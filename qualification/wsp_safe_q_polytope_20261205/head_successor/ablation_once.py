"""Six fixed masks: repair cached pair indexing; reuse two native results."""
from fractions import Fraction as F
from datetime import datetime, timezone
import copy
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
COMPILED=Path('/home/qian-qi/.local/state/wsp-train64-safe-action-q-20261204-v1')
FULL_NATIVE=Path('/home/qian-qi/.local/state/wsp-train64-safe-action-native-20261204-v1')
FEATURE=Path('/home/qian-qi/.local/state/wsp-train64-features-20261204-v3')
READER=Path('/home/qian-qi/work/wsp-fit53-fixed-reference-20261204-v1')
BINARY=READER/'target/release/fit53-fixed-reference-native-reader'
BINARY_SHA='136cff88894084be49d93dbe04dfc296f7c86a5f8ad5fdd5a67f862793b44adf'
IMPLEMENTATION='67213cb881d05ba45abe67b4384d359c095f91f305aed69e54e414d873dba24b'
MODEL='608e4f54ebf89d85f9778a26034144c6c7cc3f5f8e0b988cbcd9a5ac57dcb937'
REFERENCE='776d8403bf00e8ed36c9b9d64a4826818e8f37c455b6f364b40ecdc87edcb6b7'
FULL_MODEL='325a1392ac45edc45319a6640c38d3257ecba695388550850fb529d6a618d747'
METHODS=('wait_only','read_only','repair_only','without_wait','without_read','without_repair')
HEADS=((0,),(1,),(2,),(1,2),(0,2),(0,1))
EXPECTED_CHANGED=(40,29,10,39,50,69)
CAP=768*1024**2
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


def word_list(model):
    n=model['network']; values=[x for row in n['w1'] for x in row]+n['b1']+[x for row in n['w2'] for x in row]+n['b2']
    assert len(values)==4324
    return [struct.pack('<d',x) for x in values]


def prepare():
    os.umask(0o077)
    source_raw=(HERE/'SOURCE_PLAN.json').read_bytes(); source_plan=json.loads(source_raw)
    PINS.update({p['path']:p for p in source_plan['inputs']+source_plan['sources']})
    assert len(PINS)==len(source_plan['inputs'])+len(source_plan['sources'])
    for path in PINS:read(Path(path))
    original_raw=read(FEATURE/'artifacts/TRAINED_MODEL.json')
    full_raw=read(COMPILED/'output/PROPOSAL_MODEL.json')
    assert sha(original_raw)==MODEL and sha(full_raw)==FULL_MODEL
    original=json.loads(original_raw);full=json.loads(full_raw)
    old_words=word_list(original);full_words=word_list(full)
    changed=[i for i in range(4324) if old_words[i]!=full_words[i]]
    allowed=set(range(4128,4272))|{4320,4321,4322}
    assert len(changed)==79 and set(changed)<=allowed
    old_result=json.loads(read(FULL_NATIVE/'output/RESULT.json'))
    assert old_result['native_quality_qualified'] and old_result['candidate_sha256']==FULL_MODEL
    model_dir=HERE/'models';model_dir.mkdir(mode=0o700,exist_ok=False)
    inputs=list(source_plan['inputs']); candidates=[];mask_rows=[]
    for name,heads,expected in zip(METHODS,HEADS,EXPECTED_CHANGED,strict=True):
        candidate=copy.deepcopy(original)
        for h in heads:
            candidate['network']['w2'][h]=list(full['network']['w2'][h])
            candidate['network']['b2'][h]=full['network']['b2'][h]
        cpin=save(model_dir/(name+'.json'),candidate)
        actual=json.loads((model_dir/(name+'.json')).read_bytes());words=word_list(actual)
        selected={i for h in heads for i in list(range(4128+48*h,4176+48*h))+[4320+h]}
        assert all(words[i]==(full_words[i] if i in selected else old_words[i]) for i in range(4324))
        actual_changed=[i for i in range(4324) if words[i]!=old_words[i]]
        assert len(actual_changed)==expected and set(actual_changed)==set(changed)&selected
        delta=[F(struct.unpack('<d',words[i])[0])-F(struct.unpack('<d',old_words[i])[0]) for i in sorted(allowed)]
        l1=sum(abs(x) for x in delta);linf=max(abs(x) for x in delta);l2sq=sum(x*x for x in delta)
        assert l1<=128 and linf<=16
        candidates.append(cpin);inputs.append(cpin)
        mask_rows.append({'name':name,'heads':list(heads),'changed_words':expected,'changed_indices':actual_changed,
                         'delta_l1_exact':str(l1),'delta_linf_exact':str(linf),'delta_l2_squared_exact':str(l2sq)})
    sources=list(source_plan['sources'])+[pin(HERE/'SOURCE_PLAN.json')]
    plan={'schema':'hepta.safe-q.six-head-native-plan.v1','status':'SEALED_BEFORE_ANY_NATIVE_CALL',
        'frozen_utc':datetime.now(timezone.utc).isoformat(),'source_plan_sha256':sha(source_raw),
        'inputs':inputs,'sources':sources,'methods':list(METHODS),'head_masks':mask_rows,'native_calls':192,
        'worlds_per_candidate':64,'ordered_pairs':[[i,i+1] for i in range(0,64,2)],
        'all_six_candidates_retained':True,'new_draws':0,'optimizer_calls':0,
        'fresh64_accessed':False,'evidence_cap_bytes':CAP,'minimum_free_bytes':1024**3,
        'overall_wall_seconds':420,'parent_cpu_seconds':300,'memory_bytes':2147483648,
        'candidate_pins':candidates}
    for path in PINS:read(Path(path))
    print(json.dumps({'status':plan['status'],'plan':save(HERE/'PLAN.json',plan),
                      'candidate_pins':candidates,'new_native_calls':0}))


def run():
    os.umask(0o077);resource.setrlimit(resource.RLIMIT_CPU,(300,302));resource.setrlimit(resource.RLIMIT_AS,(2*1024**3,)*2)
    cpus=sorted(os.sched_getaffinity(0));os.sched_setaffinity(0,{cpus[min(1,len(cpus)-1)]})
    start,cpu=time.perf_counter(),time.process_time();child_start=resource.getrusage(resource.RUSAGE_CHILDREN)
    out=HERE/'output';out.mkdir(mode=0o700,exist_ok=False)
    raw_plan=(HERE/'PLAN.json').read_bytes();plan=json.loads(raw_plan)
    PINS.update({e['path']:e for e in plan['inputs']+plan['sources']})
    assert len(PINS)==len(plan['inputs'])+len(plan['sources'])
    result={'schema':'hepta.safe-q.six-head-native-comparison.v2','status':'RUNNING','plan_sha256':sha(raw_plan),
        'started_utc':datetime.now(timezone.utc).isoformat(),'native_calls':0,'reused_native_calls':0,'evaluations_reconstructed':0,'new_optimizer_calls':0,'new_draws':0,'fresh64_accessed':False,'methods':{}}
    try:
        for p in PINS:read(Path(p))
        assert shutil.disk_usage(HERE).free>=plan['minimum_free_bytes']
        original=read(FEATURE/'artifacts/TRAINED_MODEL.json').decode();reference=read(FEATURE/'artifacts/ENVIRONMENT_REFERENCE.json').decode()
        evidence_bytes=plan['reused_evidence_bytes']
        full_summary=json.loads(read(FULL_NATIVE/'output/RESULT.json'))
        full_calls={tuple(c['ordinals']):c for c in full_summary['calls']}
        assert set(full_calls)=={(i,i+1)for i in range(0,64,2)}
        for method,cpin in zip(METHODS,plan['candidate_pins']):
            directory=out/method;directory.mkdir();candidate=read(Path(cpin['path'])).decode();network=json.loads(candidate)['network']
            calls=[];worlds=[]
            result['methods'][method]={'calls':calls,'worlds':worlds}
            for first in range(0,64,2):
                assert time.perf_counter()-start<420
                assert evidence_bytes+64*1024**2<CAP and shutil.disk_usage(HERE).free>64*1024**2
                public=[]
                for i in (first,first+1):
                    b=read(FEATURE/f'artifacts/TRAIN64_PUBLIC/train_fit53_{i:04d}_PUBLIC.json');public.append({'public_json':b.decode(),'expected_public_sha256':sha(b)})
                request={'profile':'hepta.joint-renewal.fit53-fixed-reference-policy-delta-guard.v1',
                    'expected_implementation_sha256':IMPLEMENTATION,'original_json':original,'expected_original_sha256':MODEL,
                    'candidate_json':candidate,'expected_candidate_sha256':cpin['sha256'],
                    'environment_reference_json':reference,'expected_environment_reference_sha256':REFERENCE,'worlds':public}
                request_raw=encoded(request);stem=directory/f'{first:02d}'
                req=Path(str(stem)+'.request.json');res=Path(str(stem)+'.response.json');err=Path(str(stem)+'.stderr')
                reuse=next((x for x in plan['reused_calls']if x['method']==method and x['call']['ordinals']==[first,first+1]),None)
                if reuse is not None:
                    call=dict(reuse['call'])
                    assert call['exit_code']==0 and call['child_reaped'] is True
                    old_request=gzip.decompress(read(Path(call['request']['compressed']['path'])))
                    response_raw=gzip.decompress(read(Path(call['response']['compressed']['path'])))
                    assert len(old_request)==call['request']['raw_bytes'] and sha(old_request)==call['request']['raw_sha256']
                    assert request_raw==old_request
                    assert len(response_raw)==call['response']['raw_bytes'] and sha(response_raw)==call['response']['raw_sha256']
                    assert len(response_raw)<=8*1024**2
                    read(Path(call['stderr']['path']))
                    call['reused_from_primary_failure']=True
                    call['reconstructed_request_byte_identical']=True
                    calls.append(call);result['reused_native_calls']+=1
                else:
                    with req.open('xb') as f:f.write(request_raw)
                    save(Path(str(stem)+'.STARTED.json'),{'request_sha256':sha(request_raw),'candidate_sha256':cpin['sha256'],'ordinals':[first,first+1]})
                    with req.open('rb') as stdin,res.open('xb') as stdout,err.open('xb') as stderr:
                        proc=subprocess.Popen([str(BINARY)],stdin=stdin,stdout=stdout,stderr=stderr,start_new_session=True,preexec_fn=child_limits)
                        result['native_calls']+=1
                        try:code=proc.wait(timeout=min(40.,max(.1,420.-(time.perf_counter()-start))))
                        except BaseException:
                            os.killpg(proc.pid,signal.SIGKILL);proc.wait();raise
                    qr,_=compress(req);rr,response_raw=compress(res)
                    call={'ordinals':[first,first+1],'request':qr,'response':rr,'stderr':pin(err),'exit_code':code,'child_reaped':True}
                    calls.append(call);assert code==0
                    evidence_bytes+=qr['compressed']['bytes']+rr['compressed']['bytes']+err.stat().st_size
                result['evaluations_reconstructed']+=1
                response=json.loads(response_raw)
                assert response['request_sha256']==sha(request_raw) and response['source_identity']['implementation_sha256']==IMPLEMENTATION
                assert response['original_sha256']==MODEL and response['candidate_sha256']==cpin['sha256'] and response['environment_reference_sha256']==REFERENCE
                assert response['quality']['complete_requested_cohort_evaluated'] and len(response['worlds'])==len(response['quality']['worlds'])==2
                old=json.loads(gzip.decompress(read(FEATURE/f'extraction/{first:02d}.response.json.gz')))
                full_call=full_calls[(first,first+1)]
                assert PINS[full_call['response']['path']]==full_call['response']
                full_response=json.loads(read(Path(full_call['response']['path'])))
                assert full_response['candidate_sha256']==FULL_MODEL and full_response['original_sha256']==MODEL and full_response['environment_reference_sha256']==REFERENCE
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
                    full_world=full_response['worlds'][pos]
                    assert full_world['public_sha256']==world['public_sha256'] and full_world['environment_graph_sha256']==world['environment_graph_sha256']
                    assert len(full_world['rows'])==len(nodes)
                    full_nodes=[]
                    for node,old_row,full_row in zip(nodes,prior['rows'],full_world['rows'],strict=True):
                        assert full_row['state']==old_row['state'] and full_row['legal']==old_row['legal']
                        assert full_row['baseline_scores_f64_le_hex']==old_row['baseline_scores_f64_le_hex']
                        assert full_row['branches']==old_row['branches']
                        assert full_row['reference_endpoint_f64_le_hex']==old_row['reference_endpoint_f64_le_hex']
                        full_action=full_row['candidate_action'];assert full_row['legal'][full_action]
                        full_scores=struct.unpack('<6d',bytes.fromhex(full_row['candidate_scores_f64_le_hex']))
                        assert full_action==max((a for a in range(6)if full_row['legal'][a]),key=lambda a:(full_scores[a],-a))
                        full_nodes.append({**node,'baseline':full_action})
                    full_value=baseline_dp(full_nodes);_,delta_full,_=pair_dp(full_nodes,selected,full_value)
                    native=band(quality['root_gross_gain']);independent=delta[0]
                    assert native[0]<=independent[0]<=independent[1]<=native[1]
                    negative=sum(hi<0 for lo,hi in delta);unresolved=sum(lo<0<=hi for lo,hi in delta)
                    if quality['accepted']:assert negative==unresolved==0
                    changed_actions=sum(a!=n['baseline'] for a,n in zip(selected,nodes))
                    assert changed_actions==quality['changed_actions']
                    worlds.append({'ordinal':first+pos,'states':len(nodes),'changed_actions':changed_actions,
                        'native':quality,'independent_root_gain':display(independent),'independent_negative_states':negative,
                        'independent_unresolved_states':unresolved,'actions_outside_baseline_certified_safe_set':outside,
                        'baseline_root_value':display(baseline[0]),'candidate_root_value':display(after[0]),
                        'versus_full_edit_root_gain':display(delta_full[0]),
                        'versus_full_edit_negative_states':sum(hi<0 for lo,hi in delta_full),
                        'versus_full_edit_unresolved_states':sum(lo<0<=hi for lo,hi in delta_full)})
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
                'negative_roots':sum(F(w['independent_root_gain']['hi'])<0 for w in worlds),
                'versus_full_edit_mean_root_gain':display(tuple(sum((F(w['versus_full_edit_root_gain'][key]) for w in worlds),F())/64 for key in ('lo','hi'))),
                'versus_full_edit_negative_states':sum(w['versus_full_edit_negative_states'] for w in worlds),
                'versus_full_edit_unresolved_states':sum(w['versus_full_edit_unresolved_states'] for w in worlds)}
        assert result['native_calls']==190 and result['reused_native_calls']==2 and result['evaluations_reconstructed']==192
        result['status']='COMPLETE_ALL_SIX_FIXED_ABLATIONS_2_REUSED_190_NEW'
    except BaseException as error:result.update(status='FAIL',error=repr(error),traceback=traceback.format_exc())
    finally:
        try:
            for p in PINS:read(Path(p))
            result['inputs_unchanged']=True
        except BaseException as error:result.update(status='FAIL_INPUT_RECHECK',inputs_unchanged=False,input_error=repr(error))
        child=resource.getrusage(resource.RUSAGE_CHILDREN)
        result.update(finished_utc=datetime.now(timezone.utc).isoformat(),wall_seconds=time.perf_counter()-start,parent_cpu_seconds=time.process_time()-cpu,
            child_cpu_seconds=child.ru_utime+child.ru_stime-child_start.ru_utime-child_start.ru_stime,
            independent_graph_checks=sum(algebra.COUNTS.values()),peak_parent_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
        result['retained_evidence_bytes_before_final_result']=sum(p.stat().st_size for p in out.rglob('*')if p.is_file())+plan['reused_evidence_bytes']
        result['evidence_cap_bytes']=CAP
        result['evidence_cap_satisfied']=False
        if result['retained_evidence_bytes_before_final_result']+len(encoded(result))<=CAP:
            result['evidence_cap_satisfied']=True
        else:
            result.update(status='FAIL_EVIDENCE_CAP',evidence_error='final complete retained bytes exceed fixed cap')
        receipt=save(out/'RESULT.json',result)
        print(json.dumps({'status':result['status'],'receipt':receipt,'native_calls':result['native_calls'],
            'summaries':{m:r.get('summary') for m,r in result['methods'].items()},'error':result.get('error'),'wall_seconds':result['wall_seconds']}),flush=True)
    if result['status'].startswith('FAIL'):raise SystemExit(2)


if __name__=='__main__':
    assert not sys.argv[1:]
    run()
