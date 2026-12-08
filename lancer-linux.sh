#!/bin/bash
# Lance Recalprep (Linux et macOS). Cree un environnement Python local a la premiere utilisation.
cd "$(dirname "$0")" || exit 1
PY=""
for c in python3 python; do
  if command -v "$c" >/dev/null 2>&1 && "$c" -c 'import sys; sys.exit(0 if sys.version_info>=(3,8) else 1)' 2>/dev/null; then PY="$c"; break; fi
done
if [ -z "$PY" ]; then
  echo "Python 3.8 ou plus recent est necessaire."
  echo "  macOS : https://www.python.org/downloads/ (ou : xcode-select --install)"
  echo "  Linux : sudo apt install python3 python3-venv (ou l'equivalent de ta distribution)"
  read -r -p "Entree pour fermer..." _
  exit 1
fi
if [ ! -x .venv/bin/python ]; then
  echo "Premiere utilisation : preparation de l'outil, patiente une minute..."
  "$PY" -m venv .venv 2>/dev/null || echo "(environnement local impossible : installation pour l'utilisateur)"
fi
VPY="$PY"; [ -x .venv/bin/python ] && VPY=.venv/bin/python
if ! cmp -s requirements.txt .venv/requirements.ok 2>/dev/null; then
  if [ "$VPY" = "$PY" ]; then
    "$PY" -m pip install --user --disable-pip-version-check -q -r requirements.txt || true
  else
    "$VPY" -m pip install --disable-pip-version-check -q -r requirements.txt && cp requirements.txt .venv/requirements.ok
  fi
fi
"$VPY" -m recalprep "$@"
