#!/usr/bin/env bash
# Checks what tiny-buildings needs and prints the exact command for anything missing. Changes nothing.
#   bash scripts/check_env.sh
ok=1
say() { printf '%-10s %s\n' "$1" "$2"; }

if command -v uv >/dev/null 2>&1; then
  say "uv" "ok ($(uv --version 2>/dev/null))"
else
  ok=0
  say "uv" "MISSING - install: curl -LsSf https://astral.sh/uv/install.sh | sh   (or: brew install uv / pipx install uv)"
fi

if command -v uv >/dev/null 2>&1; then
  if uv python find '>=3.10' >/dev/null 2>&1; then
    say "python" "ok ($(uv python find '>=3.10' 2>/dev/null))"
  else
    say "python" "no Python >= 3.10 yet - uv downloads one on first run, or: uv python install 3.12"
  fi
fi

if command -v npx >/dev/null 2>&1; then
  say "node/npx" "ok ($(node --version 2>/dev/null)) - optional, only for validate_glb.py --khronos"
else
  say "node/npx" "optional, missing - for the Khronos glTF validator install Node.js: https://nodejs.org (or brew install node)"
fi

# network reachability (HEAD requests, short timeouts)
for url in https://nominatim.openstreetmap.org https://overpass-api.de/api/status https://commons.wikimedia.org https://server.arcgisonline.com; do
  if curl -s -o /dev/null -m 8 -I "$url"; then say "net" "ok  $url"; else say "net" "UNREACHABLE $url (OSM / photo / imagery steps need it)"; fi
done

[ -n "$MAPILLARY_TOKEN" ] && say "mapillary" "token set" || say "mapillary" "not set (optional street photos: export MAPILLARY_TOKEN=...)"
[ -n "$SKETCHFAB_TOKEN" ] && say "sketchfab" "token set" || say "sketchfab" "not set (optional upload: export SKETCHFAB_TOKEN=...)"

if [ $ok = 1 ]; then
  echo "Ready. First run of each script downloads its Python packages (numpy, shapely, pillow, jsonschema) into uv's cache."
else
  echo "Install the missing tools above, then run this again."
  exit 1
fi
