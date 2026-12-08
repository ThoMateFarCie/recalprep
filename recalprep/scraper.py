"""Moteur de scraping : prepare la collection sur le PC (une fois pour toutes les Recalbox).

- Fiches arcade hors ligne (nom officiel, annee, fabricant, genre, joueurs) depuis les donnees livrees.
- Images libretro-thumbnails (gratuit, sans compte) : captures, jaquettes ou ecrans titres,
  avec rapprochement des noms et reduction du poids (Pillow, facultatif).
- ScreenScraper (option, experimental) : descriptions et images, avec identifiants utilisateur
  et identifiants developpeur ScreenScraper.
- Fusion non destructive dans roms/<systeme>/gamelist.xml (les infos deja presentes sont gardees).

Les images vont dans roms/<systeme>/media/images/ ; la copie vers la Recalbox se fait ensuite avec
l'option "gamelists et images" de l'onglet Jeux."""
import difflib
import io
import json
import os
import re
import shutil
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
import zlib
from concurrent.futures import ThreadPoolExecutor
from typing import Callable, Dict, List, Optional, Tuple

from . import systems as S
from .collection import Game, load_data

KINDS = {"snap": "Named_Snaps", "boxart": "Named_Boxarts", "title": "Named_Titles"}
UA = "recalprep/1.0 (preparation Recalbox)"
RAW = "https://raw.githubusercontent.com/libretro-thumbnails/{repo}/master/{kind}/{name}.png"
OFFICIAL = "https://thumbnails.libretro.com/{system}/{kind}/{name}.png"
CACHE_DAYS = 30
_BAD = re.compile(r'[&*/:`<>?\\|"]')


def thumb_name(name: str) -> str:
    """Nom de fichier libretro : certains caracteres sont remplaces par _."""
    return _BAD.sub("_", name)


def repo_of(system_name: str) -> str:
    return system_name.replace(" ", "_")


def _http(url: str, timeout: int = 20, headers: Optional[dict] = None) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": UA, **(headers or {})})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


# ------------------------------------------------------------------ rapprochement des noms
_TAG = re.compile(r"\s*[\(\[][^\)\]]*[\)\]]")
_NOISE = {"hack", "hb", "homebrew", "beta", "proto", "prototype", "demo", "sample", "bootleg", "pirate", "unl"}


def _base(name: str) -> str:
    b = _TAG.sub("", name).strip().lower()
    m = re.match(r"^(.*), (the|a|an|le|la|les|l')$", b)
    if m:
        b = f"{m.group(2)} {m.group(1)}"
    b = b.replace("&", " and ").replace("_", " ")
    return " ".join(re.findall(r"[a-z0-9]+", b))


def _tags(name: str) -> set:
    out = set()
    for t in re.findall(r"[\(\[]([^\)\]]*)[\)\]]", name):
        for p in re.split(r"[,~/]| - ", t):
            p = " ".join(re.findall(r"[a-z0-9]+", p.lower()))
            if p:
                out.add(p)
    return out


class Matcher:
    """Trouve le meilleur nom d'image dans la liste d'un systeme."""

    def __init__(self, names: List[str]):
        self.names = names
        self.exact = {n.lower(): n for n in names}
        self.by_base: Dict[str, List[str]] = {}
        for n in names:
            self.by_base.setdefault(_base(n), []).append(n)
        self.bases = list(self.by_base)

    def find(self, candidates: List[str]) -> Optional[str]:
        cands = [thumb_name(c) for c in candidates if c]
        for c in cands:
            if c.lower() in self.exact:
                return self.exact[c.lower()]
        best, best_score = None, 0.0
        for c in cands:
            base, tags = _base(c), _tags(c)
            if not base:
                continue
            pool = self.by_base.get(base)
            ratio = 1.0
            if not pool:
                close = difflib.get_close_matches(base, self.bases, n=1, cutoff=0.88)
                if not close:
                    continue
                ratio = difflib.SequenceMatcher(None, base, close[0]).ratio()
                pool = self.by_base[close[0]]
            for n in pool:
                nt = _tags(n)
                score = ratio * 100 + 5 * len(tags & nt) - 2 * len(nt - tags)
                if any(w in t.split() for t in nt - tags for w in _NOISE):
                    score -= 30           # eviter les hacks / prototypes si le jeu n'en est pas un
                if score > best_score:
                    best, best_score = n, score
        return best


# ------------------------------------------------------------------ listes d'images (avec cache)
class ThumbIndex:
    def __init__(self, cache_dir: str, github_token: str = "", lister: Optional[Callable] = None):
        self.cache_dir = cache_dir
        self.token = github_token
        self.lister = lister            # remplacable pour les tests
        self.errors: List[str] = []
        os.makedirs(cache_dir, exist_ok=True)
        self._mem: Dict[Tuple[str, str], Optional[Matcher]] = {}

    def matcher(self, system_name: str, kind: str) -> Optional[Matcher]:
        key = (system_name, kind)
        if key not in self._mem:
            names = self._names(system_name, kind)
            self._mem[key] = Matcher(names) if names else None
        return self._mem[key]

    def _names(self, system_name: str, kind: str) -> List[str]:
        path = os.path.join(self.cache_dir, f"{repo_of(system_name)}__{kind}.json")
        if os.path.exists(path) and time.time() - os.path.getmtime(path) < CACHE_DAYS * 86400:
            try:
                with open(path, encoding="utf-8") as f:
                    return json.load(f)
            except (OSError, ValueError):
                pass
        sources = [self.lister] if self.lister else [self._from_github, self._from_official]
        for src in sources:
            try:
                names = src(system_name, kind)
                if names:
                    with open(path, "w", encoding="utf-8") as f:
                        json.dump(names, f)
                    return names
            except Exception as e:
                self.errors.append(f"{system_name} / {kind} : {e}")
        if os.path.exists(path):         # cache perime mais mieux que rien
            try:
                with open(path, encoding="utf-8") as f:
                    return json.load(f)
            except (OSError, ValueError):
                pass
        return []

    def _gh(self, url: str):
        h = {"Accept": "application/vnd.github+json"}
        if self.token:
            h["Authorization"] = f"Bearer {self.token}"
        return json.loads(_http(url, 30, h))

    def _from_github(self, system_name: str, kind: str) -> List[str]:
        api = f"https://api.github.com/repos/libretro-thumbnails/{repo_of(system_name)}/git/trees/"
        root = self._gh(api + "master")
        sha = next((t["sha"] for t in root.get("tree", []) if t["path"] == kind), None)
        if not sha:
            return []
        sub = self._gh(api + sha)
        return [t["path"][:-4] for t in sub.get("tree", []) if t["path"].lower().endswith(".png")]

    def _from_official(self, system_name: str, kind: str) -> List[str]:
        url = "https://thumbnails.libretro.com/" + urllib.parse.quote(f"{system_name}/{kind}/")
        html = _http(url, 30).decode("utf-8", errors="replace")
        return [urllib.parse.unquote(h)[:-4] for h in re.findall(r'href="([^"/?]+\.png)"', html)]


def download_thumb(system_name: str, kind: str, name: str, fetch=_http) -> Optional[bytes]:
    """Telecharge une image ; suit les liens symboliques du depot (alias d'un autre nom)."""
    q = urllib.parse.quote
    for _ in range(3):
        data = None
        for url in (RAW.format(repo=q(repo_of(system_name)), kind=kind, name=q(name)),
                    OFFICIAL.format(system=q(system_name), kind=kind, name=q(name))):
            try:
                data = fetch(url)
                break
            except Exception:
                continue
        if not data:
            return None
        if data[:8] == b"\x89PNG\r\n\x1a\n" or data[:3] == b"\xff\xd8\xff":
            return data
        txt = data[:300].decode("utf-8", errors="replace").strip()    # lien symbolique : "../Named_Snaps/Autre nom.png"
        if txt.lower().endswith(".png") and "\n" not in txt:
            parts = txt.split("/")
            if len(parts) >= 2 and parts[-2] in KINDS.values():
                kind = parts[-2]
            name = parts[-1][:-4]
            continue
        return None
    return None


def shrink(data: bytes, max_width: int, quality: int) -> Tuple[bytes, str]:
    """Reduit l'image (largeur max) et garde le plus leger entre PNG et JPEG
    (les captures de consoles 8/16 bits restent souvent plus legeres en PNG).
    Sans Pillow : image d'origine."""
    ext0 = ".jpg" if data[:3] == b"\xff\xd8\xff" else ".png"
    try:
        from PIL import Image
    except ImportError:
        return data, ext0
    try:
        im = Image.open(io.BytesIO(data))
        im.load()
        resized = bool(max_width and im.width > max_width)
        if resized:
            if im.mode not in ("RGB", "RGBA"):
                im = im.convert("RGBA")
            im = im.resize((max_width, max(1, round(im.height * max_width / im.width))), Image.LANCZOS)
        best = [] if resized else [(data, ext0)]
        out = io.BytesIO()
        im.save(out, "PNG", optimize=True)
        best.append((out.getvalue(), ".png"))
        rgb = im
        if im.mode in ("RGBA", "LA", "P"):
            rgba = im.convert("RGBA")
            rgb = Image.new("RGB", im.size, (0, 0, 0))
            rgb.paste(rgba, mask=rgba.split()[-1])
        elif im.mode != "RGB":
            rgb = im.convert("RGB")
        out = io.BytesIO()
        rgb.save(out, "JPEG", quality=quality, optimize=True)
        best.append((out.getvalue(), ".jpg"))
        return min(best, key=lambda x: len(x[0]))
    except Exception:
        return data, ext0


# ------------------------------------------------------------------ gamelist.xml
FIELDS = ["name", "desc", "image", "rating", "releasedate", "developer", "publisher", "genre", "players"]


def merge_gamelist(sys_dir: str, infos: Dict[str, dict], overwrite: bool = False) -> int:
    """Fusionne {chemin relatif: {champ: valeur}} dans gamelist.xml. Ne remplace pas une info existante
    (sauf overwrite). Sauvegarde l'ancien fichier en gamelist.xml.bak. Renvoie le nombre de jeux touches."""
    path = os.path.join(sys_dir, "gamelist.xml")
    root = None
    if os.path.exists(path):
        try:
            root = ET.parse(path).getroot()
        except ET.ParseError:
            shutil.copy2(path, path + ".illisible")
    if root is None:
        root = ET.Element("gameList")
    index = {}
    for g in root.findall("game"):
        p = re.sub(r"^\./", "", (g.findtext("path") or "").strip())
        if p:
            index[p] = g
    touched = 0
    for rel, info in infos.items():
        g = index.get(rel)
        if g is None:
            g = ET.SubElement(root, "game")
            ET.SubElement(g, "path").text = "./" + rel
            index[rel] = g
        changed = False
        for k in FIELDS:
            v = info.get(k)
            if v in (None, ""):
                continue
            el = g.find(k)
            if el is None:
                el = ET.SubElement(g, k)
            elif (el.text or "").strip() and not overwrite:
                continue
            if (el.text or "") != str(v):
                el.text = str(v)
                changed = True
        touched += changed
    if touched:
        if os.path.exists(path) and not os.path.exists(path + ".bak"):
            shutil.copy2(path, path + ".bak")
        if hasattr(ET, "indent"):
            ET.indent(root)
        tmp = path + ".tmp"
        ET.ElementTree(root).write(tmp, encoding="utf-8", xml_declaration=True)
        os.replace(tmp, path)
    return touched


# ------------------------------------------------------------------ ScreenScraper (option)
class ScreenScraper:
    """API v2 de screenscraper.fr. Demande des identifiants developpeur (devid / devpassword, a demander
    a ScreenScraper) ; le compte utilisateur (ssid / sspassword) est facultatif mais donne plus de requetes."""
    URL = "https://api.screenscraper.fr/api2/jeuInfos.php"

    def __init__(self, devid: str, devpassword: str, ssid: str = "", sspassword: str = "", fetch=_http):
        if not (devid and devpassword):
            raise ValueError("ScreenScraper : identifiants developpeur manquants")
        self.auth = dict(devid=devid, devpassword=devpassword, softname="recalprep", output="json")
        if ssid:
            self.auth.update(ssid=ssid, sspassword=sspassword)
        self.fetch = fetch

    @staticmethod
    def crc(path: str) -> str:
        c = 0
        with open(path, "rb") as f:
            for buf in iter(lambda: f.read(1 << 20), b""):
                c = zlib.crc32(buf, c)
        return f"{c & 0xffffffff:08X}"

    def lookup(self, game: Game, path: str) -> Optional[dict]:
        sid = S.SCREENSCRAPER_IDS.get(game.sys)
        params = dict(self.auth, romtype="rom", romnom=game.name)
        if sid:
            params["systemeid"] = sid
        if not game.is_dir:
            params.update(crc=self.crc(path), romtaille=game.size)
        try:
            data = json.loads(self.fetch(self.URL + "?" + urllib.parse.urlencode(params), 30))
        except Exception:
            return None
        jeu = (data.get("response") or {}).get("jeu")
        if not jeu:
            return None

        def pick(items, key="langue", order=("fr", "en", "wor", "eu", "us", "jp")):
            items = items or []
            for o in order:
                for it in items:
                    if it.get(key) == o or it.get("region") == o:
                        return it.get("text")
            return items[0].get("text") if items else None

        genre = None
        if jeu.get("genres"):
            genre = pick(jeu["genres"][0].get("noms"))
        note = (jeu.get("note") or {}).get("text")
        info = dict(name=pick(jeu.get("noms"), key="region"), desc=pick(jeu.get("synopsis")),
                    developer=(jeu.get("developpeur") or {}).get("text"),
                    publisher=(jeu.get("editeur") or {}).get("text"), genre=genre,
                    players=(jeu.get("joueurs") or {}).get("text"),
                    rating=f"{int(note) / 20:.2f}" if note and str(note).isdigit() else None)
        date = pick(jeu.get("dates"), key="region")
        if date:
            info["releasedate"] = _date(date)
        medias = {}
        for m in jeu.get("medias") or []:
            medias.setdefault(m.get("type"), m.get("url"))
        info["_media"] = medias
        return info

    def media(self, info: dict, kind: str) -> Optional[bytes]:
        want = {"snap": ["ss", "sstitle"], "boxart": ["box-2D", "ss"], "title": ["sstitle", "ss"]}[kind]
        for t in want:
            url = (info.get("_media") or {}).get(t)
            if url:
                try:
                    return self.fetch(url, 30)
                except Exception:
                    pass
        return None


def _date(text: str) -> Optional[str]:
    d = re.sub(r"\D", "", str(text or ""))
    if len(d) >= 8:
        return d[:8] + "T000000"
    if len(d) == 6:
        return d + "01T000000"
    if len(d) == 4:
        return d + "0101T000000"
    return None


# ------------------------------------------------------------------ fiches arcade hors ligne
def arcade_info(game: Game) -> dict:
    meta = load_data("arcade_meta").get(game.stem) or {}
    if not meta:
        return {}
    y = re.sub(r"\D", "", str(meta.get("y") or ""))[:4]
    return dict(name=meta.get("d"), releasedate=_date(y),
                developer=meta.get("m"), publisher=meta.get("m"), genre=meta.get("g"),
                players=str(meta["p"]) if meta.get("p") else None)


# ------------------------------------------------------------------ orchestration
DEFAULTS = dict(kind="snap", max_width=480, quality=85, overwrite_images=False, overwrite_info=False,
                use_arcade=True, use_libretro=True, use_screenscraper=False, workers=4)


def plan(games: List[Game], base: str) -> dict:
    """Ce qui manque : jeux sans image / sans fiche, par systeme."""
    out: Dict[str, dict] = {}
    for g in games:
        d = out.setdefault(g.sys, dict(games=0, no_image=0, supported=g.sys in S.LIBRETRO_NAMES))
        d["games"] += 1
        if not _existing_image(base, g):
            d["no_image"] += 1
    return out


def _existing_image(base: str, g: Game) -> Optional[str]:
    d = os.path.join(base, "roms", g.sys, "media", "images")
    for ext in (".jpg", ".png"):
        p = os.path.join(d, g.stem + ext)
        if os.path.exists(p):
            return p
    return None


def scrape(task, base: str, games: List[Game], options: dict, tool_dir: str,
           lister: Optional[Callable] = None, fetch=_http) -> dict:
    o = dict(DEFAULTS, **{k: v for k, v in (options or {}).items() if v is not None})
    kind = KINDS.get(o["kind"], "Named_Snaps")
    idx = ThumbIndex(os.path.join(tool_dir, "cache", "vignettes"), o.get("github_token", ""), lister)
    ss = None
    if o["use_screenscraper"]:
        ss = ScreenScraper(o.get("ss_devid", ""), o.get("ss_devpassword", ""), o.get("ss_user", ""),
                           o.get("ss_password", ""), fetch)
    by_sys: Dict[str, List[Game]] = {}
    for g in games:
        by_sys.setdefault(g.sys, []).append(g)
    stats = dict(images=0, images_bytes=0, infos=0, not_found=[], skipped=0, errors=[])
    total = max(1, len(games))
    done = [0]

    for sys, glist in sorted(by_sys.items()):
        sys_dir = os.path.join(base, "roms", sys)
        img_dir = os.path.join(sys_dir, "media", "images")
        infos: Dict[str, dict] = {}
        system_names = [S.LIBRETRO_NAMES[sys]] if sys in S.LIBRETRO_NAMES else []
        if sys in S.ARCADE_SYSTEMS:      # l'arcade cherche aussi dans l'autre depot
            system_names += [n for n in ("FBNeo - Arcade Games", "MAME") if n not in system_names]
        if task:
            task.say(f"{sys} : {len(glist)} jeu(x)")

        def one(g: Game):
            info: Dict[str, str] = {}
            if o["use_arcade"] and sys in S.ARCADE_SYSTEMS:
                info.update({k: v for k, v in arcade_info(g).items() if v})
            ssinfo = None
            if ss:
                ssinfo = ss.lookup(g, os.path.join(sys_dir, g.name))
                if ssinfo:
                    for k, v in ssinfo.items():
                        if v and not k.startswith("_") and (k not in info or k == "desc"):
                            info[k] = v
            existing = _existing_image(base, g)
            img_rel = None
            if existing and not o["overwrite_images"]:
                img_rel = "./media/images/" + os.path.basename(existing)
                result = "deja"
            else:
                data = None
                if o["use_libretro"]:
                    meta = (load_data("arcade_meta").get(g.stem) or {}) if g.arcade else {}
                    cands = [g.stem, g.fullname, meta.get("dm"), g.label, info.get("name")]
                    for sn in system_names:
                        m = idx.matcher(sn, kind)
                        hit = m.find(cands) if m else (g.stem if not g.arcade else None)
                        if hit:
                            data = download_thumb(sn, kind, hit, fetch)
                            if data:
                                break
                if not data and ss and ssinfo:
                    data = ss.media(ssinfo, o["kind"])
                if data:
                    small, ext = shrink(data, int(o["max_width"]), int(o["quality"]))
                    os.makedirs(img_dir, exist_ok=True)
                    for old in (".jpg", ".png"):
                        p = os.path.join(img_dir, g.stem + old)
                        if old != ext and os.path.exists(p):
                            os.remove(p)
                    with open(os.path.join(img_dir, g.stem + ext), "wb") as f:
                        f.write(small)
                    img_rel = f"./media/images/{g.stem}{ext}"
                    result = ("image", len(small))
                else:
                    result = "absent"
            if img_rel:
                info["image"] = img_rel
            return g, info, result

        with ThreadPoolExecutor(max_workers=1 if ss else max(1, int(o["workers"]))) as pool:
            for g, info, result in pool.map(one, glist):
                done[0] += 1
                if task:
                    task.progress = done[0] / total
                if result == "absent":
                    stats["not_found"].append(g.key)
                elif result == "deja":
                    stats["skipped"] += 1
                else:
                    stats["images"] += 1
                    stats["images_bytes"] += result[1]
                if info:
                    rel = g.name + ("/" + _main_file(sys_dir, g) if g.is_dir else "")
                    infos[rel.rstrip("/")] = info
        if infos:
            stats["infos"] += merge_gamelist(sys_dir, infos, o["overwrite_info"])
    stats["errors"] = idx.errors[:20]
    return stats


def _main_file(sys_dir: str, g: Game) -> str:
    """Pour un jeu en dossier (CD), Recalbox pointe sur le fichier de lancement (.m3u / .cue / ...)."""
    d = os.path.join(sys_dir, g.name)
    files = sorted(os.listdir(d)) if os.path.isdir(d) else []
    for ext in (".m3u", ".cue", ".chd", ".gdi", ".iso", ".pbp", ".ccd"):
        for f in files:
            if f.lower().endswith(ext):
                return f
    return ""
