"""Create-only normal transport requests. No remote call or science import."""
from pathlib import Path
import ast
import base64
import hashlib
import json
import os

ROOT = Path(__file__).resolve().parent
KEY = 'wsp601614-q147-retained-joint-20261220-v98-a'
REMOTE = '/home/qian-qi/.local/hepta-research-wsp601614-reduced-joint-v98'
OLD = ROOT.parent / 'neuron_fkeep_v85_recovery_v89/joint_q8_candidate_v94'


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def encode(value):
    return (json.dumps(value, sort_keys=True, indent=2) + '\n').encode()


def write(name, raw):
    path = ROOT / name
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with path.open('xb') as f:
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())
    return pin(raw)


def main():
    manifest_raw = (ROOT / 'PRIVATE_INPUT_MANIFEST_A.json').read_bytes()
    manifest = json.loads(manifest_raw)
    assert manifest['owning_task'] == KEY and manifest['total_bytes'] == 7109135
    cloud = (ROOT / 'CLOUD_A_REDUCED_FROZEN.py').read_bytes()
    closure = json.loads((ROOT / 'SOURCE_CLOSURE_FROZEN.json').read_bytes())
    assert pin(cloud) == closure['cloud'] and pin(manifest_raw) == closure['private_input_manifest']
    stage = '''"""Only create one owned source directory, input subdirectory and manifest."""
import resource,signal
resource.setrlimit(resource.RLIMIT_CPU,(3,4))
resource.setrlimit(resource.RLIMIT_AS,(134217728,134217728))
resource.setrlimit(resource.RLIMIT_FSIZE,(65536,65536))
resource.setrlimit(resource.RLIMIT_CORE,(0,0))
signal.alarm(12)
from pathlib import Path
import base64,hashlib,json,os,stat
ROOT=Path(@@ROOT@@)
RAW=base64.b64decode(@@RAW@@,validate=True)
EXPECTED=@@EXPECTED@@
assert ROOT.parent.resolve(strict=True)==ROOT.parent
p=ROOT.parent.stat()
assert stat.S_ISDIR(p.st_mode) and p.st_uid==os.geteuid() and not p.st_mode&0o022
assert {'bytes':len(RAW),'sha256':hashlib.sha256(RAW).hexdigest()}==EXPECTED
ROOT.mkdir(mode=0o700,exist_ok=False)
(ROOT/'inputs').mkdir(mode=0o700,exist_ok=False)
path=ROOT/'PRIVATE_INPUT_MANIFEST_A.json'
fd=os.open(str(path),os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
with os.fdopen(fd,'wb') as f:f.write(RAW);f.flush();os.fsync(f.fileno())
fd=os.open(str(path),os.O_RDONLY|os.O_NOFOLLOW)
try:
 st=os.fstat(fd);got=os.read(fd,65537)
 assert stat.S_ISREG(st.st_mode) and st.st_nlink==1 and st.st_size==len(RAW) and got==RAW
finally:os.close(fd)
for directory in (ROOT/'inputs',ROOT):
 fd=os.open(str(directory),os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
 try:os.fsync(fd)
 finally:os.close(fd)
print(json.dumps({'schema':'reduced-joint-source-stage-v98','root':str(ROOT),'manifest':EXPECTED,'science_calls':0},sort_keys=True))
'''.replace('@@ROOT@@', repr(REMOTE)).replace('@@RAW@@', repr(base64.b64encode(manifest_raw).decode())).replace('@@EXPECTED@@', repr(pin(manifest_raw)))
    ast.parse(stage)
    stage_pin = write('STAGE_SOURCE_FROZEN.py', stage.encode())
    control = {'host': 'rog', 'cwd': '/home/qian-qi', 'cpu_quota_percent': 100,
               'memory_max_bytes': 805306368, 'nice': 15,
               'executable': '/home/qian-qi/.local/bin/hepta-compute'}
    stage_request = dict(control, executable='/usr/bin/python3.14',
        args=['-I', '-S', '-B', '-'], stdin=stage, memory_max_bytes=268435456,
        timeout_seconds=30, idempotency_key=KEY+'-source-stage-once')
    stage_request_pin = write('STAGE_REQUEST_FROZEN.json', encode(stage_request))
    targets = [('source', ROOT/'CLOUD_A_REDUCED_FROZEN.py', REMOTE+'/CLOUD_A_REDUCED_FROZEN.py'),
               ('reduced_input', ROOT/'prepared_inputs/RETAINED_ORIGINAL_WORDS_DELTA.private.zip',
                REMOTE+'/inputs/RETAINED_ORIGINAL_WORDS_DELTA.private.zip')]
    uploads = []
    for label, local, target in targets:
        raw = local.read_bytes()
        upload = KEY+'-'+label+'-upload-v1'
        for ordinal, offset in enumerate(range(0, len(raw), 262144)):
            chunk = raw[offset:offset+262144]
            request = {'action': 'chunk', 'host': 'rog', 'path': target,
                'expected_version': 'absent', 'upload_id': upload, 'offset': offset,
                'data_base64': base64.b64encode(chunk).decode()}
            name = 'upload_requests/%s_CHUNK_%02d.json' % (label, ordinal)
            request_pin = write(name, encode(request))
            uploads.append({'request': name, 'request_pin': request_pin, 'action': 'chunk',
                'upload_id': upload, 'path': target, 'offset': offset,
                'chunk': pin(chunk), 'expected_next_offset': offset+len(chunk)})
        request = {'action': 'commit', 'host': 'rog', 'path': target,
            'expected_version': 'absent', 'upload_id': upload,
            'size': len(raw), 'sha256': pin(raw)['sha256']}
        name = 'upload_requests/%s_COMMIT.json' % label
        request_pin = write(name, encode(request))
        uploads.append({'request': name, 'request_pin': request_pin, 'action': 'commit',
            'upload_id': upload, 'path': target, 'whole_file': pin(raw)})
    assert len(uploads) == 9 and sum(x['action'] == 'chunk' for x in uploads) == 7
    write('UPLOAD_REQUEST_INDEX.json', encode(uploads))
    file_infos = [{'request': {'host': 'rog', 'path': str(target)},
                   'expected': pin(local.read_bytes())} for _, local, target in targets]
    file_infos.append({'request': {'host': 'rog', 'path': REMOTE+'/PRIVATE_INPUT_MANIFEST_A.json'},
                       'expected': pin(manifest_raw)})
    for item in manifest['files'][:2]:
        file_infos.append({'request': {'host': 'rog', 'path': item['path']},
                           'expected': {k: item[k] for k in ('bytes', 'sha256')}})
    write('FULL_SHA_ACCEPTANCE_REQUESTS.json', encode(file_infos))
    evaluation = {}
    for provider in ('colab', 'kaggle'):
        args = ['evaluate', '--provider', provider]
        if provider == 'colab':
            args += ['--account', 'sunfo']
        args += ['--accelerator', 'cpu', '--timeout', '60']
        evaluation[provider] = dict(control, args=args, timeout_seconds=300,
            idempotency_key=KEY+'-evaluate-'+provider)
    write('RESOURCE_EVALUATION_REQUESTS_FROZEN.json', encode(evaluation))
    args = ['plan', '--request-id', KEY, '--source', REMOTE+'/CLOUD_A_REDUCED_FROZEN.py',
        '--provider', 'colab', '--account', 'sunfo', '--accelerator', 'cpu', '--timeout', '60',
        '--private-input-manifest', REMOTE+'/PRIVATE_INPUT_MANIFEST_A.json', '--colab-private-inputs-v1']
    artifacts = ['EVIDENCE_PART_%02d.bin' % i for i in range(28)] + ['EVIDENCE_INDEX.json', 'RESULT.json']
    for name in artifacts:
        args += ['--artifact', KEY+'/'+name]
    write('PLAN_REQUEST_FROZEN.json', encode(dict(control, args=args, timeout_seconds=300,
        idempotency_key=KEY+'-plan-once')))
    write('EXECUTE_REQUEST_AWAIT_ACTUAL_PLAN_REVIEW.json', encode(dict(control,
        args=['execute', '--request-id', KEY], timeout_seconds=1500,
        idempotency_key=KEY+'-execute-once')))
    write('COLLECT_AFTER_TERMINAL_REQUEST_FROZEN.json', encode(dict(control,
        args=['collect', '--request-id', KEY, '--max-bytes', '67108864'], timeout_seconds=1500,
        idempotency_key=KEY+'-collect-once')))
    original = json.loads((OLD/'PLAN_REQUEST_FROZEN.json').read_bytes())
    assert original['executable'] == control['executable']
    write('CONTROL_REQUEST_BINDING.json', encode({
        'schema': 'v98-normal-control-source-only', 'scientific_key': KEY,
        'cloud': pin(cloud), 'private_manifest': pin(manifest_raw),
        'stage_source': stage_pin, 'stage_request': stage_request_pin,
        'upload_chunks': 7, 'upload_commits': 2, 'chunk_max': 262144,
        'full_SHA_file_info_targets': 5, 'private_input_total_bytes': 7109135,
        'old_two_input_files_not_uploaded': True,
        'new_input_file_bytes': 1361330, 'new_source_file_bytes': len(cloud),
        'resource_preference': ['colab', 'kaggle', 'separately_reviewed_configured_host'],
        'private_contract_requires_normal_official_support': True,
        'Kaggle_ready_is_not_private_profile_admission': True,
        'discovery_does_not_allocate': True,
        'actual_plan_review_required_before_single_execute': True,
        'no_configured_host_execution_request_in_this_package': True,
        'all_unknown_mutations_keep_original_identity': True,
        'new_private_release_binding_must_be_observed_not_invented': True,
        'no_remote_tool_called_by_builder': True, 'new_solver_model_calls': 0}))
    print(json.dumps({'completed': True, 'chunks': 7, 'commits': 2,
        'file_info_targets': 5, 'cloud': pin(cloud), 'private_input_total': 7109135,
        'remote_or_scientific_calls': 0}, sort_keys=True))


if __name__ == '__main__':
    main()
