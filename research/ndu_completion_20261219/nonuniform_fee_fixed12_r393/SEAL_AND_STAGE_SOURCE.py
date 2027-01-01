"""Freeze reviewed fixed12 source and stage once, without importing its modules."""
import ast
import base64
import gzip
import hashlib
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent
WORK = ROOT.parent
TARGET = Path('/home/agent/ndu-nonuniform-fees-fixed12-282018-r393-v1')
PREFIX = 'research/ndu_completion_20261219/nonuniform_fee_fixed12_r393/'


def pin(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def encoded(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':')) + '\n').encode()


def save(path, raw):
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        remaining = memoryview(raw)
        while remaining:
            count = os.write(fd, remaining)
            assert 0 < count <= len(remaining)
            remaining = remaining[count:]
        os.fsync(fd)
    finally:
        os.close(fd)
    assert path.read_bytes() == raw


peer_raw = (WORK / 'r394_recovery/nonuniform_peer/COMPLETE.exact.json').read_bytes()
assert pin(peer_raw) == dict(bytes=106917, sha256='f45e5083f2b0d1f30b8cf1fd216bea8ba7a46e949a700df9c690ae5a3b1eb8a8')
peer = {m['filename']: m for m in json.loads(peer_raw)['files']}
names = ['RUN_OWNER.py', 'RUN_ONCE.py', 'FIXED12_SPEC.md', 'source/variance_history_types.py', 'source/signed_fee_transport.py', 'source/qualify_nonuniform_fees12.py']
buffers = {name: (ROOT / name).read_bytes() for name in names}
for name, raw in buffers.items():
    record = peer['reviewed/' + name]
    assert raw.decode() == record['content'] and pin(raw) == {k: record[k] for k in ('bytes', 'sha256')}
    if name.endswith('.py'):
        ast.parse(raw, filename=name)
interpreter = Path('/opt/codex/runtimes/codex-primary-runtime/dependencies/python/bin/python3.12')
assert str(interpreter.resolve()) == str(interpreter)
interpreter_pin = pin(interpreter.read_bytes())
assert interpreter_pin == dict(bytes=13363368, sha256='ffa91f4fb142089dcfe1b2b874ce8641ef1a6f55c2505b8a81ca687ed7b8e796')
freeze = dict(schema='hepta.nonuniform-fees.fixed12.run-freeze.v1', status='SOURCE_ONLY_NOT_DISPATCHED', operation_key='ndu-nonuniform-fees-fixed12-282018-r393-local-v1', execution_root=str(TARGET), interpreter=dict(path=str(interpreter), pin=interpreter_pin, expected_version='3.12.16'), argv_flags=['-I', '-S', '-B'], files={n: pin(b) for n, b in buffers.items()}, source_modules=3, entry='qualify_nonuniform_fees12.qualify(fresh_caller_journal)', entry_calls_allowed=1, expected_counts=dict(cases=12, candidate_entered=12, candidate_returned=12, expected_refusals=0, independent_vertex_entered=12, independent_vertex_returned=12, vertex_attempts=220, feasible_vertices=55, candidate_LP_rows=24, independent_risk_entered=24, independent_risk_returned=24, model_provider_HIA_Hservice_old_qualification=0), limits=dict(CPU_soft=10, CPU_hard=15, AS=256<<20, NOFILE=64, CORE=0, FSIZE=64<<20, alarm=30, parent_wait=45, cleanup_wait=5, free_disk_floor=256<<20, nice_minimum=15, one_eligible_CPU=True, complete_RESULT_cap=2<<20), mathematical_and_owner_peer_packet=pin(peer_raw), actual_execution_performed=False, standard_library_closure_pinned=False, scope='Fixed12 nonuniform fees and three/four-event conditional finite mathematics; no model, provider, HIA, previous numerical qualification or UNKNOWN cloud retry.', supervision_scope='RESULT logical cap 2MiB; OS per-file/stream cap 64MiB; finite 45+5 parent supervision, no hard realtime or parent SIGKILL recovery claim.')
freeze_raw = encoded(freeze)
assert not TARGET.exists() and not TARGET.is_symlink()
fs = os.statvfs(TARGET.parent)
free = fs.f_bavail * fs.f_frsize
assert free >= 256 << 20
save(ROOT / 'RUN_FREEZE.json', freeze_raw)
request = dict(argv=[str(interpreter), '-I', '-S', '-B', str(TARGET / 'RUN_ONCE.py'), pin(freeze_raw)['sha256']], cwd=str(TARGET), operation_key=freeze['operation_key'], launch_attempted=False, candidate_calls=0, root_dispatch_required=True)
save(ROOT / 'LOCAL_REQUEST.json', encoded(request))
os.mkdir(TARGET, 0o700)
os.mkdir(TARGET / 'source', 0o700)
for name, raw in buffers.items():
    save(TARGET / name, raw)
save(TARGET / 'RUN_FREEZE.json', freeze_raw)
for directory in (TARGET / 'source', TARGET, TARGET.parent):
    fd = os.open(directory, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)
stage = dict(status='SOURCE_FROZEN_STAGED_NOT_DISPATCHED', source=str(ROOT), execution_root=str(TARGET), operation_key=freeze['operation_key'], freeze=pin(freeze_raw), source_files=freeze['files'], free_before_bytes=free, device=TARGET.stat().st_dev, physical_root_new=True, restored_from_peer_blob='7b7c4e127dd4e4cbd9cd43ca888e96b166df281c', restored_sources_identical=True, candidate_calls=0, reference_calls=0, owner_calls=0, launcher_calls=0)
save(ROOT / 'STAGE_RESULT.json', encoded(stage))
save(ROOT / 'INDEPENDENT_MATH_OWNER_REVIEW_ZH.md', peer['PEER_REVIEW_ZH.md']['content'].encode())
wrapper = encoded(dict(blob='7b7c4e127dd4e4cbd9cd43ca888e96b166df281c', original_pin=pin(peer_raw), encoding='gzip+base64', base64=base64.b64encode(gzip.compress(peer_raw, mtime=0)).decode()))
save(ROOT / 'COMPLETE_PEER.gzip.base64.json', wrapper)
groups = [('nonuniform_fixed12_owner', ['RUN_OWNER.py', 'RUN_FREEZE.json', 'LOCAL_REQUEST.json', 'STAGE_RESULT.json']), ('nonuniform_fixed12_launcher_peer', ['RUN_ONCE.py', 'SEAL_AND_STAGE_SOURCE.py', 'INDEPENDENT_MATH_OWNER_REVIEW_ZH.md', 'COMPLETE_PEER.gzip.base64.json'])]
for label, files in groups:
    rows = []
    for name in files:
        raw = (ROOT / name).read_bytes()
        rows.append(dict(path=PREFIX + name, text=raw.decode(), git_blob=hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest()))
    lines = sum(r['text'].count('\n') for r in rows)
    assert lines < 500
    save(ROOT / (label + '.PLAN.json'), encoded(dict(label=label, parent='SET_CURRENT_HEAD', message='research: ' + label.replace('_', ' '), files=rows)))
    print(json.dumps(dict(label=label, changed_lines=lines)))
print(json.dumps(stage, sort_keys=True))
