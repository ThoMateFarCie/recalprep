"""Tables de reference : consoles, puissance, BIOS, noms libretro, ScreenScraper."""

ARCADE_SYSTEMS = {"fbneo", "mame", "neogeo", "naomi", "naomigd", "atomiswave", "cps1", "cps2", "cps3", "model2", "daphne"}

# Dossiers et extensions ignores quand on liste les jeux
IGNORE_DIRS = {"media", "downloaded_images", "images", "videos", "manuals", "bak", "OLD"}
IGNORE_EXT = {".txt", ".xml", ".backup", ".html", ".cfg", ".rar", ".conf", ".db"}
IGNORE_SYSTEMS = {"OLD"}

# Puissance demandee : 1 leger (tout Raspberry) .. 4 tres lourd (au-dela d'un Raspberry)
SYS_POWER = {
    **dict.fromkeys(["nes", "fds", "gb", "gbc", "gba", "mastersystem", "gamegear", "sg1000", "megadrive", "pcengine",
                     "supergrafx", "atari2600", "atari5200", "atari7800", "atari800", "lynx", "colecovision",
                     "intellivision", "channelf", "gw", "lowresnx", "lutro", "vectrex", "msx1", "msx2", "amstradcpc",
                     "gx4000", "c64", "zxspectrum", "zx81", "prboom", "snes", "atarist", "apple2", "bbcmicro", "dragon",
                     "bk", "oricatmos", "ngp", "ngpc", "wswan", "wswanc", "pokemini", "scummvm", "easyrpg",
                     "240ptestsuite", "tic80", "o2em", "psx", "segacd", "pcenginecd", "neogeocd", "fbneo", "neogeo",
                     "mame", "cps1", "cps2", "satellaview", "sufami", "videopacplus"], 1),
    **dict.fromkeys(["sega32x", "amiga600", "amiga1200", "amigacd32", "amigacdtv", "dos", "virtualboy", "daphne",
                     "macintosh", "x68000", "pcfx", "apple2gs", "cps3", "nds", "msxturbor"], 2),
    **dict.fromkeys(["n64", "64dd", "dreamcast", "naomi", "naomigd", "atomiswave", "jaguar", "3do", "cdi"], 3),
    **dict.fromkeys(["saturn", "psp", "model2", "naomi2"], 4),
}
POWER_LABELS = ["", "leger", "moyen", "lourd", "tres lourd"]
N64_LIGHT = ["super mario 64", "mario kart 64", "star fox 64", "lylat wars", "f-zero x", "wave race", "pilotwings",
             "yoshi's story", "kirby", "dr. mario", "mario party", "mario tennis", "mario golf", "diddy kong",
             "bomberman", "snowboard kids", "worms", "puyo", "tetris", "pokemon puzzle"]
N64_HEAVY = ["goldeneye", "perfect dark", "conker", "banjo-tooie", "banjo tooie", "majora", "jet force",
             "world driver", "rogue squadron", "battle for naboo", "indiana jones", "turok 2", "turok 3", "starcraft",
             "donkey kong 64", "resident evil 2", "shadowman"]

REGION_MAP = {
    "europe": "Europe", "e": "Europe", "eu": "Europe", "eur": "Europe", "euro": "Europe",
    "usa": "USA", "u": "USA", "us": "USA", "america": "USA",
    "japan": "Japon", "j": "Japon", "jp": "Japon", "jpn": "Japon",
    "france": "France", "f": "France", "fr": "France",
    "world": "Monde", "w": "Monde", "asia": "Asie", "korea": "Coree", "k": "Coree",
    "germany": "Allemagne", "g": "Allemagne", "de": "Allemagne", "spain": "Espagne", "s": "Espagne",
    "es": "Espagne", "italy": "Italie", "i": "Italie", "it": "Italie", "brazil": "Bresil", "b": "Bresil",
    "taiwan": "Asie", "hong kong": "Asie", "china": "Asie",
}

GENRE_MAP = {
    "platform": "Plateforme", "platformer": "Plateforme", "shooter": "Shoot'em up", "shoot'em up": "Shoot'em up",
    "shmup": "Shoot'em up", "fighting": "Combat", "fight": "Combat", "versus fighting": "Combat",
    "beat'em up": "Beat'em up", "beat em up": "Beat'em up", "racing": "Course", "driving": "Course",
    "race": "Course", "sports": "Sport", "sport": "Sport", "puzzle": "Puzzle", "role playing game": "RPG",
    "role-playing": "RPG", "rpg": "RPG", "adventure": "Aventure", "action": "Action", "strategy": "Strategie",
    "simulation": "Simulation", "lightgun": "Tir", "shooting": "Tir", "maze": "Labyrinthe", "pinball": "Flipper",
    "quiz": "Quiz", "casino": "Casino", "board game": "Plateau", "run & gun": "Run & gun",
}

# BIOS utiles par console (noms du pack Recalbox 10).
# "dossier/" = tout le sous-dossier ; sinon motif de fichier a la racine de bios (jokers acceptes).
_ARCADE_BIOS = ["neogeo.zip", "fbneo/", "fba/", "geolith/", "stvbios.zip"]
_MSX = ["msx/", "Machines/", "Databases/", "MSX*.ROM", "DISK.ROM", "FMPAC*.ROM", "KANJI.ROM", "MSXDOS2.ROM",
        "PAINTER.ROM", "RS232.ROM", "*.FNT", "msx*db.xml"]
_AMIGA = ["amiga/", "kick*"]
_O2 = ["o2em/", "o2rom.bin", "c52.bin", "g7400.bin", "jopac.bin"]
BIOS_MAP = {
    "fbneo": _ARCADE_BIOS, "neogeo": _ARCADE_BIOS, "cps1": _ARCADE_BIOS, "cps2": _ARCADE_BIOS, "cps3": _ARCADE_BIOS,
    "mame": _ARCADE_BIOS + ["mame/", "mame2000/", "mame2003/", "mame2003-plus/", "mame2010/", "mame2015/"],
    "naomi": ["dc/"], "naomigd": ["dc/"], "atomiswave": ["dc/"], "dreamcast": ["dc/", "dc_*.bin"],
    "neogeocd": ["neocd/", "neocdz.zip", "neogeo.zip"],
    "psx": ["scph*.bin", "ps1_rom.bin", "psxonpsp660.bin"],
    "segacd": ["segacd/", "bios_CD_*.bin", "*_scd*.bin", "*_mcd*.bin"], "sega32x": ["32X_*.BIN"],
    "megadrive": ["megadrive/", "bios_MD.bin"], "mastersystem": ["mastersystem/", "bios_*.sms"],
    "gamegear": ["gamegear/", "bios.gg"], "saturn": ["saturn/", "saturn_bios.bin", "sega_101.bin", "mpr-*"],
    "gb": ["gb/", "sgb/", "gb_bios.bin", "dmg_boot.bin", "sgb*"], "gbc": ["gbc/", "gbc_bios.bin", "cgb_boot.bin"],
    "gba": ["gba/", "gba_bios.bin", "agb_boot.bin"], "fds": ["fds/", "disksys.rom"],
    "satellaview": ["satellaview/", "BS-X.bin"], "sufami": ["sufami/", "STBIOS.bin"],
    "n64": ["Mupen64plus/"], "64dd": ["Mupen64plus/", "64DD_IPL.bin"], "nds": ["nds/", "bios7.bin", "bios9.bin", "firmware.bin"],
    "pcengine": ["pcengine/", "syscard*.pce", "gexpress.pce"], "supergrafx": ["pcengine/", "syscard*.pce"],
    "pcenginecd": ["pcenginecd/", "syscard*.pce", "gexpress.pce"], "pcfx": ["pcfx/", "pcfx.rom"],
    "3do": ["3do/", "panafz*.bin", "goldstar.bin", "sanyotry.bin", "3do_arcade_saot.bin"], "cdi": ["cdi/"],
    "amiga600": _AMIGA, "amiga1200": _AMIGA, "amigacd32": _AMIGA, "amigacdtv": _AMIGA,
    "atari5200": ["atari5200/", "5200.rom"], "atari7800": ["atari7800/", "7800 BIOS*", "ProSystem.dat"],
    "atari800": ["atari800/", "ATARI*.ROM"], "atarist": ["atarist/", "tos*.img"], "lynx": ["lynx/", "lynxboot.img"],
    "jaguar": ["jagboot.rom"], "msx1": _MSX, "msx2": _MSX, "msxturbor": _MSX,
    "colecovision": ["coleco/", "colecodb.xml", "coleco*.rom"], "intellivision": ["intellivision/", "exec.bin", "grom.bin"],
    "channelf": ["channelf/", "SL*.bin"], "o2em": _O2, "videopacplus": _O2,
    "pokemini": ["pokemini/", "bios.min"], "scv": ["scv/", "upd7801g.s01"], "creativision": ["creativision/"],
    "c64": ["vice/"], "vic20": ["vice/"], "zxspectrum": ["fuse/"], "bk": ["bk/"], "dragon": ["dragon/"],
    "trs80coco": ["trs80coco/"],
    "oricatmos": ["oricutron/", "basic1*.rom", "hyperbas.rom", "jasmin.rom", "microdis.rom", "pravetzt.rom",
                  "teleass.rom", "telmon24.rom", "8dos2.rom", "BD500.ROM"],
    "apple2gs": ["apple2gs*.rom"], "macintosh": ["macintosh/"], "palm": ["palm/", "palmos*.rom", "bootloader-*.rom"],
    "ti994a": ["ti994a/"], "pc88": ["quasi88/"], "pc98": ["np2kai/"], "x1": ["xmil/"], "x68000": ["keropi/"],
    "daphne": ["daphne/"], "scummvm": ["scummvm/"], "prboom": ["prboom/"], "ports": ["ecwolf.pk3", "prboom/"],
    "spectravideo": ["svidb.xml", "svi*.rom"], "samcoupe": ["samcoupe.rom"],
}

# Noms des systemes chez libretro (images libretro-thumbnails)
LIBRETRO_NAMES = {
    "nes": "Nintendo - Nintendo Entertainment System", "fds": "Nintendo - Family Computer Disk System",
    "snes": "Nintendo - Super Nintendo Entertainment System", "n64": "Nintendo - Nintendo 64",
    "gb": "Nintendo - Game Boy", "gbc": "Nintendo - Game Boy Color", "gba": "Nintendo - Game Boy Advance",
    "nds": "Nintendo - Nintendo DS", "virtualboy": "Nintendo - Virtual Boy", "pokemini": "Nintendo - Pokemon Mini",
    "satellaview": "Nintendo - Satellaview", "sufami": "Nintendo - Sufami Turbo", "gw": "Handheld Electronic Game",
    "megadrive": "Sega - Mega Drive - Genesis", "mastersystem": "Sega - Master System - Mark III",
    "gamegear": "Sega - Game Gear", "sg1000": "Sega - SG-1000", "segacd": "Sega - Mega-CD - Sega CD",
    "sega32x": "Sega - 32X", "saturn": "Sega - Saturn", "dreamcast": "Sega - Dreamcast", "naomi": "Sega - Naomi",
    "atomiswave": "Atomiswave", "psx": "Sony - PlayStation", "psp": "Sony - PlayStation Portable",
    "pcengine": "NEC - PC Engine - TurboGrafx 16", "pcenginecd": "NEC - PC Engine CD - TurboGrafx-CD",
    "supergrafx": "NEC - PC Engine SuperGrafx", "pcfx": "NEC - PC-FX",
    "fbneo": "FBNeo - Arcade Games", "neogeo": "FBNeo - Arcade Games", "cps1": "FBNeo - Arcade Games",
    "cps2": "FBNeo - Arcade Games", "cps3": "FBNeo - Arcade Games", "mame": "MAME",
    "neogeocd": "SNK - Neo Geo CD", "ngp": "SNK - Neo Geo Pocket", "ngpc": "SNK - Neo Geo Pocket Color",
    "atari2600": "Atari - 2600", "atari5200": "Atari - 5200", "atari7800": "Atari - 7800", "lynx": "Atari - Lynx",
    "jaguar": "Atari - Jaguar", "atarist": "Atari - ST", "colecovision": "Coleco - ColecoVision",
    "intellivision": "Mattel - Intellivision", "vectrex": "GCE - Vectrex", "o2em": "Magnavox - Odyssey2",
    "channelf": "Fairchild - Channel F", "wswan": "Bandai - WonderSwan", "wswanc": "Bandai - WonderSwan Color",
    "amstradcpc": "Amstrad - CPC", "c64": "Commodore - 64", "amiga600": "Commodore - Amiga",
    "amiga1200": "Commodore - Amiga", "zxspectrum": "Sinclair - ZX Spectrum", "msx1": "Microsoft - MSX",
    "msx2": "Microsoft - MSX2", "dos": "DOS", "scummvm": "ScummVM", "3do": "The 3DO Company - 3DO", "prboom": "DOOM",
}

# Identifiants de systemes ScreenScraper (option experimentale ; a completer)
SCREENSCRAPER_IDS = {
    "megadrive": 1, "mastersystem": 2, "nes": 3, "snes": 4, "gb": 9, "gbc": 10, "virtualboy": 11, "gba": 12,
    "n64": 14, "nds": 15, "sega32x": 19, "segacd": 20, "gamegear": 21, "saturn": 22, "dreamcast": 23, "ngp": 25,
    "atari2600": 26, "jaguar": 27, "lynx": 28, "3do": 29, "pcengine": 31, "atari7800": 41, "atarist": 42,
    "wswan": 45, "wswanc": 46, "colecovision": 48, "gw": 52, "psx": 57, "psp": 61, "amiga600": 64,
    "amiga1200": 64, "amstradcpc": 65, "c64": 66, "neogeocd": 70, "fbneo": 75, "mame": 75, "cps1": 75, "cps2": 75,
    "cps3": 75, "zxspectrum": 76, "x68000": 79, "ngpc": 82, "vectrex": 102, "o2em": 104, "supergrafx": 105,
    "fds": 106, "satellaview": 107, "sufami": 108, "sg1000": 109, "msx1": 113, "pcenginecd": 114,
    "intellivision": 115, "scummvm": 123, "dos": 135, "neogeo": 142, "pokemini": 211,
}
