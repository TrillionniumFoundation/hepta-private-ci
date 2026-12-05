"""Complete dual-native comparison of one fixed final joint gradient iterate."""
from collections import Counter
from datetime import datetime, timezone
from fractions import Fraction as Q
from types import SimpleNamespace
import copy
import gzip
import hashlib
import json
import math
import os
from pathlib import Path
import resource
import signal
import struct
import subprocess
import sys
import shutil
import time
import traceback

import independent_graph as algebra
import independent_ndu as ndu
import joint_ndu
from owned_cleanup import cleanup_owned

HERE = Path(sys.argv[1]).resolve()
FEATURE = Path('/home/qian-qi/.local/state/wsp-train64-features-20261204-v3')
TRAINING = Path('/home/qian-qi/.local/state/wsp-joint-q-gradient-20261205-v1')
TARGET = Path('/home/qian-qi/.local/state/wsp-train64-joint-target-map-20261205-v2/output/01.TARGET.json')
PRIMARY = Path('/home/qian-qi/.local/state/wsp-train64-joint-safe-q-20261205-v1')
BINARY = Path('/home/qian-qi/work/wsp-fit53-fixed-reference-20261204-v1/target/release/fit53-fixed-reference-native-reader')
MODEL_SHA = '608e4f54ebf89d85f9778a26034144c6c7cc3f5f8e0b988cbcd9a5ac57dcb937'
CANDIDATE_SHA = None
REFERENCE_SHA = '776d8403bf00e8ed36c9b9d64a4826818e8f37c455b6f364b40ecdc87edcb6b7'
IMPLEMENTATION = '67213cb881d05ba45abe67b4384d359c095f91f305aed69e54e414d873dba24b'
BINARY_SHA = '136cff88894084be49d93dbe04dfc296f7c86a5f8ad5fdd5a67f862793b44adf'
NDU_BINARY = Path('/home/qian-qi/work/wsp-fit53-reference-ndu-20261205-v3/target/release/fit53-fixed-reference-ndu-reader')
NDU_BINARY_SHA = '30f2a4bc91f68b8d819489cd92bbb3014f84fd864849e5e9dbdb7cf81028729b'
NDU_IMPLEMENTATION = '6fcf62b29e6d1e45a95af1aa83b261af86c12f76e78d83b472de6e06e14d6a6d'
OUTPUT_CAP = 256*1024**2
DELTA = Q(1,2**20)
EPSILON = Q(1,2**35)
Q_ACTIONS = (1,2,3)
TERMINALS = (0,4,5)
PINS = {}
COUNTS = Counter()


def check(condition,name):
    if not condition: raise AssertionError(name)
    COUNTS[name] += 1


def sha(raw): return hashlib.sha256(raw).hexdigest()


def read(path):
    key = str(path);check(key in PINS,'declared_input')
    raw = Path(key).read_bytes();pin = PINS[key]
    check(len(raw)==pin['bytes'] and sha(raw)==pin['sha256'],'pinned_input_bytes')
    return raw


def pin(path):
    raw = path.read_bytes()
    return {'path':str(path),'bytes':len(raw),'sha256':sha(raw)}


def save(path,value,compressed=False):
    raw = (json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
    if compressed: raw=gzip.compress(raw,compresslevel=4,mtime=0)
    used=sum(p.stat().st_size for p in (HERE/'output').iterdir() if p.is_file())
    maximum=OUTPUT_CAP if path.name=='RESULT.json' else OUTPUT_CAP-16*1024**2
    check(used+len(raw)<=maximum,'complete_evidence_cap')
    with path.open('xb') as stream:
        stream.write(raw);stream.flush();os.fsync(stream.fileno())
    return pin(path)


def words(model):
    n=model['network']
    check(len(n['w1'])==48 and all(len(r)==85 for r in n['w1']) and len(n['b1'])==48,'encoder_shapes')
    check(len(n['w2'])==4 and all(len(r)==48 for r in n['w2']) and len(n['b2'])==4,'decoder_shapes')
    values=[x for r in n['w1'] for x in r]+n['b1']+[x for r in n['w2'] for x in r]+n['b2']
    check(len(values)==4324 and all(math.isfinite(x) and abs(x)<=1e6 for x in values),'admitted_words')
    return values,[struct.pack('<d',x) for x in values]


def terminal_difference(node,before,after):
    sign={0:0,4:-1,5:1};coefficient=sign[after]-sign[before]
    low,high=node['endpoint'];ends=[coefficient*(2*low-1),coefficient*(2*high-1)]
    return min(ends),max(ends)


def baseline_dp(nodes):
    values=[None]*len(nodes)
    for i in sorted(range(len(nodes)),key=lambda j:(nodes[j]['state']['tick'],j),reverse=True):
        values[i]=algebra.action_values(nodes[i],values)[nodes[i]['baseline']]
    return values


def advantages_at(node,index,values):
    q=algebra.action_values(node,values);old=node['baseline'];out={}
    for action,band in q.items():
        if action==old: out[action]=(Q(0),Q(0))
        elif action in TERMINALS and old in TERMINALS: out[action]=terminal_difference(node,old,action)
        else: out[action]=(band[0]-values[index][1],band[1]-values[index][0])
    return out


def paired_dp(nodes,selected,baseline):
    n=len(nodes);after=[None]*n;difference=[None]*n
    for i in sorted(range(n),key=lambda j:(nodes[j]['state']['tick'],j),reverse=True):
        node=nodes[i];new=selected[i]
        after[i]=algebra.action_values(node,after)[new]
        direct=(after[i][0]-baseline[i][1],after[i][1]-baseline[i][0])
        advantage=advantages_at(node,i,baseline)[new]
        if new in TERMINALS: coupled=advantage
        else:
            continuation=algebra.propagate(node['edges'][new],difference,False)
            coupled=(advantage[0]+continuation[0],advantage[1]+continuation[1])
        difference[i]=(max(direct[0],coupled[0]),min(direct[1],coupled[1]))
        check(difference[i][0]<=difference[i][1],'independent_delta_intersection')
    return after,difference


def signs(bands):
    return {'negative':sum(upper<0 for lower,upper in bands),
            'nonnegative':sum(lower>=0 for lower,upper in bands),
            'unresolved':sum(lower<0<=upper for lower,upper in bands)}


def child_limits():
    resource.setrlimit(resource.RLIMIT_AS,(1024**3,)*2)
    resource.setrlimit(resource.RLIMIT_CPU,(35,35))
    resource.setrlimit(resource.RLIMIT_FSIZE,(8*1024**2,)*2)
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))


def invoke(out,label,kind,request,binary,binary_sha,report):
    raw=(json.dumps(request,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
    check(len(raw)<=4*1024**2,'request_size')
    used=sum(p.stat().st_size for p in out.iterdir() if p.is_file())
    reserve=len(raw)+2*8*1024**2+64*1024**2
    check(used+reserve<=OUTPUT_CAP,'artifact_budget_before_call')
    check(shutil.disk_usage(HERE).free>=reserve+64*1024**2,'filesystem_budget_before_call')
    request_path=out/(label+'.request.json');response_path=out/(label+'.response.json');error_path=out/(label+'.stderr')
    with request_path.open('xb') as stream:stream.write(raw);stream.flush();os.fsync(stream.fileno())
    check(sha(read(binary))==binary_sha,'binary_before_each_call')
    started=time.monotonic();owned=None;cleanup=None;first_error=None
    with response_path.open('xb') as output_stream,error_path.open('xb') as error_stream:
        try:
            process=subprocess.Popen([str(binary)],stdin=subprocess.PIPE,stdout=output_stream,stderr=error_stream,preexec_fn=child_limits)
            owned=SimpleNamespace(process=process)
            report['native_model_calls']+=1;report[kind+'_model_calls']+=1
            process.communicate(raw,timeout=40)
            if process.returncode!=0:raise RuntimeError(kind+' native exit '+str(process.returncode))
        except BaseException as error:first_error=error
        finally:
            if owned is not None:cleanup=cleanup_owned(owned)
            output_stream.flush();os.fsync(output_stream.fileno());error_stream.flush();os.fsync(error_stream.fileno())
    call={'kind':kind,'request':pin(request_path),'response':pin(response_path),'stderr':pin(error_path),
          'cleanup':cleanup,'wall_seconds':time.monotonic()-started,'first_error':repr(first_error) if first_error else None}
    report['calls'].append(call)
    if first_error is not None:raise first_error
    check(cleanup is not None and cleanup['reaped'] and not cleanup['errors'],'owned_child_reaped')
    response_raw=response_path.read_bytes();check(len(response_raw)<=8*1024**2,'native_output_cap')
    return raw,json.loads(response_raw),call


def main():
    global CANDIDATE_SHA
    start=time.monotonic();os.umask(0o077)
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    resource.setrlimit(resource.RLIMIT_AS,(2*1024**3,)*2)
    resource.setrlimit(resource.RLIMIT_CPU,(360,390))
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    def expired(signum,frame): raise TimeoutError('fixed native qualification budget')
    signal.signal(signal.SIGALRM,expired);signal.signal(signal.SIGXCPU,expired);signal.setitimer(signal.ITIMER_REAL,450)
    plan_raw=(HERE/'PLAN.json').read_bytes();plan=json.loads(plan_raw)
    check(len(sys.argv)==3 and sha(plan_raw)==sys.argv[2],'explicit_final_plan')
    CANDIDATE_SHA=plan['candidate_sha256']
    check(shutil.disk_usage(HERE).free>=512*1024**2,'initial_free_headroom')
    deadline=time.monotonic()+420
    PINS.update({p['path']:p for p in plan['inputs']+plan['sources']})
    check(len(PINS)==len(plan['inputs'])+len(plan['sources']),'unique_input_pins')
    out=HERE/'output';out.mkdir(mode=0o700,exist_ok=False)
    save(out/'NATIVE_STARTED.json',{'plan_sha256':sha(plan_raw),'utc':datetime.now(timezone.utc).isoformat()})
    report={'schema':'hepta.train64.joint-gradient-dual-native-comparison.v1','method':plan['method'],'status':'RUNNING',
            'plan_sha256':sha(plan_raw),'started_utc':datetime.now(timezone.utc).isoformat(),
            'native_model_calls':0,'linear_model_calls':0,'ndu_model_calls':0,'optimizer_calls':0,'new_draws':0,'fresh64_accessed':False,'blind256_accessed':False,
            'original_sha256':MODEL_SHA,'candidate_sha256':CANDIDATE_SHA,'environment_reference_sha256':REFERENCE_SHA,
            'production_adoption':False,'reference_edit_fee':0,'calls':[],'worlds':[]}
    try:
        for path in PINS: read(path)
        training=json.loads(read(TRAINING/'output/RESULT.json'))
        check(training['status']=='COMPLETED_REQUIRES_DUAL_NATIVE_COMPARISON' and training['inputs_unchanged']
              and set(training['methods'])=={'fista','adam'},'fixed_completed_training')
        method=plan['method'];check(method in ('fista','adam'),'fixed_method')
        measured=training['methods'][method]['serialized_exact_check']
        check(measured['budget_exact'] and measured['eligible_for_readonly_native_comparison']
              and measured['exact_constraints']==31797,'fixed_final_budget_admissibility')
        target_record=json.loads(read(TARGET))
        check(target_record['index']==1 and target_record['target']['ordinal']==7
              and target_record['target']['state']==3164 and target_record['target']['action']==4,'same_joint_target')
        selected={'candidate':measured['candidate'],'target':target_record['target'],
                  'target_constraints':{'path':str(TARGET)},
                  'exact_gate':{'changed_indices':measured['changed_indices'],'constraints':31797}}
        report['serialized_margin_gate_passed']=measured['final_exact_gate']
        report['serialized_margin_violations']=measured['exact_violations']
        source_raw=read(FEATURE/'artifacts/TRAINED_MODEL.json');candidate_raw=read(selected['candidate']['path'])
        reference_raw=read(FEATURE/'artifacts/ENVIRONMENT_REFERENCE.json')
        check(sha(source_raw)==MODEL_SHA and sha(candidate_raw)==CANDIDATE_SHA and sha(reference_raw)==REFERENCE_SHA,'fixed_model_reference_bytes')
        check(sha(read(BINARY))==BINARY_SHA and sha(read(NDU_BINARY))==NDU_BINARY_SHA,'fixed_native_binaries')
        source=json.loads(source_raw);candidate=json.loads(candidate_raw)
        old_values,old_words=words(source);new_values,new_words=words(candidate)
        allow=set(range(4128,4272))|{4320,4321,4322}
        check(all(a==b for i,(a,b) in enumerate(zip(old_words,new_words)) if i not in allow),'protected_4177_neural_words')
        restored=copy.deepcopy(candidate)
        restored['network']['w2'][:3]=source['network']['w2'][:3]
        restored['network']['b2'][:3]=source['network']['b2'][:3]
        check(json.dumps(restored,sort_keys=True,separators=(',',':'))==json.dumps(source,sort_keys=True,separators=(',',':')),
              'protected_full_model_fields')
        displacement=[abs(Q.from_float(new_values[i])-Q.from_float(old_values[i])) for i in allow]
        check(sum(displacement)<=128 and max(displacement)<=16 and max(abs(new_values[i]) for i in allow)<17,'exact_budget_and_roundoff_domain')
        check([i for i,(a,b) in enumerate(zip(old_words,new_words)) if a!=b]==selected['exact_gate']['changed_indices'],'exact_changed_words')
        theta=[tuple(Q.from_float(x) for x in candidate['network']['w2'][a]+[candidate['network']['b2'][a]]) for a in range(3)]
        target_seal=json.loads(read(PRIMARY/'output/SAFE_SET_AND_TARGET_SEAL.json'))
        check(len(target_seal['safe_actions'])==64,'all_original_joint_masks')
        target=selected['target'];target_hit=False;target_gain=None;target_ndu_gain=None
        target_constraints=json.loads(read(selected['target_constraints']['path']))
        check(target_constraints['target']==target,'selected_target_constraints')
        expected_variable=31795+len(target_constraints['action_comparisons'])
        expected_fixed=38210+len(target_constraints['constant_comparisons'])
        extraction=json.loads(read(FEATURE/'extraction/RESULT.json'))
        check(extraction['status']=='PASS' and extraction['worlds']==64 and len(extraction['calls'])==32,'all_original_TRAIN_inputs')
        total_margin_failures=0;total_roundoff_failures=0;total_membership_failures=0
        variable_comparisons=0;fixed_comparisons=0
        for batch,old_call in enumerate(extraction['calls']):
            pair=[]
            for ordinal in (2*batch,2*batch+1):
                raw=read(FEATURE/f'artifacts/TRAIN64_PUBLIC/train_fit53_{ordinal:04d}_PUBLIC.json')
                pair.append({'public_json':raw.decode(),'expected_public_sha256':sha(raw)})
            request={'profile':'hepta.joint-renewal.fit53-fixed-reference-policy-delta-guard.v1',
                     'expected_implementation_sha256':IMPLEMENTATION,'original_json':source_raw.decode(),
                     'expected_original_sha256':MODEL_SHA,'candidate_json':candidate_raw.decode(),
                     'expected_candidate_sha256':CANDIDATE_SHA,'environment_reference_json':reference_raw.decode(),
                     'expected_environment_reference_sha256':REFERENCE_SHA,'worlds':pair}
            request_raw,response,call=invoke(out,f'{batch:02d}.linear','linear',request,BINARY,BINARY_SHA,report)
            call['ordinals']=[2*batch,2*batch+1]
            check(response['request_sha256']==sha(request_raw) and response['original_sha256']==MODEL_SHA and response['candidate_sha256']==CANDIDATE_SHA,'actual_native_model_request_binding')
            check(response['source_identity']['implementation_sha256']==IMPLEMENTATION and response['environment_reference_sha256']==REFERENCE_SHA,'actual_native_source_reference')
            check(response['quality']['complete_requested_cohort_evaluated'] and len(response['worlds'])==len(response['quality']['worlds'])==2,'complete_native_pair')
            ndu_request=dict(request)
            ndu_request['profile']='hepta.joint-renewal.fit53-fixed-reference-cost-only-ndu-guard.v1'
            ndu_request['expected_implementation_sha256']=NDU_IMPLEMENTATION
            ndu_request_raw,ndu_response,ndu_call=invoke(out,f'{batch:02d}.ndu','ndu',ndu_request,NDU_BINARY,NDU_BINARY_SHA,report)
            ndu_call['ordinals']=call['ordinals']
            check(ndu_response['request_sha256']==sha(ndu_request_raw) and ndu_response['original_sha256']==MODEL_SHA
                  and ndu_response['candidate_sha256']==CANDIDATE_SHA and ndu_response['environment_reference_sha256']==REFERENCE_SHA,
                  'actual_ndu_model_request_binding')
            check(ndu_response['profile']==ndu_request['profile'] and ndu_response['source_identity']['implementation_sha256']==NDU_IMPLEMENTATION,
                  'actual_ndu_source')
            check(not any(ndu_response[k] for k in ('production_eligible','effect_authorized','incumbent_adoption','actual_priced_net_claimed')),
                  'ndu_research_scope')
            check(ndu_response['quality']['worlds_checked']==ndu_response['quality']['worlds_requested']==2 and
                  ndu_response['quality']['complete_requested_cohort_evaluated'] and len(ndu_response['quality']['worlds'])==2,'complete_ndu_pair')
            old_raw=gzip.decompress(read(old_call['response']['path']));check(sha(old_raw)==old_call['response_sha256'],'retained_feature_response')
            old_response=json.loads(old_raw);check(len(old_response['worlds'])==2 and old_call['ordinals']==call['ordinals'],'retained_pair_order')
            for pos,(world,old_world) in enumerate(zip(response['worlds'],old_response['worlds'])):
                ordinal=2*batch+pos;rows=world['rows'];old_rows=old_world['rows'];quality=response['quality']['worlds'][pos]
                check(world['public_sha256']==old_world['public_sha256']==pair[pos]['expected_public_sha256'],'public_identity')
                check(world['environment_graph_sha256']==old_world['environment_graph_sha256']==quality['environment_graph_sha256'],'same_complete_reference_graph')
                check(len(rows)==len(old_rows)==quality['states_enumerated']==quality['states_checked'] and quality['complete_state_graph_enumerated'],'complete_native_states')
                saved=json.loads(gzip.decompress(read(target_seal['safe_actions'][ordinal]['path'])))
                check(saved['ordinal']==ordinal and saved['public_sha256']==world['public_sha256'] and saved['environment_graph_sha256']==world['environment_graph_sha256'],'safe_set_graph_binding')
                check(len(saved['states'])==len(rows),'safe_set_dimensions')
                ndu_quality=ndu_response['quality']['worlds'][pos]
                ndu_rebuilt=joint_ndu.extract(world,ndu_quality,old_world,deadline)
                for key in ('native_states','augmented_states','original_ndu_root_value','advantage_table_sha256','counts'):
                    check(ndu_rebuilt[key]==saved['ndu_coverage'][key],'independently_rebuilt_original_ndu_'+key)
                ndu_independent=ndu_rebuilt['prior_exact_native_readback']
                check(ndu_independent['native_states']==len(rows),'complete_ndu_native_states')
                nodes=algebra.graph(old_rows);before=baseline_dp(nodes);actions=[];failures=[]
                for index,(row,old_row,node,record) in enumerate(zip(rows,old_rows,nodes,saved['states'])):
                    for field in ('native_state_index','state','legal','baseline_action','baseline_scores_f64_le_hex','reference_endpoint_f64_le_hex','branches'):
                        check(row[field]==old_row[field],'protected_native_'+field)
                    check(record['native_state_index']==index and record['baseline']==node['baseline'] and record['legal']==node['legal'],'frozen_state_order')
                    check(record['canonical_state_json_sha256']==sha(json.dumps(node['state'],sort_keys=True,separators=(',',':')).encode()),'canonical_state_json_binding')
                    advantages=advantages_at(node,index,before)
                    check(record['advantages']=={str(a):list(map(str,v)) for a,v in advantages.items()} and record['baseline_value']==list(map(str,before[index])),'independently_rebuilt_baseline_advantages')
                    safe_actions=[a for a in range(6) if node['legal'][a] and advantages[a][0]>=0]
                    check(record['linear_safe_actions']==safe_actions,'independently_rebuilt_linear_safe_actions')
                    actual_ndu_record=ndu_rebuilt['records'][index]
                    check(record['ndu_actions']==actual_ndu_record['actions'] and record['ndu_costs']==actual_ndu_record['costs'],
                          'independently_rebuilt_all_cost_action_mask')
                    safe_actions=[a for a in safe_actions if actual_ndu_record['actions'][str(a)]['all_closed_costs_safe']]
                    check(record['safe_actions']==safe_actions and node['baseline'] in safe_actions,'independently_rebuilt_joint_safe_actions')
                    score=algebra.binary(row['candidate_scores_f64_le_hex'],6)
                    before_bytes=bytes.fromhex(row['baseline_scores_f64_le_hex'])
                    after_bytes=bytes.fromhex(row['candidate_scores_f64_le_hex'])
                    check(all(before_bytes[8*a:8*(a+1)]==after_bytes[8*a:8*(a+1)] for a in TERMINALS),'fixed_Belief_score_words')
                    actual=max((a for a in range(6) if node['legal'][a]),key=lambda a:(score[a],-a))
                    check(actual==row['candidate_action'],'actual_native_argmax')
                    actions.append(actual)
                    if actual not in safe_actions:
                        total_membership_failures+=1;failures.append({'state':index,'kind':'outside_certified_joint_safe_set','action':actual})
                    for action in Q_ACTIONS:
                        ideal=sum(w*h for w,h in zip(theta[action-1],node['hidden']+(Q(1),)))
                        if abs(score[action]-ideal)>EPSILON:
                            total_roundoff_failures+=1;failures.append({'state':index,'kind':'native_Q_roundoff','action':action,'error':str(score[action]-ideal)})
                    comparisons=[(node['baseline'],a) for a in range(6) if node['legal'][a] and a not in safe_actions]
                    if ordinal==target['ordinal'] and index==0:
                        comparisons.extend((target['action'],a) for a in range(6) if node['legal'][a] and a!=target['action'])
                        target_hit=actual==target['action']
                    for winner,opponent in comparisons:
                        if winner in TERMINALS and opponent in TERMINALS:
                            fixed_comparisons+=1;ok=(score[winner],-winner)>(score[opponent],-opponent)
                        else:
                            variable_comparisons+=1;ok=score[winner]-score[opponent]>=DELTA
                        if not ok:
                            total_margin_failures+=1;failures.append({'state':index,'kind':'native_margin','winner':winner,'opponent':opponent,'gap':str(score[winner]-score[opponent])})
                after,difference=paired_dp(nodes,actions,before)
                native_band=(Q.from_float(quality['root_gross_gain']['lo']),Q.from_float(quality['root_gross_gain']['hi']))
                check(max(native_band[0],difference[0][0])<=min(native_band[1],difference[0][1]),'independent_native_root_intersection')
                count=signs(difference);changed=sum(a!=node['baseline'] for a,node in zip(actions,nodes))
                check(changed==quality['changed_actions'],'actual_changed_action_count')
                if ordinal==target['ordinal']:
                    target_gain=difference[0];target_ndu_gain=tuple(Q(x) for x in ndu_independent['root_gain_exact'])
                detail={'ordinal':ordinal,'actions':actions,'baseline_values':[list(map(str,b)) for b in before],
                        'candidate_values':[list(map(str,b)) for b in after],'coupled_deltas':[list(map(str,b)) for b in difference],
                        'failures':failures}
                detail_pin=save(out/f'{ordinal:02d}.independent.json.gz',detail,True)
                report['worlds'].append({'ordinal':ordinal,'public_sha256':world['public_sha256'],'states':len(rows),
                    'native_quality':quality,'ndu_native_quality':ndu_quality,'ndu_independent':ndu_independent,
                    'independent_root_gain':list(map(str,difference[0])),
                    'independent_state_signs':count,'actual_changed_actions':changed,'detail':detail_pin,'semantic_failures':failures})
            ndu_pair=report['worlds'][-2:]
            pair_mean=tuple(sum(Q(w['ndu_independent']['root_gain_exact'][j]) for w in ndu_pair)/2 for j in (0,1))
            pair_all=all(w['ndu_independent']['all_augmented_states']['all_nonnegative'] for w in ndu_pair)
            check(ndu.exact_band(ndu_response['quality']['uniform_cohort_mean_cost_only_ndu_gain'])==pair_mean and
                  ndu.exact_band(ndu_response['quality']['uniform_cohort_mean_net_gain'])==pair_mean,'independent_ndu_pair_means')
            check(ndu_response['quality']['all_augmented_state_cost_only_ndu_noninferiority']==pair_all and
                  ndu_response['quality']['accepted']==ndu_response['quality']['full_requested_cohort_qualified']==(pair_all and pair_mean[0]>0),
                  'ndu_pair_acceptance_not_used_for_selection')
            print(json.dumps({'completed_worlds':len(report['worlds']),'native_calls':report['native_model_calls']}),flush=True)
        check(report['native_model_calls']==64 and report['linear_model_calls']==report['ndu_model_calls']==32 and len(report['worlds'])==64 and sum(w['states'] for w in report['worlds'])==29215,'complete_single_candidate_cohort')
        check(variable_comparisons==expected_variable==selected['exact_gate']['constraints'] and fixed_comparisons==expected_fixed,'all_compiler_comparisons_replayed')
        mean=[sum(Q(w['independent_root_gain'][j]) for w in report['worlds'])/64 for j in (0,1)]
        native_mean=[sum(Q.from_float(w['native_quality']['root_gross_gain'][k]) for w in report['worlds'])/64 for k in ('lo','hi')]
        independent_negative=sum(w['independent_state_signs']['negative'] for w in report['worlds'])
        independent_unresolved=sum(w['independent_state_signs']['unresolved'] for w in report['worlds'])
        native_all=all(w['native_quality']['all_state_gross_noninferiority'] for w in report['worlds'])
        external=total_membership_failures==0 and total_margin_failures==0 and total_roundoff_failures==0 and target_hit
        guarantee=Q(target['linear_lower'])
        lower_claim=bool(external and target_gain is not None and target_gain[0]>=guarantee and mean[0]>=guarantee/64)
        report.update(status='COMPARISON_COMPLETED',target_actual_action_matched=target_hit,
                      selected_root=target,selected_root_gain=list(map(str,target_gain)),
                      independent_mean_gain=list(map(str,mean)),independent_mean_display=list(map(float,mean)),
                      native_mean_gain=list(map(str,native_mean)),native_mean_display=list(map(float,native_mean)),
                      unsafe_actual_actions=total_membership_failures,native_margin_failures=total_margin_failures,
                      actual_roundoff_bound_failures=total_roundoff_failures,
                      independent_negative_states=independent_negative,independent_unresolved_states=independent_unresolved,
                      native_negative_states=sum(w['native_quality']['certified_negative_states'] for w in report['worlds']),
                      native_unresolved_states=sum(w['native_quality']['unresolved_states'] for w in report['worlds']),
                      native_all_state_accepted=native_all,external_safe_policy_certificate=external,
                      native_mean_strict_positive=native_mean[0]>0,
                      exact_policy_improvement_lower_bound_verified=lower_claim,
                      native_quality_qualified=bool(native_all and native_mean[0]>0 and external and lower_claim and not independent_negative and not independent_unresolved))
        ndu_mean=tuple(sum(Q(w['ndu_independent']['root_gain_exact'][j]) for w in report['worlds'])/64 for j in (0,1))
        ndu_augmented=sum(w['ndu_independent']['augmented_states'] for w in report['worlds'])
        check(ndu_augmented==199931,'complete_199931_cost_closure')
        ndu_negative=sum(w['ndu_independent']['all_augmented_states']['strict_negative'] for w in report['worlds'])
        ndu_unresolved=sum(w['ndu_independent']['all_augmented_states']['unresolved'] for w in report['worlds'])
        ndu_zero_negative=sum(w['ndu_independent']['zero_cost_states']['strict_negative'] for w in report['worlds'])
        ndu_zero_unresolved=sum(w['ndu_independent']['zero_cost_states']['unresolved'] for w in report['worlds'])
        ndu_all=all(w['ndu_native_quality']['all_augmented_states']['all_nonnegative'] for w in report['worlds'])
        ndu_guarantee=Q(target['ndu_c0_lower'])
        ndu_lower_claim=bool(external and target_ndu_gain is not None and target_ndu_gain[0]>=ndu_guarantee and ndu_mean[0]>=ndu_guarantee/64)
        linear_qualified=report['native_quality_qualified']
        ndu_qualified=bool(ndu_all and ndu_mean[0]>0 and external and ndu_lower_claim and not ndu_negative and not ndu_unresolved)
        report.update(linear_native_quality_qualified=linear_qualified,ndu_native_quality_qualified=ndu_qualified,
            native_quality_qualified=linear_qualified and ndu_qualified,
            joint_finite_TRAIN_reference_qualified=linear_qualified and ndu_qualified,
            ndu_augmented_states=ndu_augmented,ndu_negative_states=ndu_negative,ndu_unresolved_states=ndu_unresolved,
            ndu_zero_cost_negative_states=ndu_zero_negative,ndu_zero_cost_unresolved_states=ndu_zero_unresolved,
            ndu_mean_gain=list(map(str,ndu_mean)),ndu_mean_display=list(map(float,ndu_mean)),
            selected_root_ndu_gain=list(map(str,target_ndu_gain)),ndu_improvement_lower_bound_verified=ndu_lower_claim,
            full_runtime_owner_qualified=False,candidate_selection_changed=False,
            fixed_training_final_iterate=True,
            linear_value_guard_qualified=bool(native_all and native_mean[0]>0 and not independent_negative and not independent_unresolved),
            ndu_value_guard_qualified=bool(ndu_all and ndu_mean[0]>0 and not ndu_negative and not ndu_unresolved),
            value_guards_qualified=bool(native_all and native_mean[0]>0 and not independent_negative and not independent_unresolved
                                       and ndu_all and ndu_mean[0]>0 and not ndu_negative and not ndu_unresolved),
            external_sufficient_certificate_distinct_from_native_value_guards=True)
    except BaseException as error:
        report.update(status='FAILED',error=repr(error),traceback=traceback.format_exc(),native_quality_qualified=False,joint_finite_TRAIN_reference_qualified=False,linear_value_guard_qualified=False,ndu_value_guard_qualified=False,value_guards_qualified=False)
    finally:
        signal.setitimer(signal.ITIMER_REAL,0)
        try:
            for path in PINS:read(path)
            check((HERE/'PLAN.json').read_bytes()==plan_raw,'native_plan_unchanged')
            report['inputs_unchanged']=True
        except BaseException as error:
            report.update(status='FAILED_INPUT_RECHECK',inputs_unchanged=False,input_recheck_error=repr(error),native_quality_qualified=False,joint_finite_TRAIN_reference_qualified=False,linear_value_guard_qualified=False,ndu_value_guard_qualified=False,value_guards_qualified=False)
        report.update(finished_utc=datetime.now(timezone.utc).isoformat(),wall_seconds=time.monotonic()-start,
                      parent_cpu_seconds=time.process_time(),child_cpu_seconds=resource.getrusage(resource.RUSAGE_CHILDREN).ru_utime+resource.getrusage(resource.RUSAGE_CHILDREN).ru_stime,
                      peak_parent_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                      checks=dict(COUNTS),check_count=sum(COUNTS.values()))
        receipt=save(out/'RESULT.json',report)
        print(json.dumps({'status':report['status'],'native_quality_qualified':report.get('native_quality_qualified',False),
                          'receipt':receipt,'native_calls':report['native_model_calls'],'wall_seconds':report['wall_seconds'],'error':report.get('error')}),flush=True)
        if report['status'] in ('FAILED','FAILED_INPUT_RECHECK'):raise SystemExit(1)


if __name__=='__main__':main()
