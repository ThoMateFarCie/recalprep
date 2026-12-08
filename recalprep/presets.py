"""Preregages et sauvegardes :
- selections de jeux nommees ;
- profils de borne (reglages, Free Play, rotation, quitter, consoles masquees) avec modeles fournis ;
- instantanes complets d'une Recalbox (configuration, manettes, surcharges, liste des jeux) pour
  sauvegarder, restaurer ou cloner une borne sur une autre.
Tout est en JSON (ou zip de fichiers texte) pour pouvoir etre partage."""
import json
import os
import re
import time
import zipfile
from typing import Dict, List, Optional

from . import rbconf as conf

MODELES = [
    dict(name="Borne publique (4 boutons)", builtin=True,
         description="Demarre sur une liste unique de tous les jeux, sans choix de console ; menus reduits, pas de Kodi, Free Play, quitter en maintenant START.",
         settings={"emulationstation.menu": "bartop", "system.emulators.specialkeys": "nomenu", "kodi.enabled": "0",
                   "updates.enabled": "0", "emulationstation.filteradultgames": "1",
                   "emulationstation.selectedsystem": "allgames", "emulationstation.bootongamelist": "1",
                   "emulationstation.hidesystemview": "1", "global.hidepreinstalledgames": "1"},
         special={"freeplay": True, "vertical": "disabled", "quit": "7"}),
    dict(name="Bartop 2 joueurs", builtin=True,
         description="Menus reduits, arcade regroupee, Free Play, Hotkey + Start pour quitter.",
         settings={"emulationstation.menu": "bartop", "system.emulators.specialkeys": "nomenu", "kodi.enabled": "0",
                   "emulationstation.arcade": "1", "emulationstation.collection.multiplayers": "1"},
         special={"freeplay": True, "vertical": "disabled", "quit": ""}),
    dict(name="Table cocktail / ecran vertical", builtin=True,
         description="Jeux verticaux tournes pour un ecran pose a la verticale, Free Play, quitter en maintenant START.",
         settings={"emulationstation.menu": "bartop", "system.emulators.specialkeys": "nomenu", "kodi.enabled": "0",
                   "emulationstation.arcade": "1", "global.recalboxoverlays": "0", "global.hidepreinstalledgames": "1"},
         special={"freeplay": True, "vertical": "enabled", "quit": "7"}),
    dict(name="Atelier / mediation", builtin=True,
         description="Machine verrouillee pour le public : menus reduits, jeux pour adultes masques, Free Play, sauvegarde auto coupee.",
         settings={"emulationstation.menu": "bartop", "system.emulators.specialkeys": "nomenu", "kodi.enabled": "0",
                   "updates.enabled": "0", "emulationstation.filteradultgames": "1", "global.autosave": "0",
                   "emulationstation.selectedsystem": "allgames", "emulationstation.bootongamelist": "1",
                   "emulationstation.hidesystemview": "1", "global.hidepreinstalledgames": "1"},
         special={"freeplay": True, "vertical": "disabled", "quit": "7"}),
    dict(name="Salon (usage normal)", builtin=True,
         description="Retour aux reglages d'origine : menus complets, Kodi, mises a jour, pas de Free Play.",
         settings={"emulationstation.menu": "default", "system.emulators.specialkeys": "default", "kodi.enabled": "1",
                   "updates.enabled": "1", "emulationstation.filteradultgames": "0",
                   "emulationstation.bootongamelist": "0", "emulationstation.hidesystemview": "0",
                   "global.hidepreinstalledgames": "0"},
         special={"freeplay": False, "vertical": "disabled", "quit": ""}),
]


def _slug(name: str) -> str:
    s = re.sub(r"[^\w\- ]+", "", name, flags=re.UNICODE).strip().replace(" ", "_")
    return s[:60] or "sans_nom"


class Store:
    def __init__(self, tool_dir: str, backup_dir_fn):
        self.root = os.path.join(tool_dir, "profils")
        self._backup_dir = backup_dir_fn
        for sub in ("selections", "bornes"):
            os.makedirs(os.path.join(self.root, sub), exist_ok=True)

    # ---------- selections ----------
    def list_selections(self) -> List[dict]:
        return self._list("selections")

    def save_selection(self, name: str, keys: List[str], description: str = "") -> dict:
        data = dict(name=name, description=description, created=time.strftime("%Y-%m-%d %H:%M"), keys=sorted(set(keys)))
        self._write("selections", name, data)
        return data

    def load_selection(self, name: str) -> dict:
        return self._read("selections", name)

    def delete_selection(self, name: str):
        self._delete("selections", name)

    # ---------- profils de borne ----------
    def list_profiles(self) -> List[dict]:
        return [dict(m) for m in MODELES] + self._list("bornes")

    def get_profile(self, name: str) -> dict:
        for m in MODELES:
            if m["name"] == name:
                return dict(m)
        return self._read("bornes", name)

    def save_profile(self, name: str, settings: Dict[str, str], special: Optional[dict] = None,
                     ignored: Optional[List[str]] = None, description: str = "") -> dict:
        if any(m["name"] == name for m in MODELES):
            raise ValueError("ce nom est celui d'un modele fourni : choisis un autre nom")
        known = {s["key"] for s in conf.SETTINGS}
        data = dict(name=name, description=description, created=time.strftime("%Y-%m-%d %H:%M"),
                    settings={k: str(v) for k, v in settings.items() if k in known},
                    special=special or {}, ignored=ignored)
        self._write("bornes", name, data)
        return data

    def delete_profile(self, name: str):
        self._delete("bornes", name)

    # ---------- instantanes ----------
    def snapshot(self, app, task=None) -> str:
        """Zip : recalbox.conf, manettes, surcharges, liste des jeux installes, infos."""
        b = app.require_backend()
        from .app import _is_game_name, _safe, unique_path
        stamp = time.strftime("%Y%m%d-%H%M%S")
        path = unique_path(self._backup_dir(), f"instantane-{_safe(b.label)}-{stamp}.zip")
        files = [conf.CONF, conf.ES_INPUT, "roms/.retroarch.cfg"]
        for e in b.listdir("roms"):
            if e.is_dir:
                for n in (".core.cfg", ".retroarch.cfg", ".recalbox.conf"):
                    files.append(f"roms/{e.name}/{n}")
        free, total = b.space()
        manifest = dict(label=b.label, date=time.strftime("%Y-%m-%d %H:%M"), free=free, total=total,
                        installed=sorted(k for k in app.present if _is_game_name(k.split("/", 1)[1])), files=[])
        try:
            with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
                for rel in files:
                    if task:
                        task.say(f"Sauvegarde : {rel}")
                    if b.exists(rel):
                        try:
                            data = b.read_bytes(rel)
                        except Exception as e:
                            if rel == conf.CONF:
                                raise ValueError(f"recalbox.conf n'a pas pu etre lu ({e}) : instantane annule. "
                                                 "Reconnecte-toi puis recommence.")
                            if task:
                                task.say(f"{rel} illisible, ignore")
                            continue
                        z.writestr(rel, data)
                        manifest["files"].append(rel)
                if conf.CONF not in manifest["files"]:
                    raise ValueError("recalbox.conf n'a pas pu etre lu : instantane annule. Reconnecte-toi puis recommence.")
                z.writestr("instantane.json", json.dumps(manifest, indent=2, ensure_ascii=False))
        except Exception:
            if os.path.exists(path):
                os.remove(path)
            raise
        return os.path.basename(path)

    def list_snapshots(self) -> List[dict]:
        out = []
        d = self._backup_dir()
        for f in sorted(os.listdir(d), reverse=True):
            if f.startswith("instantane-") and f.endswith(".zip"):
                try:
                    with zipfile.ZipFile(os.path.join(d, f)) as z:
                        m = json.loads(z.read("instantane.json"))
                    out.append(dict(name=f, label=m.get("label"), date=m.get("date"), files=m.get("files", []),
                                    games=len(m.get("installed", []))))
                except Exception:
                    out.append(dict(name=f, label="?", date="?", files=[], games=0))
        return out

    def restore_snapshot(self, app, name: str, parts: List[str], task=None) -> dict:
        """parts : 'conf' (recalbox.conf), 'manettes' (es_input.cfg), 'surcharges' (.core.cfg / .retroarch.cfg).
        Un instantane de l'etat actuel est fait avant (retour arriere possible)."""
        b = app.require_backend()
        free, _t = b.space()
        if free is not None and free < 5 * 1024 * 1024:
            raise ValueError("pas assez de place sur la Recalbox pour restaurer sans risque")
        # lire l'instantane d'abord : la sauvegarde de l'etat actuel ne doit jamais pouvoir le remplacer
        with zipfile.ZipFile(os.path.join(self._backup_dir(), os.path.basename(name))) as z:
            m = json.loads(z.read("instantane.json"))
            contents = {rel: z.read(rel) for rel in m.get("files", [])}
        before = self.snapshot(app, task)
        restored = []
        for rel in m.get("files", []):
            kind = "conf" if rel == conf.CONF else "manettes" if rel == conf.ES_INPUT else "surcharges"
            if kind not in parts:
                continue
            text = contents[rel].decode("utf-8", errors="replace")
            if kind == "conf" and len(text) < 5000:
                if task:
                    task.say(f"{rel} ignore : la copie de l'instantane est incomplete")
                continue
            if task:
                task.say(f"Restauration : {rel}")
            b.makedirs(os.path.dirname(rel).replace(os.sep, "/"))
            b.write_text_safe(rel, text)
            restored.append(rel)
        return dict(restored=restored, before=before, installed=m.get("installed", []))

    # ---------- interne ----------
    def _path(self, kind: str, name: str) -> str:
        return os.path.join(self.root, kind, _slug(name) + ".json")

    def _write(self, kind, name, data):
        with open(self._path(kind, name), "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)

    def _read(self, kind, name) -> dict:
        with open(self._path(kind, name), encoding="utf-8") as f:
            return json.load(f)

    def _delete(self, kind, name):
        p = self._path(kind, name)
        if os.path.exists(p):
            os.remove(p)

    def _list(self, kind) -> List[dict]:
        out = []
        d = os.path.join(self.root, kind)
        for f in sorted(os.listdir(d)):
            if f.endswith(".json"):
                try:
                    with open(os.path.join(d, f), encoding="utf-8") as fh:
                        data = json.load(fh)
                    if kind == "selections":
                        data = dict(name=data.get("name"), description=data.get("description", ""),
                                    created=data.get("created"), count=len(data.get("keys", [])))
                    out.append(data)
                except (OSError, ValueError):
                    pass
        return out
