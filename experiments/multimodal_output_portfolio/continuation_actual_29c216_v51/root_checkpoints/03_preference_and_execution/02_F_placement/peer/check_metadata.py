"""Independent bytes/ZIP/AST review only. Does not import candidate modules."""
import ast
import base64
import hashlib
import json
from pathlib import Path
import zipfile

B = Path('/workspace/library-files/hepta_private_ci_29c21622_work')
S = B / 'runtime_hia/live_encoder_forward_placement_v2'
D = B / 'runtime_hia/live_encoder_forward_placement_v2_delivery'
P = B / 'runtime_hia/live_encoder_forward_v1'
O = Path(__file__).resolve().parent
checks = []
readset = {}

def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}

def get(path):
    raw = path.read_bytes()
    readset[str(path)] = pin(raw)
    return raw

def need(ok, label):
    if not ok:
        raise ValueError(label)
    checks.append(label)

mfraw = get(S / 'SOURCE_MANIFEST.json')
need(pin(mfraw) == {'bytes': 13624, 'sha256': 'ee4d9633a5504408e843b47915bc0b73a009027d7decd21b66a068ca851923c5'}, 'frozen source manifest')
mf = json.loads(mfraw)
need(len(mf['files']) == 86, '86 source payloads')
ast_rows = []
for name, wanted in mf['files'].items():
    raw = get(S / name)
    need(pin(raw) == wanted, 'source pin ' + name)
    if name.endswith('.py'):
        ast.parse(raw, filename=name)
        ast_rows.append(name)
need(len(ast_rows) == 29, '29 source AST only')
zipraw = get(D / 'SOURCE_ORIGINALS.zip')
need(pin(zipraw) == {'bytes': 218904, 'sha256': '60260758946123931f990c22b9de4edf5f10f8ecca141232b10de5aaef7a75f1'}, 'source archive pin')
with zipfile.ZipFile(D / 'SOURCE_ORIGINALS.zip') as z:
    need(len(z.infolist()) == len(set(z.namelist())) == 87 and set(z.namelist()) == set(mf['files']) | {'SOURCE_MANIFEST.json'}, 'complete 87 ZIP namespace')
    for name in z.namelist():
        need(z.read(name) == get(S / name), 'whole CRC/EOF/byte match ' + name)
oldraw = get(P / 'SOURCE_MANIFEST.json')
need(pin(oldraw)['sha256'] == '544fbf26137484340e58b8fb0bebd924fb29e141feb4e231a7e039891037a45f', 'original parent source')
old = json.loads(oldraw)['files']
unchanged, changed = [], []
for name, record in old.items():
    raw = get(P / name)
    need(pin(raw) == record, 'parent original pin ' + name)
    (unchanged if raw == get(S / name) else changed).append(name)
need(len(changed) == 8 and len(unchanged) == 53, '53 original / 8 changed parent payloads')
numeric = ['source/' + n + '.py' for n in ('ep_bootstrap', 'ep_boundary', 'ep_recording', 'ep_projection', 'ep_readback', 'ep_replay', 'ep_replay_readback', 'ep_environment')]
numeric += sorted(n for n in old if n.startswith('dependencies/encoder/'))
need(len(numeric) == 21 and set(numeric).issubset(unchanged), '8 numeric entries + 13 dependencies byte identical')
for name in ('INSTALL_SOURCE.py', 'MAKE_FORWARD_INTENT.py'):
    ast.parse(get(D / name), filename=name)
    ast_rows.append('delivery/' + name)
rq = json.loads(get(D / 'NORMAL_INSTALL_REQUEST.json'))
need(rq['args'] == ['-I', '-B', '-S', '-u', '-c', get(D / 'INSTALL_SOURCE.py').decode()], 'normal exact installer source')
packet = json.loads(rq['stdin'])
need(base64.b64decode(packet['base64'], validate=True) == zipraw, 'formal stdin original complete ZIP')
need(packet['manifest'] == pin(mfraw) and packet['archive'] == pin(zipraw), 'formal stdin source pins')
need(rq['cwd'] == '/data/HeptaRuntimeTasks' and rq['timeout_seconds'] == 180 and rq['memory_max_bytes'] == 384 << 20, 'source install resource request')
for unit in ('02', '03'):
    v = json.loads(get(D / ('NORMAL_MAKE_FORWARD_' + unit + '.template.json')))
    need(v['dispatchable'] is False and v['request']['args'][5] == get(D / 'MAKE_FORWARD_INTENT.py').decode(), 'metadata template exact control ' + unit)
    need(v['request']['args'][-1] is None and v['request']['args'][7] == unit, 'future selection remains unfilled ' + unit)
    v = json.loads(get(D / ('ADMIT_FORWARD_' + unit + '.template.json')))
    need(v['actual']['job_id'] is None and v['actual']['archive']['sha256'] is None and v['unit_id'] == unit, 'future actual source not forged ' + unit)
observe = json.loads(get(D / 'NORMAL_OBSERVE.template.json'))
need(observe['dispatchable'] is False and observe['request']['timeout_seconds'] == 45, 'bounded observer normal')
need(observe['request']['args'][6] == pin(mfraw)['sha256'], 'observer source pin')
need(observe['request']['args'][10] is None, 'observer original input pin remains null')
doc = json.loads(get(D / 'DELIVERY_MANIFEST.json'))
for name, wanted in doc['files'].items():
    need(pin(get(D / name)) == wanted, 'delivery pin ' + name)
with zipfile.ZipFile(D / 'DELIVERY.original.zip') as z:
    need(len(z.namelist()) == len(set(z.namelist())), 'delivery no duplicate')
    for name in z.namelist():
        need(z.read(name) == get(D / name), 'delivery ZIP exact ' + name)
full = ['controls/desktop_placement.py', 'controls/desktop_performance.py', 'OBSERVE_PLACEMENT.py',
    'CONTROL.py', 'DESKTOP_ENTRY.py', 'controls/desktop_contract.py', 'controls/desktop_io.py', 'source/ep_entry.py',
    'source/ep_recording.py', 'source/ep_bootstrap.py', 'ROOT_SEQUENCE_ZH.md', 'LIVE_FORWARD_PROFILE_ZH.md',
    'RESOURCES_PLACEMENT.json', 'WORK_COUNTS.json', 'provenance/FRESH_V1_TO_PLACEMENT_V2.patch']
record = {'schema': 'repo_audit.fresh-F-placement-v2.independent-metadata.v1', 'passed': True,
    'checks': checks, 'check_count': len(checks), 'AST_only': ast_rows, 'source_manifest': pin(mfraw),
    'full_semantic_read': full + ['delivery/INSTALL_SOURCE.py', 'delivery/MAKE_FORWARD_INTENT.py', 'delivery/READ_FIRST_ZH.md'],
    'selected_semantic_read': {'controls/desktop_admission.py': 'completed_unit plus inherited ABI comparison'},
    'byte_only_inheritance': numeric, 'changed_parent_payloads': changed, 'readset': readset,
    'candidate_modules_imported': 0, 'observer_functions_executed': 0, 'scientific_calls': 0, 'H_calls': 0, 'ref_writes': 0}
with (O / 'METADATA_CHECKS.json').open('x') as f:
    json.dump(record, f, ensure_ascii=False, sort_keys=True, indent=2); f.write('\n')
print(json.dumps({'passed': True, 'checks': len(checks), 'AST_only': len(ast_rows), 'source_zip_members': 87}))
