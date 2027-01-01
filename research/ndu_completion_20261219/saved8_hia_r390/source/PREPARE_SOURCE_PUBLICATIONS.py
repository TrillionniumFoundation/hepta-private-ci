from pathlib import Path
import ast
import hashlib
import json
import jsonschema

ROOT = Path('/workspace/scratch/282018167c22')
OUT = ROOT/'r390_audit_acceptance'
P = ROOT/'r388_saved8_hia_handoff_source_v1'

def pin(raw):
    return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())

def oid(raw):
    return hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()

raw = (P/'PACKAGE.complete.json').read_bytes()
assert pin(raw) == dict(bytes=333893,sha256='d75eb67a73c9e82e0fb75b08b31e71f403b3c95aaf46720cb6b09ee839165fb6')
assert oid(raw) == '1ebee6d43a256c1e1c9767af277a766ae8a77d89'
members = {}
for row in json.loads(raw)['files']:
    name = row.get('name',row.get('path',row.get('filename')))
    data = row['text'].encode()
    assert name not in members and not Path(name).is_absolute() and '..' not in Path(name).parts
    assert pin(data) == dict(bytes=row['bytes'],sha256=row['sha256'])
    assert (P/name).read_bytes() == data
    members[name] = data
assert len(members) == 29
freeze = json.loads(members['SOURCE_FREEZE.json'])
assert set(freeze['files']) == set(members)-{'SOURCE_FREEZE.json'}
assert all(pin(members[name]) == value for name,value in freeze['files'].items())
tree = ast.parse(members['saved8_hia_export.py'])
assert all(isinstance(n,(ast.Import,ast.Assign,ast.FunctionDef,ast.Expr)) for n in tree.body)
assert [a.name for n in tree.body if isinstance(n,ast.Import) for a in n.names] == ['hashlib','json']
original = json.loads(members['WORKLOAD_SAVED.original.json'])
normal = json.loads(members['NORMAL_WORKLOAD.explicit_counts.json'])
assert set(original) == {'schema','cases'}
assert normal == dict(original,warmup_iterations=0,repetitions=1)
assert len(normal['cases']) == 8
assert all(type(w) is int and 0 <= w < 1<<64 for row in normal['cases'] for w in row['arguments'])
discovery = json.loads((ROOT/'r389_saved8_publication/HIA_ADDITIONAL_DISCOVERY.original.json').read_text())
schema = discovery['workload']['response']['structuredContent']['result']
assert hashlib.sha256(schema['content'].encode()).hexdigest() == schema['artifact']['sha256']
jsonschema.validate(normal,json.loads(schema['content']))
catalog_raw = (ROOT/'r389_saved8_publication/HIA_TOOL_CATALOG.complete.json').read_bytes()
assert hashlib.sha256(catalog_raw).hexdigest() == 'e2f7a2377812edd8fe500e27da70aa702ca5be16fe9510f7feb405b6e5ec84a9'
report = dict(schema='ndu.saved8.hia-export-root-source-review.v1',status='PASS_SOURCE_ONLY',
    source_packet_git_blob=oid(raw),source_packet=pin(raw),members_verified=29,
    exporter=pin(members['saved8_hia_export.py']),full_exporter_semantic_read=True,
    source_freeze_members_verified=28,exporter_imports=0,exporter_calls=0,
    original_workload=pin(members['WORKLOAD_SAVED.original.json']),normal_workload=pin(members['NORMAL_WORKLOAD.explicit_counts.json']),
    original_eight_cases_exactly_preserved=True,added_fields=dict(warmup_iterations=0,repetitions=1),
    issued_complete_workload_schema_sha256=schema['artifact']['sha256'],schema_validation_passed=True,
    tool_catalog_complete_sha256=hashlib.sha256(catalog_raw).hexdigest(),
    old_context_immutable=True,new_HIA_context_required=True,physical_export_owner_pending=True,
    native_calls=0,model_calls=0,physical_generator_and_cost_admission=False,global_optimum=False)
report_raw = (json.dumps(report,indent=2)+'\n').encode()
(OUT/'SAVED8_EXPORT_ROOT_SOURCE_ADMISSION.json').write_bytes(report_raw)

def wrapper(raw):
    return (json.dumps(dict(**pin(raw),git_blob=oid(raw),original_utf8=raw.decode()),ensure_ascii=False,separators=(',',':'))+'\n').encode()

def plan(label,prefix,parent,message,items):
    files = [dict(path=prefix+name,text=data.decode(),git_blob=oid(data)) for name,data in items]
    lines = sum(row['text'].count('\n') for row in files)
    assert lines < 500, (label,lines)
    value = dict(label=label,parent=parent,message=message,files=files)
    text = json.dumps(value,ensure_ascii=False)+'\n'
    (OUT/(label+'.PUBLICATION_PLAN.json')).write_text(text)
    print(json.dumps(dict(label=label,lines=lines,chars=len(text))))

plan('saved8_hia_source','research/ndu_completion_20261219/saved8_hia_r390/source/',
     '1e220f004a638a3c75a31bdc2213e0bb01f67d62','feat: bind eight saved exact gains to a new HIA workload without solver replay',
     [('COMPLETE_PACKET.original.json',wrapper(raw)),('saved8_hia_export.py',members['saved8_hia_export.py']),
      ('HANDOFF_ABI_AND_NORMAL_PLAN_ZH.md',members['HANDOFF_ABI_AND_NORMAL_PLAN_ZH.md']),
      ('ROOT_SOURCE_ADMISSION.json',report_raw),('PREPARE_SOURCE_PUBLICATIONS.py',Path(__file__).read_bytes()),
      ('PREPARATION_V1_FAILURE.original.json',(json.dumps(dict(original_source=(OUT/'PREPARE_SOURCE_PUBLICATIONS.v1_key_failure.py').read_text(),
        failure=json.loads((OUT/'PREPARE_SOURCE_PUBLICATIONS.v1_FAILURE.json').read_text())),separators=(',',':'))+'\n').encode())])
items = [('JUST_COMPLETE_ACTUAL.original.json',wrapper((ROOT/'r386_just_private_snapshot_v2_actual.PACKAGE.json').read_bytes())),
         ('SCAN_V4_COMPLETE_SOURCE.original.json',wrapper((ROOT/'r386_ai395_migration_v4_source.PACKAGE.json').read_bytes())),
         ('VERIFY_NATIVE_SCAN_INPUT.py',(OUT/'VERIFY_NATIVE_SCAN_INPUT.py').read_bytes()),
         ('ROOT_ADMISSION.json',(OUT/'NATIVE_SCAN_V4_ROOT_ADMISSION.json').read_bytes()),
         ('ACTUAL_SCOPE.md',(ROOT/'r386_just_private_snapshot_v2_actual/ACTUAL_SCOPE.md').read_bytes()),
         ('SCAN_SOURCE.diff',(ROOT/'r386_ai395_migration_v4_source/SOURCE_SCAN.diff').read_bytes()),
         ('SCAN_CONTRACT.md',(ROOT/'r386_ai395_migration_v4_source/CONTRACT.md').read_bytes())]
plan('private_just_actual_scan_v4','research/ndu_completion_20261219/native_migration_r390/',
     'SET_FROM_SAVED8_SOURCE_PUBLICATION','fix: bind migration scanner to an independently checked private tool snapshot',items)
