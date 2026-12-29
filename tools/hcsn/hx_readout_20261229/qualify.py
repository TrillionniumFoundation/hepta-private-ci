"""Synthetic integration: pinned HX renewal features -> observable readout.

All targets and priors are explicit synthetic constructions. Tests establish
conditional numerical integration, not knowledge injection, held-out quality,
or a general replacement for backbone training. Existing sources are read only.
"""
import time
STARTED, CPU_STARTED = time.perf_counter(), time.process_time()
import argparse
import hashlib
import importlib.util
import json
import platform
from pathlib import Path
import resource
import sys
sys.dont_write_bytecode = True
import numpy as np
import scipy
from scipy.special import logsumexp

HX_SHA256 = '8401fcc3379d07ad098cc1c9d8ee3964285e0df01e9546024c9b262287c7ce49'
API_BLOB = 'da657b41854b7a69cb48e432234a4a27bd949eca'
API_COMMIT = '1301606207b80cc445290ab14850603a9cb3af2a'


def load_pinned(name, path, expected, *, git_blob=False):
    data=path.read_bytes()
    actual=(hashlib.sha1(b'blob '+str(len(data)).encode()+b'\0'+data).hexdigest()
            if git_blob else hashlib.sha256(data).hexdigest())
    if actual!=expected:
        raise ImportError(f'{name} source differs from the fixed integration input')
    spec=importlib.util.spec_from_file_location(name,path)
    module=importlib.util.module_from_spec(spec);sys.modules[name]=module;spec.loader.exec_module(module)
    return module,{'path':str(path),'sha256':hashlib.sha256(data).hexdigest(),
                   'git_blob':hashlib.sha1(b'blob '+str(len(data)).encode()+b'\0'+data).hexdigest()}


def log_probability(scores):
    return scores-logsumexp(scores,axis=1,keepdims=True)


def replay(hidden,field,target):
    actual=log_probability(hidden@field.T)
    centered=target-target.mean(axis=1,keepdims=True)
    observed=actual-actual.mean(axis=1,keepdims=True)
    residual=np.abs(centered-observed)
    return {'admitted':bool(np.all(residual<=1e-8+1e-8*np.abs(centered))),
            'centered_log_probability_max_abs_residual':float(residual.max()),
            'log_probability_max_abs_residual':float(np.max(np.abs(actual-target))),
            'probability_max_abs_residual':float(np.max(np.abs(np.exp(actual)-np.exp(target))))}


def main():
    here=Path(__file__).resolve().parent
    parser=argparse.ArgumentParser()
    parser.add_argument('--output',default=str(here/'RESULTS.local.json'))
    parser.add_argument('--hx-model',default=str(here.parent/'hx_renewal_20261229/model.py'))
    parser.add_argument('--readout',default=str(here.parents[1]/'parameter_field/observable_readout.py'))
    args=parser.parse_args();cost={}
    def timed(name,function):
        start=time.perf_counter();value=function()
        cost[name]=cost.get(name,0.)+time.perf_counter()-start
        return value
    hx,hx_source=timed('load_and_verify_hx',lambda:load_pinned('hx_readout_frozen_hx',Path(args.hx_model),HX_SHA256))
    api,api_source=timed('load_and_verify_readout',lambda:load_pinned('hx_readout_frozen_api',Path(args.readout),API_BLOB,git_blob=True))
    rng=np.random.default_rng(29122027)
    plans=[]
    for _ in range(24):
        plans.append((rng.uniform(.025,1.2,8),rng.uniform(.04,1.6,8),rng.uniform(.1,.9,2)))
    theta=hx.kernel.BASE.copy()
    def features(parameters):
        rows=[]
        for xs,dts,initial in plans:
            flow=hx.sequence(parameters,xs,dts,initial)
            rows.append([*flow['value'],1.])
        return np.asarray(rows)
    hidden=timed('original_feature_generation',lambda:features(theta))
    singular=np.linalg.svd(hidden,compute_uv=False)
    assert np.linalg.matrix_rank(hidden)==4
    outcomes=7
    prior=rng.normal(scale=.3,size=(outcomes,4))
    fixture_field=rng.normal(scale=.4,size=(outcomes,4))
    target=timed('synthetic_target_generation',lambda:log_probability(hidden@fixture_field.T))
    solved=timed('reachable_readout_solve',lambda:api.solve_observable_readout(hidden,target,prior=prior))
    reachable=timed('reachable_candidate_replay',lambda:replay(hidden,solved.field,target))
    assert reachable['admitted']
    # Construct a feasible edit in the nullspace of two actual old inputs.
    # The cost of deliberately constructing this synthetic target is included.
    def make_retained_fixture():
        keep=hidden[:2]
        _,sk,vh=np.linalg.svd(keep,full_matrices=True)
        rank=int(np.sum(sk>sk[0]*1e-12));null=vh[rank:].T
        assert rank==2 and null.shape[1]==2
        change=rng.normal(scale=.25,size=(outcomes,2))@null.T
        change-=change.mean(axis=0,keepdims=True)
        field=prior+change
        old=log_probability(keep@prior.T)
        edit=log_probability(hidden[2:]@field.T)
        return keep,old,edit,field
    keep,old_target,edit_target,retained_fixture=timed('synthetic_retained_target_construction',make_retained_fixture)
    joint=np.vstack([edit_target,old_target]);joint_hidden=np.vstack([hidden[2:],keep])
    retained=timed('retained_joint_solve',lambda:api.solve_observable_readout(joint_hidden,joint,prior=prior))
    edit_replay=timed('retained_candidate_replay',lambda:replay(hidden[2:],retained.field,edit_target))
    keep_replay=timed('retained_candidate_replay',lambda:replay(keep,retained.field,old_target))
    assert edit_replay['admitted'] and keep_replay['admitted']
    keep_change=float(np.linalg.norm(keep@(retained.field-prior).T))
    assert keep_change<1e-10
    # Rank deficiency alone is valid when observations are consistent.
    deficient_hidden=np.repeat(hidden[:1],3,axis=0)
    deficient_target=np.repeat(target[:1],3,axis=0)
    deficient=timed('rank_deficient_consistent_solve',lambda:api.solve_observable_readout(deficient_hidden,deficient_target,prior=prior))
    assert deficient.diagnostics['numerical_rank']==1
    assert deficient.diagnostics['remaining_parameter_dimensions']==22
    deficient_replay=replay(deficient_hidden,deficient.field,deficient_target)
    assert deficient_replay['admitted']
    rejections={}
    def must_reject(name,function):
        start=time.perf_counter()
        try:function()
        except api.ObservationMismatchError as exc:rejections[name]=str(exc)
        else:raise AssertionError(name+' was not rejected')
        cost[name]=time.perf_counter()-start
    # Same real input, contradictory full probabilities.
    changed_row=log_probability(target[:1]+np.array([[.8,-.4,0,0,0,0,0]]))
    contradiction=np.vstack([target[:1],changed_row])
    must_reject('contradictory_identical_input',lambda:api.solve_observable_readout(np.repeat(hidden[:1],2,axis=0),contradiction,prior=prior))
    # Deliberate numerical rank truncation removes a needed target direction.
    cutoff=float((singular[1]+singular[2])/(2*singular[0]))
    must_reject('unreachable_after_rank_truncation',lambda:api.solve_observable_readout(hidden,target,prior=prior,rcond=cutoff))
    projected=timed('explicit_projected_fit',lambda:api.solve_observable_readout(hidden,target,prior=prior,rcond=cutoff,require_consistent=False))
    assert projected.diagnostics['numerical_rank']==2 and not projected.diagnostics['consistent_at_tolerance']
    # A complete rank-four keep set leaves no observable feature direction
    # available for a contradictory edit of its first input.
    prior_target=log_probability(hidden@prior.T)
    contradictory_edit=log_probability(prior_target[:1]+np.array([[.6,-.2,0,0,0,0,0]]))
    must_reject('conflicting_edit_with_full_rank_keep_set',lambda:api.solve_observable_readout(np.vstack([hidden,hidden[:1]]),np.vstack([prior_target,contradictory_edit]),prior=prior))
    # Reordering actual state coordinates invalidates a stale field. Applying
    # the same known permutation to its columns provides an exact control.
    permutation=[1,0,2,3];permuted=hidden[:,permutation]
    stale_coordinate=timed('stale_coordinate_replay',lambda:replay(permuted,solved.field,target))
    corrected_coordinate=timed('corrected_coordinate_replay',lambda:replay(permuted,solved.field[:,permutation],target))
    assert not stale_coordinate['admitted'] and corrected_coordinate['admitted']
    # Also re-execute the pinned dynamics under changed financial parameters;
    # reusing the old readout does not preserve the old probability equations.
    changed_theta=theta.copy();changed_theta[2]=.35
    changed_hidden=timed('changed_dynamics_feature_generation',lambda:features(changed_theta))
    stale_dynamics=timed('changed_dynamics_stale_replay',lambda:replay(changed_hidden,solved.field,target))
    assert not stale_dynamics['admitted']
    report={
        'seed':29122027,'all_checks_passed':True,
        'construction':'All priors and probability targets are synthetic, with exact fixture-generating fields. No human knowledge, held-out task, or training advantage is evaluated.',
        'readout_commit':API_COMMIT,'sources':{'hx_model':hx_source,'readout_api':api_source,
            'hx_kernel':{'path':str(hx.KERNEL_PATH),'git_blob':hx.KERNEL_BLOB,'sha256':hashlib.sha256(hx.KERNEL_PATH.read_bytes()).hexdigest()},
            'integration':{'path':str(Path(__file__)),'sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}},
        'versions':{'python':platform.python_version(),'numpy':np.__version__,'scipy':scipy.__version__,'platform':platform.platform()},
        'feature_contract':{'columns':['final_boundary_readout','final_ready','total_expected_events','constant_one'],
            'rows':24,'tokens_per_row':8,'rank':4,'singular_values':singular.tolist(),'original_theta':theta.tolist(),
            'changed_theta':changed_theta.tolist(),'normalization':'none; exact stated coordinates','dtype':'float64'},
        'reachable_fit':{'replay':reachable,'solver_diagnostics':solved.diagnostics},
        'retained_edit':{'edit_rows':22,'keep_rows':2,'keep_rank':2,'target_construction':'Synthetic change deliberately lies in the keep-feature nullspace',
            'edit_replay':edit_replay,'keep_replay':keep_replay,'retained_logit_change_norm':keep_change,'solver_diagnostics':retained.diagnostics},
        'rank_deficient_consistent':{'replay':deficient_replay,'solver_diagnostics':deficient.diagnostics},
        'explicit_rejections':rejections,
        'explicit_projected_fit':{'solver_diagnostics':projected.diagnostics,'replay':replay(hidden,projected.field,target)},
        'coordinate_replay':{'permutation':permutation,'stale_candidate':stale_coordinate,'corrected_columns':corrected_coordinate},
        'changed_dynamics_replay':stale_dynamics,
        'cost':{'stages_wall_seconds':cost,'script_body_wall_seconds':time.perf_counter()-STARTED,'script_body_cpu_seconds':time.process_time()-CPU_STARTED,
            'feature_sequences_evaluated':48,'hx_tokens_evaluated':384,'frozen_sequence_ten_column_sensitivities_also_computed':True,
            'complete_probability_observation_shape':[24,outcomes],'field_shape':[outcomes,4],
            'primary_array_bytes':{'hidden':hidden.nbytes,'log_probabilities':target.nbytes,'field':solved.field.nbytes},
            'peak_process_rss_native_units':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,'rss_unit':'KiB on Linux; bytes on macOS',
            'timing_scope':'Script body including imports, source verification, features, synthetic target construction, fits and replay; excludes interpreter startup and external data/model acquisition.'},
        'fixture':{'plans':[{'x':x.tolist(),'duration':dt.tolist(),'initial':state.tolist()} for x,dt,state in plans],
            'hidden':hidden.tolist(),'prior':prior.tolist(),'target_log_probabilities':target.tolist(),'fixture_field':fixture_field.tolist(),
            'candidate_field':solved.field.tolist(),'retained_fixture_field':retained_fixture.tolist(),'retained_candidate_field':retained.field.tolist()},
        'remaining_scope':'Complete target distributions and fixed feature coordinates must still be supplied. Numerical inversion does not provide a knowledge-to-hidden-target map, held-out quality, a nonlinear backbone solution, or native low-precision activation.'}
    Path(args.output).write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({k:v for k,v in report.items() if k not in ('fixture','sources')},indent=2))


if __name__=='__main__':
    main()
