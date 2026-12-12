"""Reconstruct the 23 original frozen files from semantic records; no model calls."""
from pathlib import Path
import hashlib
import json


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False) + '\n').encode()


def verify(raw, expected):
    if len(raw) != expected['bytes'] or hashlib.sha256(raw).hexdigest() != expected['sha256']:
        raise ValueError('Frozen evidence identity mismatch')


def reconstruct(records, output):
    records, output = Path(records), Path(output)
    manifest_raw = (records / 'MANIFEST.json').read_bytes()
    verify(manifest_raw, {'bytes': 11051, 'sha256': '0ff2e20f4b2588bb2ba05ebf941f65d30b62b4ce105246622b0fa0f20f6ea739'})
    manifest = json.loads(manifest_raw)
    if manifest['schema'] != 'hepta.frozen-evidence.semantic-records.v1':
        raise ValueError('Unsupported semantic record schema')
    if len(manifest['original_files']) != 23:
        raise ValueError('Incomplete original evidence file set')
    loaded = {}
    for name, expected in manifest['records'].items():
        rel = Path(name)
        if rel.is_absolute() or '..' in rel.parts:
            raise ValueError('Unsafe record path')
        raw = (records / rel).read_bytes()
        verify(raw, expected)
        loaded[name] = raw
    originals = {name: loaded['verbatim/' + name] for name in manifest['copies']}
    excluded = []
    for prefix in '0123456789abcdef':
        values = json.loads(loaded['history/prefix_' + prefix + '.json'])
        if any(not value.startswith(prefix) or len(value) != 64 for value in values):
            raise ValueError('Invalid schedule-hash prefix record')
        excluded.extend(values)
    newly_exposed = set(json.loads(loaded['history/newly_exposed64.json']))
    if excluded != sorted(set(excluded)) or len(excluded) != 17140 or len(newly_exposed) != 64:
        raise ValueError('Invalid frozen schedule history')
    if not newly_exposed <= set(excluded):
        raise ValueError('New exclusions absent from complete history')
    plan = json.loads(loaded['plan/metadata.json'])
    plan['excluded_schedule13'] = excluded
    originals['EXECUTION_PLAN.json'] = canonical(plan)
    originals['inputs/known_history.json'] = canonical([x for x in excluded if x not in newly_exposed])
    result = json.loads(loaded['evaluation/metadata.json'])
    result['calls'] = json.loads(loaded['evaluation/calls.json'])
    result['worlds'] = [world for name in manifest['world_record_order'] for world in json.loads(loaded[name])]
    if len(result['calls']) != 512 or len(result['worlds']) != 256:
        raise ValueError('Incomplete frozen evaluation')
    originals['evaluation/RESULT.json'] = canonical(result)
    if set(originals) != set(manifest['original_files']):
        raise ValueError('Reconstructed file set mismatch')
    for name, raw in originals.items():
        verify(raw, manifest['original_files'][name])
    # Validate everything before creating any destination evidence file.
    output.mkdir(exist_ok=False)
    for name, raw in originals.items():
        rel = Path(name)
        if rel.is_absolute() or '..' in rel.parts:
            raise ValueError('Unsafe original evidence path')
        path = output / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open('xb') as handle:
            handle.write(raw)
    return {'original_files': len(originals), 'original_bytes': sum(map(len, originals.values())),
            'semantic_records': len(loaded), 'all_original_sha256_restored': True}
