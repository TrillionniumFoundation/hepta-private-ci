"""Build the public source packet without importing any candidate code."""
import ast
import base64
import difflib
import hashlib
import json
from pathlib import Path
import zlib

HERE=Path(__file__).resolve().parent
SCIENCE=Path('/tmp/ndu-ca8ebade3ce1-root/progress_tail_candidate_v1/source')
PRIOR=Path('/tmp/ndu-ca8ebade3ce1-runtime/joint_state_transport_v1')
SUPERVISOR=Path('/tmp/ndu-ca8ebade3ce1-general/video_forward_transport_v2/completion_control_supervisor_v1.py')
FROZEN='62b08e951819497f1cfbd408e394323223f7f83e15bdc0179d3326a8d5a52895'

def ident(raw):
    return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())

def encoded(value):
    return (json.dumps(value,indent=2,sort_keys=True,ensure_ascii=False)+'\n').encode()

def put(name,raw):
    path=HERE/name
    if path.exists():
        if path.read_bytes()!=raw:
            raise ValueError('refusing to overwrite different candidate: '+name)
    else:
        path.write_bytes(raw)
    return ident(raw)

frozen_raw=(SCIENCE/'SOURCE_FREEZE.json').read_bytes()
assert ident(frozen_raw)['sha256']==FROZEN
frozen=json.loads(frozen_raw)
assert len(frozen['files'])==8 and sum(x['bytes'] for x in frozen['files'].values())==46203
source={}
for name,row in frozen['files'].items():
    raw=(SCIENCE/name).read_bytes();assert ident(raw)==row
    if name.endswith('.py'):
        ast.parse(raw,filename=name)
    source[name]=raw
source['SOURCE_FREEZE.json']=frozen_raw
supervisor=SUPERVISOR.read_bytes()
assert ident(supervisor)['sha256']=='ff8dcce924dcb68d73e586d6c1f66b09059407e494f6e37f8f8a95b8fb81d403'
source['SUPERVISOR.py']=supervisor;put('SUPERVISOR.py',supervisor)
prior_entry=(PRIOR/'PUBLIC_ENTRY_TEMPLATE.py').read_bytes()
prior_driver=(PRIOR/'TRANSPORT_DRIVER.py').read_bytes()
assert ident(prior_entry)['sha256']=='91c473a94d7229f68fcb0ddac472452ab945a2aff665f57fdf7af2db07468995'
assert ident(prior_driver)['sha256']=='51cb239b736ee286285bb7253247ec541da4d832aabdd5155dec2cfd717b21d8'
template=prior_entry.decode().replace('joint_state_ca8ebade3ce1_bootstrap_v1',
    'progress_tail_ca8ebade3ce1_bootstrap_v1').replace('scientific 60-second','scientific 25-second').encode()
put('PUBLIC_ENTRY_TEMPLATE.py',template)
driver=(HERE/'TRANSPORT_DRIVER.py').read_bytes();ast.parse(driver,filename='TRANSPORT_DRIVER.py')
run=dict(schema='hepta.progress-tail-run-freeze.v1',inputs={n:ident(b) for n,b in sorted(source.items())},
    scientific_source_freeze=ident(frozen_raw),scientific_module='qualify_reduction',
    expected_records=51,positive_exact_comparisons=48,maximum_affinity_cpus=1,
    per_process_as_bytes=134217728,internal_seconds=15,external_tree_seconds=25,
    supervisor=ident(supervisor),transport_driver=ident(driver),public_entry_template=ident(template),
    public_result_paths=['QUALIFICATION.json','CASES.partial.jsonl','FAILED.json'],
    public_artifact_paths=['progress_tail_public_results.zip','bundle_receipt.json'],
    per_artifact_max_bytes=4194304,private_inputs=False,private_fixtures=False,
    scientific_launches=1,scientific_reexecution=False,model_calls=0,native_calls=0,training_updates=0,
    whole_tree_memory_enforcement='not claimed; per-process AS is explicit',
    resource_mutation_only_in_dedicated_os_driver=True,scientific_execution_at_freeze=False)
run_raw=encoded(run);put('RUN_FREEZE.json',run_raw);source['RUN_FREEZE.json']=run_raw
packet=dict(schema='hepta.progress-tail-public-transport.v1',scientific_freeze_sha256=FROZEN,
    run_freeze_identity=ident(run_raw),files=[dict(path=n,**ident(b),text=b.decode()) for n,b in sorted(source.items())])
packet_raw=encoded(packet);put('TRANSPORT_PACKET.json.zlib',zlib.compress(packet_raw,9))
entry=template.decode().replace('__PACKET_B64__',base64.b64encode(zlib.compress(packet_raw,9)).decode())
entry=entry.replace('__DRIVER_B64__',base64.b64encode(zlib.compress(driver,9)).decode())
entry=entry.replace('__PACKET_SHA256__',ident(packet_raw)['sha256']).replace('__DRIVER_SHA256__',ident(driver)['sha256'])
ast.parse(entry,filename='source.py');put('source.py',entry.encode());assert len(entry.encode())<=262144
patch=''.join(difflib.unified_diff(prior_entry.decode().splitlines(True),template.decode().splitlines(True),
    fromfile='executed_joint20/PUBLIC_ENTRY_TEMPLATE.py',tofile='PUBLIC_ENTRY_TEMPLATE.py'))
patch+=''.join(difflib.unified_diff(prior_driver.decode().splitlines(True),driver.decode().splitlines(True),
    fromfile='executed_joint20/TRANSPORT_DRIVER.py',tofile='TRANSPORT_DRIVER.py'))
put('TRANSPORT_DERIVATION.patch',patch.encode())
names=['BUILD_BUNDLE.py','TRANSPORT_DRIVER.py','PUBLIC_ENTRY_TEMPLATE.py','SUPERVISOR.py','RUN_FREEZE.json',
       'TRANSPORT_PACKET.json.zlib','source.py','TRANSPORT_DERIVATION.patch','TRANSPORT_PROTOCOL_ZH.md']
candidate=dict(schema='hepta.progress-tail-transport-candidate.v1',
    files={n:ident((HERE/n).read_bytes()) for n in names},scientific_source_freeze=ident(frozen_raw),
    scientific_source_count=8,scientific_source_bytes=46203,packet_input_count=len(source),
    packet_uncompressed=ident(packet_raw),prior_entry=ident(prior_entry),prior_driver=ident(prior_driver),
    ast_valid=True,candidate_model_native_imports=0,scientific_launches=0,provider_allocations=0,
    private_inputs=False,entry_changes_notebook_resources=False,supervisor_byte_exact=True)
result=put('CANDIDATE.json',encoded(candidate))
print(json.dumps(dict(candidate=result,source=ident(entry.encode()),run_freeze=ident(run_raw),packet_inputs=len(source))))
