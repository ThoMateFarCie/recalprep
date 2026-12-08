"""Tests du scraping : python -m tests.test_scraper [--reseau]
Sans --reseau : listes et images simulees. Avec --reseau : vrais telechargements depuis GitHub."""
import io
import os
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from recalprep import collection, scraper  # noqa: E402
from tests.fixture import make_collection  # noqa: E402

FB_REPO = "/tmp/claude-0/thumbs/fb"   # clone partiel de FBNeo - Arcade Games (facultatif)


def png(w=800, h=600):
    try:
        from PIL import Image
        b = io.BytesIO(); Image.new("RGB", (w, h), (200, 30, 30)).save(b, "PNG"); return b.getvalue()
    except ImportError:
        return b"\x89PNG\r\n\x1a\n" + b"0" * 100


def lister(system, kind):
    if system == "FBNeo - Arcade Games" and os.path.isdir(FB_REPO):
        out = subprocess.run(["git", "-C", FB_REPO, "ls-tree", "--name-only", "HEAD", kind + "/"],
                             capture_output=True, text=True).stdout.split("\n")
        return [l[len(kind) + 1:-4] for l in out if l.endswith(".png")]
    if system == "FBNeo - Arcade Games":
        return ["Metal Slug X - Super Vehicle-001 (NGM-2500 ~ NGH-2500)", "Metal Slug X (Hack)",
                "DoDonPachi (World, 1997 2_ 5 Master Ver.)", "Pac-Man (Midway)"]
    if system == "Nintendo - Nintendo Entertainment System":
        return ["Super Mario Bros. (World)", "Legend of Zelda, The (Europe) (Rev 1)", "Zelda II (Europe)"]
    if system == "Sony - PlayStation":
        return ["Ridge Racer (Europe)"]
    return []


def run_offline():
    m = scraper.Matcher(lister("Nintendo - Nintendo Entertainment System", "Named_Snaps"))
    assert m.find(["Zelda (Europe) [h1]"]) is None
    assert m.find(["The Legend of Zelda (Europe)"]) == "Legend of Zelda, The (Europe) (Rev 1)"
    fb = scraper.Matcher(lister("FBNeo - Arcade Games", "Named_Snaps"))
    assert fb.find(["mslugx", "Metal Slug X - Super Vehicle-001 (NGM-2500 ~ NGH-2500)"]) == \
        "Metal Slug X - Super Vehicle-001 (NGM-2500 ~ NGH-2500)"
    hit = fb.find(["ddonpach", "DoDonPachi (World, 1997 2/ 5 Master Ver.)"])
    assert hit and hit.startswith("DoDonPachi") and "Hack" not in hit, hit
    print("rapprochement OK :", hit)

    tmp = tempfile.mkdtemp()
    base = os.path.join(tmp, "c"); make_collection(base)
    games = collection.scan(base)
    asked = []

    def fetch(url, timeout=20, headers=None):
        asked.append(url)
        if "Pac-Man" in url:     # alias (lien symbolique dans le depot) -> doit etre suivi
            return b"../Named_Snaps/Puck Man (Japan set 1).png"
        return png()

    st = scraper.scrape(None, base, games, {"max_width": 320}, tmp, lister=lister, fetch=fetch)
    print("scraping :", {k: v for k, v in st.items() if k != "errors"})
    assert st["images"] == 5 and any("Puck%20Man" in u for u in asked), st
    img = scraper._existing_image(base, [g for g in games if g.key == "fbneo/mslugx.zip"][0])
    assert img
    from PIL import Image
    assert Image.open(img).width == 320
    gl = ET.parse(os.path.join(base, "roms", "fbneo", "gamelist.xml")).getroot()
    g = {x.findtext("path"): x for x in gl.findall("game")}
    assert g["./mslugx.zip"].findtext("name").startswith("Metal Slug X")
    assert g["./mslugx.zip"].findtext("releasedate") == "19990101T000000"
    assert g["./mslugx.zip"].findtext("image") == "./media/images/" + os.path.basename(img)
    nes = {x.findtext("path"): x for x in ET.parse(os.path.join(base, "roms", "nes", "gamelist.xml")).getroot()}
    assert nes["./Super Mario Bros. (World).nes"].findtext("genre") == "Platform", "info existante gardee"
    assert os.path.exists(os.path.join(base, "roms", "nes", "gamelist.xml.bak"))
    psx = {x.findtext("path"): x for x in ET.parse(os.path.join(base, "roms", "psx", "gamelist.xml")).getroot()}
    assert "./Ridge Racer (Europe)/Ridge Racer (Europe).cue" in psx, list(psx)
    # 2e passage : rien a refaire
    st2 = scraper.scrape(None, base, games, {}, tmp, lister=lister, fetch=fetch)
    assert st2["images"] == 0 and st2["skipped"] == st["images"], st2
    # la collection relit bien les gamelists
    g2 = {x.key: x for x in collection.scan(base)}
    assert g2["nes/Super Mario Bros. (World).nes"].label == "Super Mario Bros."
    print("TESTS DU SCRAPING (hors ligne) PASSES")


def run_network():
    for system, name in (("Nintendo - Nintendo Entertainment System", "Super Mario Bros. (World)"),
                         ("FBNeo - Arcade Games", "Metal Slug X - Super Vehicle-001 (NGM-2500 ~ NGH-2500)")):
        data = scraper.download_thumb(system, "Named_Snaps", name)
        assert data and data[:4] == b"\x89PNG", (system, data[:60] if data else None)
        small, ext = scraper.shrink(data, 400, 85)
        assert len(small) <= len(data)
        print("reseau OK :", name, len(data), "->", len(small), ext)


if __name__ == "__main__":
    run_offline()
    if "--reseau" in sys.argv:
        run_network()
