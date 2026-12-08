"""Lancement : python -m recalprep [--collection DOSSIER] [--port 8765] [--lan] [--sans-navigateur]"""
import argparse
import json
import os
import sys

from . import __version__


def default_collection(tool_dir: str) -> str:
    try:
        with open(os.path.join(tool_dir, "recalprep_reglages.json"), encoding="utf-8") as f:
            saved = json.load(f).get("collection")
        if saved and os.path.isdir(os.path.join(saved, "roms")):
            return saved
    except (OSError, ValueError):
        pass
    for cand in (os.getcwd(), os.path.dirname(tool_dir), tool_dir):
        if os.path.isdir(os.path.join(cand, "roms")):
            return cand
    return os.path.expanduser("~")


def main(argv=None):
    tool_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    ap = argparse.ArgumentParser(prog="recalprep", description="Preparer des Recalbox depuis son ordinateur.")
    ap.add_argument("--collection", help="dossier qui contient roms (et bios)")
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--lan", action="store_true", help="interface accessible depuis les autres appareils du reseau")
    ap.add_argument("--sans-navigateur", action="store_true", help="ne pas ouvrir le navigateur")
    ap.add_argument("--version", action="version", version=__version__)
    a = ap.parse_args(argv)
    if sys.version_info < (3, 8):
        raise SystemExit("Python 3.8 ou plus recent est necessaire")
    from .app import App
    from .server import serve
    base = os.path.abspath(os.path.expanduser(a.collection)) if a.collection else default_collection(tool_dir)
    app = App(base, tool_dir)
    print(f"Collection : {base} ({len(app.games)} jeux)")
    serve(app, a.port, a.lan, not a.sans_navigateur)


if __name__ == "__main__":
    main()
