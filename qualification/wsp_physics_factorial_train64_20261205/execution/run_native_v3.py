"""Exactly one complete predeclared physics batch; preserve every quality failure."""
from fractions import Fraction
import gzip
import hashlib
import json
import os
from pathlib import Path
import resource
import shutil
import signal
import struct
import subprocess
import time

from build_once import source_identity, pin, save, sha

ROOT=Path(__file__).resolve().parent
PROFILE='hepta.fit53-physics-factorial-train64-reader.v1'
ARMS=('LL','LR','RL','RR')
STREAM_CAP=16*1024**2+1
EVIDENCE_CAP=2*1024**3
FINAL_RESERVE=64*1024**2


def canonical(value):
    return (json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()


def usage(directory):
    return sum(p.stat().st_size for p in directory.rglob('*') if p.is_file())


def child_limits():
    resource.setrlimit(resource.RLIMIT_AS,(1024**3,1024**3))
    resource.setrlimit(resource.RLIMIT_CPU,(40,40))
    resource.setrlimit(resource.RLIMIT_FSIZE,(STREAM_CAP,STREAM_CAP))
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))


def fractions(band):
    assert set(band)=={'lo','hi'} and band['lo']<=band['hi']
    return Fraction(band['lo']),Fraction(band['hi'])


def report(pair):
    return {'exact':[str(x) for x in pair],'display':[float(x) for x in pair]}


def words(value,count):
    assert isinstance(value,str) and len(value)==16*count
    return struct.unpack('<'+'d'*count,bytes.fromhex(value))


def compress_file(path):
    raw=path.read_bytes();compressed=gzip.compress(raw,compresslevel=4,mtime=0)
    assert gzip.decompress(compressed)==raw
    target=path.with_suffix(path.suffix+'.gz')
    with target.open('xb') as f:f.write(compressed);f.flush();os.fsync(f.fileno())
    receipt={'raw_bytes':len(raw),'raw_sha256':sha(raw),'compressed':pin(target)}
    path.unlink()
    return receipt,raw


def immutable_inputs(stage,built):
    for item in stage['files']:
        if item['path'].startswith('reader-stage/'):continue
        got=pin(ROOT/item['path']);assert got['bytes']==item['bytes'] and got['sha256']==item['sha256'],item['path']
    assert source_identity()==built['source_identity']
    assert pin(Path(built['binary']['path']))==built['binary']


def main():
    # This directory is an exclusive execution claim, never a resume dispatch.
    out=ROOT/'native_v3';out.mkdir(mode=0o700)
    start=time.perf_counter();cpu=time.process_time();children=resource.getrusage(resource.RUSAGE_CHILDREN)
    result={'schema':'hepta.physics-factorial-native-batch.v1','status':'running','calls':[],
            'worlds':[],'complete_planned_batch':False,'new_draws':0,'optimizer_calls':0,
            'changed_network_words':0,'owner_calls':0,'incumbent_adoption':False}
    built=None;stage=None;failed=False
    try:
        stage=json.loads((ROOT/'STAGE_MANIFEST.json').read_bytes())
        plan=json.loads((ROOT/'EXECUTION_PLAN_v3.json').read_bytes())
        built_path=Path(plan['build_result']['path']);assert pin(built_path)==plan['build_result']
        built=json.loads(built_path.read_bytes());assert built['status']=='PASS'
        immutable_inputs(stage,built)
        assert plan['run_native_sha256']==sha(Path(__file__).read_bytes())
        assert plan['independent_readback_sha256']==sha((ROOT/'independent_readback_v3.py').read_bytes())
        assert plan['binary']==built['binary'] and plan['source_identity']==built['source_identity']
        assert plan['arms']==list(ARMS) and plan['world_order']==list(range(64))
        assert plan['native_requests']==128 and plan['batch_wall_seconds']==600
        assert plan['source_plan_sha256']==sha((ROOT/'PLAN_DRAFT.md').read_bytes())
        result['execution_plan']=pin(ROOT/'EXECUTION_PLAN_v3.json')
        previous=(ROOT/'native/RESULT.json').read_bytes()
        assert sha(previous)=='a6d7495c3c83f3a58164cbb3638768c0aedde86b28db5e9d42486fde228b6040'
        failure=json.loads(previous);assert failure['calls']==[] and failure['worlds']==[]
        result['zero_call_predecessor_sha256']=sha(previous)
        result['disk_free_before']=shutil.disk_usage(ROOT).free
        assert result['disk_free_before']>=EVIDENCE_CAP,'evidence capacity preflight'
        result['execution_claim']=save(out/'STARTED.json',{'plan':result['execution_plan'],'monotonic_start':start,'unix_time':time.time(),'dispatch_identity':'exclusive native directory, 128 fixed calls maximum'})
        menu=json.loads((ROOT/'physics_menu.json').read_bytes())
        assert sha((ROOT/'physics_menu.json').read_bytes())==plan['physics_menu_sha256']
        candidate_pins={x['arm']:x for x in menu['candidates']}
        original=(ROOT/'inputs/TRAINED_MODEL.json').read_text();reference=(ROOT/'inputs/ENVIRONMENT_REFERENCE.json').read_text()
        assert sha(original.encode())==menu['original_sha256'] and sha(reference.encode())==menu['environment_reference_sha256']
        schedules=[]
        for i,expected in enumerate(menu['train_schedules']):
            raw=(ROOT/f'inputs/TRAIN64_PUBLIC/train_fit53_{i:04d}_PUBLIC.json').read_bytes()
            assert expected['ordinal']==i and expected['sha256']==sha(raw) and expected['bytes']==len(raw)
            schedules.append({'public_json':raw.decode(),'expected_public_sha256':sha(raw)})
        baseline_hashes={};graph_hashes={}
        binary=Path(built['binary']['path']);environment=dict(os.environ,OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',MKL_NUM_THREADS='1')
        for arm in ARMS:
            candidate=(ROOT/f'proposals/{arm}.json').read_text()
            assert sha(candidate.encode())==candidate_pins[arm]['sha256']
            for first in range(0,64,2):
                assert time.perf_counter()-start<600,'overall fixed native batch wall cap'
                assert source_identity()==built['source_identity'] and pin(binary)==built['binary'],'live source/binary changed'
                request={'profile':PROFILE,'expected_implementation_sha256':built['source_identity']['implementation_sha256'],
                         'arm':arm,'original_json':original,'expected_original_sha256':menu['original_sha256'],
                         'candidate_json':candidate,'expected_candidate_sha256':candidate_pins[arm]['sha256'],
                         'environment_reference_json':reference,'expected_environment_reference_sha256':menu['environment_reference_sha256'],
                         'worlds':schedules[first:first+2]}
                raw=canonical(request);assert len(raw)<=4*1024**2
                reserved=len(raw)+2*STREAM_CAP+FINAL_RESERVE
                assert usage(out)+reserved<EVIDENCE_CAP and shutil.disk_usage(ROOT).free>reserved,'evidence cap reserve'
                stem=out/f'{arm}_{first:02d}'
                request_path=Path(str(stem)+'.request.json');request_path.open('xb').write(raw)
                output_path=Path(str(stem)+'.response.json');error_path=Path(str(stem)+'.stderr')
                save(Path(str(stem)+'.STARTED.json'),{'request_sha256':sha(raw),'arm':arm,'ordinals':[first,first+1],'binary':built['binary']})
                then=time.perf_counter();proc=None;error=None
                with request_path.open('rb') as stdin,output_path.open('xb') as stdout,error_path.open('xb') as stderr:
                    proc=subprocess.Popen([str(binary)],stdin=stdin,stdout=stdout,stderr=stderr,env=environment,
                                          start_new_session=True,preexec_fn=child_limits)
                    try:
                        while proc.poll() is None:
                            if time.perf_counter()-then>45 or time.perf_counter()-start>600:raise TimeoutError('native deadline')
                            if output_path.stat().st_size>STREAM_CAP or error_path.stat().st_size>STREAM_CAP:raise RuntimeError('native output cap')
                            time.sleep(.02)
                    except BaseException as issue:error=repr(issue)
                    finally:
                        if proc.poll() is None:os.killpg(proc.pid,signal.SIGKILL)
                        code=proc.wait();stdout.flush();stderr.flush();os.fsync(stdout.fileno());os.fsync(stderr.fileno())
                request_receipt,_=compress_file(request_path);response_receipt,response_raw=compress_file(output_path)
                call={'arm':arm,'ordinals':[first,first+1],'exit_code':code,'error':error,'request':request_receipt,
                      'response':response_receipt,'stderr':pin(error_path),'wall_seconds':time.perf_counter()-then,'child_reaped':True}
                result['calls'].append(call);save(Path(str(stem)+'.RECEIPT.json'),call)
                assert code==0 and error is None,'native child execution failed'
                response=json.loads(response_raw)
                assert response['source_identity']==dict(built['source_identity'],schema='hepta.named-compiled-source.v1') and response['request_sha256']==sha(raw)
                assert response['profile']==PROFILE and response['arm']==arm and response['changed_network_words']==0
                assert response['original_sha256']==menu['original_sha256'] and response['candidate_sha256']==candidate_pins[arm]['sha256']
                assert response['environment_reference_sha256']==menu['environment_reference_sha256']
                assert len(response['worlds'])==2 and response['quality']['complete_requested_cohort_evaluated']
                assert response['quality']['worlds_checked']==2 and len(response['quality']['worlds'])==2
                for offset,world in enumerate(response['worlds']):
                    ordinal=first+offset;rows=world['rows'];quality=response['quality']['worlds'][offset]
                    assert world['public_sha256']==schedules[ordinal]['expected_public_sha256']==quality['public_sha256']
                    assert world['environment_graph_sha256']==quality['environment_graph_sha256']
                    assert quality['states_checked']==quality['states_enumerated']==len(rows) and quality['complete_state_graph_enumerated']
                    graph=hashlib.sha256();baseline=hashlib.sha256();changes=0
                    for i,row in enumerate(rows):
                        assert row['native_state_index']==i and row['state_sha256']==sha(bytes.fromhex(row['state_key_hex']))
                        assert row['feature_scores_bit_identical_to_native_node'] and row['candidate_feature_scores_bit_identical_to_native_node']
                        assert row['baseline_action']<=5 and row['candidate_action']<=5
                        assert row['legal'][row['baseline_action']] and row['legal'][row['candidate_action']]
                        changes+=row['baseline_action']!=row['candidate_action']
                        for name,width in [('feature_public',43),('feature_mass',33),('feature_bank',9),('feature_hidden',48),('feature_out',4),
                                           ('candidate_mass',33),('candidate_bank',9),('candidate_hidden',48),('candidate_out',4),('baseline_scores',6),('candidate_scores',6)]:
                            values=words(row[name+'_f64_le_hex'],width);assert all(abs(x)<float('inf') for x in values)
                        graph.update(canonical({k:row[k] for k in ('state_key_hex','legal','branches','reference_endpoint_f64_le_hex')}))
                        baseline.update(canonical({k:v for k,v in row.items() if k.startswith('feature_') or k.startswith('baseline_')}))
                    assert changes==quality['changed_actions']
                    signature=(world['environment_graph_sha256'],graph.hexdigest(),len(rows))
                    if arm=='LL':graph_hashes[ordinal]=signature;baseline_hashes[ordinal]=baseline.hexdigest()
                    else:assert graph_hashes[ordinal]==signature and baseline_hashes[ordinal]==baseline.hexdigest(),'candidate altered environment or baseline'
                    root=fractions(quality['root_gross_gain'])
                    result['worlds'].append({'arm':arm,'ordinal':ordinal,'world_id':world['world_id'],'public_sha256':world['public_sha256'],
                        'environment_graph_sha256':world['environment_graph_sha256'],'independent_graph_record_sha256':graph.hexdigest(),
                        'baseline_trace_sha256':baseline.hexdigest(),'states':len(rows),'changed_actions':changes,
                        'certified_negative_states':quality['certified_negative_states'],'unresolved_states':quality['unresolved_states'],
                        'all_state_noninferiority':quality['accepted'],'root_gain':report(root),'native_quality':quality})
                print(json.dumps({'completed_calls':len(result['calls']),'completed_candidate_worlds':len(result['worlds']),
                                  'last_arm':arm,'last_ordinal':first+1,'wall_seconds':time.perf_counter()-start}),flush=True)
        assert len(result['calls'])==128 and len(result['worlds'])==256
        means={};summary={}
        for arm in ARMS:
            rows=[r for r in result['worlds'] if r['arm']==arm];assert len(rows)==64
            means[arm]=tuple(sum((Fraction(r['root_gain']['exact'][i]) for r in rows),Fraction())/64 for i in (0,1))
            summary[arm]={'uniform_root_mean':report(means[arm]),'states':sum(r['states'] for r in rows),
                          'changed_actions':sum(r['changed_actions'] for r in rows),
                          'certified_negative_states':sum(r['certified_negative_states'] for r in rows),
                          'unresolved_states':sum(r['unresolved_states'] for r in rows),
                          'all_state_noninferiority':all(r['all_state_noninferiority'] for r in rows),
                          'positive_root_lower':sum(Fraction(r['root_gain']['exact'][0])>0 for r in rows),
                          'negative_root_upper':sum(Fraction(r['root_gain']['exact'][1])<0 for r in rows)}
        def contrast(coefficients):
            lo=hi=Fraction()
            for arm,c in coefficients.items():
                a,b=means[arm];lo+=c*(a if c>=0 else b);hi+=c*(b if c>=0 else a)
            return report((lo,hi))
        result['arm_summary']=summary
        result['factorial_contrasts']={name:contrast(c) for name,c in {
            'reset_at_learned_active':{'LR':1,'LL':-1},'active_at_learned_reset':{'RL':1,'LL':-1},
            'both_vs_generated_learned':{'RR':1,'LL':-1},'interaction':{'RR':1,'RL':-1,'LR':-1,'LL':1}}.items()}
        result['regenerated_LL_no_action_change_gate']=summary['LL']['changed_actions']==0
        result['complete_planned_batch']=True;result['status']='PASS'
    except BaseException as error:
        failed=True;result['status']='FAIL';result['error']=repr(error)
    finally:
        try:
            assert stage is not None and built is not None
            immutable_inputs(stage,built);result['inputs_and_source_unchanged']=True
            assert pin(ROOT/'EXECUTION_PLAN_v3.json')==result['execution_plan']
            assert plan['run_native_sha256']==sha(Path(__file__).read_bytes())
            assert plan['independent_readback_sha256']==sha((ROOT/'independent_readback_v3.py').read_bytes())
        except BaseException as error:
            failed=True;result['status']='FAIL';result['inputs_and_source_unchanged']=False;result['final_identity_error']=repr(error)
        result['wall_seconds']=time.perf_counter()-start;result['parent_cpu_seconds']=time.process_time()-cpu
        used=resource.getrusage(resource.RUSAGE_CHILDREN)
        result['children_cpu_seconds']=used.ru_utime+used.ru_stime-children.ru_utime-children.ru_stime
        result['evidence_bytes_before_result']=usage(out)
        assert len(canonical(result))<=FINAL_RESERVE and usage(out)+len(canonical(result))<EVIDENCE_CAP
        receipt=save(out/'RESULT.json',result)
        print(json.dumps({'status':result['status'],'receipt':receipt,'calls':len(result['calls']),
                          'candidate_worlds':len(result['worlds']),'error':result.get('error'),'wall_seconds':result['wall_seconds'],
                          'arm_summary':result.get('arm_summary'),'factorial_contrasts':result.get('factorial_contrasts')},sort_keys=True),flush=True)
    if failed:raise SystemExit(2)


if __name__=='__main__':main()
