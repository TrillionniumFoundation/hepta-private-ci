"""One post-failure analytic candidate, independent exact gate, original replay."""
import argparse
import datetime
from fractions import Fraction as F
import json
import os
from pathlib import Path
import resource
import time
import traceback

import numpy as np

from analytic_feasible_ray import construct
from event_common import (check_files,durable_json,exact_input_root,load_npz,
                          read_json,sha,verify_event)
from joint_curvature_compiler import exact_check,head,load_problem
from run_reference_v2 import freeze_candidate,replay_once


def verify_construction_inputs(root,protocol):
    path=root/'CONSTRUCTION_INPUTS_MANIFEST.json'
    if sha(path.read_bytes())!=protocol['construction_inputs_manifest_sha256']:
        raise ValueError('construction manifest binding')
    rows=check_files(root,'CONSTRUCTION_INPUTS_MANIFEST.json')
    summary=read_json(root/'precheck_recompiled/RESULT.json')
    for key,value in [('worlds',33),('states',13452),('groups',8202),
                      ('comparison_rows',19943),('all_constraints',36348),
                      ('reference_primal_pass',True)]:
        if summary[key]!=value:raise ValueError('reused precheck summary mismatch: '+key)
    original=read_json(root/'precheck_recompiled/REFERENCE_STRONG_MARGIN_PRIMAL_EXACT.json')
    if not original['primal_pass'] or F(original['minimum_comparison_slack_exact'])<=0:
        raise ValueError('reference was not strictly feasible')
    return rows


def scientific(root,protocol_sha,cost):
    protocol,before=verify_event(root,protocol_sha)
    construction_before=verify_construction_inputs(root,protocol)
    durable_json(root/'INPUT_AND_PROFILE_BEFORE.json',before)
    p=load_problem(root/'precheck_recompiled')
    saved=load_npz(root/'direction_input/LAST_ITERATE.npz')
    if set(saved)!={'x','theta'}:
        raise ValueError('unexpected partial iterate arrays')
    for vector in saved.values():
        if vector.shape!=(196,) or vector.dtype!=np.float64 or not np.isfinite(vector).all():
            raise ValueError('incomplete saved direction')
    if not np.array_equal(saved['theta'].view(np.uint64),(p['reference']+saved['x']).view(np.uint64)):
        raise ValueError('saved theta/reference/x identity mismatch')
    out=root/'construction';out.mkdir(exist_ok=False)
    began,cpu=time.monotonic(),time.process_time()
    cost['analytic_ray_constructions']=1
    theta,proof=construct(p,saved['x'])
    proof.update(wall_seconds=time.monotonic()-began,cpu_seconds=time.process_time()-cpu)
    durable_json(out/'ANALYTIC_RAY_PROOF.json',proof)
    with (out/'PROPOSAL_F64.npz').open('xb') as handle:
        np.savez_compressed(handle,theta=theta,alpha=np.asarray(proof['alpha_binary64']))
        handle.flush();os.fsync(handle.fileno())
    reloaded=load_npz(out/'PROPOSAL_F64.npz')['theta']
    if not np.array_equal(theta.view(np.uint64),reloaded.view(np.uint64)):
        raise ValueError('binary64 proposal save/reload changed parameter words')
    durable_json(out/'PROPOSAL_SAVE_RECEIPT.json',{
        'sha256':sha((out/'PROPOSAL_F64.npz').read_bytes()),
        'all_196_words_roundtrip_identical':True,'Actor_calls':0})
    cost['independent_exact_checks']=1
    began,cpu=time.monotonic(),time.process_time()
    check=exact_check(p,reloaded)
    check.update(wall_seconds=time.monotonic()-began,cpu_seconds=time.process_time()-cpu)
    durable_json(root/'PROPOSAL_EXACT_CHECK.json',check)
    positive=(F(check['minimum_comparison_slack_exact'])>0 and
              F(check['minimum_trust_slack_exact'])>0 and F(check['radius_slack_exact'])>0)
    strict=F(check['objective_exact'])<F(check['reference_objective_exact'])
    gate=check['primal_pass'] and check['reference_objective_not_exceeded_exact'] and positive and strict
    durable_json(root/'PRE_ACTOR_GATE.json',{
        'exact_original_constraints_pass':check['primal_pass'],
        'all_constraint_slacks_strictly_positive':positive,
        'head_norm_strictly_below_reference':strict,
        'exact_save_reload_gate_pass':gate,'Actor_calls':0,
        'fixed_problem_or_global_optimality_claimed':False})
    if not gate:
        return {'status':'analytic_proposal_rejected_before_Actor','proof':proof,'exact_check':check}
    base=exact_input_root(root)
    parent=read_json(base/'private/source/private/fit_53_A.json.gz')
    reference=read_json(base/'factorial_safeset_v1/closest_highest/PRIVATE_CANDIDATE_BEFORE_REPLAY.json.gz')
    for model,key in ((parent,'parent'),(reference,'reference')):
        if not np.array_equal(head(model).view(np.uint64),p[key].view(np.uint64)):
            raise ValueError('compiled checkpoint head identity mismatch')
    candidate,freeze=freeze_candidate(root,reference,parent,reloaded)
    worlds=replay_once(root,candidate,cost)
    actions_safe=all(not row['unsafe_actual_state_indices'] for row in worlds)
    values_safe=all(not row['laws'][law]['vs_reference']['negative_state_indices']
                    for row in worlds for law in ('independent','learned'))
    _,after=verify_event(root,protocol_sha)
    if before!=after or construction_before!=verify_construction_inputs(root,protocol):
        raise ValueError('frozen source/input/profile changed')
    durable_json(root/'INPUT_AND_PROFILE_AFTER.json',after)
    norm2=F(check['head_norm_squared_exact'])
    ref2=2*F(check['reference_objective_exact'])
    fixed2=F(freeze['fixed_w1_edit_norm_squared_exact'])
    return {'status':('reference_value_preserved_with_smaller_head_norm' if actions_safe and values_safe
                      else 'actual_Actor_or_reference_value_gate_failed'),
            'method':'post-failure analytic conservative ray; r2 SLSQP remains failed',
            'all_actual_actions_in_reference_safe_sets':actions_safe,
            'all_design_state_values_nondecreasing_vs_reference_both_laws':values_safe,
            'head_norm_strictly_reduced':strict,
            'candidate_head_norm':float(np.sqrt(float(norm2))),
            'reference_head_norm':float(np.sqrt(float(ref2))),
            'fixed_W1_deletion_norm':float(np.sqrt(float(fixed2))),
            'candidate_whole_network_norm_from_parent':float(np.sqrt(float(norm2+fixed2))),
            'reference_whole_network_norm_from_parent':float(np.sqrt(float(ref2+fixed2))),
            'candidate_head_norm_squared_exact':str(norm2),
            'reference_head_norm_squared_exact':str(ref2),
            'fixed_W1_deletion_norm_squared_exact':str(fixed2),
            'candidate_vs_reference_head_delta_norm':float(np.linalg.norm(reloaded-head(reference))),
            'candidate_Q147_norm_from_parent':float(np.linalg.norm((reloaded-head(parent))[:147])),
            'candidate_Belief49_norm_from_parent':float(np.linalg.norm((reloaded-head(parent))[147:])),
            'proof':proof,'exact_check':check,'candidate_freeze':freeze,'world_summaries':worlds,
            'candidate_f64_execution_verified':True,'candidate_F32_execution_claimed':False,
            'fixed_problem_or_global_optimality_claimed':False,
            'independent_holdout_tested':False,'live_checkpoint_modified':False,
            'input_source_profile_unchanged':True}


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--root',required=True);parser.add_argument('--protocol-sha256',required=True)
    args=parser.parse_args();root=Path(args.root).resolve()
    protocol,_=verify_event(root,args.protocol_sha256)
    verify_construction_inputs(root,protocol)
    durable_json(root/'REQUEST_CLAIM.json',{
        'event_id':protocol['event_id'],'protocol_sha256':args.protocol_sha256,
        'attempt':1,'utc':datetime.datetime.now(datetime.timezone.utc).isoformat()})
    cost={'Actor_calls':0,'solver_calls':0,'network_backward_calls':0,
          'analytic_ray_constructions':0,'independent_exact_checks':0,
          'new_worlds':0,'new_seeds':0,'test_worlds_read':0,'recompilation_calls':0}
    began,cpu=time.monotonic(),time.process_time()
    try:result=scientific(root,args.protocol_sha256,cost)
    except BaseException as exc:
        result={'status':'failed','error_type':type(exc).__name__,'error':str(exc),
                'traceback':traceback.format_exc()}
    result.update(cost=cost,wall_seconds=time.monotonic()-began,
                  cpu_seconds=time.process_time()-cpu,
                  maxrss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                  protocol_sha256=args.protocol_sha256,
                  scientific_scope='same already exposed 33 design worlds; new post-failure analytic method')
    durable_json(root/'RESULT.json',result)
    print(json.dumps({'status':result['status'],'wall_seconds':result['wall_seconds'],
                      'cost':cost},sort_keys=True),flush=True)


if __name__=='__main__':main()
