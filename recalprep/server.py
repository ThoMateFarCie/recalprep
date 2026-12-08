"""Petit serveur web local : l'interface s'ouvre dans le navigateur (Windows, macOS, Linux).
Uniquement la bibliotheque standard de Python."""
import json
import mimetypes
import os
import secrets
import string
import sys
import threading
import traceback
import urllib.parse
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import __version__, rbconf as conf, pads, power, presets, scraper, systems as S, tasks
from .app import App, fmt_size

STATIC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static")
SECRET_KEYS = ("ss_password", "ss_devpassword", "github_token")


class Api:
    def __init__(self, app: App):
        self.app = app
        self.store = presets.Store(app.tool_dir, lambda: app.backup_dir)
        self.lock = threading.Lock()   # une seule operation qui ecrit sur la Recalbox a la fois
        self.busy = None

    # ---------- utilitaires ----------
    def _task(self, title, fn):
        if self.busy and not self.busy.done:
            raise ValueError(f"une operation est deja en cours : {self.busy.title}")
        self.busy = tasks.start(title, fn)
        return dict(task=self.busy.id)

    def _games(self):
        a = self.app
        rem = a.remote_only if a.backend else []
        return [dict(g.to_dict(), present=a.is_present(g)) for g in a.games + rem]

    # ---------- etat ----------
    def get_state(self, q):
        a = self.app
        try:
            import PIL  # noqa: F401
            pillow = True
        except ImportError:
            pillow = False
        try:
            import smbclient  # noqa: F401
            smb = True
        except ImportError:
            smb = False
        return dict(version=__version__, base=a.base, has_roms=os.path.isdir(os.path.join(a.base, "roms")),
                    settings={k: v for k, v in a.settings.items() if k not in SECRET_KEYS and k != "scrape"},
                    scrape=self._scrape_opts(), connected=a.backend.label if a.backend else None,
                    count=len(a.games), power_labels=S.POWER_LABELS, pillow=pillow, smb=smb,
                    platform=sys.platform, busy=self.busy.to_dict() if self.busy and not self.busy.done else None)

    def get_games(self, q):
        return dict(games=self._games())

    def post_base(self, d):
        self.app.set_base(os.path.expanduser(d["path"].strip()))
        return self.get_state({})

    def post_rescan(self, d):
        self.app.rescan()
        if self.app.backend:
            self.app.refresh_present()
        return dict(count=len(self.app.games))

    def get_browse(self, q):
        """Navigateur de dossiers minimal (choix de la collection, sans dependance a l'OS)."""
        path = os.path.expanduser(q.get("path") or self.app.base or "~")
        if not os.path.isdir(path):
            path = os.path.expanduser("~")
        path = os.path.abspath(path)
        dirs = []
        try:
            for e in sorted(os.scandir(path), key=lambda e: e.name.lower()):
                if e.is_dir() and not e.name.startswith("."):
                    dirs.append(e.name)
        except OSError:
            pass
        roots = []
        if os.name == "nt":
            roots = [f"{c}:\\" for c in string.ascii_uppercase if os.path.exists(f"{c}:\\")]
        return dict(path=path, parent=os.path.dirname(path), dirs=dirs, roots=roots,
                    has_roms=os.path.isdir(os.path.join(path, "roms")))

    # ---------- Recalbox ----------
    def post_connect(self, d):
        self.app.connect(d.get("target", ""), d.get("user", ""), d.get("password", ""))
        return self.get_remote({})

    def post_disconnect(self, d):
        self.app.backend = None
        self.app.present = {}
        self.app.remote_only = []
        return {}

    def get_remote(self, q):
        info = self.app.remote_info()
        return dict(info, present_sizes=None)

    def post_plan(self, d):
        p = self.app.plan(d.get("selection", []), bool(d.get("delete_unselected")), d.get("bios_mode", "utiles"))
        return dict(p, add_txt=fmt_size(p["add_size"] + p["bios_size"]), gain_txt=fmt_size(p["gain"]))

    def post_apply(self, d):
        a = self.app
        args = (d.get("selection", []), bool(d.get("delete_unselected")), d.get("bios_mode", "utiles"), bool(d.get("extras", True)))
        return self._task("Copie vers la Recalbox", lambda t: a.apply(t, *args))

    def post_wipe_preview(self, d):
        t = self.app.wipe_targets(d.get("opts", {}))
        return dict(count=len(t), sample=t[:30])

    def post_wipe(self, d):
        return self._task("Vidage de la Recalbox", lambda t: self.app.wipe(t, d.get("opts", {})))

    def get_task(self, q):
        t = tasks.get(q.get("id", ""))
        if not t:
            raise ValueError("tache inconnue")
        return t.to_dict()

    # ---------- configuration ----------
    def get_config(self, q):
        return self.app.config_state()

    def post_config(self, d):
        return self.app.save_config(d.get("values", {}), d.get("ignored"), d.get("special"), bool(d.get("force")))

    def get_backups(self, q):
        return dict(backups=self.app.list_backups())

    def post_restore(self, d):
        return self.app.restore_conf(d["name"])

    # ---------- preregages ----------
    def get_selections(self, q):
        return dict(selections=self.store.list_selections())

    def post_selection_save(self, d):
        return self.store.save_selection(d["name"].strip(), d.get("keys", []), d.get("description", ""))

    def post_selection_load(self, d):
        s = self.store.load_selection(d["name"])
        known = [k for k in s["keys"] if k in self.app.by_key]
        return dict(s, keys=known, missing=len(s["keys"]) - len(known))

    def post_selection_delete(self, d):
        self.store.delete_selection(d["name"])
        return {}

    def get_profiles(self, q):
        return dict(profiles=self.store.list_profiles())

    def post_profile_capture(self, d):
        cs = self.app.config_state()
        sp = cs["special"]
        return self.store.save_profile(d["name"].strip(), cs["values"],
                                       special=dict(freeplay=sp["freeplay"] == "1", vertical=sp["vertical"], quit=sp["quit"]),
                                       ignored=cs["ignored"] if d.get("with_ignored") else None,
                                       description=d.get("description", ""))

    def post_profile_save(self, d):
        return self.store.save_profile(d["name"].strip(), d.get("values", {}), d.get("special"),
                                       d.get("ignored"), d.get("description", ""))

    def post_profile_apply(self, d):
        p = self.store.get_profile(d["name"])
        ignored = p.get("ignored") if d.get("with_ignored", True) else None
        return self.app.save_config(p.get("settings", {}), ignored, p.get("special") or None)

    def post_profile_delete(self, d):
        self.store.delete_profile(d["name"])
        return {}

    def get_snapshots(self, q):
        return dict(snapshots=self.store.list_snapshots())

    def post_snapshot(self, d):
        return self._task("Instantane de la Recalbox", lambda t: dict(name=self.store.snapshot(self.app, t)))

    def post_snapshot_restore(self, d):
        return self._task("Restauration d'un instantane",
                          lambda t: self.store.restore_snapshot(self.app, d["name"], d.get("parts", ["conf"]), t))

    def post_snapshot_games(self, d):
        import zipfile
        with zipfile.ZipFile(os.path.join(self.app.backup_dir, os.path.basename(d["name"]))) as z:
            installed = json.loads(z.read("instantane.json")).get("installed", [])
        known = [k for k in installed if k in self.app.by_key]
        return dict(keys=known, missing=len(installed) - len(known))

    # ---------- scraping ----------
    def _scrape_opts(self):
        o = dict(scraper.DEFAULTS, **self.app.settings.get("scrape", {}))
        for k in SECRET_KEYS:
            o[k + "_set"] = bool(self.app.settings.get(k))
        return o

    def post_scrape_plan(self, d):
        keys = d.get("keys") or [g.key for g in self.app.games]
        games = [self.app.by_key[k] for k in keys if k in self.app.by_key]
        per = scraper.plan(games, self.app.base)
        return dict(systems=per, total=len(games), missing=sum(v["no_image"] for v in per.values()))

    def post_scrape(self, d):
        a = self.app
        opts = dict(d.get("options", {}))
        for k in SECRET_KEYS:          # mots de passe : gardes seulement si demande
            if opts.get(k):
                if d.get("remember"):
                    a.save_settings(**{k: opts[k]})
            else:
                opts[k] = a.settings.get(k, "")
        a.save_settings(scrape={k: v for k, v in opts.items() if k not in SECRET_KEYS})
        keys = d.get("keys") or [g.key for g in a.games]
        games = [a.by_key[k] for k in keys if k in a.by_key]

        def run(t):
            r = scraper.scrape(t, a.base, games, opts, a.tool_dir)
            a.rescan()
            r["images_txt"] = fmt_size(r["images_bytes"])
            r["not_found_count"] = len(r["not_found"])
            r["not_found"] = r["not_found"][:200]
            t.say("Termine.")
            return r
        return self._task("Scraping", run)

    def post_scrape_forget(self, d):
        for k in SECRET_KEYS:
            self.app.settings.pop(k, None)
        self.app.save_settings()
        return {}

    # ---------- manettes ----------
    def get_pads(self, q):
        b = self.app.require_backend()
        return dict(pads=pads.find_pads(b), configs=pads.read_configs(b), entries=pads.ENTRIES)

    def post_pad_suggest(self, d):
        return dict(mapping=pads.suggest(int(d.get("axes", 0)), int(d.get("hats", 0)), int(d.get("buttons", 0)),
                                         d.get("layout", "standard")))

    def post_pad_save(self, d):
        a = self.app
        b = a.require_backend()
        backup = a.backup_file(conf.ES_INPUT, "es_input")
        n = pads.save(b, d.get("guid", ""), d.get("name", ""), int(d.get("axes", 0)), int(d.get("hats", 0)),
                      int(d.get("buttons", 0)), d.get("mapping", {}))
        return dict(inputs=n, backup=backup)

    def post_power(self, d):
        """Redemarrer / eteindre la Recalbox. Refuse pendant une copie (risque de carte abimee)."""
        if self.busy and not self.busy.done:
            raise ValueError(f"attends la fin de : {self.busy.title}")
        b = self.app.backend
        host = getattr(b, "host", None) or (d.get("host") or "").strip()
        label = power.run(host, d.get("action", "reboot"), d.get("user") or "root", d.get("password") or "recalboxroot")
        self.app.backend = None          # la connexion SMB ne survit pas au redemarrage
        self.app.present = {}
        self.app.remote_only = []
        return dict(done=label, host=host)

    def post_quit(self, d):
        threading.Timer(0.3, lambda: os._exit(0)).start()
        return {}


def make_handler(api: Api, token: str, allowed_hosts):
    class Handler(BaseHTTPRequestHandler):
        server_version = "recalprep"

        def log_message(self, *a):
            pass

        def _send(self, code, body: bytes, ctype="application/json; charset=utf-8"):
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            self.wfile.write(body)

        def _json(self, code, obj):
            self._send(code, json.dumps(obj, ensure_ascii=False, default=str).encode("utf-8"))

        def _host_ok(self):
            host = (self.headers.get("Host") or "").split(":")[0]
            return allowed_hosts is None or host in allowed_hosts

        def do_GET(self):
            if not self._host_ok():
                return self._send(403, b"hote refuse", "text/plain")
            u = urllib.parse.urlparse(self.path)
            if u.path.startswith("/api/"):
                return self._api("get_", u.path[5:], dict(urllib.parse.parse_qsl(u.query)))
            name = "index.html" if u.path in ("/", "") else u.path.lstrip("/")
            path = os.path.normpath(os.path.join(STATIC, name))
            if not path.startswith(STATIC) or not os.path.isfile(path):
                return self._send(404, b"introuvable", "text/plain")
            with open(path, "rb") as f:
                body = f.read()
            if name == "index.html":
                body = body.replace(b"__TOKEN__", token.encode())
            self._send(200, body, mimetypes.guess_type(path)[0] or "application/octet-stream")

        def do_POST(self):
            if not self._host_ok() or self.headers.get("X-Recalprep") != token:
                return self._send(403, b"refuse", "text/plain")
            u = urllib.parse.urlparse(self.path)
            n = int(self.headers.get("Content-Length") or 0)
            try:
                data = json.loads(self.rfile.read(n) or b"{}")
            except ValueError:
                data = {}
            self._api("post_", u.path[5:], data)

        def _api(self, prefix, name, data):
            fn = getattr(api, prefix + name.replace("/", "_").replace("-", "_"), None)
            if not fn:
                return self._json(404, dict(error="inconnu : " + name))
            try:
                self._json(200, fn(data))
            except Exception as e:
                msg = str(e) or e.__class__.__name__
                if isinstance(e, (KeyError, TypeError, AttributeError)):
                    traceback.print_exc()
                self._json(400, dict(error=msg))
    return Handler


def serve(app: App, port: int = 8765, lan: bool = False, open_browser: bool = True):
    token = secrets.token_hex(16)
    api = Api(app)
    host = "0.0.0.0" if lan else "127.0.0.1"
    allowed = None if lan else {"127.0.0.1", "localhost"}
    httpd = None
    for p in range(port, port + 20):
        try:
            httpd = ThreadingHTTPServer((host, p), make_handler(api, token, allowed))
            port = p
            break
        except OSError:
            continue
    if not httpd:
        raise SystemExit("aucun port libre pour l'interface")
    url = f"http://127.0.0.1:{port}/"
    print(f"recalprep {__version__} - interface : {url}")
    print("Laisse cette fenetre ouverte pendant l'utilisation ; ferme-la (ou Ctrl+C) pour arreter.")
    if open_browser:
        threading.Timer(0.6, lambda: webbrowser.open(url)).start()
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
