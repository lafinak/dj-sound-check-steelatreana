#!/bin/bash
# Dvojklik: spýta sa na priečinok. Alebo: ./skontroluj-mac.command "/cesta/k/playlistu"
cd "$(dirname "$0")"
if [ -z "$1" ]; then
  echo "Pretiahni sem priečinok s playlistom a stlač Enter:"
  read -r PRIECINOK
  PRIECINOK="${PRIECINOK%\'}"; PRIECINOK="${PRIECINOK#\'}"; PRIECINOK="${PRIECINOK% }"
else
  PRIECINOK="$1"
fi
python3 skontroluj.py "$PRIECINOK"
read -r -p "Hotovo, stlač Enter na zatvorenie."
