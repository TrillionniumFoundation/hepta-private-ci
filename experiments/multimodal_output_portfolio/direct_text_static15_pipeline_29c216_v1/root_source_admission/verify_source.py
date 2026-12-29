"""Read-only source identity, archive, AST and saved-input admission; no imports."""
from pathlib import Path
import ast, base64, gzip, hashlib, io, json, zipfile

ROOT = Path('/workspace/scratch/29c21622cfa1')
PACKAGE = ROOT / 'runtime_hia_direct_text_pipeline_v1'
OUT = ROOT / 'root_text_pipeline_actual_v1'
checks = []
def sha(raw): return hashlib.sha256(raw).hexdigest()
def check(label, value):
    checks.append({'check': label, 'passed': bool(value)})
    if not value: raise ValueError(label)
def read(path):
    check('regular: ' + str(path), path.is_file() and not path.is_symlink())
    before = path.stat(); raw = path.read_bytes()
    check('stable: ' + str(path), path.stat().st_mtime_ns == before.st_mtime_ns and len(raw) == before.st_size)
    return raw
def identity(raw, expected):
    return len(raw) == expected['bytes'] and sha(raw) == expected['sha256']
def write(name, value):
    raw = (json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + '\n').encode()
    with (OUT/name).open('xb') as f: f.write(raw)
    check('output readback: ' + name, (OUT/name).read_bytes() == raw)

mf_raw = read(PACKAGE/'source/SOURCE_MANIFEST.json')
check('frozen manifest pin', sha(mf_raw) == '9f9734f3287a0662106cb2609be120c394e6358fcd448679ee22463a65bc11cc')
mf = json.loads(mf_raw)
all_bytes = {'SOURCE_MANIFEST.json': mf_raw}
ast_count = 0
for rel, pin in mf['files'].items():
    raw = read(PACKAGE/'source'/rel)
    check('manifest member: ' + rel, identity(raw,pin))
    all_bytes[rel] = raw
    if rel.endswith('.py'):
        tree = ast.parse(raw, filename=rel); compile(tree, rel, 'exec'); ast_count += 1
check('149 source members', len(all_bytes) == 149)
check('83 source AST-only', ast_count == 83)
packet_raw = read(PACKAGE/'SOURCE_PACKET.json')
check('packet frozen SHA', sha(packet_raw) == 'dad41363fcab1c323b2583e25ff5c382eb98ccb2d33adcbfcee4b497cb48d14d')
check('gzip full packet', gzip.decompress(read(PACKAGE/'SOURCE_PACKET.json.gz')) == packet_raw)
packet = json.loads(packet_raw)
check('packet exact namespace', set(packet['files']) == set(all_bytes))
for rel, item in packet['files'].items():
    raw = base64.b64decode(item['base64'],validate=True)
    check('packet member: ' + rel, raw == all_bytes[rel] and identity(raw,item))
archive_raw = read(PACKAGE/'SOURCE.original.zip')
check('archive frozen pin', sha(archive_raw) == '03b700d1f6ac108433d1655bbff43e019c9d229bc9126b907f839ced7d0f9d54')
with zipfile.ZipFile(io.BytesIO(archive_raw)) as z:
    check('ZIP exact names', len(z.namelist()) == 149 and set(z.namelist()) == {'source/' + rel for rel in all_bytes})
    for rel, raw in all_bytes.items():
        with z.open('source/' + rel) as f:
            actual = f.read(); eof = f.read(1)
        check('ZIP whole CRC EOF: ' + rel, actual == raw and not eof)
bindings = json.loads(all_bytes['DATA_BINDINGS.json'])
for rel, pin in bindings['source_inheritance'].items():
    check('inherited original: ' + rel, all_bytes[rel] == read(Path(pin['original_path'])) and identity(all_bytes[rel],pin))
check('94 inherited originals', len(bindings['source_inheritance']) == 94)
for name, pin in bindings['files'].items():
    check('saved input: ' + name, all_bytes[pin['file']] == read(Path(pin['origin_path'])) and identity(all_bytes[pin['file']],pin))
reference = json.loads(all_bytes['REFERENCE_CONTROL_BINDING.json'])
for name, pin in reference['files'].items():
    check('reference control: ' + name, all_bytes[pin['file']] == read(Path(pin['original_path'])) and identity(all_bytes[pin['file']],pin))
check('37 saved inputs', len(bindings['files']) + len(reference['files']) == 37)
preparer = read(PACKAGE/'metadata/PREPARE_SOURCE.py')
check('preparer SHA',sha(preparer) == 'cfae3595e92c4137387214c03c772a09996ca765ed0835d755d2e9c0d096a5cf')
compile(ast.parse(preparer), 'PREPARE_SOURCE.py','exec')
request_raw = read(PACKAGE/'metadata/NORMAL_SOURCE_PREPARATION_REQUEST.json')
request = json.loads(request_raw)
wire = read(PACKAGE/'metadata/SOURCE_INSTALL_WIRE.json')
check('exact stdin wire',request['stdin'].encode() == wire and len(wire) == 907785)
wire_obj = json.loads(wire)
check('wire preparer',wire_obj['preparer_utf8'].encode() == preparer)
check('wire packet',gzip.decompress(base64.b64decode(wire_obj['packet_gzip_base64'],validate=True)) == packet_raw)
check('request stable key',request['idempotency_key'] == 'ndu-direct-text-static15-source-29c21622-20261227-v1')
check('request SHA',sha(request_raw) == '4e7d274a4b656c10812649017da58de1c581625d4a0fc1043340a9c46ee22cb1')
recovered = {r['index']:r['response'] for r in json.loads((OUT/'EXTERNAL_INFO_RECOVERED.original.json').read_bytes())}
external = json.loads((OUT/'EXTERNAL_INFO.original.json').read_bytes())
for i, row in enumerate(external):
    response = recovered.get(i, row['response'].get('value'))
    check('external info not error: '+str(i),response is not None and not response.get('isError'))
    info = json.loads(response['content'][0]['text']); pin = row['expected']['pin']
    check('external actual identity: '+str(i),info['path']==pin['path'] and info['size']==pin['bytes'] and info['sha256']==pin['sha256'])
check('22 original external identities', len(external)==22)
compressed = gzip.compress(request_raw,mtime=0)
with (OUT/'NORMAL_SOURCE_PREPARATION_REQUEST.original.json.gz').open('xb') as f:f.write(compressed)
check('request gzip roundtrip',gzip.decompress((OUT/'NORMAL_SOURCE_PREPARATION_REQUEST.original.json.gz').read_bytes())==request_raw)
report = {'schema':'ndu.root-text-pipeline-source-admission.v1','passed':True,'source_manifest_sha256':sha(mf_raw),
 'source_members':len(all_bytes),'source_bytes':sum(map(len,all_bytes.values())),'source_AST_only':ast_count,
 'installer_AST_only':1,'inherited_originals':94,'saved_inputs':37,'external_identity_only_reads':22,
 'external_SSH_session_failures_retained':2,'external_failed_identity_reads_recovered':2,
 'scientific_calls':0,'candidate_imports':0,'runtime_source_preparation_pending':True,'actual_pipeline_pending':True,
 'external_target_scope':'Already exposed exports; metadata identity read only, no target data returned to candidate by this check',
 'request_original_sha256':sha(request_raw),'checks':checks}
write('ROOT_SOURCE_ADMISSION.json',report)
print(json.dumps({k:v for k,v in report.items() if k!='checks'}))
