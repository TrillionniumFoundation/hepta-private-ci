"""Read-only file identities. No reviewed imports or mathematical calls."""
from pathlib import Path
import hashlib
import json

OUT = Path(__file__).resolve().parent
SRC = Path('/workspace/scratch/29c21622cfa1/repo_audit_b2_action_ce_finite_horizon_v1')
EXPECTED = {
 'INDEX.json': (1490, '195029c95914a2f98910b099f726d17026b88da0a97cecaa86bd521254cb05da'),
 'HANDOFF.json': (2295, 'bcb150b73ce33f0aa4cc86d6acf0c30bdedc2357f9cf0074c27b1dd89860966a'),
 'SOURCE_PINS.json': (12855, 'ea4eb9c9c7898750281df6dee5560f41c1a31d322f531be1ba3442581a264f4d'),
}
checks, inventory = [], {}

def check(name, passed, detail):
    checks.append(dict(name=name, passed=bool(passed), detail=detail))

def read(path, expected):
    path = Path(path)
    raw = path.read_bytes()
    actual = dict(path=str(path), bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())
    pair = expected if type(expected) is tuple else (expected['bytes'], expected['sha256'])
    check('identity:' + str(path), (actual['bytes'], actual['sha256']) == pair,
          dict(actual=actual, expected=dict(bytes=pair[0], sha256=pair[1])))
    if str(path) in inventory:
        check('repeat-unchanged:' + str(path), inventory[str(path)] == actual, actual)
    inventory[str(path)] = actual
    return raw

def write(name, value):
    raw = (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2)+'\n').encode()
    with (OUT/name).open('xb') as f:
        f.write(raw)

index = json.loads(read(SRC/'INDEX.json', EXPECTED['INDEX.json']))
check('delivered-member-count', index['member_count'] == len(index['files']) == 9,
      dict(declared=index['member_count'], actual=len(index['files'])))
for name, pin in index['files'].items():
    read(SRC/name, pin)
handoff = json.loads(read(SRC/'HANDOFF.json', EXPECTED['HANDOFF.json']))
for pin in handoff['files'].values():
    read(pin['path'], pin)
pins = json.loads(read(SRC/'SOURCE_PINS.json', EXPECTED['SOURCE_PINS.json']))
manifests = {}
for pin in pins['manifests']:
    manifests[str(Path(pin['path']).parent)] = json.loads(read(pin['path'], pin))['files']
root = Path(pins['source_root'])
outer, inner = manifests[str(root)], manifests[str(root/'vendor_b2')]
check('manifest-layout', type(outer) is dict and type(inner) is dict,
      dict(outer_count=len(outer), inner_count=len(inner)))
full_read = []
for pin in pins['files']:
    path = Path(pin['path'])
    read(path, pin)
    rel, inner_rel = path.relative_to(root).as_posix(), path.relative_to(root/'vendor_b2').as_posix()
    a = inventory[str(path)]
    for label, member in [('outer', outer[rel]), ('B2', inner[inner_rel])]:
        check('manifest-member:'+label+':'+rel,
              (a['bytes'], a['sha256']) == (member['bytes'], member['sha256']), a)
    full_read.append(dict(a, reading_scope='full source', author_scope=pin['reading_scope']))
for rel in ['core/modal_study.py', 'core/modal_native_adapter.py']:
    path = root/'vendor_b2'/rel
    read(path, inner[rel])
    a, member = inventory[str(path)], outer['vendor_b2/'+rel]
    check('extra-outer-member:'+rel,
          (a['bytes'], a['sha256']) == (member['bytes'], member['sha256']), a)
    full_read.append(dict(a, reading_scope='full source', author_scope='additional independent read'))
for path, pin in list(inventory.items()):
    raw = Path(path).read_bytes()
    check('after-unchanged:'+path,
          (len(raw), hashlib.sha256(raw).hexdigest()) == (pin['bytes'], pin['sha256']), pin)
passed = all(c['passed'] for c in checks)
write('SOURCE_PINS.json', dict(
 schema='ndu.b2-action-ce.independent-source-pins.v1', reviewed_root=str(SRC),
 actual_source_root=str(root),
 reviewed_delivery_files=[inventory[str(SRC/n)] for n in index['files']],
 reviewed_delivery_index=inventory[str(SRC/'INDEX.json')],
 reviewed_delivery_handoff=inventory[str(SRC/'HANDOFF.json')],
 manifests=[inventory[p['path']] for p in pins['manifests']],
 fully_read_actual_sources=full_read, source_after_unchanged=passed,
 other_manifest_files_not_semantically_approved=True))
write('IDENTITY_CHECKS.json', dict(
 schema='ndu.b2-action-ce.independent-identities.v1', status='PASSED' if passed else 'FAILED',
 check_count=len(checks), checks=checks, unique_read_files=len(inventory),
 checks_are_file_identity_checks_not_experiments=True,
 candidate_imports=0, candidate_function_calls=0, qualification_runs=0,
 model_target_native_Rust_remote_Git_calls=0))
print(json.dumps(dict(status='PASSED' if passed else 'FAILED', identity_checks=len(checks),
                     unique_files=len(inventory), fully_read_actual_sources=len(full_read),
                     candidate_calls=0), sort_keys=True))
raise SystemExit(0 if passed else 1)
