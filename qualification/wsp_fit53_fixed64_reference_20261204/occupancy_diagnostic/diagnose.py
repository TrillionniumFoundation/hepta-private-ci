"""Exact interval root occupancy on existing native traces; no model execution."""
from collections import Counter
from datetime import datetime, timezone
from fractions import Fraction as F
import hashlib
import json
import math
import os
from pathlib import Path
import resource
import signal
import struct
import time

HERE=Path(__file__).resolve().parent
DATA=Path('/home/qian-qi/work/wsp-fit53-new-schedules-20261204-v1/draw_once')
LABELS=('trained_q_trained_b','trained_q_compiled_b','derived_q_trained_b','derived_q_compiled_b','compiled_q_trained_b','compiled_q_compiled_b','derived_q_gradient_b','gradient_q_compiled_b')
PAIRS=[(x,LABELS[0]) for x in LABELS[1:]]+[(LABELS[6],LABELS[3]),(LABELS[7],LABELS[5])]
ZERO=(F(0),F(0));ONE=(F(1),F(1))
COUNTS=Counter()

def ok(c,k):
    COUNTS[k]+=1
    if not c:raise AssertionError(k)

def add(a,b):return a[0]+b[0],a[1]+b[1]
def sub(a,b):return a[0]-b[1],a[1]-b[0]
def mul(a,b):
    p=[x*y for x in a for y in b]
    return min(p),max(p)
def point(x):return F(x),F(x)
def total(items):
    a=ZERO
    for b in items:a=add(a,b)
    return a
def scale(a,n):return mul(a,point(n))
def inside(inner,outer):return outer[0]<=inner[0]<=inner[1]<=outer[1]

def sha(b):return hashlib.sha256(b).hexdigest()
def encoded(v):return json.dumps(v,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
def band(v):return {'lo':str(v[0]),'hi':str(v[1]),'lo_diagnostic':float(v[0]),'hi_diagnostic':float(v[1])}
def unband(v):return F(v['lo']),F(v['hi'])

def floats(hexword,n):
    b=bytes.fromhex(hexword)
    ok(len(b)==8*n,'word_length')
    x=struct.unpack('<'+'d'*n,b)
    ok(all(math.isfinite(v) for v in x),'finite_word')
    return x

def prob(hexword):
    x=floats(hexword,2)
    a,b=F(x[0]),F(x[1])
    ok(a<=b and max(a,0)<=min(b,1),'probability_semantic_intersection')
    return max(a,F(0)),min(b,F(1))

def read_pinned(path,pin):
    before=path.stat();b=path.read_bytes();after=path.stat()
    ok((before.st_ino,before.st_size,before.st_mtime_ns)==(after.st_ino,after.st_size,after.st_mtime_ns),'stable_read')
    ok(len(b)==pin['bytes'] and sha(b)==pin['sha256'],'content_pin')
    return b

def controls():
    ok(add((F(-2),F(3)),(F(1,3),F(2,3)))==(F(-5,3),F(11,3)),'control_add')
    ok(mul((F(1,3),F(2,3)),(F(-2),F(3)))==(F(-4,3),F(2)),'control_signed_product')
    # Two actual paths: probabilities 1/4,3/4; returns +1,-1; fees 1/8,1/4.
    reward=add(mul(point(F(1,4)),ONE),mul(point(F(3,4)),point(-1)))
    cost=add(mul(point(F(1,4)),point(F(1,8))),mul(point(F(3,4)),point(F(1,4))))
    ok(reward==point(F(-1,2)) and cost==point(F(7,32)) and sub(reward,cost)==point(F(-23,32)),'control_reward_fee_identity')
    ok(total([point(F(1,4)),point(F(3,4))])==ONE,'control_probability_mass')
    ok(not inside(ONE,(F(0),F(3,4))),'control_reject_probability_loss')

def inspect_world(world,expected,model):
    rows=world['rows'];n=len(rows)
    ok(n==expected['states'] and world['environment_graph_sha256']==expected['environment_graph_sha256'],'graph_identity')
    ok(world['public_sha256']==expected['public_json_sha256'],'public_identity')
    actions=[];edges=[];endpoints=[];ticks=[]
    for i,row in enumerate(rows):
        ok(row['native_state_index']==i,'row_index')
        state=row['state'];tick=state['tick'];ticks.append(tick)
        ok(type(tick) is int and 0<=tick<=6,'finite_ticks')
        score=floats(row['candidate_scores_f64_le_hex'],6)
        legal=[j for j,v in enumerate(row['legal']) if v]
        ok(legal and len(row['legal'])==6,'legal_actions')
        chosen=max(legal,key=lambda j:(score[j],-j))
        ok(chosen==row['candidate_action'],'stored_argmax_tie')
        actions.append(chosen);endpoints.append(prob(row['reference_endpoint_f64_le_hex']))
        by_action={}
        for e in row['branches']:
            target=e['next_native_state_index'];a=e['action']
            ok(type(target) is int and 0<=target<n and rows[target]['state']['tick']>tick,'strict_forward_edge')
            ok(a in (1,2,3) and a in legal,'legal_continuation_edge')
            p=prob(e['normalized_probability_f64_le_hex'])
            fee_word=floats(e['fee_f64_le_hex'],1)[0];fee=F(fee_word)
            ok(fee>=0,'nonnegative_fee')
            difference=rows[target]['state']['charges']-state['charges']
            ok(struct.pack('<d',difference).hex()==e['fee_f64_le_hex'],'actual_fee_subtraction_word')
            by_action.setdefault(a,[]).append((target,p,point(fee)))
        for a, ee in by_action.items():
            ok(inside(ONE,total(e[1] for e in ee)),'continuation_mass_encloses_one')
        if chosen in (1,2,3):ok(bool(by_action.get(chosen)),'chosen_branch_coverage')
        edges.append(by_action.get(chosen,[]))
    ok(ticks[0]==0,'root_tick')
    occupancy=[ZERO]*n;occupancy[0]=ONE
    reward=ZERO;cost=ZERO
    stopped=[ZERO]*7;terminal={0:ZERO,4:ZERO,5:ZERO};visits=[ZERO]*6
    positive_occupancy_states=0
    for i in sorted(range(n),key=lambda j:(ticks[j],j)):
        mass=occupancy[i]
        if mass[1]==0:continue
        positive_occupancy_states+=1
        action=actions[i];visits[action]=add(visits[action],mass)
        if action in terminal:
            terminal[action]=add(terminal[action],mass);stopped[ticks[i]]=add(stopped[ticks[i]],mass)
            payoff=ZERO if action==0 else sub(scale(endpoints[i],2),ONE)
            if action==4:payoff=scale(payoff,-1)
            reward=add(reward,mul(mass,payoff))
        else:
            for target,p,fee in edges[i]:
                flow=mul(mass,p)
                occupancy[target]=add(occupancy[target],flow)
                cost=add(cost,mul(flow,fee))
    ok(inside(ONE,total(stopped)) and inside(ONE,total(terminal.values())),'terminal_mass_encloses_one')
    actual_value=sub(reward,cost)
    declared=unband(expected['root_values'][model])
    ok(inside(declared,actual_value),'decomposition_contains_independent_value')
    expected_tick=total(scale(v,i) for i,v in enumerate(stopped))
    ok(cost[0]>=0 and expected_tick[0]>=0,'nonnegative_moments')
    return {'reward':reward,'fees':cost,'value':actual_value,'independent_value':declared,
            'terminal_tick':stopped,'terminal_action':[terminal[a] for a in (0,4,5)],
            'expected_decision_tick':expected_tick,'expected_action_visits':visits,
            'states_with_possible_root_occupancy':positive_occupancy_states,'states':n}

def serial(record):
    return {k:([band(x) for x in v] if isinstance(v,list) else band(v) if isinstance(v,tuple) else v) for k,v in record.items()}

def main():
    def timeout_handler(signum,frame):
        raise TimeoutError('fixed 60-second diagnostic wall budget')
    signal.signal(signal.SIGALRM,timeout_handler);signal.alarm(60)
    resource.setrlimit(resource.RLIMIT_AS,(512*1024**2,512*1024**2));resource.setrlimit(resource.RLIMIT_CPU,(45,45))
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    start=time.perf_counter();cpu=time.process_time();controls()
    plan_raw=(HERE/'PLAN.json').read_bytes();plan=json.loads(plan_raw)
    for name,p in plan['source_files'].items():read_pinned(HERE/name,p)
    payload={name:json.loads(read_pinned(DATA/path,plan['compact_inputs'][name])) for name,path in plan['input_locations'].items()}
    results=payload['RESULTS'];manifest=payload['EVIDENCE_MANIFEST'];stats=payload['STATISTICS']
    allrows={(w['domain'],w['ordinal']):w for w in results['worlds']}
    mp={x['path']:x for x in manifest['files']}
    outrows={};processed=[];max_width=F(0)
    for j,call in enumerate(results['native_calls']):
        ok(time.perf_counter()-start<60,'wall_budget')
        ok(call['model']==LABELS[j%8] and call['batch']==j//8,'fixed_model_order')
        p=call['response'];ok(p==mp[p['path']],'manifest_response_binding')
        response=json.loads(read_pinned(Path(p['path']),p));processed.append(p)
        model=call['model'];domain=call['domain']
        ok(response['candidate_sha256']==results['model_sha256'][model] and response['original_sha256']==results['model_sha256'][LABELS[0]],'model_binding')
        ok(response['environment_reference_sha256']==results['environment_reference_sha256']==plan['reference_sha256'],'reference_binding')
        ok(response['source_identity']['implementation_sha256']==plan['native_implementation_sha256'] and response['profile']==plan['native_profile'],'native_source_binding')
        ok(response['request_sha256']==call['request']['sha256'],'request_binding')
        ok(len(response['worlds'])==len(call['ordinals'])==2,'two_world_response')
        for world,ordinal in zip(response['worlds'],call['ordinals'],strict=True):
            key=(domain,ordinal,model);ok(key not in outrows,'unique_model_world')
            row=inspect_world(world,allrows[domain,ordinal],model)
            max_width=max(max_width,row['value'][1]-row['value'][0]);outrows[key]=row
        if (j+1)%64==0:print(json.dumps({'progress_responses':j+1,'elapsed_seconds':time.perf_counter()-start}),flush=True)
    ok(len(outrows)==512 and len(processed)==256,'complete_fixed_pool')
    means={d:{} for d in ('iid','ood')};contrasts={d:[] for d in ('iid','ood')}
    for domain in means:
        for model in LABELS:
            rr=[outrows[domain,i,model] for i in range(32)]
            mean={k:scale(total(r[k] for r in rr),F(1,32)) for k in ('reward','fees','value','independent_value','expected_decision_tick')}
            for k,size in [('terminal_tick',7),('terminal_action',3),('expected_action_visits',6)]:
                mean[k]=[scale(total(r[k][i] for r in rr),F(1,32)) for i in range(size)]
            means[domain][model]=mean
        for a,b in PAIRS:
            av,bv=means[domain][a],means[domain][b]
            dr,dc=sub(av['reward'],bv['reward']),sub(av['fees'],bv['fees'])
            dg=sub(dr,dc);old=sub(av['independent_value'],bv['independent_value'])
            record=next(x for x in stats['domain_results'][domain]['contrasts'] if x['candidate']==a and x['baseline']==b)
            frozen=F(record['paired_mean']['lo_exact']),F(record['paired_mean']['hi_exact'])
            ok(old==frozen and inside(frozen,dg),'frozen_contrast_component_enclosure')
            contrasts[domain].append({'candidate':a,'baseline':b,'reward_change':band(dr),'fee_change':band(dc),
               'gain_component_enclosure':band(dg),'frozen_paired_mean_gain':band(frozen),
               'decision_tick_change':band(sub(av['expected_decision_tick'],bv['expected_decision_tick']))})
    for name,path in plan['input_locations'].items():read_pinned(DATA/path,plan['compact_inputs'][name])
    out={'schema':'hepta-fixed64-occupancy-decomposition-v1','status':'PASS','plan_sha256':sha(plan_raw),
         'source_sha256':sha(Path(__file__).read_bytes()),'checks':dict(COUNTS),'check_count':sum(COUNTS.values()),
         'models':list(LABELS),'worlds':64,'model_worlds':512,'responses_read':256,
         'native_probability_intervals_conditional_on_existing_qualification':True,
         'new_native_calls':0,'new_model_forwards':0,'new_fits':0,'new_entropy_requests':0,
         'objective':'additive reference-law endpoint payoff minus represented branch fees; not clipped Q32 NDU',
         'terminal_action_order':['STOP','PUT','CALL'],'action_visit_order':['STOP','WAIT','REQUEST','REPAIR','PUT','CALL'],
         'maximum_value_enclosure_width':str(max_width),'mean_components':{d:{m:serial(v) for m,v in mm.items()} for d,mm in means.items()},
         'contrasts':contrasts,'world_components':[{'domain':d,'ordinal':i,'model':m,**serial(r)} for (d,i,m),r in outrows.items()],
         'response_manifest':processed,'compact_input_pins':plan['compact_inputs'],
         'original_initiation_and_entropy_authenticity_not_established':True,
         'population_inference':'No new inference; original simultaneous confidence intervals unchanged.',
         'wall_seconds':time.perf_counter()-start,'cpu_seconds':time.process_time()-cpu}
    raw=encoded(out)+b'\n'
    with (HERE/'RESULT.json').open('xb') as f:f.write(raw)
    small={k:v for k,v in out.items() if k not in ('world_components','response_manifest')}
    small['result_identity']={'path':str(HERE/'RESULT.json'),'sha256':sha(raw),'bytes':len(raw)}
    with (HERE/'SUMMARY.json').open('xb') as f:f.write(encoded(small)+b'\n')
    scalars={'status':'PASS','plan_sha256':sha(plan_raw),'result':small['result_identity'],'summary':{'path':str(HERE/'SUMMARY.json'),'sha256':sha((HERE/'SUMMARY.json').read_bytes()),'bytes':(HERE/'SUMMARY.json').stat().st_size},'wall_seconds':out['wall_seconds'],'cpu_seconds':out['cpu_seconds'],'check_count':out['check_count']}
    with (HERE/'SCALARS.json').open('xb') as f:f.write(encoded(scalars)+b'\n')
    print(json.dumps(scalars,sort_keys=True),flush=True)

if __name__=='__main__':main()
