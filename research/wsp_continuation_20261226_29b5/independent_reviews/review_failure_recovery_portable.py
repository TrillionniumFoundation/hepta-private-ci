"""Read-only recheck of retained 13-case recovery evidence; never execute a model/kernel."""
from pathlib import Path
from collections import Counter
import hashlib,json,struct,time,tarfile
start=time.process_time()
import argparse
_parser=argparse.ArgumentParser(description=__doc__)
_parser.add_argument('--evidence-root',type=Path,required=True)
BASE=_parser.parse_args().evidence_root
ROOT=BASE/'transaction_recovery_private/failure_recovery_v1'
def ident(b):return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def obj(p):return json.loads(p.read_bytes())
archive=BASE/'FAILURE_RECOVERY_PRIVATE_EVIDENCE.tar.gz'
assert ident(archive.read_bytes())=={'bytes':522765,'sha256':'91841c5fc62a3a8314f595d7577a561d660b94c42db82bc277b49182a87aa100'}
manifest=obj(ROOT/'PRIVATE_EVIDENCE_MANIFEST.json')
assert len(manifest)==166
for name,pin in manifest.items():
    p=ROOT/name
    assert p.resolve().is_relative_to(ROOT.resolve()) and p.is_file() and not p.is_symlink()
    assert ident(p.read_bytes())==pin
raw=(ROOT/'run_v1/RESULT.public.json').read_bytes()
assert ident(raw)['sha256']=='1bb5938ec5acc0750ce7ad27dc1db1af4957756c2e2937a587d7b536634d18cb'
result=json.loads(raw);protocol=obj(ROOT/'run_v1/PROTOCOL.public.json')
assert ident((ROOT/'run_v1/PROTOCOL.public.json').read_bytes())==result['protocol']
assert result['complete'] and result['cases_planned']==result['cases_passed']==13 and result['failure'] is None
for name,pin in result['sources'].items():assert ident((ROOT/'code'/name).read_bytes())==pin
for name,pin in result['fixture'].items():assert ident((ROOT/'inputs'/name).read_bytes())==pin
assert result['retained_Runtime_before']==result['retained_Runtime_after']
parent=(ROOT/'inputs/PARENT.safetensors').read_bytes();child=(ROOT/'inputs/CANDIDATE.safetensors').read_bytes()
offset=8+struct.unpack('<Q',parent[:8])[0]
assert len(parent)==len(child)==1656 and offset==480 and parent[:offset]==child[:offset]
assert sum(parent[offset+8*i:offset+8*i+8]!=child[offset+8*i:offset+8*i+8] for i in range(147))==87
assert sum(a!=b for a,b in zip(parent,child))==606
attempts=Counter();successes=Counter();missing=[];cases=[];restored=verified=0
for i,c in enumerate(result['cases'],1):
    name=c['case'];root=ROOT/'run_v1/cases'/name
    assert c['passed'] and obj(ROOT/'run_v1'/f'{i:02d}_{name}.public.json')==c
    active=(root/'ACTIVE.safetensors').read_bytes();assert ident(active)==c['final_active']
    journal=obj(root/'JOURNAL.json') if (root/'JOURNAL.json').exists() else None
    events=[json.loads(x) for x in (root/'EVENTS.jsonl').read_bytes().splitlines()] if (root/'EVENTS.jsonl').exists() else []
    if c.get('all_1656_parent_bytes_equal'):
        assert active==parent and journal['phase']=='rolled_back'
        assert (root/journal['parent']['file']).read_bytes()==parent
        assert (root/journal['candidate']['file']).read_bytes()==child
        assert (root/journal['parent']['file']).stat().st_mode&0o777==0o400
        assert events[-1]['event']=='parent_restored' and events[-1]['backend']=='already_parent' and events[-1]['active_changed'] is False
        verified+=1
        if c.get('candidate_was_published'):
            assert any(e['event']=='parent_restored' and e['active_changed'] for e in events)
            restored+=1
    if name=='sigkill_prepared_journal_restart':
        assert c['owned_child_signal_exit']==-9 and c['phase_after_crash']=='prepared'
        assert not c['recovery_worker_received_fixture_paths']
        assert any(e.get('previous_phase')=='prepared' and e.get('active_changed') for e in events)
    if name=='unknown_active_conflict':
        assert active==b'UNRECOGNIZED-INDEPENDENT-WRITER-CONTENT' and journal['phase']=='published'
        assert (root/journal['parent']['file']).read_bytes()==parent
        assert events[-1]['event']=='conflict' and not any(e['event']=='parent_restored' for e in events)
    if name=='parent_snapshot_corruption':
        assert active==child and (root/journal['parent']['file']).read_bytes()==b'CORRUPTED-SNAPSHOT'
        assert not any(e['event']=='parent_restored' for e in events)
    if name=='writer_lock_contention':
        assert journal is None and active==parent and c['competing_process_rejected'] and c['lock_reacquired_after_release']
    if name=='prior_pending_transaction_preserved':
        assert c['new_trial_rejected'] and c['old_pending_journal_byte_unchanged'] and c['old_candidate_active_unchanged_by_rejected_trial']
        assert [e['event'] for e in events][:3]==['prepared','published','parent_restored']
    if name=='prepare_after_journal_exception':
        assert c['original_exception_preserved'] and not c['candidate_ever_published']
        assert events[0]['previous_phase']=='prepared' and not events[0]['active_changed']
    native=c.get('real_native_runtime')
    if native:
        rows=[json.loads(x) for x in (root/'native_logs/MCP_TRANSCRIPT.jsonl').read_bytes().splitlines()]
        req={};responses={};local_attempts=Counter();local_success=Counter()
        for row in rows:
            value=row['value']
            if row['side']=='request' and value.get('method')=='tools/call':
                assert value['id'] not in req
                req[value['id']]=value['params'];local_attempts[value['params']['name']]+=1
            elif row['side'] in ('response','late-response') and 'id' in value:
                assert value['id'] not in responses;responses[value['id']]=value
        for identn,request in req.items():
            tool=request['name'];reply=responses.get(identn)
            if tool=='weight_artifact_patch':
                edits=request['arguments']['edits'];assert len(edits)==147
                for e in edits:
                    k=e['index'];assert e['expected_hex']==parent[offset+8*k:offset+8*k+8].hex() and e['replacement_hex']==child[offset+8*k:offset+8*k+8].hex()
            if reply is None:
                assert name=='owned_mcp_exit' and tool=='weight_artifact_restore'
                assert identn==max(req) and local_attempts[tool]==1
                missing.append({'case':name,'request_id':identn,'tool':tool});continue
            assert 'error' not in reply
            value=reply['result']
            if value.get('isError'):
                assert (name,tool) in {('native_restore_rejected','weight_artifact_restore'),('native_readback_rejected','rea_read_model')}
                continue
            local_success[tool]+=1
            payload=json.loads(next(x['text'] for x in value['content'] if x['type']=='text'))
            if tool in ('weight_artifact_patch','weight_artifact_restore'):
                parts=Path(payload['artifact_path']).parts;at=parts.index('controller-state');artifact=root/Path(*parts[at:])
                b=artifact.read_bytes();expected=child if tool=='weight_artifact_patch' else parent
                assert b==expected and hashlib.sha256(b).hexdigest()==payload['sha256'] and len(b)==payload['byte_length']
                assert payload['source_modified'] is False and payload['production_eligible'] is False
            if tool=='rea_read_model':assert bytes.fromhex(payload['result']['bytes_hex'])==parent[offset:]
        assert dict(local_attempts)==native['tool_attempts'] and dict(local_success)==native['successful_tool_returns']
        attempts.update(local_attempts);successes.update(local_success)
        if name=='owned_mcp_exit':assert native['unknown_request_not_retried'] and native['owned_child_kill_exit_code']==-9
    cases.append({'case':name,'final_bytes_verified':True,'journal_phase':journal['phase'] if journal else None,'native_transcript_verified':bool(native)})
assert verified==10 and restored==9 and sum(attempts.values())==12 and sum(successes.values())==9 and len(missing)==1
assert dict(attempts)==result['counts']['native_tool_attempts'] and dict(successes)==result['counts']['native_successful_tool_returns']
assert sum(c.get('native_HIA_calls',0) for c in result['cases'])==5
cost=obj(ROOT/'PROCESS_COST.public.json')
assert cost['exit_code']==0 and not cost['forced_owned_group_kill']
assert abs(cost['CPU_user_seconds']+cost['CPU_system_seconds']-cost['CPU_total_seconds'])<1e-12
assert cost['CPU_total_seconds']>=result['measured_from_harness_main']['total_CPU_seconds']
review={'schema':'hepta.wsp.independent-failure-recovery-evidence-review.v1','passed':True,'source':ident(Path(__file__).read_bytes()),'archive':ident(archive.read_bytes()),'reviewed_result':ident(raw),'manifest_files_verified':166,'cases':cases,'full_parent_final_byte_checks':10,'candidate_to_parent_cases':9,'native_tool_requests_recounted':dict(attempts),'native_tool_successes_recounted':dict(successes),'unanswered_request_not_replayed':missing,'new_native_calls':0,'new_model_calls':0,'new_worlds':0,'recorded_process_CPU_seconds_including_imports_and_waited_children':cost['CPU_total_seconds'],'recorded_harness_main_CPU_seconds':result['measured_from_harness_main']['total_CPU_seconds'],'scope':'retained evidence and source audit, not independent syscall tracing or arbitrary power-failure proof; no new quality evaluation','CPU_seconds':time.process_time()-start}
p=Path(__file__).with_name('FAILURE_RECOVERY_REVIEW.public.json');assert not p.exists();p.write_text(json.dumps(review,sort_keys=True,separators=(',',':'))+'\n')
print(json.dumps({'passed':True,'result':ident(p.read_bytes()),'CPU_seconds':review['CPU_seconds']}))
