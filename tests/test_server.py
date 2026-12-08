"""Test de l'interface web (API) : python -m tests.test_server [--capture DOSSIER]"""
import json
import os
import re
import sys
import tempfile
import threading
import time
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from recalprep import app as appmod, server  # noqa: E402
from tests.fixture import make_collection, make_box  # noqa: E402

LOG = ('2026-11-15 [Input] Added joystick Mega World USB 2-Axis 8-Button Gamepad '
       '(GUID: 0300d8ecb50700001302000000010000, Name: x, Index: 0, Axis: 2, Hats: 0, Buttons: 8)\n')


def start(tmp):
    base = os.path.join(tmp, "collection"); make_collection(base)
    box = os.path.join(tmp, "box"); os.makedirs(box); make_box(box)
    os.makedirs(os.path.join(box, "system", "logs"))
    with open(os.path.join(box, "system", "logs", "frontend.log"), "w") as f:
        f.write(LOG)
    a = appmod.App(base, tmp)
    port = 18765
    th = threading.Thread(target=server.serve, args=(a, port, False, False), daemon=True)
    th.start()
    time.sleep(0.8)
    url = f"http://127.0.0.1:{port}/"
    html = urllib.request.urlopen(url).read().decode()
    token = re.search(r'const TOKEN = "([0-9a-f]+)"', html).group(1)
    return url, token, box


def call(url, token, path, data=None):
    req = urllib.request.Request(url + "api/" + path)
    if data is not None:
        req.data = json.dumps(data).encode()
        req.add_header("Content-Type", "application/json")
        req.add_header("X-Recalprep", token)
    try:
        return json.loads(urllib.request.urlopen(req).read())
    except urllib.error.HTTPError as e:
        raise AssertionError(f"{path}: {e.code} {e.read().decode()}")


def wait(url, token, r):
    for _ in range(100):
        t = call(url, token, "task?id=" + r["task"])
        if t["done"]:
            assert not t["error"], t
            return t["result"]
        time.sleep(0.1)
    raise AssertionError("tache trop longue")


def run():
    tmp = tempfile.mkdtemp()
    url, tok, box = start(tmp)
    c = lambda p, d=None: call(url, tok, p, d)  # noqa: E731
    st = c("state"); assert st["count"] == 7 and st["smb"], st
    # POST sans jeton refuse
    try:
        urllib.request.urlopen(urllib.request.Request(url + "api/rescan", data=b"{}"))
        raise AssertionError("POST sans jeton accepte")
    except urllib.error.HTTPError as e:
        assert e.code == 403
    r = c("connect", {"target": box}); assert "snes/old game.sfc" in r["present"] and r["remote_only"] == 1
    g = [x for x in c("games")["games"] if x["key"] == "snes/old game.sfc"][0]
    assert g["remote_only"] and g["present"], g
    assert r["systems_with_games"] == ["snes"], r["systems_with_games"]
    p = c("plan", {"selection": ["fbneo/mslugx.zip"], "bios_mode": "utiles"}); assert p["deps"] == ["fbneo/neogeo.zip"], p
    res = wait(url, tok, c("apply", {"selection": ["fbneo/mslugx.zip", "nes/Super Mario Bros. (World).nes"], "extras": True}))
    assert res["copied"] == 3 and not res["failed"], res
    cfg = c("config"); assert cfg["conf_ok"]
    r = c("profile/apply", {"name": "Borne publique (4 boutons)"}); assert "emulationstation.menu" in r["changed"], r
    c("profile/capture", {"name": "Test", "with_ignored": True})
    assert any(x["name"] == "Test" for x in c("profiles")["profiles"])
    c("selection/save", {"name": "S1", "keys": ["fbneo/mslugx.zip"]})
    assert c("selection/load", {"name": "S1"})["keys"] == ["fbneo/mslugx.zip"]
    snap = wait(url, tok, c("snapshot", {}))["name"]
    assert c("snapshot/games", {"name": snap})["keys"], "liste des jeux de l'instantane"
    pads = c("pads"); assert pads["pads"][0]["buttons"] == 8 and not pads["pads"][0]["configured"], pads
    m = c("pad/suggest", {"axes": 2, "hats": 0, "buttons": 4, "layout": "borne4"})["mapping"]
    assert m["start"] == m["select"] == "Bouton 3" and "hotkey" not in m, m
    r = c("pad/save", {"guid": "0300d8ecb50700001302000000010000", "name": "Mega World", "axes": 2, "hats": 0, "buttons": 8, "mapping": m})
    assert r["inputs"] == 9, r
    assert c("pads")["pads"][0]["configured"]
    sp = c("scrape/plan", {"keys": []}); assert sp["total"] == 7
    br = c("browse?path=" + urllib.request.quote(tmp)); assert "collection" in br["dirs"]
    w = c("wipe/preview", {"opts": {"temp": True}}); assert w["count"] >= 2
    # redemarrage : connexion par dossier -> IP demandee ; SSH simule
    from recalprep import power
    seen = []
    real = power.run
    def fake(host, action, *a, **k):
        if not host:
            raise power.PowerError("adresse IP de la Recalbox inconnue")
        seen.append((host, action))
        return "Redemarrage"
    power.run = fake
    try:
        try:
            c("power", {"action": "reboot"})
            raise AssertionError("sans IP accepte")
        except AssertionError as e:
            assert "400" in str(e), e
        r = c("power", {"action": "reboot", "host": "192.168.1.64"})
        assert r["host"] == "192.168.1.64" and seen[-1] == ("192.168.1.64", "reboot"), (r, seen)
        assert c("state")["connected"] is None, "deconnecte apres redemarrage"
    finally:
        power.run = real
    print("API OK")
    return url


if __name__ == "__main__":
    run()
