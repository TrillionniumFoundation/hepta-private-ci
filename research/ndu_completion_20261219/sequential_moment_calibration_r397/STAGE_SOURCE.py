"""Stage fixed input bytes and a request; does not launch the qualification."""
import hashlib
import json
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent
DEST = Path('/home/agent/ndu-sequential-moments-282018-r397-v1')


def pin(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


expected = {
    'joint_moment_state.py': (11423, '1287a5be501790bb2409adc2c90a96637917ff242bdcc7b8eb0910a7c60141db'),
    'sequential_calibration.py': (11423, '89038b58ecab4a71f55d36971e253c6600d17e12c9d02a51aabc0540a4141736'),
    'qualify_sequential_calibration.py': (15255, '80ae5b875cb395657e2677122e31a0e68877ef9c8f3c4aa272adf2d90265dc5f'),
    'THEORY_ZH.md': (18120, '57b066bb05141705d23bf400a155fc456e5d2f7eedd44a9e6db23c78711ded6c'),
    'FIXED_QUALIFICATION_SPEC.md': (4686, '2d3bf2e585760a38e3817a91715b77708a2486e8fa68348170a534090bf0c668'),
    'RUN_OWNER.py': (13328, 'a38a9d6a235154da6a95bd319984d99dbeb1c917ebde5282e7b75e0158da4b6b'),
    'RUN_ONCE.py': (9148, '2ac12c51f5945517c0d90d2caee56679738daf588392df8e6362b22a4c123777')}
buffers = {}
for name, (size, digest) in expected.items():
    raw = (ROOT / name).read_bytes()
    assert pin(raw) == dict(bytes=size, sha256=digest)
    subdirectory = 'source/' if name in ('joint_moment_state.py', 'sequential_calibration.py',
                                        'qualify_sequential_calibration.py') else ''
    buffers[subdirectory + name] = raw
interpreter = Path(sys.executable).resolve()
interpreter_bytes = interpreter.read_bytes()
assert len(interpreter_bytes) <= 32 << 20
freeze = {'schema': 'hepta.sequential-calibration.local-freeze.v1',
          'operation_key': 'ndu-sequential-moments-282018-r397-local-v1',
          'execution_root': str(DEST),
          'interpreter': {'path': str(interpreter), 'pin': pin(interpreter_bytes)},
          'files': {name: pin(raw) for name, raw in buffers.items()},
          'candidate_entry_count': 154, 'normal_returns': 142, 'expected_refusals': 12,
          'cpu_soft_hard_seconds': [10, 15], 'address_space_bytes': 256 << 20,
          'child_alarm_seconds': 30, 'parent_wall_seconds': 45, 'cleanup_wait_seconds': 5,
          'result_cap_bytes': 2 << 20, 'cloud_tasks': 0, 'real_model_calls': 0}
freeze_raw = (json.dumps(freeze, sort_keys=True, separators=(',', ':')) + '\n').encode()
buffers['RUN_FREEZE.json'] = freeze_raw
DEST.mkdir(mode=0o700)
(DEST / 'source').mkdir(mode=0o700)
for name, raw in buffers.items():
    target = DEST / name
    with target.open('xb') as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    target.chmod(0o600)
    assert target.read_bytes() == raw
with (ROOT / 'RUN_FREEZE.json').open('xb') as stream:
    stream.write(freeze_raw)
request = {'cmd': ' '.join([str(interpreter), '-I', '-S', '-B',
                           str(DEST / 'RUN_ONCE.py'), pin(freeze_raw)['sha256']]),
           'workdir': str(DEST), 'yield_time_ms': 1000, 'max_output_tokens': 2000}
with (ROOT / 'LOCAL_REQUEST.json').open('x') as stream:
    json.dump(request, stream, sort_keys=True)
    stream.write('\n')
result = {'status': 'STAGED_NOT_EXECUTED', 'destination': str(DEST),
          'freeze': pin(freeze_raw), 'files': {name: pin(raw) for name, raw in buffers.items()},
          'request': request, 'candidate_imports': 0, 'candidate_calls': 0}
with (ROOT / 'STAGE_RESULT.json').open('x') as stream:
    json.dump(result, stream, sort_keys=True, indent=2)
    stream.write('\n')
print(json.dumps({'status': result['status'], 'destination': str(DEST), 'freeze': pin(freeze_raw)}))
