"""Robustesse : un fichier illisible ne doit jamais etre pris pour un fichier vide.
python -m tests.test_robust [adresse_smb dossier_partage]"""
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from recalprep import app as appmod, presets, remote  # noqa: E402
from tests.fixture import make_collection, make_box  # noqa: E402


def run(target=None, share_dir=None):
    tmp = tempfile.mkdtemp()
    base = os.path.join(tmp, "c"); make_collection(base)
    share_dir = share_dir or os.path.join(tmp, "box")
    os.makedirs(share_dir, exist_ok=True); make_box(share_dir)
    a = appmod.App(base, tmp)
    a.connect(target or share_dir)
    b = a.backend
    if target:   # le serveur refuse "stat" mais liste les dossiers
        def bad_stat(*x, **k):
            raise OSError("STATUS_ACCESS_DENIED (simule)")
        b.smb.stat = bad_stat
        assert b.exists("system/recalbox.conf") and b.isdir("roms/nes") and b.size("roms/snes/old game.sfc") == 5000
        assert not b.exists("system/absent.cfg")
        assert a.config_state()["conf_ok"]
        snap = presets.Store(tmp, lambda: a.backup_dir).snapshot(a)
        print("repli sur le listage OK :", snap)
    # lecture impossible -> erreur claire, jamais "vide"
    real = b.read_bytes
    b.read_bytes = lambda rel: (_ for _ in ()).throw(OSError("connexion coupee (simule)"))
    for fn in (a.config_state, lambda: a.save_config({"kodi.enabled": "0"})):
        try:
            fn()
            raise AssertionError("aurait du echouer")
        except remote.RemoteError as e:
            assert "pas pu etre lu" in str(e) and "abime" not in str(e), e
    try:
        presets.Store(tmp, lambda: a.backup_dir).snapshot(a)
        raise AssertionError("instantane sans recalbox.conf accepte")
    except Exception as e:
        assert "recalbox.conf" in str(e), e
    assert not [f for f in os.listdir(a.backup_dir) if f.startswith("instantane-") and "-box-" in f] or target
    b.read_bytes = real
    assert "kodi.enabled" in a.save_config({"kodi.enabled": "0"})["changed"]
    print("TESTS DE ROBUSTESSE PASSES", "(SMB)" if target else "(dossier)")


if __name__ == "__main__":
    run(*sys.argv[1:3]) if len(sys.argv) > 2 else run()
