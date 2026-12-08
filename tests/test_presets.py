"""Tests des preregages et instantanes : python -m tests.test_presets"""
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from recalprep import app as appmod, presets  # noqa: E402
from tests.fixture import make_collection, make_box  # noqa: E402


def run():
    tmp = tempfile.mkdtemp()
    base = os.path.join(tmp, "collection"); make_collection(base)
    box1 = os.path.join(tmp, "box1"); os.makedirs(box1); make_box(box1)
    box2 = os.path.join(tmp, "box2"); os.makedirs(box2); make_box(box2)
    a = appmod.App(base, tmp)
    st = presets.Store(tmp, lambda: a.backup_dir)

    # selections
    st.save_selection("Borne 4 boutons", ["fbneo/mslugx.zip", "nes/Super Mario Bros. (World).nes"], "test")
    lst = st.list_selections()
    assert lst[0]["name"] == "Borne 4 boutons" and lst[0]["count"] == 2, lst
    assert st.load_selection("Borne 4 boutons")["keys"] == ["fbneo/mslugx.zip", "nes/Super Mario Bros. (World).nes"]
    print("selections OK")

    # profil modele applique a la box1
    a.connect(box1)
    m = st.get_profile("Borne publique (4 boutons)")
    a.save_config(m["settings"], ignored=None, special=m["special"])
    c = a.read_conf()
    assert c.get("emulationstation.menu") == "bartop" and c.get("kodi.enabled") == "0"
    # capture du profil courant
    cs = a.config_state()
    st.save_profile("Ma borne", cs["values"], special={"freeplay": cs["special"]["freeplay"] == "1",
                                                        "vertical": cs["special"]["vertical"], "quit": cs["special"]["quit"]},
                    ignored=cs["ignored"])
    p = st.get_profile("Ma borne")
    assert p["settings"]["emulationstation.menu"] == "bartop" and p["special"]["quit"] == "7", p
    try:
        st.save_profile("Salon (usage normal)", {})
        raise AssertionError("nom reserve accepte")
    except ValueError:
        pass
    assert any(x["name"] == "Ma borne" for x in st.list_profiles())
    print("profils OK")

    # instantane box1 -> clonage sur box2
    snap = st.snapshot(a)
    assert st.list_snapshots()[0]["name"] == snap
    a.connect(box2)
    assert a.read_conf().get("emulationstation.menu") is None
    r = st.restore_snapshot(a, snap, ["conf", "surcharges"])
    assert "system/recalbox.conf" in r["restored"] and "roms/fbneo/.core.cfg" in r["restored"], r
    assert a.read_conf().get("emulationstation.menu") == "bartop"
    assert 'input_quit_gamepad_combo = "7"' in a.backend.read_text("roms/.retroarch.cfg")
    assert r["before"].startswith("instantane-")
    print("instantanes et clonage OK")

    # deux machines au chemin tres long, meme seconde : les instantanes ne doivent pas s'ecraser
    long = os.path.join(tmp, "x" * 80)
    l1, l2 = os.path.join(long, "box1"), os.path.join(long, "box2")
    for d in (l1, l2):
        os.makedirs(d); make_box(d)
    a.connect(l1); a.save_config({}, special={"freeplay": True, "vertical": "disabled", "quit": "7"})
    s1 = st.snapshot(a)
    a.connect(l2)
    r = st.restore_snapshot(a, s1, ["conf", "surcharges"])
    assert r["before"] != s1 and "roms/fbneo/.core.cfg" in r["restored"], r
    assert st.snapshot(a) != st.snapshot(a), "deux instantanes dans la meme seconde"
    print("noms d'instantanes uniques OK")
    print("TOUS LES TESTS DES PREREGLAGES SONT PASSES")


if __name__ == "__main__":
    run()
