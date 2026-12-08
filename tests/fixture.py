"""Cree une collection factice et une fausse Recalbox pour les tests."""
import os
import zipfile


def make_collection(base: str):
    roms = os.path.join(base, "roms")
    for sys in ("nes", "fbneo", "psx", "mame"):
        os.makedirs(os.path.join(roms, sys), exist_ok=True)
    with open(os.path.join(roms, "nes", "Super Mario Bros. (World).nes"), "wb") as f:
        f.write(b"N" * 40000)
    with open(os.path.join(roms, "nes", "Zelda (Europe) [h1].nes"), "wb") as f:
        f.write(b"Z" * 30000)
    with open(os.path.join(roms, "nes", "_lisezmoi.txt"), "w") as f:
        f.write("x")
    with open(os.path.join(roms, "nes", "gamelist.xml"), "w", encoding="utf-8") as f:
        f.write('<?xml version="1.0"?><gameList><game><path>./Super Mario Bros. (World).nes</path>'
                '<name>Super Mario Bros.</name><genre>Platform</genre><releasedate>19850913T000000</releasedate>'
                '<players>1-2</players></game></gameList>')
    for name, size in (("mslugx.zip", 200000), ("ddonpach.zip", 150000), ("neogeo.zip", 50000), ("pacman.zip", 20000)):
        with zipfile.ZipFile(os.path.join(roms, "fbneo", name), "w") as z:
            z.writestr("a.bin", os.urandom(size))
    os.makedirs(os.path.join(roms, "psx", "Ridge Racer (Europe)"), exist_ok=True)
    for n in ("Ridge Racer (Europe).cue", "Ridge Racer (Europe) (Track 1).bin"):
        with open(os.path.join(roms, "psx", "Ridge Racer (Europe)", n), "wb") as f:
            f.write(b"R" * 60000)
    os.makedirs(os.path.join(roms, "psx", "media", "images"), exist_ok=True)
    with open(os.path.join(roms, "psx", "media", "images", "x.png"), "wb") as f:
        f.write(b"P" * 100)
    bios = os.path.join(base, "bios")
    os.makedirs(os.path.join(bios, "fbneo"), exist_ok=True)
    os.makedirs(os.path.join(bios, "dc"), exist_ok=True)
    for rel in ("scph1001.bin", "neogeo.zip", "fbneo/hiscore.dat", "dc/dc_boot.bin", "gba_bios.bin"):
        with open(os.path.join(bios, *rel.split("/")), "wb") as f:
            f.write(b"B" * 1000)


CONF_TEXT = "\n".join(["# recalbox.conf de test"] + [f";option.{i}=x" for i in range(400)] + [
    "global.ratio=auto", ";emulationstation.menu=default", "kodi.enabled=1", "snes.ignore=0", ""])


def make_box(share: str):
    for d in ("roms/nes", "roms/fbneo", "roms/snes", "bios", "system/.emulationstation", "saves/nes", "screenshots"):
        os.makedirs(os.path.join(share, *d.split("/")), exist_ok=True)
    with open(os.path.join(share, "system", "recalbox.conf"), "w") as f:
        f.write(CONF_TEXT)
    with open(os.path.join(share, "roms", "nes", "_readme.txt"), "w") as f:
        f.write("readme")
    with open(os.path.join(share, "roms", "snes", "old game.sfc"), "wb") as f:
        f.write(b"S" * 5000)
    with open(os.path.join(share, "saves", "nes", "partie.srm"), "wb") as f:
        f.write(b"s")
    with open(os.path.join(share, "screenshots", "a.png"), "wb") as f:
        f.write(b"p")
