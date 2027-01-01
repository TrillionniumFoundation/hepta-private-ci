"""Stage one frozen grid experiment; this script does not import the candidate."""
import hashlib
import json
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent
DEST = Path('/home/agent/ndu-grid-confidence-282018-r398-v1')
MODULES = ('joint_moment_state.py', 'grid_confidence.py', 'qualify_grid_confidence.py')


def pin(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


lock_bytes = (ROOT / 'SOURCE_INPUTS.json').read_bytes()
assert len(sys.argv) == 2 and pin(lock_bytes)['sha256'] == sys.argv[1]
expected = json.loads(lock_bytes)
assert set(expected) == set(MODULES) | {
    'THEORY_ZH.md', 'FIXED_QUALIFICATION_SPEC.md', 'RUN_OWNER.py',
    'RUN_ONCE.py', 'R397_RESULT.original.json'}
buffers = {}
for name, identity in expected.items():
    raw = (ROOT / name).read_bytes()
    assert pin(raw) == identity
    prefix = 'source/' if name in MODULES else ('reference/' if name == 'R397_RESULT.original.json' else '')
    buffers[prefix + name] = raw
interpreter = Path(sys.executable).resolve()
interpreter_bytes = interpreter.read_bytes()
assert pin(interpreter_bytes) == dict(bytes=13363368, sha256='ffa91f4fb142089dcfe1b2b874ce8641ef1a6f55c2505b8a81ca687ed7b8e796')
freeze = dict(schema='hepta.grid-confidence.local-freeze.v1',
    operation_key='ndu-grid-confidence-282018-r398-local-v1', execution_root=str(DEST),
    interpreter=dict(path=str(interpreter), pin=pin(interpreter_bytes)),
    files={name: pin(raw) for name, raw in buffers.items()},
    candidate_entry_count=149, normal_returns=137, expected_refusals=12,
    nested_grid_rechecks=4, cpu_soft_hard_seconds=[10, 15], address_space_bytes=256 << 20,
    child_alarm_seconds=30, parent_wall_seconds=45, cleanup_wait_seconds=5,
    result_cap_bytes=8 << 20, cloud_tasks=0, real_model_calls=0,
    old_candidate_replays=0, source_input_lock=pin(lock_bytes))
freeze_raw = (json.dumps(freeze, sort_keys=True, separators=(',', ':')) + '\n').encode()
buffers['RUN_FREEZE.json'] = freeze_raw
DEST.mkdir(mode=0o700)
for name in ('source', 'reference'):
    (DEST / name).mkdir(mode=0o700)
for name, raw in buffers.items():
    target = DEST / name
    with target.open('xb') as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    target.chmod(0o600)
    assert target.read_bytes() == raw
for directory in (DEST / 'source', DEST / 'reference', DEST, DEST.parent):
    fd = os.open(directory, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)
with (ROOT / 'RUN_FREEZE.json').open('xb') as stream:
    stream.write(freeze_raw)
request = dict(cmd=' '.join((str(interpreter), '-I', '-S', '-B',
               str(DEST / 'RUN_ONCE.py'), pin(freeze_raw)['sha256'])),
               workdir=str(DEST), yield_time_ms=1000, max_output_tokens=2000)
with (ROOT / 'LOCAL_REQUEST.json').open('x') as stream:
    json.dump(request, stream, sort_keys=True)
    stream.write('\n')
result = dict(status='STAGED_NOT_EXECUTED', destination=str(DEST), freeze=pin(freeze_raw),
              files={name: pin(raw) for name, raw in buffers.items()}, request=request,
              source_input_lock=pin(lock_bytes), candidate_imports=0, candidate_calls=0)
with (ROOT / 'STAGE_RESULT.json').open('x') as stream:
    json.dump(result, stream, sort_keys=True, indent=2)
    stream.write('\n')
print(json.dumps(dict(status=result['status'], destination=str(DEST), freeze=pin(freeze_raw))))
