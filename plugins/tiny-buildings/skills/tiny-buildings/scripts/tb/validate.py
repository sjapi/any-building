"""Spec validation: JSON schema first, then the checks a schema cannot express. Messages name the JSON path."""
import json
from pathlib import Path

from . import facade as fc

SCHEMA = Path(__file__).resolve().parents[2] / 'assets' / 'spec.schema.json'


def _path(p):
    out = '$'
    for x in p:
        out += f'[{x}]' if isinstance(x, int) else f'.{x}'
    return out


def validate(spec, spec_dir=None):
    """(errors, warnings) as lists of strings."""
    import jsonschema
    errors, warnings = [], []
    schema = json.loads(SCHEMA.read_text())
    v = jsonschema.Draft202012Validator(schema)
    for e in sorted(v.iter_errors(spec), key=lambda e: list(e.absolute_path)):
        msg = e.message
        if e.validator == 'additionalProperties':
            msg += ' (typo? see references/spec-format.md for the allowed keys)'
        errors.append(f'{_path(e.absolute_path)}: {msg}')
    if errors:
        return errors, warnings
    cols = spec.get('colors', {})
    if 'wall' not in cols:
        warnings.append('$.colors.wall is missing: the wall colour must come from evidence (photos); a neutral grey-beige default is used')
    if 'roof' not in cols:
        warnings.append('$.colors.roof is missing: copy the roof colour from the satellite (fetch_imagery.py prints it)')
    if not spec.get('evidence'):
        warnings.append('$.evidence is empty: list the photos / imagery you used so credits.json is complete')
    ids = set()
    for i, part in enumerate(spec['parts']):
        pid = part.get('id', f'part{i}')
        if pid in ids:
            errors.append(f'$.parts[{i}].id: duplicate id {pid!r}')
        ids.add(pid)
        fp = part.get('footprint', 'osm')
        if isinstance(fp, str) and (fp == 'osm' or fp.startswith('osm:')) and not spec.get('osm'):
            errors.append(f'$.parts[{i}].footprint: {fp!r} needs "osm": "osm.json" at the top of the spec')
        if isinstance(fp, str) and fp.startswith('part:') and fp[5:] not in ids:
            errors.append(f'$.parts[{i}].footprint: {fp!r} must name an earlier part')
        fh = part.get('floor_heights')
        if fh and len(fh) != part['floors']:
            errors.append(f'$.parts[{i}].floor_heights: {len(fh)} values for {part["floors"]} floors')
        for where in ('facade', 'street', 'other'):
            _check_facade(part.get(where), f'$.parts[{i}].{where}', part['floors'], errors)
        for k, f in (part.get('edges') or {}).items():
            _check_facade(f, f'$.parts[{i}].edges.{k}', part['floors'], errors)
        r = part.get('roof', {})
        if r.get('type') == 'mansard' and r.get('dormers') is None:
            warnings.append(f'$.parts[{i}].roof: a mansard without dormers looks bare; add "dormers": {{}} if the photos show them')
    if spec.get('osm') and spec_dir is not None and not (Path(spec_dir) / spec['osm']).exists():
        errors.append(f'$.osm: {spec["osm"]} not found next to the spec (run fetch_osm.py --dir <slug>)')
    for i, x in enumerate(spec.get('extras', [])):
        z = x.get('z')
        if isinstance(z, str):
            from .builder import Z_REF
            m = Z_REF.match(z)
            if not m or m.group(2) not in ids | {e.get('id') for e in spec.get('extras', []) if e.get('id')}:
                errors.append(f'$.extras[{i}].z: {z!r} - use a number, "<part id>", "roof:<part id>", optionally +1.5 / -0.3')
        for key in ('color', 'roof_color'):
            c = x.get(key)
            if c and not c.startswith('#') and c not in cols and c not in _ROLES:
                errors.append(f'$.extras[{i}].{key}: {c!r} is neither #rrggbb nor a colour role / key in $.colors')
    return errors, warnings


_ROLES = {'wall', 'glass', 'frame', 'door', 'trim', 'sill', 'wall_ground', 'plinth', 'reveal', 'reveal_dark', 'roof',
          'shop_glass', 'shop_frame', 'balcony', 'balcony_panel', 'railing', 'awning', 'canopy', 'step', 'mullion',
          'spandrel', 'glass_rail', 'panel_joint', 'parapet', 'dormer', 'chimney', 'fascia', 'roof_flat', 'roof_trim'}


def _check_facade(f, where, floors, errors):
    if not f:
        return
    sels = []
    for b in f.get('balconies', []):
        sels += [(b.get('floors', 'upper'), f'{where}.balconies.floors', True), (b.get('bays', 'all'), f'{where}.balconies.bays', False)]
    g = f.get('ground', {})
    if 'doors' in g:
        sels.append((g['doors'], f'{where}.ground.doors', False))
    for o in f.get('floor_overrides', []):
        sels.append((o.get('floors'), f'{where}.floor_overrides.floors', True))
    for k in ('blank_bays', 'blank_floors'):
        if k in f:
            sels.append((f[k], f'{where}.{k}', k == 'blank_floors'))
    for s, path, is_floor in sels:
        try:
            (fc.floor_pick if is_floor else fc.pick)(s, 0, max(2, floors))
        except Exception as e:
            errors.append(f'{path}: {e}')
