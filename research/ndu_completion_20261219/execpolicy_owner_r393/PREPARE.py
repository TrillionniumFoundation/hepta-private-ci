from pathlib import Path
import base64
import difflib
import gzip
import hashlib
import json

ROOT=Path('/workspace/scratch/282018167c22')
SOURCE=ROOT/'ndu_r386_execpolicy_cancel_fix_v1'
OUT=Path(__file__).parent
PREFIX='research/ndu_completion_20261219/execpolicy_owner_r393/'


def pin(raw):
    return len(raw),hashlib.sha256(raw).hexdigest(),hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()


raw=(SOURCE/'EXECPOLICY_CANCEL.packet.json').read_bytes()
assert pin(raw)==(1150462,'45b4be86988e742f25850f224decefba6b76d279c12e90ade7413fff7c90fa29',
                  '3e505f6576953afde34d59667d91b746ddfdd58f')
packet=json.loads(raw);assert packet['base_commit']=='ef53c581eb283faba7ee9b26fa64fd0caadc08be'
members={}
for f in packet['files']:
    name,b=f['filename'],f['content'].encode()
    assert name not in members and not Path(name).is_absolute() and '..' not in Path(name).parts
    assert pin(b)[:2]==(f['bytes'],f['sha256'])
    assert (SOURCE/name).read_bytes()==b
    members[name]=b
assert len(members)==36
before_path='codex-rs/core/src/exec_policy.rs'
paths=[before_path,'codex-rs/core/src/exec_policy/update.rs','codex-rs/core/src/exec_policy/update_tests.rs']
assert set(n[6:] for n in members if n.startswith('after/'))==set(paths)
assert pin(members['before/'+before_path])==(39414,
    '876e42cd25f8bab1b494328ceb1bbe04d87d25003b43db2e8d9d64cf1b53bdff',
    'f24b062469d579929739c2cb4221661499ca9248')
rows=[];patch=[];changed=0
for path in paths:
    old=members.get('before/'+path,b'');new=members['after/'+path]
    delta=list(difflib.unified_diff(old.decode().splitlines(keepends=True),new.decode().splitlines(keepends=True),
        fromfile='a/'+path if old else '/dev/null',tofile='b/'+path))
    changed+=sum(1 for line in delta if line.startswith(('+','-')) and not line.startswith(('+++','---')))
    patch.extend(delta)
    row=dict(path=path,text=new.decode(),git_blob=pin(new)[2],expected_status='modified' if old else 'added')
    if old:row.update(before_text=old.decode(),before_blob=pin(old)[2])
    rows.append(row)
assert ''.join(patch).encode()==members['COMPLETE.patch'] and changed==406
old_tests=members['support/codex-rs/core/src/exec_policy_tests.rs'].decode()
assert 'codex_execpolicy::NetworkRuleProtocol::Https' in old_tests
assert 'use super::*;' in old_tests
update=members['after/codex-rs/core/src/exec_policy/update.rs'].decode()
assert update.count('.acquire_owned()')==2 and update.count('spawn_blocking(move ||')==2
assert update.count('let _update_guard = update_guard;')==2
assert update.count('policy.store(Arc::new(updated_policy))')==2
gate=json.loads(members['NORMAL_GATE_PLAN.json'])
assert gate['status']=='UNRUN' and gate['new_instances']==4 and gate['no_test_after_fix_or_fmt']
assert [r['id'] for r in gate['steps']]==['test_core','test_all','fix_core','fmt']
report=dict(schema='ndu.execpolicy.owner.root-source-admission.v1',status='SOURCE_ONLY_RUST_UNRUN',
    source_base=packet['base_commit'],packet_bytes=pin(raw)[0],packet_sha256=pin(raw)[1],packet_git_blob=pin(raw)[2],
    full_members_checked=36,root_whole_packet_git_readback_equal=True,exact_patch_rebuilt=True,
    modified_paths=1,new_paths=2,source_changed_lines=406,
    root_semantic_review='Complete patch, source chain, real writer and cancellation contexts, test design, original-test import compatibility and full gate plan.',
    responsibility='One blocking worker owns the same manager permit, original file append and successful in-memory policy publication.',
    error_semantics='Original typed append/add errors; unexpected in-worker panic is observed through existing JoinBlockingTask by a still-waiting caller.',
    test_definition='Four parameterized real file-lock and typed-open-failure regression instances.',
    regressions_executed=0,rust_parse_compile_test_fix_fmt=0,h_calls=0,model_provider_calls=0,
    parent_applicability='Publication checks complete original parent bytes and exact added/modified status before non-force ref CAS.',
    canonical_audit_credit=0,accepted_canonical=1990,remaining_canonical=1908,
    boundary='No crash atomicity, fsync durability, cross-manager transaction or complete proxy callback ownership claim.',
    peer_review_status_at_preparation='Requested; separate immutable peer conclusion is not implied by this root source review.')
report_raw=(json.dumps(report,indent=2)+'\n').encode()
rows.append(dict(path=PREFIX+'ROOT_SOURCE_ADMISSION.json',text=report_raw.decode(),git_blob=pin(report_raw)[2]))
assert changed+report_raw.count(b'\n')<500
production=dict(label='execpolicy_owned_worker_fix',parent='e48dc2fa0bc028575e8e344ed7fcafdaa073bff0',
    mode='EXACT_EXECPOLICY_OWNER_PATCH',
    message='fix(core): retain policy update ownership through blocking append and publication',files=rows)
compressed=gzip.compress(raw,mtime=0)
wrapper=dict(encoding='gzip+base64',original_bytes=len(raw),original_sha256=pin(raw)[1],original_git_blob=pin(raw)[2],
    data=base64.b64encode(compressed).decode())
assert gzip.decompress(base64.b64decode(wrapper['data']))==raw
evidence=[]
for name,b in [('COMPLETE_SOURCE_PACKET.gzip.base64.json',(json.dumps(wrapper,separators=(',',':'))+'\n').encode()),
               ('PREPARE.py',Path(__file__).read_bytes())]+[(n,members[n]) for n in
                 ['README_ZH.md','SOURCE_CHAIN_ZH.md','TEST_DESIGN_ZH.md','NORMAL_GATE_PLAN.json']]:
    evidence.append(dict(path=PREFIX+name,text=b.decode(),git_blob=pin(b)[2]))
evidence_plan=dict(label='execpolicy_owned_worker_evidence',parent='SET_PRODUCTION_HEAD',
    message='research: retain complete policy owner patch and real cancellation regressions',files=evidence)
assert sum(r['text'].count('\n') for r in evidence)<500
for name,o in [('ROOT_SOURCE_ADMISSION.json',report),('PRODUCTION_PLAN.json',production),('EVIDENCE_PLAN.json',evidence_plan)]:
    with (OUT/name).open('x') as h:h.write(json.dumps(o,ensure_ascii=False,indent=2 if name.startswith('ROOT') else None)+'\n')
print(json.dumps(dict(status='SOURCE_ONLY',production_lines=changed+report_raw.count(b'\n'),
    production_chars=len((OUT/'PRODUCTION_PLAN.json').read_text()),
    evidence_lines=sum(r['text'].count('\n') for r in evidence),evidence_chars=len((OUT/'EVIDENCE_PLAN.json').read_text()))))
