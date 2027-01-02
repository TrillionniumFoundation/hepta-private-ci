"""One full read-only comparison of both predeclared gradient candidates."""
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

import independent_graph as algebra

HERE=Path(__file__).resolve().parent
TRAIN=Path('/home/qian-qi/.local/state/wsp-safe-q-gradient-20261204-v1')
FEATURE=Path('/home/qian-qi/.local/state/wsp-train64-features-20261204-v3')
READER=Path('/home/qian-qi/work/wsp-fit53-fixed-reference-20261204-v1')
BINARY=READER/'target/release/fit53-fixed-reference-native-reader'
BINARY_SHA='136cff88894084be49d93dbe04dfc296f7c86a5f8ad5fdd5a67f862793b44adf'
IMPLEMENTATION='67213cb881d05ba45abe67b4384d359c095f91f305aed69e54e414d873dba24b'
MODEL='608e4f54ebf89d85f9778a26034144c6c7cc3f5f8e0b988cbcd9a5ac57dcb937'
REFERENCE='776d8403bf00e8ed36c9b9d64a4826818e8f37c455b6f364b40ecdc87edcb6b7'
TRAIN_RESULT='3bc9b4be1273412e0aa722ddfbb9c1efa0b892c9d7eb762cd24c6b0e64f8274e'
METHODS=('fista','adam')
CAP=256*1024**2
PINS={}


def sha(b):return hashlib.sha256(b).hexdigest()


def encoded(x):return (json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()


def pin(p):
    b=p.read_bytes();return {'path':str(p),'bytes':len(b),'sha256':sha(b)}


def save(p,x):
    b=encoded(x)
    with p.open('xb') as f:f.write(b);f.flush();os.fsync(f.fileno())
    return pin(p)


def read(p):
    e=PINS[str(p)];b=p.read_bytes();assert len(b)==e['bytes'] and sha(b)==e['sha256'],str(p)
    return b


def band(v):return F(v['lo']),F(v['hi'])


def display(v):return {'lo':str(v[0]),'hi':str(v[1]),'display':[float(x) for x in v]}


def baseline_dp(nodes):
    values=[None]*len(nodes)
    for i in sorted(range(len(nodes)),key=lambda j:(nodes[j]['state']['tick'],j),reverse=True):
        values[i]=algebra.action_values(nodes[i],values)[nodes[i]['baseline']]
    return values


def advantage(node,action,baseline_value,values):
    old=node['baseline']
    if action==old:return F(),F()
    if action in (0,4,5) and old in (0,4,5):
        signs={0:0,4:-1,5:1};c=signs[action]-signs[old]
        ends=[c*(2*p-1) for p in node['endpoint']];return min(ends),max(ends)
    q=algebra.action_values(node,values)[action]
    return q[0]-baseline_value[1],q[1]-baseline_value[0]


def pair_dp(nodes,selected,baseline):
    after=[None]*len(nodes);delta=[None]*len(nodes);outside=0
    for i in sorted(range(len(nodes)),key=lambda j:(nodes[j]['state']['tick'],j),reverse=True):
        node=nodes[i];new=selected[i]
        after[i]=algebra.action_values(node,after)[new]
        direct=(after[i][0]-baseline[i][1],after[i][1]-baseline[i][0])
        adv=advantage(node,new,baseline[i],baseline);outside+=adv[0]<0
        if new in (0,4,5):coupled=adv
        else:
            continuation=algebra.propagate(node['edges'][new],delta,False)
            coupled=adv[0]+continuation[0],adv[1]+continuation[1]
        delta[i]=max(direct[0],coupled[0]),min(direct[1],coupled[1])
        assert delta[i][0]<=delta[i][1]
    return after,delta,outside


def compress(p):
    b=p.read_bytes();target=Path(str(p)+'.gz');data=gzip.compress(b,compresslevel=4,mtime=0)
    with target.open('xb') as f:f.write(data);f.flush();os.fsync(f.fileno())
    receipt={'raw_sha256':sha(b),'raw_bytes':len(b),'compressed':pin(target)}
    p.unlink();return receipt,b


def child_limits():
    resource.setrlimit(resource.RLIMIT_AS,(1024**3,)*2)
    resource.setrlimit(resource.RLIMIT_CPU,(35,35))
    resource.setrlimit(resource.RLIMIT_FSIZE,(8*1024**2,)*2)
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))


def prepare():
    result_path=TRAIN/'output/RESULT.json';assert pin(result_path)['sha256']==TRAIN_RESULT
    training=json.loads(result_path.read_bytes());assert training['status']=='COMPLETED_REQUIRES_NATIVE_COMPARISON'
    assert training['inputs_unchanged'] and not training['fresh64_accessed']
    inputs=[pin(result_path),pin(TRAIN/'PLAN.json'),pin(FEATURE/'artifacts/TRAINED_MODEL.json'),
        pin(FEATURE/'artifacts/ENVIRONMENT_REFERENCE.json'),pin(FEATURE/'extraction/RESULT.json'),pin(BINARY),
        pin(READER/'COMPILED_SOURCE_MANIFEST_V1.json')]
    assert inputs[2]['sha256']==MODEL and inputs[3]['sha256']==REFERENCE and inputs[5]['sha256']==BINARY_SHA
    manifest=json.loads((READER/'COMPILED_SOURCE_MANIFEST_V1.json').read_bytes())
    for e in manifest['files']:
        q=pin(READER/e['path']);assert q['bytes']==e['bytes'] and q['sha256']==e['sha256'];inputs.append(q)
    for method in METHODS:
        checked=training['methods'][method]['serialized_exact_check']
        assert checked['eligible_for_readonly_native_comparison'] and checked['budget_exact']
        e=checked['candidate'];assert pin(Path(e['path']))==e;inputs.append(e)
    extraction=json.loads((FEATURE/'extraction/RESULT.json').read_bytes())
    for c in extraction['calls']:
        e=c['response'];assert pin(Path(e['path']))==e;inputs.append(e)
    for i in range(64):inputs.append(pin(FEATURE/f'artifacts/TRAIN64_PUBLIC/train_fit53_{i:04d}_PUBLIC.json'))
    sources=[pin(HERE/name) for name in ('native_compare.py','independent_graph.py','NATIVE_PLAN.md')]
    plan={'schema':'hepta.safe-q.gradient-native-plan.v1','status':'SEALED_BEFORE_ANY_NATIVE_CALL',
        'inputs':inputs,'sources':sources,'methods':list(METHODS),'native_calls':64,
        'worlds_per_candidate':64,'ordered_pairs':[[i,i+1] for i in range(0,64,2)],
        'all_candidates_retained_even_if_margin_failed':True,'new_draws':0,'optimizer_calls':0,
        'fresh64_accessed':False,'evidence_cap_bytes':CAP,'minimum_free_bytes':512*1024**2,
        'overall_wall_seconds':240,'parent_cpu_seconds':180,'memory_bytes':2147483648,
        'candidate_pins':[training['methods'][method]['serialized_exact_check']['candidate'] for method in METHODS]}
    print(json.dumps({'status':plan['status'],'plan':save(HERE/'PLAN.json',plan),'new_native_calls':0}))


def run():
    os.umask(0o077);resource.setrlimit(resource.RLIMIT_CPU,(180,182));resource.setrlimit(resource.RLIMIT_AS,(2*1024**3,)*2)
    cpus=sorted(os.sched_getaffinity(0));os.sched_setaffinity(0,{cpus[min(1,len(cpus)-1)]})
    start,cpu=time.perf_counter(),time.process_time();child_start=resource.getrusage(resource.RUSAGE_CHILDREN)
    out=HERE/'output';out.mkdir(mode=0o700,exist_ok=False)
    raw_plan=(HERE/'PLAN.json').read_bytes();plan=json.loads(raw_plan)
    PINS.update({e['path']:e for e in plan['inputs']+plan['sources']})
    assert len(PINS)==len(plan['inputs'])+len(plan['sources'])
    result={'schema':'hepta.safe-q.matched-native-comparison.v1','status':'RUNNING','plan_sha256':sha(raw_plan),
        'native_calls':0,'new_optimizer_calls':0,'new_draws':0,'fresh64_accessed':False,'methods':{}}
    try:
        for p in PINS:read(Path(p))
        assert shutil.disk_usage(HERE).free>=plan['minimum_free_bytes']
        original=read(FEATURE/'artifacts/TRAINED_MODEL.json').decode();reference=read(FEATURE/'artifacts/ENVIRONMENT_REFERENCE.json').decode()
        evidence_bytes=0
        for method,cpin in zip(METHODS,plan['candidate_pins']):
            directory=out/method;directory.mkdir();candidate=read(Path(cpin['path'])).decode();network=json.loads(candidate)['network']
            calls=[];worlds=[]
            result['methods'][method]={'calls':calls,'worlds':worlds}
            for first in range(0,64,2):
                assert time.perf_counter()-start<240
                assert evidence_bytes+32*1024**2<CAP and shutil.disk_usage(HERE).free>32*1024**2
                public=[]
                for i in (first,first+1):
                    b=read(FEATURE/f'artifacts/TRAIN64_PUBLIC/train_fit53_{i:04d}_PUBLIC.json');public.append({'public_json':b.decode(),'expected_public_sha256':sha(b)})
                request={'profile':'hepta.joint-renewal.fit53-fixed-reference-policy-delta-guard.v1',
                    'expected_implementation_sha256':IMPLEMENTATION,'original_json':original,'expected_original_sha256':MODEL,
                    'candidate_json':candidate,'expected_candidate_sha256':cpin['sha256'],
                    'environment_reference_json':reference,'expected_environment_reference_sha256':REFERENCE,'worlds':public}
                request_raw=encoded(request);stem=directory/f'{first:02d}'
                req=Path(str(stem)+'.request.json');res=Path(str(stem)+'.response.json');err=Path(str(stem)+'.stderr')
                with req.open('xb') as f:f.write(request_raw)
                save(Path(str(stem)+'.STARTED.json'),{'request_sha256':sha(request_raw),'candidate_sha256':cpin['sha256'],'ordinals':[first,first+1]})
                with req.open('rb') as stdin,res.open('xb') as stdout,err.open('xb') as stderr:
                    proc=subprocess.Popen([str(BINARY)],stdin=stdin,stdout=stdout,stderr=stderr,start_new_session=True,preexec_fn=child_limits)
                    result['native_calls']+=1
                    try:code=proc.wait(timeout=min(40.,max(.1,240.-(time.perf_counter()-start))))
                    except BaseException:
                        os.killpg(proc.pid,signal.SIGKILL);proc.wait();raise
                qr,_=compress(req);rr,response_raw=compress(res)
                call={'ordinals':[first,first+1],'request':qr,'response':rr,'stderr':pin(err),'exit_code':code,'child_reaped':True}
                calls.append(call);assert code==0
                evidence_bytes+=qr['compressed']['bytes']+rr['compressed']['bytes']+err.stat().st_size
                response=json.loads(response_raw)
                assert response['request_sha256']==sha(request_raw) and response['source_identity']['implementation_sha256']==IMPLEMENTATION
                assert response['original_sha256']==MODEL and response['candidate_sha256']==cpin['sha256'] and response['environment_reference_sha256']==REFERENCE
                assert response['quality']['complete_requested_cohort_evaluated'] and len(response['worlds'])==len(response['quality']['worlds'])==2
                old=json.loads(gzip.decompress(read(FEATURE/f'extraction/{first:02d}.response.json.gz')))
                for pos,(world,prior,quality) in enumerate(zip(response['worlds'],old['worlds'],response['quality']['worlds'])):
                    assert world['public_sha256']==public[pos]['expected_public_sha256']==quality['public_sha256']
                    assert world['environment_graph_sha256']==prior['environment_graph_sha256']==quality['environment_graph_sha256']
                    assert len(world['rows'])==len(prior['rows'])==quality['states_enumerated']==quality['states_checked']
                    nodes=algebra.graph(prior['rows']);selected=[]
                    for i,(row,previous) in enumerate(zip(world['rows'],prior['rows'])):
                        for key in ('native_state_index','state','legal','baseline_action','baseline_scores_f64_le_hex','reference_endpoint_f64_le_hex','branches'):
                            assert row[key]==previous[key],key
                        scores=struct.unpack('<6d',bytes.fromhex(row['candidate_scores_f64_le_hex']))
                        before=struct.unpack('<6d',bytes.fromhex(row['baseline_scores_f64_le_hex']))
                        assert all(struct.pack('<d',scores[a])==struct.pack('<d',before[a]) for a in (0,4,5))
                        hidden=struct.unpack('<48d',bytes.fromhex(previous['feature_hidden_f64_le_hex']))
                        for a in range(3):
                            total=0.
                            for w,h in zip(network['w2'][a],hidden):total=total+w*h
                            total+=network['b2'][a]
                            assert struct.pack('<d',total)==struct.pack('<d',scores[a+1])
                        chosen=max((a for a in range(6) if row['legal'][a]),key=lambda a:(scores[a],-a))
                        assert chosen==row['candidate_action'];selected.append(chosen)
                    baseline=baseline_dp(nodes);after,delta,outside=pair_dp(nodes,selected,baseline)
                    native=band(quality['root_gross_gain']);independent=delta[0]
                    assert native[0]<=independent[0]<=independent[1]<=native[1]
                    negative=sum(hi<0 for lo,hi in delta);unresolved=sum(lo<0<=hi for lo,hi in delta)
                    if quality['accepted']:assert negative==unresolved==0
                    changed_actions=sum(a!=n['baseline'] for a,n in zip(selected,nodes))
                    assert changed_actions==quality['changed_actions']
                    worlds.append({'ordinal':first+pos,'states':len(nodes),'changed_actions':changed_actions,
                        'native':quality,'independent_root_gain':display(independent),'independent_negative_states':negative,
                        'independent_unresolved_states':unresolved,'actions_outside_baseline_certified_safe_set':outside,
                        'baseline_root_value':display(baseline[0]),'candidate_root_value':display(after[0])})
                print(json.dumps({'method':method,'worlds':len(worlds),'native_calls':result['native_calls']}),flush=True)
            assert len(worlds)==64 and sum(w['states'] for w in worlds)==29215
            native_mean=tuple(sum((F(w['native']['root_gross_gain'][key]) for w in worlds),F())/64 for key in ('lo','hi'))
            indie_mean=tuple(sum((F(w['independent_root_gain'][key]) for w in worlds),F())/64 for key in ('lo','hi'))
            result['methods'][method]['summary']={'native_mean_root_gain':display(native_mean),'independent_mean_root_gain':display(indie_mean),
                'native_negative_states':sum(w['native']['certified_negative_states'] for w in worlds),
                'native_unresolved_states':sum(w['native']['unresolved_states'] for w in worlds),
                'independent_negative_states':sum(w['independent_negative_states'] for w in worlds),
                'independent_unresolved_states':sum(w['independent_unresolved_states'] for w in worlds),
                'changed_actions':sum(w['changed_actions'] for w in worlds),
                'actions_outside_baseline_certified_safe_set':sum(w['actions_outside_baseline_certified_safe_set'] for w in worlds),
                'all_state_retention':all(w['native']['accepted'] and w['independent_negative_states']==w['independent_unresolved_states']==0 for w in worlds),
                'positive_roots':sum(F(w['independent_root_gain']['lo'])>0 for w in worlds),
                'negative_roots':sum(F(w['independent_root_gain']['hi'])<0 for w in worlds)}
        assert result['native_calls']==64;result['status']='COMPLETE_BOTH_CANDIDATES_RETAINED'
    except BaseException as error:result.update(status='FAIL',error=repr(error),traceback=traceback.format_exc())
    finally:
        try:
            for p in PINS:read(Path(p))
            result['inputs_unchanged']=True
        except BaseException as error:result.update(status='FAIL_INPUT_RECHECK',inputs_unchanged=False,input_error=repr(error))
        child=resource.getrusage(resource.RUSAGE_CHILDREN)
        result.update(wall_seconds=time.perf_counter()-start,parent_cpu_seconds=time.process_time()-cpu,
            child_cpu_seconds=child.ru_utime+child.ru_stime-child_start.ru_utime-child_start.ru_stime,
            independent_graph_checks=sum(algebra.COUNTS.values()),peak_parent_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
        receipt=save(out/'RESULT.json',result)
        print(json.dumps({'status':result['status'],'receipt':receipt,'native_calls':result['native_calls'],
            'summaries':{m:r.get('summary') for m,r in result['methods'].items()},'error':result.get('error'),'wall_seconds':result['wall_seconds']}),flush=True)
    if result['status'].startswith('FAIL'):raise SystemExit(2)


if __name__=='__main__':
    if sys.argv[1:]==['--prepare']:prepare()
    else:assert not sys.argv[1:];run()
