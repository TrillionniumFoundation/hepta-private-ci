from pathlib import Path
import base64, difflib, gzip, hashlib, json

ROOT=Path('/workspace/scratch/282018167c22')
P=ROOT/'ndu_r386_realtime_receive_buffer_fix_v1'
OUT=ROOT/'r390_audit_acceptance'
PREFIX='research/ndu_completion_20261219/realtime_receive_buffer_r390/'
def pin(raw):
    return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())
def oid(raw):
    return hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()
raw=(P/'REALTIME_BUFFER_FIX.packet.json').read_bytes()
assert pin(raw)==dict(bytes=2129631,sha256='99c457334930e3c247146148d50ae00b7a68f8b232b9ebbee5d64d65d66bc9e3')
assert oid(raw)=='a251c21de666bf62636515024b80be160645423f'
members={}
for row in json.loads(raw)['files']:
    name,data=row['filename'],row['content'].encode()
    assert name not in members and not Path(name).is_absolute() and '..' not in Path(name).parts
    assert pin(data)==dict(bytes=row['bytes'],sha256=row['sha256']) and (P/name).read_bytes()==data
    members[name]=data
assert len(members)==40
ids=json.loads(members['SOURCE_IDENTITIES.json'])
parent=json.loads((OUT/'REALTIME_PARENT_FILES.original.json').read_text())
assert parent['parent']=='ac529509038f974c558436384f17e9c2ec80e237'
for item in ids['pins']:
    data=members[item['role']+'/'+item['path']]
    assert pin(data)==dict(bytes=item['bytes'],sha256=item['sha256']) and oid(data)==item['git_blob']
    if item['role']=='before':
        actual=parent['files'][item['path']]
        assert actual['content'].encode()==data and actual['sha']==item['git_blob']
files=[];changed=0
for row in ids['changes']:
    path=row['path'];after=members['after/'+path];before=members.get('before/'+path,b'')
    delta=list(difflib.unified_diff(before.decode().splitlines(True),after.decode().splitlines(True),n=3))
    additions=sum(x.startswith('+') and not x.startswith('+++') for x in delta)
    deletions=sum(x.startswith('-') and not x.startswith('---') for x in delta)
    assert (additions,deletions)==(row['additions'],row['deletions'])
    changed+=additions+deletions
    entry=dict(path=path,text=after.decode(),git_blob=oid(after),expected_status='modified' if before else 'added')
    if before:entry.update(before_text=before.decode(),before_blob=oid(before))
    files.append(entry)
assert changed==384 and len(files)==6
response='codex-rs/codex-api/src/endpoint/responses_websocket_buffer.rs'
old='pub(super) const MESSAGE_LIMIT: usize = 1600;\npub(super) const PAYLOAD_LIMIT: u32 = 64 * 1024 * 1024;\npub(super) const OVERFLOW: &str = "websocket receive buffer capacity exceeded";'
new='pub(super) use crate::endpoint::websocket_receive_limits::MESSAGE_LIMIT;\npub(super) use crate::endpoint::websocket_receive_limits::OVERFLOW;\npub(super) use crate::endpoint::websocket_receive_limits::PAYLOAD_LIMIT;'
assert members['before/'+response].decode().replace(old,new,1)==members['after/'+response].decode()
assert members['after/codex-rs/codex-api/src/endpoint/websocket_receive_limits.rs'].decode()==old+'\n'
report=dict(schema='ndu.realtime-buffer.root-source-admission.v1',status='SOURCE_REVIEW_PASS_RUST_UNRUN',
    applicable_parent=parent['parent'],original_patch_base='2fd2ced96fead51c789628a6adb7706126c5c817',
    packet=dict(**pin(raw),git_blob=oid(raw)),all_members_verified=40,
    exact_current_parent_files_verified=3,new_files=3,changed_lines=changed,
    full_patch_and_all_seven_new_fixture_sources_read=True,original_capacity_values_preserved=True,
    response_buffer_algorithm_unchanged=True,pending_message_limit=1600,pending_payload_limit_bytes=64<<20,
    separate_terminal_error_slots=1,cloneable_event_handles_preserved=True,normal_error_fifo_preserved=True,
    scope='Logical pending count and queued payload; not RSS, predecode memory or hard real-time delivery.',
    concurrency_limit='An already in-flight next_event may overlap terminal publication; no absolute ordering across all concurrent calls.',
    normal_gate='All TEST gates before FIX then FMT; no tests after FIX/FMT.',
    rust_tests_executed=0,rust_parser_or_compiler_runs=0,physical_incident_reproduction=False,canonical_audit_new_credit=0,
    library_file_id='libfile_fde3_f-fff2c695676c8191b341b442c4653e36_8da960a3c0b48191a74898256d846263')
record=(json.dumps(report,indent=2)+'\n').encode();(OUT/'REALTIME_FIX_ROOT_ADMISSION.json').write_bytes(record)
files.append(dict(path=PREFIX+'ROOT_SOURCE_ADMISSION.json',text=record.decode(),git_blob=oid(record)))
assert changed+record.count(b'\n')<500
plan=dict(label='realtime_receive_buffer_fix',mode='EXACT_REALTIME_BUFFER_PATCH',parent=parent['parent'],message='fix: bound realtime websocket receive queues and preserve owned terminal errors',files=files)
text=json.dumps(plan,ensure_ascii=False)+'\n';(OUT/'REALTIME_FIX.PUBLICATION_PLAN.json').write_text(text)
compressed=gzip.compress(raw,compresslevel=9,mtime=0);assert gzip.decompress(compressed)==raw
evidence=dict(schema='ndu.complete-gzip-source-packet.v1',original=dict(**pin(raw),git_blob=oid(raw)),compressed=pin(compressed),encoding='base64',content=base64.b64encode(compressed).decode())
er=(json.dumps(evidence,separators=(',',':'))+'\n').encode()
items=[('COMPLETE_SOURCE_PACKET.gzip.base64.json',er),('PREPARE_REALTIME_FIX.py',Path(__file__).read_bytes()),('SOURCE_CHAIN_AND_INVARIANTS.md',members['SOURCE_CHAIN_AND_INVARIANTS.md']),('NORMAL_GATE_PLAN.md',members['NORMAL_GATE_PLAN.md'])]
ef=[dict(path=PREFIX+n,text=d.decode(),git_blob=oid(d)) for n,d in items]
ep=dict(label='realtime_receive_complete_evidence',parent='SET_FROM_PRODUCTION_PUBLICATION',message='audit: retain the complete realtime buffer source and validation contract',files=ef)
et=json.dumps(ep,ensure_ascii=False)+'\n';(OUT/'REALTIME_EVIDENCE.PUBLICATION_PLAN.json').write_text(et)
print(json.dumps(dict(status='PASS_SOURCE_ONLY',production_chars=len(text),production_lines=changed+record.count(b'\n'),evidence_chars=len(et),evidence_lines=sum(f['text'].count('\n') for f in ef))))
