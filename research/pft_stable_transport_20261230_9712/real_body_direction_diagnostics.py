"""Read-only finite-feature derivative and necessary-radius diagnostics.

No candidate fit, native model forward, alpha optimization, or protocol mutation.
The rank-one left direction is fixed at the first Qb coordinate before evaluation.
"""

import argparse
import hashlib
import json
import math
from pathlib import Path

import numpy as np
import scipy
from scipy.special import ndtr


EXPECTED_INPUT = "e50855d23abb9c3e69af82bada9d10b4a902abe808794efdd8e2ad1f82a73592"
EXPECTED_ALPHA = "a494c8b0394e97e7c676b15ae687800111d207a7f8c8fc90d1b467e018839001"


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def spectrum(matrix):
    values = np.linalg.svd(matrix,compute_uv=False)
    threshold = np.finfo(float).eps*max(matrix.shape)*values[0]
    return dict(rows=matrix.shape[0],columns=matrix.shape[1],largest=float(values[0]),
        smallest=float(values[-1]),rank_threshold=float(threshold),
        numerical_rank=int(np.sum(values>threshold)),
        condition=float(values[0]/values[-1]) if values[-1]>0 else None)


def positive_quadratic_root(gap, linear, quadratic):
    if gap <= 0: return 0.
    if quadratic > 0: return 2*gap/(linear+math.sqrt(linear*linear+4*quadratic*gap))
    return gap/linear if linear>0 else None


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--input',default='/tmp/hepta_pft_stable_9712/gelu_inputs/LAYA_GELU_INPUTS.private.npz')
    parser.add_argument('--alpha',default='/tmp/hepta_pft_stable_9712/margin_recovery/private/alpha_zero.private.npy')
    parser.add_argument('--binding',default='/tmp/hepta_pft_stable_9712/private_laya_inputs/LAYA_SHARED_SCORER_BINDING.private.json')
    parser.add_argument('--original-head-input',default='/tmp/hepta_pft_stable_9712/private_laya_inputs/LAYA_SHARED_SCORER_MINIMAL.private.npz')
    parser.add_argument('--output')
    args=parser.parse_args()
    if sha(args.input)!=EXPECTED_INPUT or sha(args.alpha)!=EXPECTED_ALPHA:
        raise ValueError('Pinned recovered inputs do not match')
    before={name:sha(getattr(args,name)) for name in ('input','alpha','binding','original_head_input')}
    with np.load(args.input,allow_pickle=False) as data:
        h=data['h1'].reshape(42,768).copy(); z=data['z4'].reshape(42,4).copy()
        hidden=data['h3'].reshape(42,768).copy(); captured=data['captured_h3'].reshape(42,768).copy()
        b=data['b1'].copy(); w=data['head'].copy(); bias=float(data['bias'])
        slots=data['target_slots'].copy()
        body_scale,head_scale=float(data['body_scale']),float(data['head_scale'])
    binding=json.loads(Path(args.binding).read_text())
    expected_slots=np.array([g['slot_to_semantic'].index(g['target_semantic_class']) for g in binding['groups']])
    if not np.array_equal(slots,expected_slots): raise ValueError('Group target mapping differs')
    with np.load(args.original_head_input,allow_pickle=False) as old:
        old_h=np.concatenate([old[g['prefix']+'_child_h3'] for g in binding['groups']]).reshape(42,768)
        old_w=old['base_scorer3_weight_f32'][0].astype(float)+float(old['child_scorer3_B'][0,0])*old['child_scorer3_A'][0].astype(float)
    if not np.array_equal(old_h,captured): raise ValueError('Original capture ordering differs')
    alpha=np.load(args.alpha,allow_pickle=False)
    if alpha.shape!=(36,) or not np.isfinite(alpha).all() or np.any(alpha<0): raise ValueError('Invalid recovered nonnegative witness')
    qb,rb=np.linalg.qr(b,mode='reduced')
    basis=np.linalg.qr(h.T,mode='reduced')[0]
    head_basis=np.linalg.qr(np.column_stack((hidden.T,np.eye(768,4))),mode='reduced')[0]
    projected=h@basis
    derivative=ndtr(z)+z*np.exp(-z*z/2)/math.sqrt(2*math.pi)
    qi=(derivative*w[:4])@qb
    body_j=(qi[:,:,None]*projected[:,None,:]).reshape(42,-1)
    helmert=np.zeros((6,7))
    for j in range(1,7):
        helmert[j-1,:j]=1/math.sqrt(j*(j+1));helmert[j-1,j]=-j/math.sqrt(j*(j+1))
    contrast=np.kron(np.eye(6),helmert)
    body_relative=contrast@body_j
    head_relative=contrast@(hidden@head_basis)
    rank_one_relative=contrast@(qi[:,0,None]*projected)
    joint_relative=np.column_stack((body_scale*body_relative,head_scale*head_relative))
    kappa=math.sqrt(2/math.pi);slope=float(ndtr(math.sqrt(2))+math.exp(-1)/math.sqrt(math.pi))
    rank_one_curvature=kappa*float(np.abs(w[:4])@(qb[:,0]**2))
    rank_one_lipschitz=rank_one_curvature*float(np.linalg.norm(np.sum(projected**2,axis=1)))
    rank_one_spectrum=spectrum(rank_one_relative)
    sigma=rank_one_spectrum['smallest']

    scores=hidden@w+bias
    pairs=[]
    for group in range(6):
        for competitor in range(7):
            if competitor != slots[group]: pairs.append((7*group+int(slots[group]),7*group+competitor))
    differences=np.stack([hidden[t]-hidden[c] for t,c in pairs])
    rhs=np.array([scores[c]-scores[t] for t,c in pairs])
    row_norms=np.linalg.norm(differences,axis=1)
    row_bounds=np.divide(np.maximum(rhs,0),row_norms,out=np.zeros_like(rhs),where=row_norms>0)
    single=np.zeros(36);single[int(np.argmax(row_bounds))]=1.
    witnesses=[]
    for name,weights in [('recovered_qp_alpha',alpha),('strongest_single_head_pair',single)]:
        signed=np.zeros(42)
        for value,(target,competitor) in zip(weights,pairs):
            signed[target]+=value;signed[competitor]-=value
        numerator=float(weights@rhs)
        v=signed@hidden
        gradient=np.einsum('i,ik,ir->kr',signed,qi,projected)
        gs=np.linalg.svd(gradient,compute_uv=False)
        knorm=float(np.abs(signed)@np.linalg.norm(projected,axis=1))
        quadratic=.5*kappa*float(np.max(np.abs(w[:4])))*float(np.abs(signed)@np.sum(projected**2,axis=1))
        gn=float(np.linalg.norm(gradient));vn=float(np.linalg.norm(v))
        joint_linear=math.hypot(body_scale*gn,head_scale*vn)
        cross=.5*slope*knorm*body_scale*head_scale
        quadratic_matrix=np.array([[quadratic*body_scale**2,cross],[cross,0.]])
        joint_quadratic=float(np.linalg.eigvalsh(quadratic_matrix)[-1])
        budgets=[]
        for radius in (.01,.1):
            hb,bb=radius*head_scale,radius*body_scale
            gap=numerator-hb*vn
            direct_denominator=slope*knorm*(np.linalg.norm(w[:4])+hb)
            direct=max(gap,0.)/direct_denominator if direct_denominator>0 else None
            refined=positive_quadratic_root(gap,gn+slope*knorm*hb,quadratic)
            budgets.append(dict(normalized_radius=radius,head_cap=hb,body_cap=bb,
                head_witness_gap=gap,global_body_necessary_lower=direct,
                derivative_body_necessary_lower=refined,
                numerical_outer_caps_obstruction=refined is not None and refined>bb))
        witnesses.append(dict(name=name,nonnegative=True,numerator=numerator,head_dual_norm=vn,
            head_only_necessary_radius=numerator/vn if numerator>0 and vn>0 else 0.,
            body_aggregate_gradient_frobenius=gn,body_best_rank_one_directional_gain=float(gs[0]),
            body_second_singular_value=float(gs[1]),signed_feature_lipschitz_sum=knorm,
            body_quadratic_remainder_coefficient=quadratic,
            joint_normalized_necessary_radius=positive_quadratic_root(numerator,joint_linear,joint_quadratic),
            budgets=budgets))
    result=dict(schema='hepta.laya_body_direction.diagnostic.v1',
        source_sha256=sha(__file__),input_sha256=before,
        recovered_alpha_is_original_lost_bytes=False,
        alpha_scope='Newly rerun recovered witness; applied to newly bound F64 graph by recomputing numerator and derivative.',
        group_mapping_matches=True,original_capture_order_matches=True,
        head_matches_old_F64_prior=bool(np.array_equal(w,old_w)),
        new_hidden_vs_old_capture_max_abs=float(np.max(np.abs(hidden-captured))),
        baseline_GELU_consistency_max_abs=float(np.max(np.abs(hidden[:,:4]-z*ndtr(z)))),
        body_scale=body_scale,head_scale=head_scale,groups=6,unique_historical_inputs=3,
        local_observation_geometry=dict(h1=spectrum(h),projected_h1=spectrum(projected),
            fixed_b=spectrum(b),q_norm_min=float(np.linalg.norm(qi,axis=1).min()),
            q_norm_max=float(np.linalg.norm(qi,axis=1).max()),
            fixed_rank_one_left_direction=[1.,0.],minimum_abs_projected_q=float(np.min(np.abs(qi[:,0]))),
            body_relative=spectrum(body_relative),head_relative=spectrum(head_relative),
            scaled_joint_relative=spectrum(joint_relative),rank_one_relative=rank_one_spectrum),
        rank_one_local_inverse=dict(global_jacobian_lipschitz=rank_one_lipschitz,
            numeric_sigma_min=sigma,numeric_sufficient_relative_target_norm=sigma*sigma/(4*rank_one_lipschitz),
            numeric_physical_radius_at_threshold=sigma/(2*rank_one_lipschitz),
            rigorous_singular_value_lower_bound_established=False),
        witnesses=witnesses,interval_rounding_verified=False,
        all_bounds_are_ordinary_float_diagnostics=True,new_candidate_optimized=False,
        protocol_modified=False,native_forward_performed=False,
        private_arrays_or_alpha_elements_published=False,numpy=np.__version__,scipy=scipy.__version__,
        input_bytes_unchanged=all(sha(getattr(args,name))==value for name,value in before.items()))
    out=Path(args.output) if args.output else Path(__file__).with_name('real_body_direction_results.json')
    out.write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
    print(json.dumps(dict(output=str(out),geometry=result['local_observation_geometry'],
        local_inverse=result['rank_one_local_inverse'],witnesses=witnesses),indent=2))


if __name__=='__main__':
    main()
