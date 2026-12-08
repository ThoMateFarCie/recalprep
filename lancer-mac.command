#!/bin/bash
# Double-clic depuis le Finder (la premiere fois : clic droit > Ouvrir).
cd "$(dirname "$0")" || exit 1
exec bash ./lancer-linux.sh "$@"
