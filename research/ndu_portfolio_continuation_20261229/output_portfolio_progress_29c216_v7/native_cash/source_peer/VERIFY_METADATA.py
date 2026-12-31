"""Byte/JSON/AST/ZIP closure only. No reviewed-module import or numerical call."""
from pathlib import Path
import ast
import hashlib
import json
import stat
import zipfile

BASE = Path('/workspace/library-files/hepta_private_ci_29c216_restored')
SOURCE = BASE / 'native_cash_gplus_v1/source'
PEER = BASE / 'ndu_theory/native_cash_gplus_source_peer_v1'
DELIVERY = BASE / 'ndu_theory/native_cash_gplus_source_peer_v1_delivery'
SOURCE_SHA = '822b60fedb223580e7c20fe86502ac39ae0360a433dc939d7a6005d2d5230a0c'

def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}

def stable(path):
    a = path.stat()
    assert stat.S_ISREG(a.st_mode)
    raw = path.read_bytes()
    b = path.stat()
    assert (a.st_dev,a.st_ino,a.st_size,a.st_mtime_ns,a.st_ctime_ns) == (b.st_dev,b.st_ino,b.st_size,b.st_mtime_ns,b.st_ctime_ns)
    assert len(raw) == a.st_size
    return raw

def encoded(obj):
    return (json.dumps(obj,ensure_ascii=False,sort_keys=True,indent=2)+'\n').encode()

def put(path,raw):
    with path.open('xb') as f:
        f.write(raw)
    assert stable(path) == raw

manifest_raw = stable(SOURCE / 'SOURCE_MANIFEST.json')
assert pin(manifest_raw)['sha256'] == SOURCE_SHA
source_manifest = json.loads(manifest_raw)
readset = json.loads(stable(PEER / 'READSET.json'))
assert len(source_manifest['files']) == 9
assert {x['name'] for x in readset['files']} == set(source_manifest['files']) | {'SOURCE_MANIFEST.json'}
assert {p.name for p in SOURCE.iterdir()} == set(source_manifest['files']) | {'SOURCE_MANIFEST.json'}
ast_files = []
originals = {}
for row in readset['files']:
    name = row['name']
    original = stable(SOURCE/name)
    copied = stable(PEER/'readset'/name)
    assert copied == original
    assert pin(original) == {'bytes':row['bytes'],'sha256':row['sha256']}
    if name != 'SOURCE_MANIFEST.json':
        assert pin(original) == source_manifest['files'][name]
    if name.endswith('.py'):
        tree = ast.parse(original.decode(),filename=name)
        ast_files.append({'file':name,'imports':[ast.unparse(x) for x in tree.body if isinstance(x,(ast.Import,ast.ImportFrom))]})
    originals[name] = pin(original)
assert len(ast_files) == 4

cases_raw = stable(SOURCE/'CASES.json')
wire = stable(SOURCE/'INPUT.txt')
cases = json.loads(cases_raw)
assert pin(wire) == cases['input']
assert len(cases['cases']) == 44
assert len({x['id'] for x in cases['cases']}) == 44
assert sum(x['expected']=='ACCEPT' for x in cases['cases']) == 29
assert sum(x['expected']!='ACCEPT' for x in cases['cases']) == 15
lines = ['HEPTA_CASH_GPLUS_V1 '+str(len(cases['cases']))]
for row in cases['cases']:
    lines.append('CASE '+row['id']+' '+str(len(row['atoms']))+' '+' '.join(row[k] for k in ('h','beta','lower','upper','fee_lo','fee_hi')))
    for atom in row['atoms']:
        lines.append('ATOM '+str(atom['count'])+' '+atom['lo']+' '+atom['hi'])
assert wire == ('\n'.join(lines)+'\n').encode('ascii')
findings = json.loads(stable(PEER/'FINDINGS.json'))
assert findings['source_manifest_sha256'] == SOURCE_SHA and findings['must_fix'] == [] and findings['actual'] is None
report = stable(PEER/'REVIEW_ZH.md')
record = {
    'schema':'hepta-native-cash-gplus-peer-static-metadata-v1',
    'source_manifest':pin(manifest_raw),'source_payloads':9,
    'source_payload_bytes':sum(v['bytes'] for v in source_manifest['files'].values()),
    'originals':originals,'python_ast':ast_files,
    'case_registry':{'total':44,'positive':29,'negative':15,'whole_wire_exact':True},
    'report':pin(report),'candidate_imports_or_calls':0,'compile_calls':0,
    'mathematical_function_calls':0,'H_calls':0,'Git_calls':0,'actual':None}
assert record['source_payload_bytes'] == 112495
put(PEER/'STATIC_METADATA.json',encoded(record))

payloads = {}
for path in sorted(PEER.rglob('*')):
    if path.is_file():
        payloads[path.relative_to(PEER).as_posix()] = stable(path)
peer_manifest = {'schema':'hepta-native-cash-gplus-source-peer-manifest-v1',
                 'status':'CONDITIONAL_SOURCE_ADMISSION','reviewed_source_manifest_sha256':SOURCE_SHA,
                 'files':{k:pin(v) for k,v in payloads.items()},'actual':None}
put(PEER/'SOURCE_MANIFEST.json',encoded(peer_manifest))
payloads['SOURCE_MANIFEST.json'] = stable(PEER/'SOURCE_MANIFEST.json')
DELIVERY.mkdir(exist_ok=False)
archive = DELIVERY/'COMPLETE_PEER.zip'
with zipfile.ZipFile(archive,'x',compression=zipfile.ZIP_STORED) as z:
    for name,raw in sorted(payloads.items()):
        zi=zipfile.ZipInfo(name,date_time=(1980,1,1,0,0,0))
        zi.compress_type=zipfile.ZIP_STORED
        zi.external_attr=0o100444<<16
        z.writestr(zi,raw)
with zipfile.ZipFile(archive,'r') as z:
    assert z.namelist()==sorted(payloads) and z.testzip() is None
    for name,raw in payloads.items():
        assert z.read(name)==raw
archive_raw=stable(archive)
handoff={'schema':'hepta-native-cash-gplus-independent-peer-handoff-v1',
         'source_root':str(SOURCE),'source_manifest':pin(manifest_raw),
         'peer_root':str(PEER),'report':pin(report),'readset':pin(stable(PEER/'READSET.json')),
         'peer_manifest':pin(stable(PEER/'SOURCE_MANIFEST.json')),
         'whole_zip':{'path':str(archive),**pin(archive_raw),'members':len(payloads),'all_crc_and_exact_bytes':True},
         'status':'CONDITIONAL_SOURCE_ADMISSION','must_fix':[],
         'actual':None,'candidate_or_compile_calls':0,'H_calls':0,'Git_calls':0}
put(DELIVERY/'HANDOFF.json',encoded(handoff))
print(json.dumps(handoff,ensure_ascii=False,sort_keys=True))
