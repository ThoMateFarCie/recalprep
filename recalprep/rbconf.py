"""recalbox.conf et fichiers de surcharge (.core.cfg, .retroarch.cfg) de la Recalbox."""
import re
from typing import Dict, List, Optional, Tuple

from .collection import load_data

CONF = "system/recalbox.conf"
ES_INPUT = "system/.emulationstation/es_input.cfg"
BLOCK_START = "## >>> recalprep"
BLOCK_END = "## <<< recalprep"
# blocs ecrits par l'ancienne version PowerShell : relus et remplaces
OLD_BLOCKS = [("## >>> choisir_jeux", "## <<< choisir_jeux")]

_KEY = re.compile(r"^\s*([A-Za-z0-9_][A-Za-z0-9_.\-]*)\s*=(.*)$")

# Schema des reglages proposes dans l'interface.
# type : bool | choice | int | text ; groupe : affichage | image | verrouillage | manettes
SETTINGS = [
    # Affichage
    dict(key="emulationstation.bootongamelist", type="bool", group="affichage", label="Démarrer directement dans la liste de jeux", default="0"),
    dict(key="emulationstation.hidesystemview", type="bool", group="affichage", label="Masquer le choix des consoles", default="0",
         help="on reste dans une seule liste ; START ne permet plus de changer de console"),
    dict(key="global.hidepreinstalledgames", type="bool", group="affichage", label="Masquer les jeux préinstallés par Recalbox", default="0",
         help="2048, homebrews... : intégrés au système, on ne peut pas les supprimer, seulement les masquer"),
    dict(key="emulationstation.selectedsystem", type="dyn", source="boot", group="affichage", label="Liste affichée au démarrage", default="favorites",
         help="\"Tous les jeux\" ou \"Arcade\" activent la collection correspondante"),
    dict(key="emulationstation.theme.folder", type="dyn", source="themes", group="affichage", label="Thème (habillage des menus)", default="recalbox-next",
         help="les images des consoles viennent du thème, pas du scraping"),
    dict(key="emulationstation.favoritesonly", type="bool", group="affichage", label="N'afficher que les favoris", default="0"),
    dict(key="emulationstation.gamelistonly", type="bool", group="affichage", label="N'afficher que les jeux présents dans les listes", default="0"),
    dict(key="emulationstation.arcade", type="bool", group="affichage", label="Regrouper l'arcade dans une console \"Arcade\"", default="0"),
    dict(key="emulationstation.arcade.includeneogeo", type="bool", group="affichage", label="... y inclure la Neo-Geo", default="1"),
    dict(key="emulationstation.arcade.hideoriginals", type="bool", group="affichage", label="... masquer FBNeo / MAME / Neo-Geo en double", default="1"),
    dict(key="emulationstation.collection.multiplayers", type="bool", group="affichage", label="Collection \"Multijoueur\"", default="0"),
    dict(key="emulationstation.collection.lastplayed", type="bool", group="affichage", label="Collection \"Derniers joués\"", default="0"),
    dict(key="emulationstation.collection.allgames", type="bool", group="affichage", label="Collection \"Tous les jeux\"", default="0"),
    dict(key="emulationstation.filteradultgames", type="bool", group="affichage", label="Masquer les jeux pour adultes", default="0"),
    dict(key="emulationstation.screensaver.type", type="choice", group="affichage", label="Économiseur d'écran", default="dim",
         choices=[["dim", "Assombrir"], ["black", "Écran noir"], ["demo", "Démo (jeux au hasard)"], ["gameclip", "Clips vidéo"]]),
    # Image, son
    dict(key="global.ratio", type="choice", group="image", label="Format d'image", default="auto",
         choices=[["auto", "Automatique"], ["4/3", "4/3"], ["16/9", "16/9 (image etiree sur ecran large)"], ["16/10", "16/10"],
                  ["squarepixel", "Pixels carrés"], ["core", "Fourni par l'émulateur"]]),
    dict(key="global.recalboxoverlays", type="bool", group="image", label="Habillage décoratif sur les côtés (overlays)", default="1"),
    dict(key="global.shaderset", type="choice", group="image", label="Effet d'écran", default="none",
         choices=[["none", "Aucun"], ["retro", "Rétro"], ["scanlines", "Lignes de balayage"]]),
    dict(key="global.smooth", type="bool", group="image", label="Lisser l'image", default="0"),
    dict(key="global.integerscale", type="bool", group="image", label="Pixels parfaits (échelle entière)", default="0"),
    dict(key="audio.volume", type="int", group="image", label="Volume général", default="90", min=0, max=100),
    dict(key="audio.bgmusic", type="bool", group="image", label="Musique de fond dans les menus", default="1"),
    dict(key="global.rewind", type="bool", group="image", label="Retour arrière en jeu", default="0"),
    dict(key="global.autosave", type="bool", group="image", label="Sauvegarde et reprise automatiques", default="0"),
    # Verrouillage
    dict(key="emulationstation.menu", type="choice", group="verrouillage", label="Menus de l'interface (bouton START)", default="default",
         choices=[["default", "Complets"], ["bartop", "Réduits (borne)"], ["none", "Aucun (recherche seulement)"]]),
    dict(key="system.emulators.specialkeys", type="choice", group="verrouillage", label="Touches spéciales en jeu (Hotkey)", default="default",
         choices=[["default", "Toutes"], ["nomenu", "Sans le menu RetroArch"], ["none", "Aucune"]]),
    dict(key="kodi.enabled", type="bool", group="verrouillage", label="Afficher Kodi", default="1"),
    dict(key="updates.enabled", type="bool", group="verrouillage", label="Proposer les mises à jour", default="1"),
    dict(key="system.manager.enabled", type="bool", group="verrouillage", label="Web Manager", default="1"),
    dict(key="system.ssh.enabled", type="bool", group="verrouillage", label="Accès SSH", default="1"),
    # Manettes
    dict(key="controllers.xarcade.enabled", type="bool", group="manettes", label="Encodeurs X-Arcade / Xin-Mo", default="1"),
    dict(key="controllers.gpio.enabled", type="bool", group="manettes", label="Boutons branchés sur le GPIO", default="0"),
    dict(key="controllers.gpio.args", type="choice", group="manettes", label="Joueurs sur le GPIO", default="map=1,2",
         choices=[["map=1", "1 joueur"], ["map=1,2", "2 joueurs"]]),
]
SETTINGS_BY_KEY = {s["key"]: s for s in SETTINGS}

# Reglages "speciaux" (fichiers de surcharge)
VERTICAL_CHOICES = [["disabled", "Normale"], ["enabled", "Tournée (écran vertical)"], ["alternate", "Tournée, autre sens"],
                    ["TATE", "TATE"], ["TATE alternate", "TATE, autre sens"]]
QUIT_CHOICES = [["", "Hotkey + Start (Recalbox)"], ["7", "Maintenir START 2 s"], ["8", "Maintenir SELECT 2 s"],
                ["4", "START + SELECT"], ["9", "BAS + SELECT"], ["3", "L1 + R1 + START + SELECT"], ["6", "L1 + R1"]]


class RecalboxConf:
    """recalbox.conf : lecture, modification ligne a ligne (le reste du fichier est conserve)."""

    def __init__(self, text: str):
        self.lines = [l.rstrip("\r") for l in text.split("\n")]

    @property
    def text(self) -> str:
        return "\n".join(self.lines)

    def values(self) -> Dict[str, str]:
        out = {}
        for l in self.lines:
            m = _KEY.match(l)
            if m:
                out[m.group(1)] = m.group(2).strip()
        return out

    def get(self, key: str, default: Optional[str] = None) -> Optional[str]:
        return self.values().get(key, default)

    def set(self, key: str, value: str):
        esc = re.escape(key)
        for pat in (rf"^\s*{esc}\s*=", rf"^\s*;\s*{esc}\s*="):
            for i, l in enumerate(self.lines):
                if re.match(pat, l):
                    self.lines[i] = f"{key}={value}"
                    return
        while self.lines and self.lines[-1] == "":
            self.lines.pop()
        self.lines += [f"{key}={value}", ""]

    def size_ok(self) -> bool:
        """Un recalbox.conf complet fait ~22 Ko ; un fichier tres court a ete vide."""
        return len(self.text) >= 5000


# ---------- blocs geres dans les fichiers de surcharge ----------
def read_block(text: str) -> List[str]:
    for start, end in [(BLOCK_START, BLOCK_END)] + OLD_BLOCKS:
        m = re.search(re.escape(start) + r"[^\n]*\n(.*?)" + re.escape(end), text, re.S)
        if m:
            return [l.rstrip("\r") for l in m.group(1).split("\n") if l.strip()]
    return []


def write_block(text: str, lines: List[str]) -> str:
    for start, end in [(BLOCK_START, BLOCK_END)] + OLD_BLOCKS:
        text = re.sub(re.escape(start) + r".*?" + re.escape(end) + r"\r?\n?", "", text, flags=re.S)
    text = text.rstrip("\r\n")
    if lines:
        if text:
            text += "\n"
        text += f"{BLOCK_START} (genere par recalprep, ne pas modifier)\n" + "\n".join(lines) + f"\n{BLOCK_END}\n"
    elif text:
        text += "\n"
    return text


def freeplay_lines(game_stems: List[str], enabled: bool) -> List[str]:
    fp = load_data("freeplay_db")
    out = []
    for g in sorted(set(game_stems)):
        for key, on, off in fp.get(g, []):
            out.append(f'{key} = "{on if enabled else off}"')
    return out


def special_state(backend) -> Dict[str, str]:
    """Etat Free Play / rotation / quitter, lu dans les blocs des surcharges."""
    st = {"freeplay": "0", "vertical": "disabled", "quit": ""}
    for rel in ("roms/fbneo/.core.cfg",):
        if backend.exists(rel):
            for l in read_block(backend.read_text(rel)):
                if l.startswith("## freeplay="):
                    st["freeplay"] = l.split("=", 1)[1].strip()
                elif l.startswith("## vertical="):
                    st["vertical"] = l.split("=", 1)[1].strip()
    if backend.exists("roms/.retroarch.cfg"):
        for l in read_block(backend.read_text("roms/.retroarch.cfg")):
            m = re.match(r'input_quit_gamepad_combo\s*=\s*"?(\d+)"?', l)
            if m:
                st["quit"] = m.group(1)
    return st


def apply_special(backend, freeplay: bool, vertical: str, quit_combo: str, arcade_names: Dict[str, List[str]]):
    """Ecrit Free Play + rotation (roms/fbneo|neogeo/.core.cfg) et la combinaison pour quitter (roms/.retroarch.cfg)."""
    for sys in ("fbneo", "neogeo"):
        rel = f"roms/{sys}/.core.cfg"
        lines = [f"## freeplay={'1' if freeplay else '0'}"]
        if sys == "fbneo":
            lines += [f"## vertical={vertical}", f'fbneo-vertical-mode = "{vertical}"']
        lines += freeplay_lines(arcade_names.get(sys, []), freeplay)
        old = backend.read_text(rel) if backend.exists(rel) else ""
        backend.makedirs(f"roms/{sys}")
        backend.write_text_safe(rel, write_block(old, lines))
    rel = "roms/.retroarch.cfg"
    old = backend.read_text(rel) if backend.exists(rel) else ""
    lines = [f'input_quit_gamepad_combo = "{quit_combo}"'] if quit_combo else []
    if lines or read_block(old):
        backend.write_text_safe(rel, write_block(old, lines))


def ignored_systems(values: Dict[str, str]) -> List[str]:
    return sorted(k[:-len(".ignore")] for k, v in values.items() if k.endswith(".ignore") and v == "1")
