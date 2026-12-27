"""One reconstructed v2 design event, one proposal and one original Actor replay."""
import argparse
import copy
import datetime
from fractions import Fraction as F
import gzip
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import traceback

import numpy as np

from event_common import (canonical, check_profile, durable_json, exact_input_root,
                          load_npz, read_json, sha, verify_event)
from joint_curvature_compiler import exact_check, frac, head, load_problem


def run_child(root, script, protocol_sha, name, limit):
    with (root / (name+'.stdout')).open('xb') as stdout, (root / (name+'.stderr')).open('xb') as stderr:
        began = time.monotonic()
        process = subprocess.Popen([sys.executable, '-B', str(root/'source'/script),
                                    '--root', str(root), '--protocol-sha256', protocol_sha],
                                   stdout=stdout, stderr=stderr)
        try:
            code = process.wait(timeout=limit)
            timed_out = False
        except subprocess.TimeoutExpired:
            process.kill()  # Own worker, including its numerical-library threads.
            code = process.wait()
            timed_out = True
        receipt = {'script': script, 'returncode': code, 'hard_wall_seconds': limit,
                   'timed_out': timed_out, 'wall_seconds': time.monotonic()-began,
                   'automatic_retries': 0}
        durable_json(root/(name+'_PROCESS_RECEIPT.json'), receipt)
        return receipt


def check_recompilation(root):
    result = read_json(root/'precheck_recompiled/RESULT.json')
    expected = read_json(root/'EXPECTED_PRECHECK_SUMMARY.json')
    for key in ('worlds', 'states', 'groups', 'comparison_rows', 'all_constraints',
                'groups_with_safe_actions_outside_prior_parent_safe'):
        if result[key] != expected[key]:
            raise ValueError('recompilation aggregate mismatch: '+key)
    if (result['status'] != 'precheck_completed' or result['empty_common_safe_groups']
            or result['nonuniform_reference_action_groups'] or not result['reference_primal_pass']
            or result['reference_negative_comparison_count'] != 0):
        raise ValueError('reference precheck failed')
    for key, old_key in [('reference_minimum_comparison_slack_exact', 'reference_minimum_slack_exact'),
                         ('reference_objective_exact', 'reference_objective_exact')]:
        if F(result[key]) != F(expected[old_key]):
            raise ValueError('recompilation exact reference mismatch: '+key)
    cost = result['cost']
    for key, value in [('baseline_residual_rows',26904), ('law_graphs_validated',66),
                       ('all_action_edges_validated',29164), ('solver_calls',0), ('Actor_calls',0),
                       ('new_worlds',0), ('new_seeds',0), ('test_worlds_read',0)]:
        if cost[key] != value:
            raise ValueError('recompilation count mismatch: '+key)
    durable_json(root/'RECOMPILATION_COMPARISON.json', {
        'same_frozen_inputs_and_compiler': True, 'recorded_old_aggregates_match': True,
        'old_original_output_bytes_recovered': False,
        'original_matrix_byte_equality_claimed': False,
        'comparison_constraints':19943, 'all_constraints':36348,
        'reference_exact_primal_pass':True,
        'reference_minimum_slack_exact':result['reference_minimum_comparison_slack_exact'],
        'new_execution_cost':cost})
    return result


def freeze_candidate(root, reference, parent, theta):
    candidate = copy.deepcopy(reference)
    matrix = np.asarray(theta, dtype=np.float64).reshape(4,49)
    if not np.isfinite(matrix).all():
        raise ValueError('nonfinite proposal')
    candidate['network']['w2'] = matrix[:,:48].tolist()
    candidate['network']['b2'] = matrix[:,48].tolist()
    for key in reference:
        if key != 'network' and candidate[key] != reference[key]:
            raise ValueError('non-network mutation')
    for key in ('w1','b1'):
        if candidate['network'][key] != reference['network'][key]:
            raise ValueError('upstream mutation')
    pw1, rw1 = np.asarray(parent['network']['w1']), np.asarray(reference['network']['w1'])
    if not np.all(rw1[:,3]==0) or not np.array_equal(np.delete(pw1,3,axis=1),np.delete(rw1,3,axis=1)):
        raise ValueError('wrong fixed W1 charge-column deletion')
    if parent['network']['b1'] != reference['network']['b1']:
        raise ValueError('reference b1 mismatch')
    out = root/'candidate'
    out.mkdir(exist_ok=False)
    raw = gzip.compress(canonical(candidate), mtime=0)
    path = out/'CANDIDATE_FROZEN_PRIVATE.json.gz'
    with path.open('xb') as handle:
        handle.write(raw); handle.flush(); os.fsync(handle.fileno())
    if path.read_bytes()!=raw or not np.array_equal(head(read_json(path)).view(np.uint64),theta.view(np.uint64)):
        raise ValueError('candidate parameter word readback failed')
    receipt = {'path':path.name, 'bytes':len(raw), 'sha256':sha(raw),
               'utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),
               'head_words':196, 'head_storage_semantics':'JSON exact binary64 roundtrip',
               'Actor_calls_before_freeze':0, 'new_seeds':0, 'test_worlds_read':0,
               'fixed_w1_edit_norm_squared_exact':str(sum((frac(x)**2 for x in (rw1-pw1).ravel()),F(0))),
               'all_nonhead_reference_values_unchanged':True}
    durable_json(out/'CANDIDATE_FREEZE.json',receipt)
    return candidate,receipt


def compare_values(candidate, baseline, root_index):
    delta = [a-b for a,b in zip(candidate,baseline)]
    return {'root_delta_exact':str(delta[root_index]),
            'minimum_state_delta_exact':str(min(delta)),
            'maximum_state_delta_exact':str(max(delta)),
            'negative_state_indices':[i for i,x in enumerate(delta) if x<0],
            'improved_states':sum(x>0 for x in delta),
            'unchanged_states':sum(x==0 for x in delta)}


def replay_once(root,candidate,cost):
    base=exact_input_root(root)
    sys.path.insert(0,str(base/'private/source/vendor'))
    from original import load_context
    from fixed_value_core import prepare_law,evaluate,verify_baseline
    pins0=read_json(base/'private/source/original_sources/ORIGINAL_SOURCE_PINS.json')
    pins={key:{'bytes':value['bytes'],'sha256':value['sha256']} for key,value in pins0.items()}
    _,Actor,*_=load_context(np,base/'private/source/original_sources',pins,cost)
    actor=Actor(candidate)
    prior=read_json(base/'results/design33/PRE_SOLVER_RECEIPT.json')
    choices=read_json(root/'precheck_recompiled/REFERENCE_GROUP_CHOICES_PRIVATE.json')
    safe=[None]*13452
    for choice in choices:
        for index in choice['members']:
            if safe[int(index)] is not None:raise ValueError('overlapping reference-safe groups')
            safe[int(index)]=set(choice['safe'])
    if any(value is None for value in safe):raise ValueError('incomplete safe sets')
    parent_cache=load_npz(base/'safeset_q147_v1/FROZEN_FULL_CALIBRATION_FORWARD.npz')
    v1root=root/'comparison_inputs/v1/output'
    v1result=read_json(v1root/'RESULT.json')
    v1freeze=read_json(v1root/'CANDIDATE_FREEZE.json')
    if sha((v1root/'CANDIDATE_FROZEN_PRIVATE.json.gz').read_bytes()) != v1freeze['sha256']:
        raise ValueError('v1 frozen candidate binding')
    if v1result['candidate_freeze']['sha256'] != v1freeze['sha256']:
        raise ValueError('v1 original replay binding')
    out=root/'replay';out.mkdir(exist_ok=False)
    worlds=[];offset=0
    for wi,item in enumerate(prior['inputs']):
        phase,index=item['phase'],item['index']
        if phase not in ('old','train','validation'):raise ValueError('forbidden evaluation phase')
        short=f'{phase}_{index:02d}';prefix=f'{wi:02d}_{short}'
        world_path=base/f'private/worlds/{short}_inputs.json.gz'
        if sha(world_path.read_bytes()) != item['sha256']:raise ValueError('world identity')
        world=read_json(world_path);n=len(world['states']);masks=np.asarray(world['masks'],dtype=bool)
        root_index=int(world['root'])
        reference_values=read_json(root/f'inputs/reference/{short}_exact_values.json.gz')
        reference_forward=load_npz(root/f'inputs/reference/{short}_full_replay.npz')
        v1values=read_json(v1root/f'replay/{prefix}_values.json.gz')
        v1forward=load_npz(v1root/f'replay/{prefix}_forward.npz')
        v1summary=v1result['world_summaries'][wi]
        if (v1summary['world'],v1summary['phase'],v1summary['index'],v1summary['states']) != (wi,phase,index,n):
            raise ValueError('v1 state/world identity')
        reference_actions=np.asarray(reference_forward['candidate_actions'],dtype=np.int64)
        v1actions=np.asarray(v1forward['actions'],dtype=np.int64)
        for scores,actions in ((reference_forward['candidate_q'],reference_actions),(v1forward['q'],v1actions)):
            if scores.shape!=(n,6) or not np.isfinite(scores).all() or not np.array_equal(np.where(masks,scores,-np.inf).argmax(axis=1),actions):
                raise ValueError('reference/v1 saved first-argmax binding')
        rows=[]
        for state in world['states']:
            rows.append(actor.predict(world['public'],state));cost['Actor_calls']+=1
            if cost['Actor_calls']>13452:raise ValueError('Actor cap')
        q=np.asarray([row['q'] for row in rows],dtype=np.float64)
        if q.shape!=(n,6) or not np.isfinite(q).all():raise ValueError('nonfinite/full Actor shape')
        actions=np.where(masks,q,-np.inf).argmax(axis=1).tolist()
        unsafe=[i for i,a in enumerate(actions) if a not in safe[offset+i]]
        parent_actions=parent_cache['parent_actions'][offset:offset+n]
        with (out/(prefix+'_forward.npz')).open('xb') as handle:
            np.savez_compressed(handle,q=q,actions=np.asarray(actions),
                                belief=np.asarray([row['belief'] for row in rows]),
                                logit=np.asarray([row['logit'] for row in rows]),
                                mass=np.asarray([row['mass'] for row in rows]),
                                bank=np.asarray([row['bank'] for row in rows]))
        law_summary={};all_values={}
        for law_name in ('independent','learned'):
            law=prepare_law(world['raw_laws'][law_name],world['states'],world['masks'],cost)
            ref=list(map(F,reference_values[law_name]['candidate_values']))
            par=list(map(F,reference_values[law_name]['parent_values']))
            previous=list(map(F,v1values[law_name]['candidate']))
            if par!=list(map(F,v1values[law_name]['parent'])):raise ValueError('v1 parent value mismatch')
            if len(ref)!=n or len(par)!=n or len(previous)!=n:raise ValueError('value extent')
            # Saved v1 policy gets exact substitution only, with no new Actor/DP.
            verify_baseline(law,v1actions.tolist(),previous,cost)
            value=evaluate(law,actions,cost,66,26904)
            law_summary[law_name]={
                'vs_reference':compare_values(value,ref,root_index),
                'vs_parent':compare_values(value,par,root_index),
                'vs_v1':compare_values(value,previous,root_index)}
            all_values[law_name]={key:[str(x) for x in vector] for key,vector in
                                  [('candidate',value),('reference',ref),('parent',par),('v1',previous)]}
        row={'world':wi,'phase':phase,'index':index,'states':n,
             'unsafe_actual_state_indices':unsafe,
             'changed_actions_vs_reference':int(np.sum(np.asarray(actions)!=reference_actions)),
             'changed_actions_vs_parent':int(np.sum(np.asarray(actions)!=parent_actions)),
             'changed_actions_vs_v1':int(np.sum(np.asarray(actions)!=v1actions)),
             'laws':law_summary}
        durable_json(out/(prefix+'_values_PRIVATE.json.gz'),all_values,True)
        durable_json(out/(prefix+'_summary.json'),row)
        worlds.append(row);offset+=n
        print(json.dumps({'stage':'Actor_and_DAG','completed_worlds':wi+1,
                          'Actor_calls':cost['Actor_calls'],'candidate_DAG_passes':cost['fresh_value_passes']}),flush=True)
    if offset!=13452 or cost['Actor_calls']!=13452 or cost['fresh_value_passes']!=66 or cost['fresh_value_updates']!=26904:
        raise ValueError('incomplete unique candidate replay')
    return worlds


def scientific(root,protocol_sha,cost):
    protocol,before=verify_event(root,protocol_sha)
    durable_json(root/'INPUT_AND_PROFILE_BEFORE.json',before)
    recompile=run_child(root,'recompile_worker.py',protocol_sha,'RECOMPILATION',300)
    if recompile['returncode']!=0 or recompile['timed_out']:
        return {'status':'recompilation_failed','process':recompile}
    precheck=check_recompilation(root)
    cost['solver_calls']=1
    solver_process=run_child(root,'v2_solver_worker.py',protocol_sha,'SOLVER',180)
    if solver_process['returncode']!=0 or solver_process['timed_out']:
        return {'status':'solver_failed_or_timeout','process':solver_process,'precheck_cost':precheck['cost']}
    solver=read_json(root/'solver/SOLVER_RESULT.json')
    p=load_problem(root/'precheck_recompiled')
    proposal=load_npz(root/'solver/SOLVER_OUTPUT.npz')
    check=exact_check(p,proposal['theta'],proposal['multipliers'],512)
    durable_json(root/'PROPOSAL_EXACT_CHECK.json',check)
    gate=check['primal_pass'] and check['reference_objective_not_exceeded_exact']
    durable_json(root/'PRE_ACTOR_GATE.json',{'exact_original_constraints_and_norm_pass':gate,
                 'solver_success':solver['success'],'Actor_calls':0,
                 'near_optimality_gap_pass':check.get('fixed_problem_gap_le_1e_minus_8',False),
                 'solver_success_or_near_optimality_does_not_replace_exact_feasibility':True})
    if not gate:
        return {'status':'proposal_rejected_before_Actor','solver':solver,'exact_check':check,
                'precheck_cost':precheck['cost']}
    base=exact_input_root(root)
    parent=read_json(base/'private/source/private/fit_53_A.json.gz')
    reference=read_json(base/'factorial_safeset_v1/closest_highest/PRIVATE_CANDIDATE_BEFORE_REPLAY.json.gz')
    if not np.array_equal(head(parent).view(np.uint64),p['parent'].view(np.uint64)) or not np.array_equal(head(reference).view(np.uint64),p['reference'].view(np.uint64)):
        raise ValueError('compiled model head identity mismatch')
    candidate,freeze=freeze_candidate(root,reference,parent,proposal['theta'])
    worlds=replay_once(root,candidate,cost)
    actions_safe=all(not row['unsafe_actual_state_indices'] for row in worlds)
    values_safe=all(not row['laws'][law]['vs_reference']['negative_state_indices']
                    for row in worlds for law in ('independent','learned'))
    strict=F(check['objective_exact'])<F(check['reference_objective_exact'])
    _,after=verify_event(root,protocol_sha)
    if before!=after:raise ValueError('input/source/profile changed during event')
    durable_json(root/'INPUT_AND_PROFILE_AFTER.json',after)
    theta=proposal['theta'];parent_head=head(parent);reference_head=head(reference)
    return {'status':('reference_value_preserved_with_smaller_head_norm' if strict else 'reference_value_preserved_no_strict_norm_gain') if actions_safe and values_safe else 'actual_Actor_or_reference_value_gate_failed',
            'all_actual_actions_in_reference_safe_sets':actions_safe,
            'all_design_state_values_nondecreasing_vs_reference_both_laws':values_safe,
            'head_norm_strictly_reduced':strict,
            'candidate_head_norm':float(np.linalg.norm(theta-parent_head)),
            'reference_head_norm':float(np.linalg.norm(reference_head-parent_head)),
            'candidate_vs_reference_head_delta_norm':float(np.linalg.norm(theta-reference_head)),
            'candidate_Q147_norm_from_parent':float(np.linalg.norm((theta-parent_head)[:147])),
            'candidate_Belief49_norm_from_parent':float(np.linalg.norm((theta-parent_head)[147:])),
            'candidate_head_words_changed_from_reference':int(np.sum(theta.view(np.uint64)!=reference_head.view(np.uint64))),
            'candidate_freeze':freeze,'solver':solver,'exact_check':check,
            'world_summaries':worlds,'precheck_cost':precheck['cost'],
            'candidate_f64_execution_verified':True,'candidate_F32_execution_claimed':False,
            'independent_holdout_tested':False,'live_checkpoint_modified':False,
            'input_source_profile_unchanged':True}


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--root',required=True);parser.add_argument('--protocol-sha256',required=True)
    args=parser.parse_args();root=Path(args.root).resolve()
    protocol,_=verify_event(root,args.protocol_sha256)
    if os.statvfs(root).f_bavail*os.statvfs(root).f_frsize<256*1024*1024:
        raise ValueError('disk reserve below frozen minimum')
    durable_json(root/'REQUEST_CLAIM.json',{'event_id':protocol['event_id'],
                 'protocol_sha256':args.protocol_sha256,'attempt':1,
                 'utc':datetime.datetime.now(datetime.timezone.utc).isoformat()})
    cost={'Actor_calls':0,'solver_calls':0,'new_worlds':0,'new_seeds':0,
          'test_worlds_read':0,'network_backward_calls':0}
    began,cpu=time.monotonic(),time.process_time()
    try:result=scientific(root,args.protocol_sha256,cost)
    except BaseException as exc:
        result={'status':'failed','error_type':type(exc).__name__,'error':str(exc),
                'traceback':traceback.format_exc()}
    result.update(cost=cost,wall_seconds=time.monotonic()-began,
                  main_cpu_seconds=time.process_time()-cpu,
                  protocol_sha256=args.protocol_sha256,
                  scientific_scope='same already_exposed 33 design worlds; no fresh generalization claim')
    durable_json(root/'RESULT.json',result)
    print(json.dumps({'status':result['status'],'wall_seconds':result['wall_seconds'],
                      'cost':cost},sort_keys=True),flush=True)


if __name__=='__main__':
    main()
