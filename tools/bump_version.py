"""Set the version everywhere it is declared:  python3 tools/bump_version.py 0.2.0
Then add a CHANGELOG.md entry, commit, tag vX.Y.Z and push with --tags."""
import json, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
v = sys.argv[1] if len(sys.argv) > 1 else sys.exit(__doc__)
if not re.fullmatch(r'\d+\.\d+\.\d+', v):
    sys.exit('version must look like 1.2.3')
for rel in ('plugins/any-building/.claude-plugin/plugin.json', 'plugins/any-building/.codex-plugin/plugin.json'):
    p = ROOT / rel; j = json.loads(p.read_text()); j['version'] = v
    p.write_text(json.dumps(j, indent=2, ensure_ascii=False) + '\n')
p = ROOT / '.claude-plugin/marketplace.json'; j = json.loads(p.read_text())
for pl in j['plugins']:
    pl['version'] = v
p.write_text(json.dumps(j, indent=2, ensure_ascii=False) + '\n')
p = ROOT / 'plugins/any-building/skills/any-building/SKILL.md'
p.write_text(re.sub(r'(\n  version: )"[^"]*"', rf'\1"{v}"', p.read_text(), count=1))
print('version set to', v)
