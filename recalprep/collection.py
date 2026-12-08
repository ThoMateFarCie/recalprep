"""Lecture de la collection de jeux sur le PC (dossier roms) et de leurs informations."""
import json
import os
import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field, asdict
from typing import Dict, List, Optional

from . import systems as S

DATA_DIR = os.path.join(os.path.dirname(__file__), "data")
_cache: Dict[str, dict] = {}


def load_data(name: str) -> dict:
    """Charge un fichier de donnees livre avec l'outil (arcade_meta, arcade_db, freeplay_db)."""
    if name not in _cache:
        path = os.path.join(DATA_DIR, name + ".json")
        try:
            with open(path, encoding="utf-8") as f:
                _cache[name] = json.load(f)
        except OSError:
            _cache[name] = {}
    return _cache[name]


@dataclass
class Game:
    sys: str
    name: str            # nom du fichier ou du dossier dans roms/<sys>
    size: int
    is_dir: bool
    label: str
    year: int = 0
    players: int = 0
    genre: Optional[str] = None
    maker: Optional[str] = None
    regions: List[str] = field(default_factory=list)
    orient: Optional[str] = None   # 'v' = vertical (TATE)
    cocktail: bool = False
    ctl: Optional[str] = None      # joy2 / joy4 / joy8 / analog
    buttons: Optional[int] = None
    clone: bool = False
    hack: bool = False
    bios: bool = False
    power: int = 1
    freeplay: bool = False
    arcade: bool = False
    fullname: Optional[str] = None  # nom officiel complet (utile pour les images)
    remote_only: bool = False       # present sur la Recalbox mais pas dans la collection de l'ordinateur

    @property
    def key(self) -> str:
        return f"{self.sys}/{self.name}"

    @property
    def stem(self) -> str:
        return self.name if self.is_dir else os.path.splitext(self.name)[0]

    def to_dict(self) -> dict:
        d = asdict(self)
        d["key"] = self.key
        return d


def _dir_size(path: str) -> int:
    total = 0
    for root, _dirs, files in os.walk(path):
        for f in files:
            try:
                total += os.path.getsize(os.path.join(root, f))
            except OSError:
                pass
    return total


def read_gamelist(sys_dir: str) -> Dict[str, dict]:
    """Lit roms/<sys>/gamelist.xml -> {nom de fichier: {name, genre, releasedate, players, ...}}."""
    path = os.path.join(sys_dir, "gamelist.xml")
    if not os.path.isfile(path):
        return {}
    with open(path, "rb") as f:
        return parse_gamelist(f.read())


def parse_gamelist(data: bytes) -> Dict[str, dict]:
    out: Dict[str, dict] = {}
    try:
        root = ET.fromstring(data)
    except ET.ParseError:
        return out
    for g in root.iter("game"):
        p = (g.findtext("path") or "").strip()
        if not p:
            continue
        rel = re.sub(r"^\./", "", p)
        info = {t: (g.findtext(t) or "").strip() for t in
                ("name", "genre", "releasedate", "players", "developer", "publisher", "desc", "image")}
        out[rel] = info
        first = rel.split("/")[0]
        out.setdefault(first, info)
    return out


def norm_genre(g: Optional[str]) -> Optional[str]:
    if not g:
        return None
    first = re.split(r"[/,;]", g)[0].strip()
    k = first.lower()
    if k in S.GENRE_MAP:
        return S.GENRE_MAP[k]
    return first.title() if first else None


def norm_maker(m: Optional[str]) -> Optional[str]:
    if not m:
        return None
    x = re.split(r" \(| / |, ", m)[0].strip()
    if re.match(r"^(bootleg|hack)", x, re.I):
        return "Bootleg / hack"
    return x or None


def regions_of(text: Optional[str]) -> List[str]:
    out: List[str] = []
    if not text:
        return out
    for m in re.finditer(r"\(([^)]*)\)", text):
        for part in m.group(1).split(","):
            words = part.strip().split()
            w = words[0].lower() if words else ""
            r = S.REGION_MAP.get(w)
            if r and r not in out:
                out.append(r)
    return out


def power_of(sys: str, meta: Optional[dict], label: str) -> int:
    if meta:
        if sys == "mame" and meta.get("pm"):
            return int(meta["pm"])
        return int(meta.get("pw") or 1)
    base = S.SYS_POWER.get(sys, 2)
    if sys == "n64":
        low = label.lower()
        if any(k in low for k in S.N64_HEAVY):
            return 4
        if any(k in low for k in S.N64_LIGHT):
            return 2
    return base


def _year(s: Optional[str]) -> int:
    if not s:
        return 0
    digits = re.sub(r"\D", "", s)[:4]
    try:
        return int(digits.ljust(4, "0")) if digits else 0
    except ValueError:
        return 0


def make_game(sys: str, name: str, size: int, is_dir: bool, gi: dict, meta_all: dict, fp: dict,
              remote_only: bool = False) -> Game:
    is_arcade = sys in S.ARCADE_SYSTEMS
    stem = name if is_dir else os.path.splitext(name)[0]
    meta = meta_all.get(stem) if is_arcade else None
    nice = gi.get("name") or (meta or {}).get("d")
    label = nice if nice else name
    year = _year((meta or {}).get("y")) or _year(gi.get("releasedate"))
    players = int((meta or {}).get("p") or 0)
    if not players and gi.get("players"):
        nums = re.findall(r"\d+", gi["players"])
        players = int(nums[-1]) if nums else 0
    genre = (meta or {}).get("g") or norm_genre(gi.get("genre"))
    maker = norm_maker((meta or {}).get("m")) or norm_maker(gi.get("publisher")) or norm_maker(gi.get("developer"))
    regions = regions_of((meta or {}).get("d")) if meta else regions_of(name)
    if meta:
        hack = bool(meta.get("bl"))
    else:
        hack = bool(re.search(r"\[(h|b|t|f|o|a)\d*[^\]]*\]|\(hack\)", name, re.I))
    return Game(
        sys=sys, name=name, size=size, is_dir=is_dir, label=label, year=year, players=players,
        genre=genre, maker=maker, regions=regions,
        orient=(meta or {}).get("o"), cocktail=bool((meta or {}).get("c")),
        ctl=(meta or {}).get("ct"), buttons=(meta or {}).get("b"),
        clone=bool((meta or {}).get("cl")), hack=hack, bios=bool((meta or {}).get("bios")),
        power=power_of(sys, meta, label), freeplay=(sys in ("fbneo", "neogeo") and stem in fp),
        arcade=bool(meta), fullname=(meta or {}).get("d"), remote_only=remote_only,
    )


def scan(base: str) -> List[Game]:
    """Liste tous les jeux de <base>/roms."""
    roms = os.path.join(base, "roms")
    games: List[Game] = []
    if not os.path.isdir(roms):
        return games
    meta_all = load_data("arcade_meta")
    fp = load_data("freeplay_db")
    for sys in sorted(os.listdir(roms)):
        sys_dir = os.path.join(roms, sys)
        if not os.path.isdir(sys_dir) or sys in S.IGNORE_SYSTEMS:
            continue
        infos = read_gamelist(sys_dir)
        is_arcade = sys in S.ARCADE_SYSTEMS
        for entry in sorted(os.scandir(sys_dir), key=lambda e: e.name.lower()):
            name = entry.name
            if entry.is_dir():
                if name in S.IGNORE_DIRS:
                    continue
                size = _dir_size(entry.path)
                if not size:
                    continue
                is_dir = True
            else:
                ext = os.path.splitext(name)[1].lower()
                if name.startswith("_") or name.startswith(".") or ext in S.IGNORE_EXT:
                    continue
                size = entry.stat().st_size
                is_dir = False
            games.append(make_game(sys, name, size, is_dir, infos.get(name, {}), meta_all, fp))
    return games


def arcade_dependencies(game: Game) -> List[str]:
    """Jeux parents / BIOS d'arcade dont un jeu a besoin (noms sans extension)."""
    if game.sys not in S.ARCADE_SYSTEMS:
        return []
    db = load_data("arcade_db")
    deps: List[str] = []
    for k in ("fb", "m3"):
        e = db.get(k, {}).get(game.stem)
        if not e:
            continue
        for dep in (e.get("p"), e.get("b")):
            if dep and dep not in deps:
                deps.append(dep)
    return deps


def needed_bios(base: str, systems: List[str]) -> List[str]:
    """Chemins relatifs (a <base>/bios) des BIOS utiles aux consoles donnees."""
    import fnmatch
    bios_dir = os.path.join(base, "bios")
    if not os.path.isdir(bios_dir):
        return []
    root_files = [f for f in os.listdir(bios_dir) if os.path.isfile(os.path.join(bios_dir, f))]
    out: List[str] = []
    seen = set()
    for sys in systems:
        for pat in S.BIOS_MAP.get(sys, []):
            if pat.endswith("/"):
                d = os.path.join(bios_dir, pat.rstrip("/"))
                if os.path.isdir(d):
                    for root, _dirs, files in os.walk(d):
                        for f in files:
                            rel = os.path.relpath(os.path.join(root, f), bios_dir).replace(os.sep, "/")
                            if rel not in seen:
                                seen.add(rel); out.append(rel)
            else:
                for f in root_files:
                    if fnmatch.fnmatch(f.lower(), pat.lower()) and f not in seen:
                        seen.add(f); out.append(f)
    return out
