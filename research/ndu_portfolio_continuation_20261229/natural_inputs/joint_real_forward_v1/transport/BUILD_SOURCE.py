"""Prepare the frozen joint-real transport without importing scientific code."""
import ast
import base64
import hashlib
import json
from pathlib import Path
import zlib

ROOT = Path(__file__).resolve().parent
SCIENCE = Path('/tmp/ndu-ca8ebade3ce1-root/joint_real_candidate_v2')
DEST = 'research/ndu_portfolio_continuation_20261229/natural_inputs/joint_real_forward_v1'

def identity(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())

def save(name, value):
    raw = (json.dumps(value, indent=2, sort_keys=True, allow_nan=False)+'\n').encode()
    with (ROOT/name).open('xb') as stream:
        stream.write(raw)
    return raw

freeze = (SCIENCE/'SOURCE_FREEZE.json').read_bytes()
assert identity(freeze) == dict(bytes=8914, sha256='1e7ec96362c6f6866f25f913dfcf2b6e3fdee4a305d6495246a6d5be4b3d9215')
frozen = json.loads(freeze)
assert len(frozen['files']) == 37
raws = {}
for name, expected in frozen['files'].items():
    raw = (SCIENCE/'repo'/name).read_bytes()
    assert identity(raw) == expected
    raws[name] = raw
helper = (ROOT/'SUPERVISOR.py').read_bytes()
assert identity(helper) == dict(bytes=7348, sha256='ff8dcce924dcb68d73e586d6c1f66b09059407e494f6e37f8f8a95b8fb81d403')
driver = (ROOT/'TRANSPORT_DRIVER.py').read_bytes()
entry = (ROOT/'PUBLIC_ENTRY_TEMPLATE.py').read_bytes()
ast.parse(driver)
ast.parse(entry)
inputs = json.loads((ROOT/'OLD_INPUT_IDENTITIES.json').read_bytes())
assert len(inputs) == 10 and sum(v['identity']['bytes'] for v in inputs.values()) == 1553084
inputs['finite_moment_ndu_probe'] = dict(group='native', identity=dict(bytes=23645016,
    sha256='ca7ae31b490aa7e9cde54610768b0a061e97208f978778df01f3949c871e5321'))
public = ['QUALIFICATION.json', 'FAILED.json', 'uninterrupted/GRAPH.json',
    'private_state_fixtures/OWNER_REQUEST.json',
    'private_state_fixtures/CRASH_PROCESS_RECEIPT.json',
    'private_state_fixtures/RESUME_PROCESS_RECEIPT.json',
    'private_state_fixtures/crash.stdout.log', 'private_state_fixtures/crash.stderr.log',
    'private_state_fixtures/resume.stdout.log', 'private_state_fixtures/resume.stderr.log',
    'private_state_fixtures/crash_child/COMMITTED_EXIT.json',
    'private_state_fixtures/crash_child/FAILED.json',
    'private_state_fixtures/crash_child/GRAPH.json',
    'private_state_fixtures/resume_child/QUALIFICATION.json',
    'private_state_fixtures/resume_child/FAILED.json']
for parent in ('uninterrupted/native_plan/', 'private_state_fixtures/crash_child/native_plan/'):
    public += [parent+name for name in ('input.tsv','stdout.tsv','stderr.log','NATIVE_RECEIPT.json')]
sf = DEST+'/SOURCE_FREEZE_V2.json'
sup = DEST+'/transport/completion_control_supervisor_v1.py'
rp = DEST+'/transport/RUN_FREEZE_V2.json'
route_path = DEST+'/transport/ROUTING_COMPATIBILITY_V2.json'
route = dict(schema='hepta.joint-real-route-compatibility.v2',
    installed_profile='private-ml-cpu600-as16g-art96m-v1',
    installed_protocol='/home/qian-qi/.hepta-kaggle-adoption-releases/v23-readiness-diagnostics-29c21622-v2/colab_private_cpu600.py',
    installed_protocol_identity=dict(bytes=16064,sha256='1c300b275fdf0d75d5e25fb012caa829a3979dddd90ba6cee50cc8f4fc5f94c9'),
    original_evidence='continuation-20261229/execution/video_forward_provider_review_v1/PROFILE_COMPATIBILITY.json',
    original_evidence_identity=dict(bytes=1867,sha256='a17d2ab8deab93b3c01da9beea0cc1a1922406cacfbbbdcecb58a1e968b399a5'),
    installed_caps=dict(files=16,private_single_file_bytes=4194304,private_total_bytes=8388608,
        affinity_count=1,cgroup_enforced=False,aggregate_memory_or_CPU_quota_claimed=False),
    requested=dict(private_files=11,private_total_bytes=25198100,native_file_bytes=23645016,
        affinity_cpus=2,whole_tree_memory_max_bytes=2147483648,cpu_quota_percent=200),
    installed_colab_profile_compatible=False,
    reasons=['native single-file and total-input caps','two-CPU profile not matched',
        'no enforced whole-tree memory cap'],
    admission_rejection_claimed=False,known_readiness_observation='cancelled with exit -15; no result',
    kaggle_matching_profile_proven=False,route='authorized isolated ROG cgroup',
    provider_limits_modified=False,scientific_source_or_native_binary_modified=False)
route_raw = save('ROUTING_COMPATIBILITY_V2.json',route)
run = dict(schema='hepta.joint-real-run-freeze.v2', execution_requires_root_transport_review=True,
    source_freeze=dict(path=sf, **identity(freeze)), private_inputs=inputs,
    old_input_manifest_sha256='b6d2861c39b179be92944c1842d0c64b5b23891ef7f0e81fa43b5845c487b998',
    core_manifest_sha256='ad8326ff7b619cf8f88c74af55aeb94c1708746701b416ce4b3b1b09e0fc4f41',
    supervisor=dict(path=sup, **identity(helper)), transport_driver=identity(driver),
    public_entry_template=identity(entry), public_result_paths=public,
    scientific_limits=dict(affinity_cpus=2, torch_threads=2, interop_threads=1,
        per_process_as_bytes=2147483648, whole_scientific_tree_seconds=240,
        internal_full_seconds=180, internal_child_seconds=90),
    required_external_cgroup_memory_max_bytes=2147483648, required_external_cpu_quota_percent=200,
    routing_compatibility=dict(path=route_path,**identity(route_raw)),
    science_launch_limit=1, scientific_execution_at_freeze=False, training_updates=0,
    native_execution_expectation=dict(uninterrupted=1, crash=1, fresh_resume=0),
    resource_limits_set_only_in_dedicated_os_driver=True)
run_raw = save('RUN_FREEZE_V2.json', run)
raws[sf] = freeze
raws[sup] = helper
raws[rp] = run_raw
raws[route_path] = route_raw
assert len(raws) == 41
packet = dict(schema='hepta.joint-real-transport-packet.v2',
    scientific_directory=DEST, source_freeze_path=sf, source_freeze_identity=identity(freeze),
    supervisor_path=sup, run_freeze_path=rp, run_freeze_identity=identity(run_raw),
    private_inputs=inputs, public_result_paths=public,
    sources={name:dict(identity=identity(raw),compressed_b85=base64.b85encode(zlib.compress(raw,9)).decode())
        for name,raw in sorted(raws.items())})
packet_raw = save('PACKET_V2.json',packet)
assert len(packet_raw) < 1048576
source = entry.decode().replace('__PACKET_B64__',base64.b64encode(zlib.compress(packet_raw,9)).decode())
source = source.replace('__DRIVER_B64__',base64.b64encode(zlib.compress(driver,9)).decode())
source = source.replace('__PACKET_SHA256__',identity(packet_raw)['sha256'])
source = source.replace('__DRIVER_SHA256__',identity(driver)['sha256'])
ast.parse(source)
source_raw = source.encode()
with (ROOT/'source.py').open('xb') as stream:
    stream.write(source_raw)
prefix='/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust'
stage=prefix+'/continuation-20261229'
remote=stage+'/execution/joint_real_forward_transport_v2'
actual=stage+'/execution/joint_real_forward_actual_rog_v2'
config=dict(schema='hepta.joint-real-rog-command.v2',
    executable='/home/qian-qi/ndu-hcsn-graph-env-282018-r330-v1/.venv/bin/python',
    args=['-B',remote+'/source.py'],cwd=actual,
    env=dict(HEPTA_PRIVATE_INPUT_ROOT=prefix+'/private-inputs/joint-real-flat-20261229-v2',
        PYTHONDONTWRITEBYTECODE='1',OMP_NUM_THREADS='2',MKL_NUM_THREADS='2',OPENBLAS_NUM_THREADS='1'),
    cpu_quota_percent=200,memory_max_bytes=2147483648,timeout_seconds=600,nice=10,
    scientific_tree_seconds=240,source=identity(source_raw),run_freeze=identity(run_raw),
    routing_compatibility=identity(route_raw),private_inputs=inputs,
    scientific_execution_at_freeze=False,execution_requires_root_final_review=True)
config_raw=save('ROG_INVOCATION_V2.json',config)
transport=dict(schema='hepta.joint-real-transport-freeze.v2',
    scientific_source_count=37,scientific_source_bytes=244557,transport_source_count=len(raws),
    source_freeze=identity(freeze),inputs={name:record['identity'] for name,record in inputs.items()},
    packet=identity(packet_raw),files={name:identity((ROOT/name).read_bytes()) for name in
        ['TRANSPORT_DRIVER.py','PUBLIC_ENTRY_TEMPLATE.py','SUPERVISOR.py','RUN_FREEZE_V2.json',
         'ROUTING_COMPATIBILITY_V2.json','ROG_INVOCATION_V2.json','source.py','BUILD_SOURCE.py']},
    imported_scientific_modules=False,model_calls=0,native_calls=0,
    original_V1_candidate_retained=True,private_bytes_embedded_in_source=False,
    runtime_environment_read_only=True)
f=save('TRANSPORT_FREEZE_V2.json',transport)
print(json.dumps(dict(source=identity(source_raw),packet=identity(packet_raw),
    run_freeze=identity(run_raw),transport_freeze=identity(f),config=identity(config_raw),
    driver=identity(driver),scientific_source_count=37,transport_source_count=41,
    private_input_count=len(inputs),private_input_bytes=sum(v['identity']['bytes'] for v in inputs.values()),
    science_started=False)))
