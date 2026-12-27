"""Create-only exact dependency copy and syntax preparation, no imports."""
from pathlib import Path
import ast
import hashlib
import json

ROOT = Path(__file__).resolve().parent
ORIGIN = Path('/workspace/scratch/29c21622cfa1/root_action_ce_interval_v1')
EXPECTED = {
 'action_ce_intervals.py': (10406, 'c5bdcc79d8f3de0c5a61bb7ed599642437dbdcdab62ed31d51e94d9759e96a37'),
 'action_ce_error_bounds.py': (6663, '5c2e8546d5aaf421f660ccd6b338c60f9ce1f13bb0f781a44da75817324cac55'),
}

def pin(path):
    raw = path.read_bytes()
    return dict(path=str(path), bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())

def write(name, data):
    with (ROOT/name).open('xb') as f:
        f.write((json.dumps(data, ensure_ascii=False, sort_keys=True, indent=2)+'\n').encode())

origin_manifest = pin(ORIGIN/'SOURCE_MANIFEST.json')
if origin_manifest['sha256'] != '0bce9d76847fd810a005740ba2f69926d0ff3ee7af0963db75e288205b1f158b':
    raise ValueError('strict source manifest changed')
(ROOT/'dependencies').mkdir(exist_ok=False)
copies = {}
for name, expected in EXPECTED.items():
    source = ORIGIN/'source'/name
    raw = source.read_bytes()
    if (len(raw), hashlib.sha256(raw).hexdigest()) != expected:
        raise ValueError('dependency source differs')
    destination = ROOT/'dependencies'/name
    with destination.open('xb') as f:
        f.write(raw)
    if destination.read_bytes() != raw:
        raise ValueError('dependency copy differs')
    copies[name] = dict(source=pin(source), copied=pin(destination), exact=True)
write('DEPENDENCIES.json', dict(schema='ndu.multilayer-ce.dependencies.v1',
      original_manifest=origin_manifest, copies=copies,
      old_sources_modified=False, old_qualification_not_replayed=True))
paths = sorted((ROOT/'source').glob('*.py')) + sorted((ROOT/'dependencies').glob('*.py'))
prepared = []
for path in paths:
    before = pin(path)
    text = path.read_text()
    tree = ast.parse(text, filename=str(path))
    compile(tree, str(path), 'exec')
    if pin(path) != before:
        raise ValueError('source changed during syntax preparation')
    prepared.append(dict(identity=before, AST=True, compile_without_exec=True))
write('STATIC_REVIEW.json', dict(schema='ndu.multilayer-ce.source-only-static.v1',
      prepared=prepared, python_files=len(prepared), dependency_copies_exact=True,
      candidate_imports=0, candidate_API_calls=0, new_numerical_qualifications=0,
      model_target_native_remote_Git_calls=0))
print(json.dumps(dict(status='SOURCE_ONLY_PREPARED', exact_dependency_copies=len(copies),
                     AST_compile_only=len(prepared), candidate_calls=0),sort_keys=True))
