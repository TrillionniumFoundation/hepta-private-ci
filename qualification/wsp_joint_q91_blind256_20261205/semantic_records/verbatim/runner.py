"""One presealed draw and one complete blind native evaluation, no fitting."""
from fractions import Fraction as F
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
import sys
import time
import traceback

import qualified_sampler as sampler
import qualified_dp as dp
import statistics as stats
import independent_ndu as ndu
import model_guard

HERE=Path(__file__).resolve().parent
FEATURE=Path('/home/qian-qi/.local/state/wsp-train64-features-20261204-v3')
READER=Path('/home/qian-qi/work/wsp-fit53-fixed-reference-20261204-v1')
BINARY=READER/'target/release/fit53-fixed-reference-native-reader'
FBINARY=FEATURE/'build/target/release/fit53-fixed-reference-native-reader'
MODEL='608e4f54ebf89d85f9778a26034144c6c7cc3f5f8e0b988cbcd9a5ac57dcb937'
REFERENCE='776d8403bf00e8ed36c9b9d64a4826818e8f37c455b6f364b40ecdc87edcb6b7'
IMPL='67213cb881d05ba45abe67b4384d359c095f91f305aed69e54e414d873dba24b'
FIMPL='052673d78d67935a838974e5716b99763188de4f244746ad9a9d17fa4d2ebeb1'
NDU_READER=Path('/home/qian-qi/work/wsp-fit53-reference-ndu-20261205-v3')
NDU_BINARY=NDU_READER/'target/release/fit53-fixed-reference-ndu-reader'
NDU_IMPL='6fcf62b29e6d1e45a95af1aa83b261af86c12f76e78d83b472de6e06e14d6a6d'
MODEL_DEFINITION=json.loads((HERE/'inputs/FROZEN_MODELS.json').read_bytes())
MODELS={label:(MODEL_DEFINITION['candidates'][label]['path'],MODEL_DEFINITION['candidates'][label]['sha256']) for label in stats.LABELS}
NAMESPACE='hepta-joint-q91-blind256-20261205/v1'
COUNT=128
CAP=2*1024**3
PINS={}


def sha(b):return hashlib.sha256(b).hexdigest()
def enc(x):return (json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
def pin(p):
    b=p.read_bytes();return {'path':str(p),'bytes':len(b),'sha256':sha(b)}
def save(p,x):
    b=enc(x)
    with p.open('xb') as f:f.write(b);f.flush();os.fsync(f.fileno())
    return pin(p)
def read(p):
    e=PINS[str(p)];b=p.read_bytes();assert len(b)==e['bytes'] and sha(b)==e['sha256'],str(p)
    return b
def load_plan():
    raw=(HERE/'EXECUTION_PLAN.json').read_bytes();p=json.loads(raw)
    PINS.update({e['path']:e for e in p['inputs']+p['sources']})
    assert len(PINS)==len(p['inputs'])+len(p['sources'])
    for name in PINS:read(Path(name))
    return raw,p
def protected(x):
    x=json.loads(x);n=x['network']
    for i in range(3):n['w2'][i]=[0]*48;n['b2'][i]=0
    return enc(x)


def prepare():
    os.umask(0o077)
    assert MODEL_DEFINITION['status']=='FROZEN_BEFORE_NEW_ENTROPY'
    assert MODELS['joint_q91'][1]=='1baf14262fae5adb2bfdbfe4e8dca6332492b644612ac4f97cf29fd1b6ed1ead'
    assert MODELS['linear_q79'][1]=='325a1392ac45edc45319a6640c38d3257ecba695388550850fb529d6a618d747'
    built_path=FEATURE/'build/BUILD_RESULT.json';built=json.loads(built_path.read_bytes())
    assert built['status']=='PASS' and built['source_identity']['implementation_sha256']==FIMPL
    assert pin(FBINARY)==built['binary']
    assert pin(FBINARY)['sha256']=='3f17104e25ecdf9da3b4e1d81eba08fcd3c3a64ea4c28077f44241db3a7f8c34'
    assert pin(BINARY)['sha256']=='136cff88894084be49d93dbe04dfc296f7c86a5f8ad5fdd5a67f862793b44adf'
    inputs=[pin(FEATURE/'artifacts/TRAINED_MODEL.json'),pin(FEATURE/'artifacts/ENVIRONMENT_REFERENCE.json'),pin(built_path),pin(FBINARY),pin(BINARY),pin(READER/'COMPILED_SOURCE_MANIFEST_V1.json')]
    assert inputs[0]['sha256']==MODEL and inputs[1]['sha256']==REFERENCE
    original=(FEATURE/'artifacts/TRAINED_MODEL.json').read_bytes()
    for e in built['source_identity']['files']:
        p=FEATURE/'reader-stage'/e['path'];a=pin(p);assert a['bytes']==e['bytes'] and a['sha256']==e['sha256'];inputs.append(a)
    manifest=json.loads((READER/'COMPILED_SOURCE_MANIFEST_V1.json').read_bytes())
    for e in manifest['files']:
        p=READER/e['path'];a=pin(p);assert a['bytes']==e['bytes'] and a['sha256']==e['sha256'];inputs.append(a)
    ndu_manifest_path=NDU_READER/'COMPILED_SOURCE_MANIFEST_V3.json'
    assert pin(ndu_manifest_path)['sha256']=='aafc6ced73ca7f188530164a51dbde70d9ef5f6af61f8f38128546358053312b'
    assert pin(NDU_BINARY)['sha256']=='30f2a4bc91f68b8d819489cd92bbb3014f84fd864849e5e9dbdb7cf81028729b'
    inputs.extend((pin(ndu_manifest_path),pin(NDU_BINARY),pin(HERE/'inputs/FROZEN_MODELS.json')))
    for rel,expected in sorted(json.loads(ndu_manifest_path.read_bytes()).items()):
        observed=pin(NDU_READER/rel)
        assert observed['bytes']==expected['bytes'] and observed['sha256']==expected['sha256']
        inputs.append(observed)
    for e in MODEL_DEFINITION['qualification_pins']:
        observed=pin(Path(e['path']));assert observed==e;inputs.append(observed)
    parameter_admission={}
    for label,(path,digest) in MODELS.items():
        p=Path(path);a=pin(p);assert a['sha256']==digest
        parameter_admission[label]=model_guard.admit(original,p.read_bytes())
        assert protected(p.read_bytes())==protected(original)
        inputs.append(a)
    protocol=HERE/'inputs/protocol.json';known_path=HERE/'inputs/known_history.json';old_path=HERE/'inputs/previous_exposed64.json'
    assert pin(protocol)['sha256']=='1c6ffc51d8d9df8f57bb350dd9d80a264b889a14882da553c63e60c547a18606'
    assert pin(known_path)['sha256']=='69afe89f4e2106ef4418d7dfbb8ecadcdcdf412fb99e514947e753d4965b1ecc'
    assert pin(old_path)['sha256']=='599cfb05beb8bd2d667d048ed68304d9cabe7e7b29a3097bede1d51ddd201b26'
    inputs.extend(map(pin,(protocol,known_path,old_path)))
    inputs.extend(pin(HERE/'inputs'/name) for name in ('CHARGE_BOUND_V1.json','charge_bound.py','charge_proof_semantic_source.rs','charge_proof_joint_task.py'))
    bound=json.loads((HERE/'inputs/CHARGE_BOUND_V1.json').read_bytes())
    assert pin(HERE/'inputs/charge_proof_semantic_source.rs')['sha256']==bound['source_semantic_lib_sha256']
    assert pin(HERE/'inputs/charge_proof_joint_task.py')['sha256']==bound['original_joint_task_sha256']
    for domain in stats.DOMAINS:
        c=bound['domains'][domain];assert c['verified']
        assert F(int(c['fixed_cap']['numerator']),int(c['fixed_cap']['denominator']))==stats.CAP[domain]
    known=set(json.loads(known_path.read_bytes()));assert len(known)==17076
    previous=json.loads(old_path.read_bytes());assert len(previous['worlds'])==64
    for w in previous['worlds']:
        h=sampler.schedule_hash(w['public']);assert h==w['schedule13_sha256'];known.add(h)
    old256_path=HERE/'inputs/previous_exposed256.json'
    assert pin(old256_path)['sha256']=='bf3dbaa6baa3a323d7542f3acdbbdead139dfabbefaa0b720b6151fbad3cd604'
    old256=json.loads(old256_path.read_bytes());assert len(old256['worlds'])==256
    inputs.append(pin(old256_path))
    for w in old256['worlds']:
        h=sampler.schedule_hash(w['public']);assert h==w['schedule13_sha256'] and h not in known;known.add(h)
    for i in range(64):
        p=FEATURE/f'artifacts/TRAIN64_PUBLIC/train_fit53_{i:04d}_PUBLIC.json';inputs.append(pin(p));known.add(sampler.schedule_hash(json.loads(p.read_bytes())))
    sources=[pin(HERE/n) for n in ('runner.py','statistics.py','PLAN.md','qualified_sampler.py','qualified_dp.py','independent_graph.py','CONTROL_RESULT.json','controls.py','independent_ndu.py','model_guard.py')]
    assert sources[3]['sha256']=='a4e1cb596051b653767e4b7936306f4544ddd2b87de542a7d0f96ecaac6a61c7'
    plan={'schema':'hepta.joint-q91.blind256.execution-plan.v1','status':'SEALED_BEFORE_ENTROPY',
          'inputs':inputs,'sources':sources,'models':MODELS,'model_order':list(stats.LABELS),'parameter_admission':parameter_admission,
          'worlds_per_domain':COUNT,'feature_calls':128,'policy_calls':512,'ndu_calls':512,'namespace':NAMESPACE,
          'excluded_schedule13':sorted(known),'excluded_count':len(known),'statistics':stats.constants(len(known)),
          'new_fits':0,'candidate_selection':False,'minimum_free_bytes':4*1024**3,'evidence_cap_bytes':CAP,
          'parent_cpu_seconds':1200,'wall_seconds':1500,'parent_memory_bytes':2*1024**3}
    assert len(known)==17396
    assert len({e['path'] for e in inputs+sources})==len(inputs)+len(sources)
    print(json.dumps({'status':plan['status'],'plan':save(HERE/'EXECUTION_PLAN.json',plan),'known_count':len(known),'entropy_calls':0,'model_calls':0}),flush=True)


def draw():
    raw,plan=load_plan();assert shutil.disk_usage(HERE).free>=plan['minimum_free_bytes']
    protocol=json.loads(read(HERE/'inputs/protocol.json'));known=set(plan['excluded_schedule13'])
    sampler.NAMESPACE=NAMESPACE
    out=HERE/'draw';out.mkdir(mode=0o700,exist_ok=False)
    save(out/'STARTED.json',{'plan_sha256':sha(raw),'started_unix_ns':time.time_ns(),'requested':256,'model_calls':0})
    sampler.sync_directory(out)
    worlds=[];chosen=set();requests=0
    try:
        with (out/'ENTROPY.jsonl').open('xb') as f:
            for domain in stats.DOMAINS:
                n=sampler.support_size(protocol,domain);assert n==3*(48 if domain=='iid' else 72)**6
                cutoff=(1<<256)-((1<<256)%n);ordinal=0
                while ordinal<COUNT:
                    assert requests<4096
                    entropy=os.urandom(32);request= requests;requests+=1
                    sampler.append_record(f,{'kind':'entropy','request':request,'domain':domain,'hex':entropy.hex()})
                    x=int.from_bytes(entropy,'little')
                    if x>=cutoff:sampler.append_record(f,{'kind':'decision','request':request,'reason':'modulo_tail'});continue
                    rank=x%n;public=sampler.decode_rank(rank,protocol,domain,ordinal);h=sampler.schedule_hash(public)
                    reason='known_history' if h in known else 'duplicate' if h in chosen else 'accepted'
                    sampler.append_record(f,{'kind':'decision','request':request,'rank':rank,'schedule13_sha256':h,'reason':reason,'domain':domain,'ordinal':ordinal})
                    if reason=='accepted':
                        b=enc(public);worlds.append({'domain':domain,'ordinal':ordinal,'entropy_request':request,'rank':rank,
                            'schedule13_sha256':h,'public_sha256':sha(b),'public':public});chosen.add(h);ordinal+=1
        assert len(worlds)==len(chosen)==256 and chosen.isdisjoint(known)
        assert load_plan()[0]==raw
        schedules=save(out/'SCHEDULES.json',{'schema':'hepta.joint-q91.blind256.schedules.v1','plan_sha256':sha(raw),'worlds':worlds})
        result={'status':'COMPLETE_ONE_DRAW','plan_sha256':sha(raw),'schedules':schedules,'entropy':pin(out/'ENTROPY.jsonl'),
            'entropy_requests':requests,'known_excluded':len(known),'all_known_history_excluded':True,'missing512_exclusion_proven':False,
            'model_calls':0,'optimizer_calls':0,'finished_unix_ns':time.time_ns()}
        receipt=save(out/'RESULT.json',result);sampler.sync_directory(out);print(json.dumps({'status':result['status'],'receipt':receipt,'schedules':schedules}),flush=True)
    except BaseException as error:
        save(out/'FAILED.json',{'error':repr(error),'entropy_requests':requests,'partial_worlds':worlds,'redraw_forbidden':True});raise


def child_limits():
    resource.setrlimit(resource.RLIMIT_AS,(1024**3,)*2)
    resource.setrlimit(resource.RLIMIT_CPU,(35,36))
    resource.setrlimit(resource.RLIMIT_FSIZE,(16*1024**2,)*2)
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))


def do_call(binary,request,stem,result,deadline):
    assert time.perf_counter()<deadline
    used=sum(p.stat().st_size for p in (HERE/'evaluation').iterdir() if p.is_file())
    assert used+128*1024**2<CAP and shutil.disk_usage(HERE).free>128*1024**2
    read(binary)
    raw=enc(request);assert len(raw)<=4*1024**2
    req=Path(str(stem)+'.request.json');res=Path(str(stem)+'.response.json');err=Path(str(stem)+'.stderr')
    with req.open('xb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
    save(Path(str(stem)+'.STARTED.json'),{'request_sha256':sha(raw),'candidate_sha256':request['expected_candidate_sha256'],'started_unix_ns':time.time_ns()})
    with req.open('rb') as stdin,res.open('xb') as stdout,err.open('xb') as stderr:
        proc=subprocess.Popen([str(binary)],stdin=stdin,stdout=stdout,stderr=stderr,start_new_session=True,preexec_fn=child_limits)
        result['feature_calls' if binary==FBINARY else 'ndu_calls' if binary==NDU_BINARY else 'policy_calls']+=1
        try:code=proc.wait(timeout=min(40.,max(.01,deadline-time.perf_counter())))
        finally:
            if proc.poll() is None:os.killpg(proc.pid,signal.SIGKILL);proc.wait()
            stdout.flush();os.fsync(stdout.fileno());stderr.flush();os.fsync(stderr.fileno())
    qr,_=dp.compress(req);rr,raw_response=dp.compress(res)
    record={'kind':'feature' if binary==FBINARY else 'ndu' if binary==NDU_BINARY else 'linear','request':qr,'response':rr,'stderr':pin(err),'exit_code':code,'child_reaped':True}
    result['calls'].append(record);save(Path(str(stem)+'.CALL.json'),record);assert code==0
    response=json.loads(raw_response)
    assert response['request_sha256']==sha(raw) and response['profile']==request['profile']
    assert response['source_identity']['implementation_sha256']==request['expected_implementation_sha256']
    for k in ('original','candidate','environment_reference'):assert response[k+'_sha256']==request['expected_'+k+'_sha256']
    assert response['quality']['complete_requested_cohort_evaluated']
    assert len(response['quality']['worlds'])==2
    if binary!=NDU_BINARY:
        assert len(response['worlds'])==2 and not response['artifacts_published']
    else:
        q=response['quality']
        assert q['worlds_requested']==q['worlds_checked']==2
        assert q['full_requested_cohort_qualified']==q['accepted']
    for flag in ('production_eligible','effect_authorized','incumbent_adoption','actual_priced_net_claimed'):assert not response[flag]
    return response


def check_world(world,quality,prior,public,network,nodes,baseline):
    assert world['public_sha256']==quality['public_sha256']==public['public_sha256']
    assert world['environment_graph_sha256']==quality['environment_graph_sha256']==prior['environment_graph_sha256']
    assert len(world['rows'])==len(prior['rows'])==quality['states_checked']==quality['states_enumerated']
    selected=[]
    for row,old in zip(world['rows'],prior['rows']):
        for key in ('native_state_index','state','legal','baseline_action','baseline_scores_f64_le_hex','reference_endpoint_f64_le_hex','branches'):assert row[key]==old[key]
        scores=struct.unpack('<6d',bytes.fromhex(row['candidate_scores_f64_le_hex']))
        before=struct.unpack('<6d',bytes.fromhex(row['baseline_scores_f64_le_hex']))
        assert all(struct.pack('<d',scores[a])==struct.pack('<d',before[a]) for a in (0,4,5))
        hidden=struct.unpack('<48d',bytes.fromhex(old['feature_hidden_f64_le_hex']))
        for a in range(3):
            total=0.
            for w,h in zip(network['w2'][a],hidden):total=total+w*h
            total+=network['b2'][a];assert struct.pack('<d',total)==struct.pack('<d',scores[a+1])
        chosen=max((a for a in range(6) if row['legal'][a]),key=lambda a:(scores[a],-a))
        assert chosen==row['candidate_action'];selected.append(chosen)
    after,delta,outside=dp.pair_dp(nodes,selected,baseline);nlo,nhi=dp.band(quality['root_gross_gain'])
    assert nlo<=delta[0][0]<=delta[0][1]<=nhi
    negative=sum(hi<0 for lo,hi in delta);unresolved=sum(lo<0<=hi for lo,hi in delta)
    changed=sum(a!=n['baseline'] for a,n in zip(selected,nodes));assert changed==quality['changed_actions']
    if quality['accepted']:assert negative==unresolved==0
    return {'states':len(world['rows']),'native':quality,'independent_gain':stats.band(*delta[0]),'independent_root_value':stats.band(*after[0]),
            'negative_states':negative,'unresolved_states':unresolved,'changed_actions':changed,'actions_outside_baseline_safe_set':outside,
            'all_state_retention':quality['accepted'] and negative==unresolved==0}


def run(expected_draw_sha):
    raw,plan=load_plan();assert shutil.disk_usage(HERE).free>=plan['minimum_free_bytes']
    draw_result_raw=(HERE/'draw/RESULT.json').read_bytes();assert sha(draw_result_raw)==expected_draw_sha
    draw_result=json.loads(draw_result_raw);assert draw_result['status']=='COMPLETE_ONE_DRAW' and draw_result['plan_sha256']==sha(raw)
    schedules_raw=(HERE/'draw/SCHEDULES.json').read_bytes();assert sha(schedules_raw)==draw_result['schedules']['sha256']
    entropy_pin=pin(HERE/'draw/ENTROPY.jsonl');assert entropy_pin==draw_result['entropy']
    schedule=json.loads(schedules_raw);worlds=schedule['worlds'];assert len(worlds)==256 and schedule['plan_sha256']==sha(raw)
    assert [(w['domain'],w['ordinal']) for w in worlds]==[(d,i) for d in stats.DOMAINS for i in range(COUNT)]
    for w in worlds:assert sha(enc(w['public']))==w['public_sha256'] and sampler.schedule_hash(w['public'])==w['schedule13_sha256']
    out=HERE/'evaluation';out.mkdir(mode=0o700,exist_ok=False)
    binding={'plan_sha256':sha(raw),'draw_result':pin(HERE/'draw/RESULT.json'),
             'entropy':entropy_pin,'schedules':pin(HERE/'draw/SCHEDULES.json'),'feature_calls':0,'policy_calls':0,'ndu_calls':0}
    save(out/'PRE_FORWARD_BINDING.json',binding)
    os.umask(0o077);resource.setrlimit(resource.RLIMIT_AS,(2*1024**3,)*2);resource.setrlimit(resource.RLIMIT_CPU,(1200,1230))
    cpus=sorted(os.sched_getaffinity(0));os.sched_setaffinity(0,{cpus[min(1,len(cpus)-1)]})
    def timeout(sig,frame):raise TimeoutError('fixed blind evaluation budget expired')
    signal.signal(signal.SIGALRM,timeout);signal.signal(signal.SIGXCPU,timeout);signal.setitimer(signal.ITIMER_REAL,1500)
    start,cpu=time.perf_counter(),time.process_time();child=resource.getrusage(resource.RUSAGE_CHILDREN);deadline=start+1500;ndu_deadline=time.monotonic()+1500
    result={'schema':'hepta.joint-q91.blind256.native-result.v1','status':'RUNNING','plan_sha256':sha(raw),'schedules_sha256':sha(schedules_raw),
            'draw_binding':binding,'feature_calls':0,'policy_calls':0,'ndu_calls':0,'optimizer_calls':0,'new_draws':0,'candidate_selection':False,'calls':[],'worlds':[]}
    try:
        original=read(FEATURE/'artifacts/TRAINED_MODEL.json').decode();reference=read(FEATURE/'artifacts/ENVIRONMENT_REFERENCE.json').decode()
        candidates={m:read(Path(path)).decode() for m,(path,digest) in MODELS.items()}
        networks={m:json.loads(b)['network'] for m,b in candidates.items()}
        common={'original_json':original,'expected_original_sha256':MODEL,'environment_reference_json':reference,'expected_environment_reference_sha256':REFERENCE}
        for first in range(0,256,2):
            public=worlds[first:first+2];request_worlds=[{'public_json':enc(w['public']).decode(),'expected_public_sha256':w['public_sha256']} for w in public]
            request={**common,'profile':'hepta.fit53-train64-feature-reader.v1','expected_implementation_sha256':FIMPL,
                     'candidate_json':original,'expected_candidate_sha256':MODEL,'worlds':request_worlds}
            features=do_call(FBINARY,request,out/f'{first:03d}_features',result,deadline)
            nodes=[];baselines=[];records=[]
            for pos,w in enumerate(public):
                native=features['worlds'][pos];assert native['public_sha256']==w['public_sha256'] and 0<len(native['rows'])<=20000
                graph=dp.algebra.graph(native['rows']);nodes.append(graph);value=dp.baseline_dp(graph);baselines.append(value)
                records.append({'domain':w['domain'],'ordinal':w['ordinal'],'public_sha256':w['public_sha256'],'schedule13_sha256':w['schedule13_sha256'],
                                'states':len(graph),'baseline_root_value':stats.band(*value[0]),'models':{}})
            for label in stats.LABELS:
                request={**common,'profile':'hepta.joint-renewal.fit53-fixed-reference-policy-delta-guard.v1','expected_implementation_sha256':IMPL,
                    'candidate_json':candidates[label],'expected_candidate_sha256':MODELS[label][1],'worlds':request_worlds}
                response=do_call(BINARY,request,out/f'{first:03d}_{label}',result,deadline)
                nrequest={**request,'profile':'hepta.joint-renewal.fit53-fixed-reference-cost-only-ndu-guard.v1',
                          'expected_implementation_sha256':NDU_IMPL}
                nresponse=do_call(NDU_BINARY,nrequest,out/f'{first:03d}_{label}_ndu',result,deadline)
                pair_bands=[];pair_all=True
                for pos,w in enumerate(public):
                    linear=check_world(response['worlds'][pos],response['quality']['worlds'][pos],features['worlds'][pos],w,networks[label],nodes[pos],baselines[pos])
                    nquality=nresponse['quality']['worlds'][pos]
                    nverified,ngain=ndu.evaluate(response['worlds'][pos],nquality,ndu_deadline)
                    assert nquality['public_sha256']==w['public_sha256']
                    signs=nverified['all_augmented_states']
                    nrecord={'states':nverified['augmented_states'],'native':nquality,'independent':nverified,
                             'independent_gain':stats.band(*ngain),'changed_actions':linear['changed_actions'],
                             'negative_states':signs['strict_negative'],'unresolved_states':signs['unresolved'],
                             'all_state_retention':signs['all_nonnegative']}
                    records[pos]['models'][label]={'linear':linear,'ndu':nrecord}
                    pair_bands.append(ngain);pair_all=pair_all and signs['all_nonnegative']
                pair_mean=tuple(sum(v[j] for v in pair_bands)/2 for j in (0,1))
                assert ndu.exact_band(nresponse['quality']['uniform_cohort_mean_cost_only_ndu_gain'])==pair_mean
                assert nresponse['quality']['all_augmented_state_cost_only_ndu_noninferiority']==pair_all
                assert nresponse['quality']['accepted']==(pair_all and pair_mean[0]>0)
            result['worlds'].extend(records)
            print(json.dumps({'completed_worlds':len(result['worlds']),'feature_calls':result['feature_calls'],'policy_calls':result['policy_calls']}),flush=True)
        assert result['feature_calls']==128 and result['policy_calls']==512 and result['ndu_calls']==512 and len(result['worlds'])==256
        result['statistics']=stats.summarize(result['worlds'],plan['excluded_count']);result['status']='COMPLETE_ALL_FIXED_CANDIDATES_AND_WORLDS'
    except BaseException as error:result.update(status='FAIL_PARTIAL_NO_POPULATION_CLAIM',error=repr(error),traceback=traceback.format_exc())
    finally:
        signal.setitimer(signal.ITIMER_REAL,0)
        try:
            assert (HERE/'EXECUTION_PLAN.json').read_bytes()==raw
            for p in PINS:read(Path(p))
            assert (HERE/'draw/SCHEDULES.json').read_bytes()==schedules_raw
            assert (HERE/'draw/RESULT.json').read_bytes()==draw_result_raw
            assert pin(HERE/'draw/ENTROPY.jsonl')==entropy_pin
            result['inputs_unchanged']=True
        except BaseException as error:result.update(status='FAIL_INPUT_RECHECK',input_error=repr(error),inputs_unchanged=False)
        endchild=resource.getrusage(resource.RUSAGE_CHILDREN)
        result.update(wall_seconds=time.perf_counter()-start,parent_cpu_seconds=time.process_time()-cpu,
                      child_cpu_seconds=endchild.ru_utime+endchild.ru_stime-child.ru_utime-child.ru_stime,
                      independent_graph_checks=sum(dp.algebra.COUNTS.values()),peak_parent_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
        result['evidence_bytes_before_result']=sum(p.stat().st_size for p in out.iterdir() if p.is_file())
        assert result['evidence_bytes_before_result']+len(enc(result))<=CAP,'complete result would exceed frozen evidence cap'
        receipt=save(out/'RESULT.json',result)
        print(json.dumps({'status':result['status'],'receipt':receipt,'feature_calls':result['feature_calls'],'policy_calls':result['policy_calls'],
                          'ndu_calls':result['ndu_calls'],'wall_seconds':result['wall_seconds'],'statistics':result.get('statistics'),'error':result.get('error')}),flush=True)
    if result['status'].startswith('FAIL'):raise SystemExit(2)


if __name__=='__main__':
    if len(sys.argv)==3 and sys.argv[1]=='run':run(sys.argv[2])
    else:
        assert len(sys.argv)==2
        {'prepare':prepare,'draw':draw}[sys.argv[1]]()
