"""One deterministic SLSQP attempt; one immutable returned F32 endpoint."""
from pathlib import Path
import json,time
import numpy as np
import scipy
from scipy.linalg import expm  # load original second BLAS image; never call expm
from scipy.optimize import minimize
from io2241 import need,sha,canonical,external,decl,arrays,eq,save,write,save_arrays,recheck_inputs
from numeric_profile import RoundingGuard,observe
from f32_codec import decode_f32,encode_f32
from joint_inner import JointInner,fr

def finite_float(value):
    value=float(value)
    return value if np.isfinite(value) else None

def run(p,payload,out,counts):
    guard=RoundingGuard();expected=json.loads(decl(p,payload,'original_numeric_profile'))
    profile=observe(np,scipy,guard)
    need(canonical(profile)==canonical(expected),'exact original planning NumPy/SciPy/Python/BLAS/fenv/affinity')
    save(out,'NUMERIC_PROFILE_BEFORE.json',profile)
    data=arrays(external(p,'combined2241'))
    row_ids=arrays(decl(p,payload,'preflight_row_identities'))
    preflight=json.loads(decl(p,payload,'preflight_result'))
    need(preflight['status']=='COMPLETE_READ_ONLY_CONSTRAINT_COMPILATION' and
         preflight['inputs_sha256']==p['external_inputs']['combined2241']['sha256'] and
         preflight['row_identities']['sha256']==p['declarations']['preflight_row_identities']['sha256'],'same qualified comparison compiler')
    bp4_raw=external(p,'BP4');R_raw=external(p,'R')
    bp4={k:np.asarray(v,np.float64) for k,v in decode_f32(bp4_raw).items()}
    R={k:np.asarray(v,np.float64) for k,v in decode_f32(R_raw).items()}
    need(all(eq(bp4[k],R[k]) for k in ('w1','b1')),'common immutable trunk')
    need(eq(np.column_stack((bp4['w2'],bp4['b2'])),data['reference_head']),'actual BP4 full reference')
    inner=JointInner(data,np.column_stack((R['w2'],R['b2'])),row_ids)
    frozen=save(out,'COMPILED_INNER.json.gz',inner.freeze_description())
    matrix=save_arrays(out,'SOLVER_APPROXIMATION.npz',A=inner.A,rhs=inner.rhs_float,center_BP4=inner.base,
                       center_R=inner.reference,radius_squared=np.asarray(float(inner.t2)))
    save(out,'BEFORE_SOLVER_FROZEN.json',{'protocol_sha256':p['_protocol_sha256'],'compiled':frozen,'approximation':matrix,
         'counts':counts.copy(),'candidate_selection':'sole returned endpoint only','no_solver_has_run':counts['new_optimizer']==0})
    cost={'objective_evaluations':0,'objective_jacobian_evaluations':0,'linear_constraint_evaluations':0,
          'linear_jacobian_evaluations':0,'ball_constraint_evaluations':0,'ball_jacobian_evaluations':0,
          'iteration_callbacks':0,'trace_diagnostic_linear_evaluations':0}
    begin=time.monotonic()
    def fun(x):
        cost['objective_evaluations']+=1
        if cost['objective_evaluations']==1:
            save(out,'SOLVER_FIRST_OBJECTIVE.json',{'sole_SLSQP_invocation_has_entered':True,'counts':counts.copy()})
        v=x-inner.base;return .5*float(v@v)
    def jac(x):cost['objective_jacobian_evaluations']+=1;return x-inner.base
    def linear(x):cost['linear_constraint_evaluations']+=1;return inner.A@(x-inner.base)-inner.rhs_float
    def linear_jac(x):cost['linear_jacobian_evaluations']+=1;return inner.A
    def ball(x):
        cost['ball_constraint_evaluations']+=1;v=x-inner.reference
        return float(inner.t2)-float(v@v)
    def ball_jac(x):cost['ball_jacobian_evaluations']+=1;return -2*(x-inner.reference)
    def callback(x):
        guard.check();cost['iteration_callbacks']+=1
        # Trace every iteration, but never serialize or select its weights.
        cost['trace_diagnostic_linear_evaluations']+=1
        delta=x-inner.base;z=x-inner.reference
        row={'iteration':cost['iteration_callbacks'],'wall_seconds':time.monotonic()-begin,
             'objective':finite_float(.5*float(delta@delta)),
             'min_approximate_linear_residual':finite_float(np.min(inner.A@delta-inner.rhs_float)),
             'approximate_ball_residual':finite_float(float(inner.t2)-float(z@z)),'cost':cost.copy()}
        with (out/'ITERATIONS.jsonl').open('ab') as f:f.write(canonical(row)+b'\n');f.flush()
    need(p['solver']=={'method':'SLSQP','maxiter':1024,'ftol':1e-13,'start':'actual_BP4_Q147','numerical_solves':1,
                      'intermediate_selection':False,'pre_solver_projection':False},'fixed solver policy')
    guard.check();counts['new_optimizer']+=1
    result=minimize(fun,inner.base.copy(),jac=jac,method='SLSQP',
        constraints=[{'type':'ineq','fun':linear,'jac':linear_jac},{'type':'ineq','fun':ball,'jac':ball_jac}],
        callback=callback,options={'maxiter':1024,'ftol':1e-13,'disp':False})
    guard.check()
    x=np.asarray(result.x,np.float64).copy()
    endpoint=save_arrays(out,'NUMERICAL_ENDPOINT.npz',q147=x,
        multipliers=np.asarray(getattr(result,'multipliers',[]),np.float64))
    counts['numerical_endpoints_returned']+=1
    termination={'success':bool(result.success),'status':int(result.status),'message':str(result.message),
                 'nit':int(result.nit),'fun':finite_float(result.fun),'cost':cost,'wall_seconds':time.monotonic()-begin,
                 'endpoint':endpoint,'finite_endpoint':bool(x.shape==(147,) and np.isfinite(x).all())}
    save(out,'SOLVER_TERMINATION.json',termination)
    if not termination['finite_endpoint']:
        return {'status':'NO_FINITE_ENDPOINT_RETAINED_BP4','solver':termination,'stored_gate':False,
                'audit_eligible':False,'selected_sha256':p['BP4_sha256'],'continuous_or_discrete_optimality_proved':False}
    stored,proof=inner.stored_proof(x)
    proof_pin=save(out,'STORED_WORD_PROOF.json.gz',proof)
    network={k:v.copy() for k,v in bp4.items()}
    network['w2'][:3]=stored.reshape(3,49)[:,:48]
    network['b2'][:3]=stored.reshape(3,49)[:,48]
    candidate,mapping=encode_f32({'network':network})
    decoded={k:np.asarray(v,np.float64) for k,v in decode_f32(candidate).items()}
    need(all(eq(decoded[k],bp4[k]) for k in ('w1','b1')) and eq(decoded['w2'][3],bp4['w2'][3])
         and eq(decoded['b2'][3],bp4['b2'][3]),'all immutable trunk/Belief words preserved')
    need(eq(np.column_stack((decoded['w2'][:3],decoded['b2'][:3])).ravel(),stored),'exact proven stored Q words')
    blob=write(out,'CANDIDATE_FROZEN.safetensors',candidate);counts['new_checkpoints']+=1
    freeze=save(out,'CANDIDATE_FREEZE.json',{'protocol_sha256':p['_protocol_sha256'],'candidate':blob,
        'source_BP4_sha256':sha(bp4_raw),'numeric_endpoint':endpoint,'compiled_inner':frozen,'stored_proof':proof_pin,
        'whole_checkpoint_has_all_four_tensors':True,'tensor_storage_map':mapping,'candidate_count':1,
        'intermediate_or_best_iteration_selection':False,'body_B_unchanged':True})
    dual=inner.dual_lower_bound(getattr(result,'multipliers',[]),proof['continuous_inner'],proof['stored_point_in_continuous_inner'])
    need(not (proof['stored_executable_geometry_gate'] and
         dual['same_multiplier_ball_separation']['fixed_labels_stored_F32_with_original_R_radius_infeasible_proved']),
         'no executable witness versus outer infeasibility contradiction')
    dual_pin=save(out,'CONTINUOUS_INNER_DUAL_BOUND.json',dual)
    need(canonical(observe(np,scipy,guard))==canonical(expected),'same original numerical profile after planning')
    counts['input_final_rechecks']=recheck_inputs()
    save(out,'NUMERIC_PROFILE_AFTER.json',observe(np,scipy,guard))
    return {'status':'COMPLETE_ONE_JOINT_Q147_ENDPOINT','solver':termination,'candidate':blob,'candidate_freeze':freeze,
        'stored_proof':proof_pin,'stored_gate':proof['stored_executable_geometry_gate'],
        'continuous_inner_dual_bound':dual_pin,
        'audit_eligible':proof['stored_executable_geometry_gate'],
        'continuous_inner_feasible':proof['continuous_inner']['feasible'],
        'stored_point_in_continuous_inner':proof['stored_point_in_continuous_inner']['feasible'],
        'continuous_or_discrete_optimality_proved':False,'all_fixed_terminal_comparisons_pass':True,
        'body_B_words_unchanged':True,'selected_sha256':p['BP4_sha256'],'candidate_not_adopted_before_original_Actor_audit':True,
        'live_model_mutated':False,'automatic_retry':False,'counts':counts.copy(),
        'scope':'Fixed exposed289 policies; exact stored feasibility is independent of numerical solver success/continuous optimality. Existing prior failed gates remain unchanged.'}
