"""One fixed gradient candidate: native all-state reading and immutable roundtrip."""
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
from fractions import Fraction as F

TASK = Path('/home/qian-qi/work/wsp-fit53-b49-gradient-20261204-v1')
NATIVE = Path('/home/qian-qi/work/wsp-fit53-b49-20261204-v1/native')
STAGE = NATIVE/'reader-stage'
sys.path.insert(0,str(STAGE))
from shadow_mcp import Client, encoded
from owned_cleanup import cleanup_owned

def sha(b):
    return hashlib.sha256(b).hexdigest()

def words(m):
    n=m['network']
    return [v for r in n['w1'] for v in r]+n['b1']+[v for r in n['w2'] for v in r]+n['b2']

def main():
    plan_bytes=sys.stdin.buffer.read()
    plan=json.loads(plan_bytes)
    os.umask(0o077)
    output=TASK/'native-comparison-v1'
    output.mkdir(mode=0o700,exist_ok=False)
    (output/'NATIVE_PLAN.json').write_bytes(plan_bytes)
    started=time.perf_counter()
    report={'schema':'hepta.fit53-b49-gradient-native-comparison.v1','status':'running',
            'native_plan_sha256':sha(plan_bytes),'checks':[],
            'production_adoption':False,'independent_holdout':False,
            'external_environment_authenticated':False,
            'gradient_final_delta_constraints_pass':plan['final_delta_constraints_pass'],
            'prior_no_op_and_negative_controls_reused':True}
    transcript=[];client=None;failure=None;manifest=None
    def check(name,passed,**facts):
        report['checks'].append({'name':name,'passed':bool(passed),**facts})
        if not passed: raise AssertionError(name)
    def verify_packet():
        for name,meta in manifest.items():
            b=(STAGE/name).read_bytes()
            assert len(b)==meta['bytes'] and sha(b)==meta['sha256'],name
    try:
        check('runner_source_bound',sha(Path(__file__).read_bytes())==plan['runner_source_sha256'])
        manifest_bytes=(STAGE/'PACKET_MANIFEST.json').read_bytes()
        check('prior_packet_identity',sha(manifest_bytes)==plan['packet_manifest_sha256'])
        manifest=json.loads(manifest_bytes);verify_packet()
        build=json.loads((STAGE/'BUILD_RESULT.json').read_bytes())
        reader=Path(build['binary_path']);runtime=NATIVE/'hepta-runtime'
        check('reader_binary_identity',sha(reader.read_bytes())==plan['reader_binary_sha256'])
        check('full_owner_binary_identity',sha(runtime.read_bytes())==plan['runtime_binary_sha256'])
        original=(STAGE/'inputs/BASELINE_MODEL.json').read_bytes()
        candidate=(TASK/'CANDIDATE_MODEL.json').read_bytes()
        source=(STAGE/'inputs/base.safetensors').read_bytes()
        check('source_model_identity',sha(original)==plan['original_sha256'])
        check('candidate_model_identity',sha(candidate)==plan['candidate_sha256'])
        check('source_container_identity',sha(source)==plan['source_sha256'])
        old=json.loads(original);new=json.loads(candidate)
        old_words=words(old);new_words=words(new)
        check('network_word_count',len(old_words)==len(new_words)==4324)
        editable=set(range(4272,4320))|{4323}
        changed=[i for i,(a,b) in enumerate(zip(old_words,new_words))
                 if struct.pack('<d',a)!=struct.pack('<d',b)]
        check('allowed49_and_protected4275',bool(changed) and set(changed)<=editable,
              changed_words=len(changed),changed_indices=changed)
        delta=[F(new_words[i])-F(old_words[i]) for i in sorted(editable)]
        check('exact_parameter_budgets',sum(map(abs,delta),F(0))<=128 and max(map(abs,delta))<=16)
        old_non={k:v for k,v in old.items() if k!='network'}
        new_non={k:v for k,v in new.items() if k!='network'}
        check('non_network_values_unchanged',old_non==new_non)
        targets=json.loads((STAGE/'inputs/FIXED_TARGETS.json').read_bytes())
        worlds=[]
        for wid in ['0000','0032']:
            p=(STAGE/f'inputs/world_{wid}_PUBLIC.json').read_bytes()
            check(f'world_{wid}_identity',sha(p)==targets[wid]['public_sha256'])
            worlds.append({'public_json':p.decode(),'expected_public_sha256':sha(p)})
        request={'original_json':original.decode(),'expected_original_sha256':sha(original),
                 'candidate_json':candidate.decode(),'expected_candidate_sha256':sha(candidate),'worlds':worlds}
        raw=encoded(request);(output/'reader.request.json').write_bytes(raw)
        began=time.perf_counter()
        run=subprocess.run([str(reader)],input=raw,capture_output=True,timeout=40)
        elapsed=time.perf_counter()-began
        (output/'reader.response.json').write_bytes(run.stdout)
        (output/'reader.stderr').write_bytes(run.stderr)
        check('single_reader_exit_zero',run.returncode==0,exit_code=run.returncode)
        check('reader_output_bounded',len(run.stdout)<=8*1024*1024)
        r=json.loads(run.stdout)
        check('reader_input_identity',r['original_sha256']==sha(original) and r['candidate_sha256']==sha(candidate))
        mismatch=0;changed_actions=0;per_world=[]
        for wid,wr in zip(['0000','0032'],r['worlds']):
            expected=targets[wid]['rows'];actual=wr['rows']
            check(f'all_states_{wid}',len(actual)==len(expected),count=len(actual))
            errors=0;changes=0
            for a,e in zip(actual,expected):
                assert a['native_state_index']==e['native_state_index']
                for key in ['state_key_hex','state_sha256','legal','baseline_action',
                            'baseline_scores_f64_le_hex','verifier_endpoint_f64_le_hex']:
                    assert a[key]==e[key],key
                branches=[{key:b[key] for key in ['action','next_native_state_index',
                           'normalized_probability_f64_le_hex','fee_f64_le_hex']} for b in e['branches']]
                assert a['branches']==branches
                assert a['candidate_scores_f64_le_hex'][:64]==a['baseline_scores_f64_le_hex'][:64]
                errors+=a['candidate_action']!=e['candidate_action']
                changes+=a['candidate_action']!=e['baseline_action']
            q=wr['quality']
            check(f'complete_DP_{wid}',q['complete_requested_cohort_evaluated'] and q['states_enumerated']==len(expected))
            mismatch+=errors;changed_actions+=changes
            per_world.append({'world':wid,'target_action_mismatches':errors,'changed_actions':changes,'quality':q})
        check('two_worlds_exact_coverage',len(r['worlds'])==2 and sum(len(w['rows']) for w in r['worlds'])==792)
        report['reader']={'request_sha256':sha(raw),'response_sha256':sha(run.stdout),
            'response_bytes':len(run.stdout),'elapsed_seconds':elapsed,'native_report_seconds':r['wall_seconds'],
            'target_action_mismatches':mismatch,'changed_actions':changed_actions,
            'all_target_actions_matched':mismatch==0,'worlds':per_world,'cohort_quality':r['cohort_quality']}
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
        check('original_owner_tool_present','weight_policy_semantic_roundtrip' in {t['name'] for t in listing['result']['tools']})
        arguments={'operation':'roundtrip','profile':'hepta.joint-renewal.normalized-policy-delta-guard.v1',
            'expected_implementation_sha256':plan['owner_implementation_sha256'],
            'path':str(path),'expected_sha256':sha(source),'checkpoint_json':original.decode(),
            'expected_checkpoint_sha256':sha(original),'candidate_checkpoint_json':candidate.decode(),
            'expected_candidate_checkpoint_sha256':sha(candidate),'worlds':worlds,
            'maximum_update_l2_norm':128.,'declared_edit_cost':0.,'minimum_net_gain':0.}
        began=time.perf_counter()
        owner=client.call('weight_policy_semantic_roundtrip',arguments)
        owner_elapsed=time.perf_counter()-began
        (output/'owner.json').write_bytes(encoded(owner))
        restored=Path(owner['restoration']['artifact_path']).resolve(strict=True)
        edited=Path(owner['candidate']['artifact_path']).resolve(strict=True)
        check('owner_artifacts_confined',restored.is_relative_to(state.resolve()) and edited.is_relative_to(state.resolve()))
        check('owner_complete_source_restore',owner['restored_original_bytes'] and restored.read_bytes()==source)
        payload=struct.pack('<4324d',*new_words)
        check('owner_candidate_payload_exact',edited.read_bytes()==source[:-len(payload)]+payload)
        check('owner_original_source_untouched',path.read_bytes()==source)
        check('owner_derived_changed_word_count',owner['derived_patch']['changed_words']==len(changed))
        report['owner']={'accepted':owner['accepted'],'quality':owner['quality'],
            'response_sha256':sha(encoded(owner)),'elapsed_seconds':owner_elapsed,
            'server_wall_seconds':owner['wall_seconds'],'restored_original_bytes':True}
        client.close()
        check('owned_runtime_eof_reaped',client.process.returncode==0)
        report['status']='comparison_completed'
    except BaseException as e:
        failure=e;report['status']='failed';report['primary_failure']=f'{type(e).__name__}: {e}'
        report['traceback']=traceback.format_exc()
    finally:
        if client is not None and client.process.poll() is None:
            report['owned_cleanup']=cleanup_owned(client)
        try:
            if manifest is not None: verify_packet()
            assert sha((NATIVE/'hepta-runtime').read_bytes())==plan['runtime_binary_sha256']
            report['retained_inputs_and_runtime_bytes_unchanged']=True
        except BaseException as e:
            report['final_identity_error']=f'{type(e).__name__}: {e}';report['status']='failed'
            if failure is None: failure=e
        report['total_seconds']=time.perf_counter()-started
        (output/'RPC_TRANSCRIPT.json').write_bytes(encoded(transcript))
        (output/'RESULT.json').write_text(json.dumps(report,indent=2,sort_keys=True)+'\n')
        archive=TASK/'native-comparison-evidence.zip'
        with zipfile.ZipFile(archive,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=9) as z:
            for p in sorted(output.iterdir()):
                if p.is_file():z.write(p,p.name)
        print(json.dumps({'status':report['status'],'result_sha256':sha((output/'RESULT.json').read_bytes()),
            'evidence_zip_bytes':archive.stat().st_size,'evidence_zip_sha256':sha(archive.read_bytes()),
            'checks':len(report['checks']),'seconds':report['total_seconds'],
            'primary_failure':report.get('primary_failure')},sort_keys=True))
    if failure is not None: raise failure

if __name__=='__main__':
    main()
