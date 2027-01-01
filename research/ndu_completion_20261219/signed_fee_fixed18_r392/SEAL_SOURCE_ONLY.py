"""Freeze source and finite execution contract; never import the qualification."""
from pathlib import Path
import ast
import base64
import gzip
import hashlib
import io
import json
import tarfile

ROOT = Path(__file__).parent
REPO_PREFIX = 'research/ndu_completion_20261219/signed_fee_fixed18_r392/'


def pin(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def save(name, raw):
    with (ROOT/name).open('xb') as handle:
        handle.write(raw)


def encoded(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':'))+'\n').encode()


peer_raw = (ROOT/'PEER_REVIEW_PACKET.original.json').read_bytes()
assert pin(peer_raw) == dict(bytes=86913,sha256='2473cb2990a9f7500d8a4c7bf818ae68e4a68a3ac653e90e34fab85ff533b52b')
peer = {}
for row in json.loads(peer_raw)['files']:
    raw = row['text'].encode()
    assert pin(raw) == {k:row[k] for k in ('bytes','sha256')}
    peer[row['name']] = raw
assert len(peer) == 8
for name, counterpart in [('variance_history_types.py','dependencies/variance_history_types.py'),
        ('signed_fee_transport.py','reviewed/signed_fee_transport.py'),
        ('qualify_signed_fees.py','reviewed/qualify_signed_fees_v2.py')]:
    assert (ROOT/'source'/name).read_bytes() == peer[counterpart]
save('INDEPENDENT_MATH_REVIEW_ZH.md',peer['review/INDEPENDENT_STATIC_REVIEW_ZH.md'])
required = ['RUN_OWNER.py','RUN_ONCE.py','FIXED18_SPEC.md',
    'source/variance_history_types.py','source/signed_fee_transport.py','source/qualify_signed_fees.py']
files = {name:pin((ROOT/name).read_bytes()) for name in required}
for name in required:
    if name.endswith('.py'):
        ast.parse((ROOT/name).read_bytes(),filename=name)
interpreter = '/opt/codex/runtimes/codex-primary-runtime/dependencies/python/bin/python3.12'
interpreter_pin = dict(bytes=13363368,sha256='ffa91f4fb142089dcfe1b2b874ce8641ef1a6f55c2505b8a81ca687ed7b8e796')
assert pin(Path(interpreter).read_bytes()) == interpreter_pin
freeze = dict(schema='hepta.signed-fees.fixed18.run-freeze.v1',status='SOURCE_ONLY_NOT_DISPATCHED',
    operation_key='ndu-signed-fees-fixed18-282018-r392-local-v1',
    execution_root='/tmp/ndu-signed-fees-fixed18-282018-r392-v1',
    interpreter=dict(path=interpreter,pin=interpreter_pin,expected_version='3.12.16'),
    argv_flags=['-I','-S','-B'],files=files,source_modules=3,
    entry='qualify_signed_fees.qualify(fresh_caller_journal)',entry_calls_allowed=1,
    expected_counts=dict(cases=18,candidate_entered=20,candidate_returned=12,
        expected_refusals=8,CONTINUE_returned=9,DIRECT_STOP_returned=3,
        independent_vertex_entered=9,independent_vertex_returned=9,
        vertex_attempts=30,feasible_vertices=15,candidate_LP_rows=18,
        independent_risk_entered=8,independent_risk_returned=8,
        model_provider_HIA_Hservice_old_qualification=0),
    limits=dict(CPU_soft=10,CPU_hard=15,AS=256<<20,NOFILE=64,CORE=0,FSIZE=64<<20,
        alarm=30,parent_wait=45,cleanup_wait=5,free_disk_floor=256<<20,
        nice_minimum=15,one_eligible_CPU=True,complete_RESULT_cap=2<<20),
    supervision_scope='RESULT has a 2 MiB logical cap; OS per-file/stream limit is 64 MiB. 45+5 seconds are supervision boundaries, not hard realtime promises. SIGKILL or an externally killed parent cannot guarantee Python finally recovery.',
    external_preconditions='Same actual conditional laws and common complete payoff/root domains; true local advantages; actual budget and fee units remain external.',
    mathematical_peer_packet=pin(peer_raw),
    physical_owner_review='Root complete helper/diff review and independent peer complete owner/launcher/before/diff review accepted; formal peer packet follows separately.',
    actual_execution_performed=False,standard_library_closure_pinned=False)
freeze_raw = encoded(freeze)
save('RUN_FREEZE.json',freeze_raw)
request = dict(argv=[interpreter,'-I','-S','-B',freeze['execution_root']+'/RUN_ONCE.py',pin(freeze_raw)['sha256']],
    cwd=freeze['execution_root'],operation_key=freeze['operation_key'],
    source_only=True,launch_attempted=False,root_dispatch_required=True)
save('LOCAL_REQUEST.json',encoded(request))
names = sorted(str(p.relative_to(ROOT)) for p in ROOT.rglob('*') if p.is_file())
members = []
for name in names:
    raw = (ROOT/name).read_bytes()
    members.append(dict(name=name,text=raw.decode(),**pin(raw)))
packet = encoded(dict(schema='hepta.signed-fees.fixed18.complete-source.v1',
    status='SOURCE_ONLY_UNRUN',candidate_calls=0,module_imports=0,H_calls=0,files=members))
save('COMPLETE_SOURCE_PACKET.json',packet)
archive_members = {row['name']:row['text'].encode() for row in members}
archive_members['COMPLETE_SOURCE_PACKET.json'] = packet
tar_buffer = io.BytesIO()
with tarfile.open(fileobj=tar_buffer,mode='w') as archive:
    for name,raw in sorted(archive_members.items()):
        info=tarfile.TarInfo(name);info.size=len(raw);info.mode=0o600;info.mtime=0
        archive.addfile(info,io.BytesIO(raw))
compressed = gzip.compress(tar_buffer.getvalue(),mtime=0)
save('NDU_Signed_Recursive_Fee_Fixed18_Source_R392.private.tar.gz',compressed)
wrapper = encoded(dict(original_pin=pin(packet),encoding='gzip+base64',
    base64=base64.b64encode(gzip.compress(packet,mtime=0)).decode()))
groups = [
    ('signed_fee_fixed18_dependencies',['source/variance_history_types.py','source/signed_fee_transport.py']),
    ('signed_fee_fixed18_qualification',['source/qualify_signed_fees.py','FIXED18_SPEC.md','INDEPENDENT_MATH_REVIEW_ZH.md']),
    ('signed_fee_fixed18_owner',['RUN_OWNER.py','RUN_FREEZE.json','LOCAL_REQUEST.json']),
    ('signed_fee_fixed18_source_evidence',['RUN_ONCE.py','SEAL_SOURCE_ONLY.py','COMPLETE_SOURCE_PACKET.gzip.base64.json'])]
for label,names in groups:
    rows=[]
    for name in names:
        raw=wrapper if name=='COMPLETE_SOURCE_PACKET.gzip.base64.json' else (ROOT/name).read_bytes()
        rows.append(dict(path=REPO_PREFIX+name,text=raw.decode(),
            git_blob=hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()))
    lines=sum(r['text'].count('\n') for r in rows)
    assert lines<500
    plan=dict(label=label,parent='SET_CURRENT_HEAD',message='research: '+label.replace('_',' '),files=rows)
    plan_raw=encoded(plan);save(label+'.PLAN.json',plan_raw)
    print(json.dumps(dict(label=label,lines=lines,plan_characters=len(plan_raw.decode()))))
print(json.dumps(dict(status='SOURCE_FROZEN_UNRUN',freeze=pin(freeze_raw),packet=pin(packet),
    archive=pin(compressed),members=len(members),module_imports=0,qualification_calls=0)))

