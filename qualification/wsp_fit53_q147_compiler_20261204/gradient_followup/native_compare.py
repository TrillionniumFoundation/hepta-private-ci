"""One Q147 gradient endpoint; full native comparisons and original owner restore."""
from fractions import Fraction as F
import hashlib
import json
import os
from pathlib import Path
import struct
import subprocess
import sys
import time
import traceback
import zipfile

TASK=Path('/home/qian-qi/work/wsp-fit53-q147-gradient-20261204-v1')
NATIVE=Path('/home/qian-qi/work/wsp-fit53-b49-20261204-v1/native')
STAGE=NATIVE/'reader-stage'
sys.path.insert(0,str(STAGE))
from shadow_mcp import Client, encoded
from owned_cleanup import cleanup_owned

def sha(b):return hashlib.sha256(b).hexdigest()
def words(m):
    n=m['network']
    return [v for r in n['w1']for v in r]+n['b1']+[v for r in n['w2']for v in r]+n['b2']

def main():
    raw_plan=sys.stdin.buffer.read();plan=json.loads(raw_plan)
    os.umask(0o077)
    output=TASK/'native-comparison-v1';output.mkdir(mode=0o700,exist_ok=False)
    (output/'NATIVE_PLAN.json').write_bytes(raw_plan)
    report={'schema':'hepta.fit53-q147-gradient-native-comparison.v1','status':'running',
        'native_plan_sha256':sha(raw_plan),'checks':[],'reader_results':{},
        'gradient_final_delta_constraints_pass':plan['final_delta_constraints_pass'],
        'production_adoption':False,'active_pointer_changed':False,
        'independent_holdout':False,'full_Q32_NDU_claimed':False,'declared_edit_cost':0}
    started=time.perf_counter();transcript=[];client=None;failure=None;packet=None
    captured={}
    def check(name,ok,**facts):
        report['checks'].append({'name':name,'passed':bool(ok),**facts})
        if not ok:raise AssertionError(name)
    def retain(name,path,expected):
        raw=path.read_bytes();assert sha(raw)==expected,name
        captured[name]=(path,raw)
        return raw
    def prior_packet_check():
        for name,meta in packet.items():
            raw=(STAGE/name).read_bytes()
            assert len(raw)==meta['bytes'] and sha(raw)==meta['sha256'],name
    try:
        check('runner_source_bound',sha(Path(__file__).read_bytes())==plan['runner_source_sha256'])
        b=(STAGE/'PACKET_MANIFEST.json').read_bytes()
        check('prior_packet_manifest_bound',sha(b)==plan['packet_manifest_sha256'])
        packet=json.loads(b);prior_packet_check()
        build=json.loads((STAGE/'BUILD_RESULT.json').read_bytes())
        reader=Path(build['binary_path']);runtime=NATIVE/'hepta-runtime'
        check('reader_binary_bound',sha(reader.read_bytes())==plan['reader_binary_sha256'])
        check('full_owner_binary_bound',sha(runtime.read_bytes())==plan['runtime_binary_sha256'])
        original=retain('original',STAGE/'inputs/BASELINE_MODEL.json',plan['original_sha256'])
        belief=retain('belief',STAGE/'inputs/CANDIDATE_MODEL.json',plan['belief_sha256'])
        candidate=retain('candidate',TASK/'CANDIDATE_MODEL.json',plan['candidate_sha256'])
        source=retain('container',STAGE/'inputs/base.safetensors',plan['source_sha256'])
        targets=json.loads(retain('targets',TASK/'FIXED_TARGETS.json',plan['targets_sha256']))
        retained=json.loads(retain('retained_graph',NATIVE/'qualification-v1/reader-candidate.response.json',plan['retained_graph_sha256']))
        old,mid,new=[json.loads(b)for b in (original,belief,candidate)]
        ow,mw,nw=[words(m)for m in (old,mid,new)]
        check('full_network_word_counts',len(ow)==len(mw)==len(nw)==4324)
        q_domain=set(range(4128,4272))|{4320,4321,4322}
        q_changed=[i for i,(a,b)in enumerate(zip(mw,nw))if struct.pack('<d',a)!=struct.pack('<d',b)]
        combined=[i for i,(a,b)in enumerate(zip(ow,nw))if struct.pack('<d',a)!=struct.pack('<d',b)]
        check('Q_only_147_domain',bool(q_changed) and set(q_changed)<=q_domain,
              changed_words=len(q_changed),protected_words=4177)
        d=[F(nw[i])-F(mw[i])for i in sorted(q_domain)]
        check('exact_Q_budgets',sum(map(abs,d),F(0))<=128 and max(map(abs,d))<=16)
        l2sq=sum(((F(a)-F(b))**2 for a,b in zip(nw,ow)),F(0))
        check('exact_combined_owner_radius',l2sq<=128**2,squared_norm_exact=str(l2sq))
        check('non_network_values_unchanged',{k:v for k,v in new.items()if k!='network'}=={k:v for k,v in mid.items()if k!='network'})
        report['changed_q_word_indices']=q_changed;report['combined_changed_word_indices']=combined
        worlds=[]
        for wid in ['0000','0032']:
            raw=(STAGE/f'inputs/world_{wid}_PUBLIC.json').read_bytes()
            worlds.append({'public_json':raw.decode(),'expected_public_sha256':sha(raw)})
        check('two_target_worlds',len(targets['worlds'])==len(retained['worlds'])==2)
        for label,base in [('original',original),('accepted_belief',belief)]:
            request={'original_json':base.decode(),'expected_original_sha256':sha(base),
                'candidate_json':candidate.decode(),'expected_candidate_sha256':sha(candidate),'worlds':worlds}
            raw=encoded(request);(output/f'reader-{label}.request.json').write_bytes(raw)
            began=time.perf_counter()
            run=subprocess.run([str(reader)],input=raw,capture_output=True,timeout=45)
            elapsed=time.perf_counter()-began
            (output/f'reader-{label}.response.json').write_bytes(run.stdout)
            (output/f'reader-{label}.stderr').write_bytes(run.stderr)
            check(label+'_reader_exit',run.returncode==0)
            check(label+'_output_budget',len(run.stdout)<=8*1024*1024)
            response=json.loads(run.stdout)
            check(label+'_input_identity',response['original_sha256']==sha(base) and response['candidate_sha256']==sha(candidate))
            check(label+'_world_count',len(response['worlds'])==2)
            errors=changes=0;per_world=[]
            for wi,(world,target,prior)in enumerate(zip(response['worlds'],targets['worlds'],retained['worlds'])):
                n=442 if wi==0 else 350
                check(f'{label}_{wi}_public',world['public_sha256']==target['public_sha256']==prior['public_sha256'])
                check(f'{label}_{wi}_coverage',len(world['rows'])==len(target['rows'])==len(prior['rows'])==n)
                bad=changed=0
                for actual,wanted,oldrow in zip(world['rows'],target['rows'],prior['rows']):
                    assert actual['native_state_index']==wanted[0]==oldrow['native_state_index']
                    assert actual['state_sha256']==wanted[1]==oldrow['state_sha256']
                    for key in ['state_key_hex','legal','branches','verifier_endpoint_f64_le_hex']:
                        assert actual[key]==oldrow[key],key
                    baseline_key='baseline_scores_f64_le_hex'if label=='original'else'candidate_scores_f64_le_hex'
                    assert actual['baseline_scores_f64_le_hex']==oldrow[baseline_key]
                    before=bytes.fromhex(oldrow['candidate_scores_f64_le_hex'])
                    after=bytes.fromhex(actual['candidate_scores_f64_le_hex'])
                    assert before[:8]==after[:8] and before[32:]==after[32:]
                    bad+=actual['candidate_action']!=wanted[2]
                    changed+=actual['candidate_action']!=actual['baseline_action']
                quality=world['quality']
                check(f'{label}_{wi}_complete_DP',quality['complete_requested_cohort_evaluated'] and quality['states_enumerated']==n)
                per_world.append({'world':('0000','0032')[wi],'target_mismatches':bad,
                    'changed_actions':changed,'quality':quality})
                errors+=bad;changes+=changed
            report['reader_results'][label]={'target_mismatches':errors,'changed_actions':changes,
                'worlds':per_world,'cohort_quality':response['cohort_quality'],
                'response_sha256':sha(run.stdout),'elapsed_seconds':elapsed,'native_wall_seconds':response['wall_seconds']}
        state=output/'state';fixtures=output/'fixtures'
        state.mkdir(mode=0o700);fixtures.mkdir(mode=0o700)
        path=fixtures/'base.safetensors';path.write_bytes(source);path.chmod(0o600)
        policy=output/'runtime.json'
        policy.write_bytes(encoded({'state_dir':str(state),'controller_workspace_roots':[str(fixtures)],
            'hosts':{'disabled_fixture':{'ssh_target':'never-connect.invalid','platform':'linux',
                'remote_state_dir':str(output/'never-launch'),'allow_execute':False,'allow_pty':False,
                'allow_write':False,'allow_job_network':False,'allow_detached_fallback':False}},'weight_workers':{}}))
        policy.chmod(0o600)
        client=Client(runtime,policy,fixtures,output,1,transcript)
        listing=client.rpc('tools/list',{})
        check('original_owner_advertised','weight_policy_semantic_roundtrip'in {t['name']for t in listing['result']['tools']})
        began=time.perf_counter()
        owner=client.call('weight_policy_semantic_roundtrip',{
            'operation':'roundtrip','profile':'hepta.joint-renewal.normalized-policy-delta-guard.v1',
            'expected_implementation_sha256':plan['owner_implementation_sha256'],
            'path':str(path),'expected_sha256':sha(source),'checkpoint_json':original.decode(),
            'expected_checkpoint_sha256':sha(original),'candidate_checkpoint_json':candidate.decode(),
            'expected_candidate_checkpoint_sha256':sha(candidate),'worlds':worlds,
            'maximum_update_l2_norm':128.,'declared_edit_cost':0.,'minimum_net_gain':0.})
        elapsed=time.perf_counter()-began
        (output/'OWNER_RECEIPT.json').write_bytes(encoded(owner))
        restored=Path(owner['restoration']['artifact_path']).resolve(strict=True)
        patched=Path(owner['candidate']['artifact_path']).resolve(strict=True)
        check('owner_artifacts_confined',restored.is_relative_to(state.resolve()) and patched.is_relative_to(state.resolve()))
        check('full_original_restore',owner['restored_original_bytes'] and restored.read_bytes()==source)
        payload=struct.pack('<4324d',*nw)
        check('candidate_payload_exact',patched.read_bytes()==source[:-len(payload)]+payload)
        check('original_source_untouched',path.read_bytes()==source)
        check('combined_changed_word_count',owner['derived_patch']['changed_words']==len(combined))
        report['owner']={'accepted':owner['accepted'],'quality':owner['quality'],
            'restored_original_bytes':True,'elapsed_seconds':elapsed,
            'native_wall_seconds':owner['wall_seconds'],'response_sha256':sha(encoded(owner))}
        client.close();check('owned_runtime_eof_reaped',client.process.returncode==0)
        report['all_target_actions_match']=all(r['target_mismatches']==0 for r in report['reader_results'].values())
        report['native_quality_qualified']=report['all_target_actions_match'] and owner['accepted']
        report['B49_retention_qualified']=report['reader_results']['accepted_belief']['cohort_quality']['all_state_gross_noninferiority']
        report['status']='comparison_completed'
    except BaseException as error:
        failure=error;report['status']='failed';report['primary_failure']=f'{type(error).__name__}: {error}'
        report['traceback']=traceback.format_exc()
    finally:
        if client is not None and client.process.poll()is None:report['owned_cleanup']=cleanup_owned(client)
        try:
            if packet is not None:prior_packet_check()
            for name,(path,raw)in captured.items():assert path.read_bytes()==raw,name
            assert sha((NATIVE/'hepta-runtime').read_bytes())==plan['runtime_binary_sha256']
            assert sha(Path(__file__).read_bytes())==plan['runner_source_sha256']
            report['all_retained_inputs_and_source_unchanged']=True
        except BaseException as error:
            report['final_identity_error']=repr(error);report['status']='failed'
            if failure is None:failure=error
        report['total_seconds']=time.perf_counter()-started
        (output/'TRANSCRIPT.json').write_bytes(encoded(transcript))
        (output/'RESULT.json').write_text(json.dumps(report,indent=2,sort_keys=True)+'\n')
        archive=TASK/'native-comparison-evidence.zip'
        with zipfile.ZipFile(archive,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=9)as z:
            for p in sorted(output.iterdir()):
                if p.is_file():z.write(p,p.name)
        print(json.dumps({'status':report['status'],'checks':len(report['checks']),
            'result_sha256':sha((output/'RESULT.json').read_bytes()),
            'evidence_zip_bytes':archive.stat().st_size,'evidence_zip_sha256':sha(archive.read_bytes()),
            'native_quality_qualified':report.get('native_quality_qualified'),
            'seconds':report['total_seconds'],'primary_failure':report.get('primary_failure')},sort_keys=True))
    if failure is not None:raise failure

if __name__=='__main__':main()
