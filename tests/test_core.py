"""Tests du coeur : python -m tests.test_core [adresse_smb]  (sans argument : mode dossier)."""
import os
import shutil
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from recalprep import app as appmod, rbconf as conf, tasks  # noqa: E402
from tests.fixture import make_collection, make_box  # noqa: E402


class FakeTask:
    progress = 0.0
    def say(self, m): self.last = m


def run(target=None, share_dir=None):
    tmp = tempfile.mkdtemp()
    base = os.path.join(tmp, "collection")
    make_collection(base)
    if share_dir is None:
        share_dir = os.path.join(tmp, "box")
    if os.path.exists(share_dir):
        shutil.rmtree(share_dir)
    os.makedirs(share_dir)
    make_box(share_dir)
    a = appmod.App(base, tmp)

    keys = sorted(g.key for g in a.games)
    assert keys == ['fbneo/ddonpach.zip', 'fbneo/mslugx.zip', 'fbneo/neogeo.zip', 'fbneo/pacman.zip',
                    'nes/Super Mario Bros. (World).nes', 'nes/Zelda (Europe) [h1].nes',
                    'psx/Ridge Racer (Europe)'], keys
    g = a.by_key['nes/Super Mario Bros. (World).nes']
    assert g.label == "Super Mario Bros." and g.genre == "Plateforme" and g.year == 1985 and g.players == 2, g
    assert g.regions == ["Monde"], g.regions
    assert a.by_key['nes/Zelda (Europe) [h1].nes'].hack
    dd = a.by_key['fbneo/ddonpach.zip']
    assert dd.orient == 'v' and dd.arcade and dd.year == 1997, dd
    assert a.by_key['fbneo/mslugx.zip'].freeplay
    assert a.by_key['psx/Ridge Racer (Europe)'].is_dir and a.by_key['psx/Ridge Racer (Europe)'].size == 120000
    print("scan OK :", len(a.games), "jeux")

    a.connect(target or share_dir)
    assert a.present.get("snes/old game.sfc") == 5000
    info = a.remote_info()
    print("connexion OK :", info["label"], "libre", info["free"])

    sel = ['fbneo/mslugx.zip', 'nes/Super Mario Bros. (World).nes', 'psx/Ridge Racer (Europe)']
    p = a.plan(sel, delete_unselected=False, bios_mode="utiles")
    assert 'fbneo/neogeo.zip' in p["deps"], p          # parent / BIOS d'arcade ajoute
    assert set(p["bios"]) == {"neogeo.zip", "fbneo/hiscore.dat", "scph1001.bin"}, p["bios"]
    res = a.apply(FakeTask(), sel, delete_unselected=False, bios_mode="utiles", extras=True)
    assert not res["failed"], res
    for k in sel + ['fbneo/neogeo.zip']:
        assert a.is_present(a.by_key[k]), k
    b = a.backend
    assert b.exists("roms/psx/Ridge Racer (Europe)/Ridge Racer (Europe).cue")
    assert b.exists("roms/nes/gamelist.xml") and b.exists("roms/psx/media/images/x.png")
    assert b.exists("bios/fbneo/hiscore.dat") and not b.exists("bios/gba_bios.bin")
    print("copie OK :", res)

    # suppression des jeux decoches
    res = a.apply(FakeTask(), ['nes/Super Mario Bros. (World).nes'], delete_unselected=True, bios_mode="aucun", extras=False)
    assert not a.is_present(a.by_key['psx/Ridge Racer (Europe)']) and not res["failed"], res
    assert "snes/old game.sfc" in res.get("deleted_keys", ["snes/old game.sfc"]) and not b.exists("roms/snes/old game.sfc"), \
        "un jeu present seulement sur la Recalbox et decoche doit etre supprime"
    print("suppression des decoches OK")

    # configuration
    st = a.config_state()
    assert st["values"]["emulationstation.menu"] == "default" and st["conf_ok"], st["conf_size"]
    r = a.save_config({"emulationstation.menu": "bartop", "kodi.enabled": "0", "global.ratio": "auto"},
                      ignored=["psx"], special={"freeplay": True, "vertical": "enabled", "quit": "7"})
    assert sorted(r["changed"]) == ["emulationstation.menu", "kodi.enabled", "psx.ignore"], r
    c = a.read_conf()
    assert c.get("emulationstation.menu") == "bartop" and c.get("psx.ignore") == "1" and c.get("snes.ignore") == "0"
    assert ";option.399=x" in c.text, "le reste du fichier doit etre conserve"
    core = b.read_text("roms/fbneo/.core.cfg")
    assert "fbneo-dipswitch-mslugx-Free_play = \"On\"" in core and 'fbneo-vertical-mode = "enabled"' in core, core
    assert 'input_quit_gamepad_combo = "7"' in b.read_text("roms/.retroarch.cfg")
    sp = conf.special_state(b)
    assert sp == {"freeplay": "1", "vertical": "enabled", "quit": "7"}, sp
    a.save_config({}, special={"freeplay": False, "vertical": "disabled", "quit": ""})
    core = b.read_text("roms/fbneo/.core.cfg")
    assert "fbneo-dipswitch-mslugx-Free_play = \"Off\"" in core and core.count("## >>> recalprep") == 1, core
    assert "input_quit_gamepad_combo" not in b.read_text("roms/.retroarch.cfg")
    print("configuration OK")

    # configuration videe -> refus, puis restauration
    bk = a.list_backups()
    good = [x["name"] for x in bk if x["ok"] and x["name"].endswith(".conf")][0]
    b.write_text_safe("system/recalbox.conf", "global.ratio=core\n")
    try:
        a.save_config({"kodi.enabled": "1"})
        raise AssertionError("aurait du refuser")
    except Exception as e:
        assert "abime" in str(e), e
    a.restore_conf(good)
    assert a.read_conf().size_ok()
    print("restauration OK")

    # vidage
    res = a.wipe(FakeTask(), {"bios": True, "temp": True, "screenshots": True, "saves": False})
    assert res["left_count"] == 0, res
    assert b.exists("roms/nes/_readme.txt") and b.exists("roms/fbneo/.core.cfg") and b.exists("saves/nes/partie.srm")
    assert not b.exists("roms/nes/Super Mario Bros. (World).nes") and not b.exists("bios/scph1001.bin")
    assert not b.exists("screenshots/a.png") and b.exists("system/recalbox.conf")
    print("vidage OK")
    print("TOUS LES TESTS DU COEUR SONT PASSES", "(SMB)" if target else "(dossier)")


if __name__ == "__main__":
    if len(sys.argv) > 2:
        run(sys.argv[1], sys.argv[2])
    else:
        run()
