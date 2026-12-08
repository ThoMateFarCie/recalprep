"""Etat de l'application et operations sur la Recalbox."""
import json
import os
import posixpath
import time
from typing import Dict, List, Optional

from . import collection, rbconf as conf, remote
from .collection import Game

RESERVE = 30 * 1024 * 1024   # marge gardee libre sur la carte
KEEP_IN_ROMS = {".core.cfg", ".retroarch.cfg", ".recalbox.conf"}
EXTRA_DIRS = ["media", "downloaded_images", "images", "videos", "manuals"]


def fmt_size(b: float) -> str:
    sign = "-" if b < 0 else ""
    b = abs(b)
    if b >= 1024 ** 3:
        return f"{sign}{b / 1024 ** 3:.1f} Go"
    if b >= 1024 ** 2:
        return f"{sign}{b / 1024 ** 2:.0f} Mo"
    return f"{sign}{b / 1024:.0f} Ko"


class App:
    def __init__(self, base: str, tool_dir: str):
        self.base = base
        self.tool_dir = tool_dir
        self.games: List[Game] = []
        self.by_key: Dict[str, Game] = {}
        self.remote_only: List[Game] = []   # jeux presents seulement sur la Recalbox
        self.backend: Optional[remote.Backend] = None
        self.present: Dict[str, int] = {}       # cle -> taille sur la Recalbox (-1 = dossier)
        self.settings = self._load_settings()
        self.rescan()

    # ---------- reglages de l'outil ----------
    @property
    def settings_path(self) -> str:
        return os.path.join(self.tool_dir, "recalprep_reglages.json")

    def _load_settings(self) -> dict:
        try:
            with open(self.settings_path, encoding="utf-8") as f:
                return json.load(f)
        except (OSError, ValueError):
            return {}

    def save_settings(self, **kw):
        self.settings.update(kw)
        with open(self.settings_path, "w", encoding="utf-8") as f:
            json.dump(self.settings, f, indent=2, ensure_ascii=False)

    @property
    def backup_dir(self) -> str:
        d = os.path.join(self.base, "sauvegardes_recalbox")
        os.makedirs(d, exist_ok=True)
        return d

    # ---------- collection ----------
    def set_base(self, base: str):
        if not os.path.isdir(os.path.join(base, "roms")):
            raise ValueError(f"pas de dossier roms dans {base}")
        self.base = base
        self.save_settings(collection=base)
        self.rescan()

    def rescan(self):
        self.games = collection.scan(self.base)
        self.by_key = {g.key: g for g in self.games}

    # ---------- Recalbox ----------
    def connect(self, target: str, user: str = "", password: str = ""):
        self.backend = remote.connect(target, user, password)
        self.save_settings(target=target, user=user)
        self.refresh_present()

    def require_backend(self) -> remote.Backend:
        if not self.backend:
            raise remote.RemoteError("connecte-toi d'abord a une Recalbox")
        return self.backend

    def refresh_present(self):
        b = self.require_backend()
        self.present = {}
        systems = {g.sys for g in self.games} | {e.name for e in b.listdir("roms") if e.is_dir}
        for sys in systems:
            for e in b.listdir(f"roms/{sys}"):
                self.present[f"{sys}/{e.name}"] = -1 if e.is_dir else e.size
        self._find_remote_only()

    def _find_remote_only(self):
        """Jeux de la Recalbox absents de la collection de l'ordinateur (jeux livres avec Recalbox,
        homebrews, copies faites ailleurs) : ils apparaissent dans la liste pour pouvoir etre retires."""
        from . import systems as S
        b = self.backend
        extra: Dict[str, list] = {}
        for k, size in self.present.items():
            sys, name = k.split("/", 1)
            if k in self.by_key or sys in S.IGNORE_SYSTEMS or not _is_game_name(name):
                continue
            extra.setdefault(sys, []).append((name, size))
        meta_all = collection.load_data("arcade_meta")
        fp = collection.load_data("freeplay_db")
        out = []
        for sys, items in sorted(extra.items()):
            infos = {}
            try:
                if b.exists(f"roms/{sys}/gamelist.xml"):
                    infos = collection.parse_gamelist(b.read_bytes(f"roms/{sys}/gamelist.xml"))
            except Exception:
                pass
            for name, size in items:
                out.append(collection.make_game(sys, name, max(size, 0), size == -1, infos.get(name, {}),
                                                meta_all, fp, remote_only=True))
        self.remote_only = out

    def is_present(self, g: Game) -> bool:
        if g.remote_only:
            return g.key in self.present
        s = self.present.get(g.key)
        return s is not None and (g.is_dir or s == g.size)

    def remote_info(self) -> dict:
        b = self.require_backend()
        free, total = b.space()
        return dict(label=b.label, free=free, total=total,
                    present=[g.key for g in self.games if self.is_present(g)] + [g.key for g in self.remote_only],
                    remote_only=len(self.remote_only),
                    remote_systems=sorted({k.split("/")[0] for k in self.present}),
                    systems_with_games=sorted({k.split("/")[0] for k in self.present if _is_game_name(k.split("/", 1)[1])}))

    # ---------- plan de copie ----------
    def plan(self, selection: List[str], delete_unselected: bool, bios_mode: str) -> dict:
        sel = [self.by_key[k] for k in selection if k in self.by_key]
        keys = {g.key for g in sel}
        to_copy = [g for g in sel if not self.is_present(g)]
        added_deps = []
        for g in list(to_copy):
            for dep in collection.arcade_dependencies(g):
                k = f"{g.sys}/{dep}.zip"
                d = self.by_key.get(k)
                if d and k not in keys and not self.is_present(d):
                    to_copy.append(d); keys.add(k); added_deps.append(k)
        keep = keys | set(selection)
        # tout ce qui est sur la Recalbox sous ce nom, meme dans une autre version (taille differente)
        unchecked = [g for g in self.games + self.remote_only if g.key in self.present and g.key not in keep]
        to_delete = unchecked if delete_unselected else []
        bios = []
        if bios_mode == "utiles":
            bios = collection.needed_bios(self.base, sorted({g.sys for g in sel}))
        elif bios_mode == "tous":
            bdir = os.path.join(self.base, "bios")
            for root, _d, files in os.walk(bdir):
                for f in files:
                    bios.append(os.path.relpath(os.path.join(root, f), bdir).replace(os.sep, "/"))
        if self.backend and bios:      # ne compter que les BIOS absents ou differents
            b = self.backend
            bios = [r for r in bios if not (b.exists(f"bios/{r}") and
                    b.size(f"bios/{r}") == os.path.getsize(os.path.join(self.base, "bios", *r.split("/"))))]
        bios_size = sum(os.path.getsize(os.path.join(self.base, "bios", *r.split("/"))) for r in bios)
        add = sum(g.size for g in to_copy)
        gain = sum(g.size for g in to_delete)
        return dict(copy=[g.key for g in to_copy], delete=[g.key for g in to_delete], deps=added_deps,
                    bios=bios, add_size=add, bios_size=bios_size, gain=gain,
                    unchecked_present=0 if delete_unselected else len(unchecked))

    def apply(self, task, selection: List[str], delete_unselected: bool, bios_mode: str, extras: bool):
        b = self.require_backend()
        p = self.plan(selection, delete_unselected, bios_mode)
        failed, done = [], 0
        total = max(1, p["add_size"] + p["bios_size"])
        # 1. suppressions (liberent de la place)
        for k in p["delete"]:
            task.say(f"Suppression : {k}")
            try:
                b.remove(f"roms/{k}")
            except Exception as e:
                failed.append(f"{k} : suppression impossible ({e})")
        # 2. BIOS d'abord (sans eux les jeux ne servent a rien)
        for rel in p["bios"]:
            local = os.path.join(self.base, "bios", *rel.split("/"))
            size = os.path.getsize(local)
            if b.exists(f"bios/{rel}") and b.size(f"bios/{rel}") == size:
                done += size; continue
            task.say(f"BIOS : {rel}")
            if not b.upload(local, f"bios/{rel}"):
                failed.append(f"bios/{rel} : copie incomplete, retiree")
            done += size
            task.progress = done / total
        # 3. jeux, avec controle de place avant chacun
        for k in p["copy"]:
            g = self.by_key[k]
            free, _t = b.space()
            if free is not None and free < g.size + RESERVE:
                failed.append(f"{k} : pas assez de place ({fmt_size(free)} libres)")
                done += g.size; task.progress = done / total
                continue
            task.say(f"Copie : {k} ({fmt_size(g.size)})")
            local = os.path.join(self.base, "roms", g.sys, g.name)

            def prog(n, _base=done):
                task.progress = min(1.0, (prog.acc + n) / total)
                prog.acc += n
            prog.acc = done
            if b.upload(local, f"roms/{k}", prog):
                pass
            else:
                failed.append(f"{k} : copie incomplete, retiree")
            done += g.size
            task.progress = done / total
        # 4. listes de jeux et images des consoles concernees
        if extras:
            for sys in sorted({k.split("/")[0] for k in selection}):
                sdir = os.path.join(self.base, "roms", sys)
                gl = os.path.join(sdir, "gamelist.xml")
                if os.path.isfile(gl):
                    task.say(f"Liste de jeux : {sys}")
                    b.upload(gl, f"roms/{sys}/gamelist.xml")
                for d in EXTRA_DIRS:
                    if os.path.isdir(os.path.join(sdir, d)):
                        free, _t = b.space()
                        if free is not None and free < 100 * 1024 * 1024:
                            failed.append(f"images de {sys} non copiees : moins de 100 Mo libres")
                            break
                        task.say(f"Images : {sys}/{d}")
                        b.upload(os.path.join(sdir, d), f"roms/{sys}/{d}")
        self.refresh_present()
        task.say("Termine." if not failed else f"Termine avec {len(failed)} probleme(s).")
        return dict(failed=failed, copied=len(p["copy"]), deleted=len(p["delete"]), bios=len(p["bios"]))

    # ---------- vidage ----------
    def wipe_targets(self, opts: dict) -> List[str]:
        b = self.require_backend()
        out = []
        for e in b.listdir("roms"):
            if not e.is_dir:
                if opts.get("temp") and e.name.startswith(("tmp-recalprep-", "tmp-choisir-")):
                    out.append(f"roms/{e.name}")
                continue
            for f in b.listdir(f"roms/{e.name}"):
                n = f.name
                if n.startswith(("tmp-recalprep-", "tmp-choisir-")) or n.endswith(".tmp-choisir"):
                    if opts.get("temp"):
                        out.append(f"roms/{e.name}/{n}")
                    continue
                if n.startswith("_") or n in KEEP_IN_ROMS:
                    continue
                out.append(f"roms/{e.name}/{n}")
        for opt, folder in (("bios", "bios"), ("screenshots", "screenshots"), ("saves", "saves")):
            if opts.get(opt):
                out += [f"{folder}/{e.name}" for e in b.listdir(folder)]
        if opts.get("temp"):
            for e in b.listdir("system"):
                if e.name.startswith(("recalbox.conf.backup-", "tmp-recalprep-", "tmp-choisir-")):
                    out.append(f"system/{e.name}")
        return out

    def wipe(self, task, opts: dict):
        b = self.require_backend()
        free_before, _t = b.space()
        left = []
        for attempt in (1, 2):
            targets = self.wipe_targets(opts)
            if not targets:
                break
            for i, rel in enumerate(targets):
                task.say(f"Suppression (passe {attempt}) : {rel}")
                try:
                    b.remove(rel)
                except Exception:
                    pass
                task.progress = (i + 1) / len(targets)
            left = self.wipe_targets(opts)
        self.refresh_present()
        free_after, _t = b.space()
        return dict(left=left[:20], left_count=len(left),
                    freed=(free_after - free_before) if (free_before is not None and free_after is not None) else None)

    # ---------- configuration ----------
    def read_conf(self) -> conf.RecalboxConf:
        b = self.require_backend()
        try:
            text = b.read_text(conf.CONF)
        except Exception as e:
            # surtout ne pas confondre "illisible" et "vide" : on ecrirait une configuration vide par-dessus
            if b.exists(conf.CONF):
                raise remote.RemoteError(f"recalbox.conf est sur la Recalbox mais n'a pas pu etre lu ({e}). "
                                         "Reconnecte-toi (bouton Connecter) puis reessaie.")
            raise remote.RemoteError("recalbox.conf introuvable sur la Recalbox (dossier system du partage). "
                                     "Reconnecte-toi, et verifie que l'adresse est bien celle de la Recalbox.")
        return conf.RecalboxConf(text)

    def backup_conf(self, suffix: str = "") -> str:
        b = self.require_backend()
        name = f"recalbox-{_safe(b.label)}-{time.strftime('%Y%m%d-%H%M%S')}{suffix}.conf"
        path = unique_path(self.backup_dir, name)
        data = b.read_bytes(conf.CONF)     # erreur si illisible : pas de modification sans sauvegarde
        with open(path, "wb") as f:
            f.write(data)
        return path

    def backup_file(self, rel: str, prefix: str) -> Optional[str]:
        """Copie un fichier de la Recalbox dans sauvegardes_recalbox avant de le modifier."""
        b = self.require_backend()
        if not b.exists(rel):
            return None
        ext = os.path.splitext(rel)[1] or ".txt"
        path = unique_path(self.backup_dir, f"{prefix}-{_safe(b.label)}-{time.strftime('%Y%m%d-%H%M%S')}{ext}")
        with open(path, "wb") as f:
            f.write(b.read_bytes(rel))
        return os.path.basename(path)

    def config_state(self) -> dict:
        b = self.require_backend()
        c = self.read_conf()
        vals = c.values()
        free, _t = b.space()
        return dict(
            settings=conf.SETTINGS, values={s["key"]: vals.get(s["key"], s["default"]) for s in conf.SETTINGS},
            ignored=conf.ignored_systems(vals),
            systems=sorted({g.sys for g in self.games} | {k.split("/")[0] for k in self.present}),
            special=conf.special_state(b), vertical_choices=conf.VERTICAL_CHOICES, quit_choices=conf.QUIT_CHOICES,
            conf_size=len(c.text), conf_ok=c.size_ok(), free=free,
            dynamic=dict(boot=self.boot_choices(vals), themes=self.theme_choices(vals)),
        )

    def boot_choices(self, vals: Dict[str, str]) -> List[List[str]]:
        out = [["allgames", "Tous les jeux (une seule liste)"], ["arcade", "Arcade (FBNeo, MAME, Neo-Geo)"],
               ["favorites", "Favoris"], ["multiplayers", "Multijoueur"], ["lastplayed", "Derniers joues"]]
        with_games = {k.split("/")[0] for k in self.present if _is_game_name(k.split("/", 1)[1])}
        out += [[s, s] for s in sorted(with_games)]
        cur = vals.get("emulationstation.selectedsystem")
        if cur and cur not in [k for k, _ in out]:
            out.append([cur, cur])
        return out

    def theme_choices(self, vals: Dict[str, str]) -> List[List[str]]:
        b = self.require_backend()
        found = {"recalbox-next"}
        for d in ("themes", "system/.emulationstation/themes"):
            for e in b.listdir(d):
                if e.is_dir and not e.name.startswith("."):
                    found.add(e.name)
        cur = vals.get("emulationstation.theme.folder")
        if cur:
            found.add(cur)
        return [[t, t + (" (theme d'origine)" if t == "recalbox-next" else "")] for t in sorted(found, key=lambda t: (t != "recalbox-next", t.lower()))]

    def arcade_names(self) -> Dict[str, List[str]]:
        names: Dict[str, List[str]] = {"fbneo": [], "neogeo": []}
        for g in self.games:
            if g.sys in names and not g.is_dir:
                names[g.sys].append(g.stem)
        for k in self.present:
            sys, n = k.split("/", 1)
            if sys in names and n.lower().endswith(".zip"):
                names[sys].append(n[:-4])
        return names

    def save_config(self, values: Dict[str, str], ignored: Optional[List[str]] = None,
                    special: Optional[dict] = None, force: bool = False) -> dict:
        b = self.require_backend()
        free, _t = b.space()
        if free is not None and free < 5 * 1024 * 1024:
            raise remote.RemoteError(f"plus que {fmt_size(free)} libres sur la Recalbox : libere de la place d'abord")
        c = self.read_conf()
        if not c.size_ok() and not force:
            raise remote.RemoteError(f"recalbox.conf ne fait que {len(c.text)} caracteres au lieu d'environ 22 000 : il a ete "
                                     "abime (carte pleine ?). Restaure d'abord une sauvegarde (onglet Configuration).")
        backup = self.backup_conf()
        before = c.values()
        values = dict(values or {})
        need = {"allgames": "emulationstation.collection.allgames", "arcade": "emulationstation.arcade",
                "multiplayers": "emulationstation.collection.multiplayers", "lastplayed": "emulationstation.collection.lastplayed"}
        boot = values.get("emulationstation.selectedsystem", before.get("emulationstation.selectedsystem"))
        if boot in need:      # la liste choisie au demarrage doit exister
            values[need[boot]] = "1"
        changed = []
        for k, v in (values or {}).items():
            v = str(v)
            cur = before.get(k, conf.SETTINGS_BY_KEY.get(k, {}).get("default"))
            if v != cur:
                c.set(k, v); changed.append(k)
        if ignored is not None:
            now = set(ignored)
            systems = set(self.config_state()["systems"]) | set(conf.ignored_systems(before))
            if now and now >= systems:
                raise ValueError("toutes les consoles seraient masquees")
            for s in systems:
                want = "1" if s in now else "0"
                if before.get(f"{s}.ignore", "0") != want:
                    c.set(f"{s}.ignore", want); changed.append(f"{s}.ignore")
        if changed:
            b.write_text_safe(conf.CONF, c.text)
        if special is not None:
            conf.apply_special(b, special.get("freeplay") in (True, "1", 1), special.get("vertical", "disabled"),
                               special.get("quit", ""), self.arcade_names())
        return dict(changed=changed, backup=os.path.basename(backup))

    def restore_conf(self, filename: str) -> dict:
        b = self.require_backend()
        path = os.path.join(self.backup_dir, os.path.basename(filename))
        with open(path, encoding="utf-8", errors="replace") as f:
            text = f.read()
        free, _t = b.space()
        if free is not None and free < 5 * 1024 * 1024:
            raise remote.RemoteError("pas assez de place sur la Recalbox pour restaurer sans risque")
        before = self.backup_conf("-avant-restauration")
        b.write_text_safe(conf.CONF, text)
        return dict(restored=os.path.basename(path), backup=os.path.basename(before))

    def list_backups(self) -> List[dict]:
        out = []
        for f in sorted(os.listdir(self.backup_dir), reverse=True):
            p = os.path.join(self.backup_dir, f)
            if os.path.isfile(p):
                out.append(dict(name=f, size=os.path.getsize(p), ok=os.path.getsize(p) >= 5000 if f.endswith(".conf") else True))
        return out


def _is_game_name(n: str) -> bool:
    from . import systems as S
    low = n.lower()
    return not (n.startswith(("_", ".", "tmp-")) or low in ("gamelist.xml", "gamelist.xml.bak") or n in S.IGNORE_DIRS
                or os.path.splitext(low)[1] in S.IGNORE_EXT)


def _safe(label: str) -> str:
    import re
    s = re.sub(r"[^\w.-]+", "_", label).strip("_")
    return s[-60:].strip("_")   # la fin du chemin distingue mieux deux machines que son debut


def unique_path(folder: str, name: str) -> str:
    """Chemin libre dans folder : ajoute -2, -3... si un fichier du meme nom existe deja
    (deux sauvegardes dans la meme seconde ne doivent jamais s'ecraser)."""
    stem, ext = os.path.splitext(name)
    path, n = os.path.join(folder, name), 2
    while os.path.exists(path):
        path, n = os.path.join(folder, f"{stem}-{n}{ext}"), n + 1
    return path
