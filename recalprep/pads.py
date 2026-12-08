"""Manettes : liste des manettes vues par la Recalbox et ecriture manuelle d'une configuration
dans system/.emulationstation/es_input.cfg (pour les manettes que Recalbox ne retient pas,
ou pour une borne a 4 boutons sans SELECT ni HOTKEY)."""
import re
import xml.etree.ElementTree as ET
from typing import Dict, List, Optional

from . import rbconf as conf

ENTRIES = [("up", "Haut"), ("down", "Bas"), ("left", "Gauche"), ("right", "Droite"), ("a", "A"), ("b", "B"),
           ("x", "X"), ("y", "Y"), ("start", "START"), ("select", "SELECT (piece)"), ("hotkey", "HOTKEY"),
           ("l1", "L1"), ("r1", "R1"), ("l2", "L2"), ("r2", "R2")]
HAT_DIRS = [(1, "haut"), (2, "droite"), (4, "bas"), (8, "gauche")]
_LOG = re.compile(r"\[Input\] (Unknown|Added) joystick (.*?) \(GUID: ([0-9a-fA-F]+),.*?Axis: (\d+), Hats: (\d+), Buttons: (\d+)\)")


def find_pads(backend) -> List[dict]:
    found: Dict[str, dict] = {}
    for e in backend.listdir("system/logs"):
        if e.name.startswith("frontend") and not e.is_dir:
            try:
                txt = backend.read_text(f"system/logs/{e.name}")
            except Exception:
                continue
            for m in _LOG.finditer(txt):
                g = m.group(3).lower()
                key = f"{g}|{m.group(4)}|{m.group(5)}|{m.group(6)}"
                found[key] = dict(name=m.group(2), guid=g, axes=int(m.group(4)), hats=int(m.group(5)),
                                  buttons=int(m.group(6)), known=m.group(1) == "Added", source="journal")
    configured = {(c["guid"], c["axes"], c["hats"], c["buttons"]) for c in read_configs(backend)}
    for p in found.values():
        p["configured"] = (p["guid"], p["axes"], p["hats"], p["buttons"]) in configured
    for c in read_configs(backend):
        key = f"{c['guid']}|{c['axes']}|{c['hats']}|{c['buttons']}"
        if key not in found:
            found[key] = dict(c, known=True, configured=True, source="es_input.cfg")
    return list(found.values())


def _load(backend) -> ET.Element:
    if backend.exists(conf.ES_INPUT):
        try:
            return ET.fromstring(backend.read_bytes(conf.ES_INPUT))
        except ET.ParseError:
            pass
    return ET.Element("inputList")


def read_configs(backend) -> List[dict]:
    out = []
    for ic in _load(backend).findall("inputConfig"):
        if ic.get("type") != "joystick":
            continue
        out.append(dict(name=ic.get("deviceName", ""), guid=(ic.get("deviceGUID") or "").lower(),
                        axes=int(ic.get("deviceNbAxes") or 0), hats=int(ic.get("deviceNbHats") or 0),
                        buttons=int(ic.get("deviceNbButtons") or 0), mapping=_mapping(ic)))
    return out


def _mapping(ic) -> Dict[str, str]:
    m = {}
    for i in ic.findall("input"):
        n = {"pageup": "l1", "pagedown": "r1"}.get(i.get("name"), i.get("name"))
        m[n] = to_choice(i.get("type"), int(i.get("id") or 0), int(i.get("value") or 0))
    return m


def to_choice(typ: str, id_: int, value: int) -> str:
    if typ == "button":
        return f"Bouton {id_}"
    if typ == "axis":
        return f"Axe {id_} {'-' if value < 0 else '+'}"
    if typ == "hat":
        for v, d in HAT_DIRS:
            if v == value:
                return f"Croix {id_} {d}"
    return ""


def from_choice(text: str) -> Optional[dict]:
    m = re.match(r"^Bouton (\d+)$", text or "")
    if m:
        i = int(m.group(1))
        return dict(type="button", id=i, value=1, code=288 + i if i < 16 else 704 + i - 16)
    m = re.match(r"^Axe (\d+) ([-+])$", text or "")
    if m:
        return dict(type="axis", id=int(m.group(1)), value=-1 if m.group(2) == "-" else 1, code=int(m.group(1)))
    m = re.match(r"^Croix (\d+) (\w+)$", text or "")
    if m:
        i = int(m.group(1))
        v = dict((d, val) for val, d in HAT_DIRS).get(m.group(2), 0)
        return dict(type="hat", id=i, value=v, code=17 + 2 * i if v in (1, 4) else 16 + 2 * i)
    return None


def suggest(axes: int, hats: int, buttons: int, layout: str = "standard") -> Dict[str, str]:
    """Disposition proposee. layout='borne4' : START + 3 boutons (pas de SELECT/HOTKEY) ;
    SELECT partage le bouton START pour pouvoir lancer, pas de HOTKEY (quitter = maintenir START)."""
    m: Dict[str, str] = {}
    if hats:
        m.update(up="Croix 0 haut", down="Croix 0 bas", left="Croix 0 gauche", right="Croix 0 droite")
    elif axes >= 2:
        m.update(up="Axe 1 -", down="Axe 1 +", left="Axe 0 -", right="Axe 0 +")
    if layout == "borne4":
        order = ["b", "a", "y"]
        for i, k in enumerate(order):
            if i < buttons:
                m[k] = f"Bouton {i}"
        if buttons:
            m["start"] = f"Bouton {min(3, buttons - 1)}"
            m["select"] = m["start"]
        return m
    order = ["a", "b", "x", "y", "l1", "r1", "select", "start", "l2", "r2"]
    for i, k in enumerate(order):
        if i < buttons:
            m[k] = f"Bouton {i}"
    if buttons > 6:
        m["hotkey"] = m["select"]
    return m


def save(backend, guid: str, name: str, axes: int, hats: int, buttons: int, mapping: Dict[str, str]) -> int:
    guid = (guid or "").strip().lower()
    if not re.fullmatch(r"[0-9a-f]{32}", guid):
        raise ValueError("identifiant (GUID) invalide : 32 caracteres hexadecimaux attendus")
    inputs = [(k, from_choice(mapping.get(k, ""))) for k, _l in ENTRIES]
    inputs = [(k, i) for k, i in inputs if i]
    names = {k for k, _ in inputs}
    if not {"a", "start"} <= names:
        raise ValueError("il faut au moins A et START")
    free, _t = backend.space()
    if free is not None and free < 5 * 1024 * 1024:
        raise ValueError("plus assez de place sur la Recalbox")
    root = _load(backend)
    for ic in list(root.findall("inputConfig")):
        if ((ic.get("deviceGUID") or "").lower() == guid and int(ic.get("deviceNbAxes") or 0) == axes
                and int(ic.get("deviceNbHats") or 0) == hats and int(ic.get("deviceNbButtons") or 0) == buttons):
            root.remove(ic)
    ic = ET.SubElement(root, "inputConfig", type="joystick", deviceName=name or "", deviceGUID=guid,
                       deviceNbAxes=str(axes), deviceNbHats=str(hats), deviceNbButtons=str(buttons))
    for k, i in inputs:
        ET.SubElement(ic, "input", name=k, type=i["type"], id=str(i["id"]), value=str(i["value"]), code=str(i["code"]))
    if hasattr(ET, "indent"):
        ET.indent(root)
    text = '<?xml version="1.0"?>\n' + ET.tostring(root, encoding="unicode") + "\n"
    backend.makedirs("system/.emulationstation")
    backend.write_text_safe(conf.ES_INPUT, text)
    return len(inputs)
