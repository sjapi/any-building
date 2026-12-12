# /// script
# requires-python = ">=3.10"
# dependencies = ["shapely>=2.1", "numpy", "jsonschema"]
# ///
"""Check a spec.json before building: schema (typos, wrong types, unknown keys) and the cross-checks a schema cannot
do (part ids, footprint references, extra heights, selectors, floor_heights length). Exit code 1 on errors.

  uv run validate_spec.py my-building/spec.json
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from tb.validate import validate  # noqa: E402

if len(sys.argv) != 2:
    sys.exit(__doc__)
p = Path(sys.argv[1])
try:
    spec = json.loads(p.read_text())
except json.JSONDecodeError as e:
    sys.exit(f'ERROR {p} is not valid JSON: {e}')
errors, warnings = validate(spec, p.resolve().parent)
for w in warnings:
    print('WARN ', w)
for e in errors:
    print('ERROR', e)
print(f'SPEC {"OK" if not errors else "INVALID"}: {len(errors)} error(s), {len(warnings)} warning(s)')
sys.exit(1 if errors else 0)
