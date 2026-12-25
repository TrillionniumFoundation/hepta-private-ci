"""Load unchanged All8 science; this module performs no model forward call."""
import hashlib
import importlib
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ALL8 = HERE.parent/'hepta_all_boundary_control_20261225'
ALL8_MANIFEST = 'ed36700788d7ba1d9cd50acbbdae274f11f65abbe9bc934f545ca0da5a8ef154'


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def verify_manifest(root, expected=None):
    path = root/'SOURCE_MANIFEST.json'
    if expected is not None and sha(path) != expected:
        raise ValueError('Frozen source manifest changed')
    raw = json.loads(path.read_text())
    records = raw['files']
    records = records.items() if isinstance(records, dict) else ((r['path'], r) for r in records)
    for name, identity in records:
        source = root/name
        if sha(source) != identity['sha256'] or source.stat().st_size != identity['bytes']:
            raise ValueError('Frozen source changed: '+name)
    return sha(path)


verify_manifest(ALL8, ALL8_MANIFEST)
sys.path.insert(0, str(ALL8))


def checked(name):
    module = importlib.import_module(name)
    if Path(module.__file__).resolve() != ALL8/(name+'.py'):
        raise ValueError('Scientific module namespace differs: '+name)
    return module


core = checked('all_boundary_core')
inference = checked('all_boundary_inference')
study = checked('all_boundary_study')
base = checked('base_dependencies')
q, runtime, validation, data, adam = base.q, base.runtime, base.validation, base.data, base.adam


def source_identity():
    return {'critic_source_manifest_sha256': verify_manifest(HERE),
            'all8_source_manifest_sha256': verify_manifest(ALL8, ALL8_MANIFEST),
            'original_scientific_closure': study.source_identity()}
