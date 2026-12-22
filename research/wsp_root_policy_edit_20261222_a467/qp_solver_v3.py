"""One predeclared min-norm cutting-plane target, original177 only."""
import time
START=time.monotonic()
import argparse,copy,json,resource,signal,traceback
from collections import Counter
from fractions import Fraction as F
from pathlib import Path
import qp_common_v1 as c
import qp_dual_v3 as dual

def linear(spec,H,z0,epsilon,tie,np):
    row=np.zeros(147)
    kind,i,good,bad=spec
    for action,sign in ((good,1),(bad,-1)):
        if action in (1,2,3):row[(action-1)*49:action*49]+=sign*H[i]
    return row,float(dual.rhs_exact(spec,z0,epsilon,tie))

def actual_candidate(a,x,p,np,counts):
    manifest=c.load(Path(p['materials'])/'MATERIALS_MANIFEST.json',p['materials_manifest'])
    model=c.load(Path(p['materials'])/'confirmation_models/e6.json.gz',manifest['confirmation_models/e6.json.gz'])
    net={k:np.asarray(v,dtype=np.float64) for k,v in model['network'].items()}
    assert np.array_equal(np.column_stack((net['w2'][:3],net['b2'][:3])),a['theta0'])
    theta=a['theta0']+x.reshape(3,49)
    norm2=sum(((F(float(u))-F(float(v)))**2 for u,v in zip(theta.flat,a['theta0'].flat)),F(0))
    net['w2']=net['w2'].copy();net['b2']=net['b2'].copy()
    net['w2'][:3]=theta[:,:48];net['b2'][:3]=theta[:,48]
    out=np.asarray([net['w2']@row[:48]+net['b2'] for row in a['H']])
    counts['actual_F64_cached_head_rows']+=len(out)
    assert np.array_equal(out[:,3].view('u8'),a['out'][:,3].view('u8'))
    scores=c.scores(out,np)
    action=np.argmax(np.where(a['masks'],scores,-np.inf),axis=1).astype('u1')
    counts['actual_full_state_BAD_classifications']+=2*len(action)
    bad={law:int(mask[np.arange(len(action)),action].sum()) for law,mask in a['bad'].items()}
    updated=copy.deepcopy(model)
    updated['network']['w2'][:3]=theta[:,:48].tolist();updated['network']['b2'][:3]=theta[:,48].tolist()
    restored=copy.deepcopy(updated)
    restored['network']['w2'][:3]=model['network']['w2'][:3]
    restored['network']['b2'][:3]=model['network']['b2'][:3]
    assert restored==model,'only147 designated weights may differ'
    return updated,action,scores,norm2,bad

def main():
    ap=argparse.ArgumentParser();ap.add_argument('protocol');ap.add_argument('sha256');ap.add_argument('ordinal',type=int);args=ap.parse_args()
    c.limits(20,30);p,np=c.protocol(args.protocol,args.sha256)
    from scipy.optimize import minimize,LinearConstraint
    root=Path(p['output_root']);prefix='solve/target_%03d/'%args.ordinal
    result=dict(schema='hepta-QP-target-result-v1',completed=False,
        ordinal=args.ordinal,protocol_sha256=args.sha256,classification='UNKNOWN',
        new_worlds=0,confirmation_worlds_read=0,neural_gradient_steps=0)
    counts=Counter();history=[];specs=[];x=np.zeros(147);last=None;scales=None
    try:
        dr,d,a=c.dataset(p,np,features=True)
        frozen=c.load(Path(p['constraint_freeze_root'])/p['constraint_freeze']['file'],p['constraint_freeze'])
        target=frozen['targets'][args.ordinal];result['target']=target
        assert target['ordinal']==args.ordinal and not target['constant_certificates']
        assert args.ordinal in p['active_ordinals']
        assert str(dual.GUARD)==p['rounding_guard_exact']
        result['guarded_constraint_system']=p['guarded_systems'][target['id']]
        rootrow,t=int(target['root_index']),int(target['target'])
        epsilon=F(p['epsilon_exact']);tie=F(p['tie_margin_exact']);radius=F(p['radius_exact'])
        H,z0=a['H'],a['scores'];cfg=p['solver']
        for row in target['root_rows']:
            spec=tuple(row['spec']);v,b=linear(spec,H,z0,epsilon,tie,np)
            if np.any(v):specs.append(spec)
            else:assert b<=0
        assert specs
        active=set(specs)
        ri,ba=np.nonzero(a['union']);keep=ri!=rootrow;ri,ba=ri[keep],ba[keep]
        good=a['actions'][ri]
        gaps=z0[ri,good]-z0[ri,ba]
        margins=np.where(ba<good,np.minimum(float(tie),gaps/2),0.)
        assert np.all(gaps>=margins) and np.all(margins[ba<good]>0)
        editable=np.isin(good,(1,2,3))|np.isin(ba,(1,2,3))
        margins+=np.where(editable,float(dual.GUARD),0.)
        all_index=np.arange(len(ri));reason='round_limit'
        for round_index in range(cfg['rounds']):
            rows=[linear(spec,H,z0,epsilon,tie,np) for spec in specs]
            A=np.stack([r[0] for r in rows]);b=np.asarray([r[1] for r in rows])
            scales=np.linalg.norm(A,axis=1);assert np.all(scales>0)
            As=A/scales[:,None];bs=b/scales
            last=minimize(lambda v:.5*float(v@v),x,jac=lambda v:v,method='SLSQP',
                constraints=[LinearConstraint(As,bs,np.inf)],
                options={'ftol':cfg['ftol'],'maxiter':cfg['iterations'],'disp':False})
            counts['SLSQP_calls']+=1;counts['SLSQP_iterations']+=int(last.nit)
            x=np.asarray(last.x,dtype=float)
            entry=dict(round=round_index,rows=len(specs),solver_success=bool(last.success),
                solver_status=int(last.status),solver_message=str(last.message),iterations=int(last.nit))
            entry['delta']=c.save(root,prefix+'iterates/round_%03d.f64le'%round_index,x.astype('<f8').tobytes(),binary=True)
            if not np.isfinite(x).all():
                entry['nonfinite']=True;history.append(entry);reason='nonfinite_solver';break
            norm=float(np.linalg.norm(x));entry['norm']=norm
            z=z0.copy();z[:,1:4]+=H@x.reshape(3,49).T
            counts['affine_screen_rows']+=len(H)
            violations=margins-(z[ri,good]-z[ri,ba])
            root_violation=max(float(epsilon)-(z[rootrow,t]-z[rootrow,j]) for j in np.flatnonzero(a['masks'][rootrow]) if j!=t)
            entry.update(root_max_violation=root_violation,
                safety_max_violation=float(np.max(violations)),linear_active_min_residual=float(np.min(A@x-b)))
            violated=all_index[violations>cfg['scan_tolerance']]
            entry['violated_safety_rows']=len(violated)
            history.append(entry)
            if round_index==0:
                _,ablation_actions,_,ablation_norm2,ablation_bad=actual_candidate(a,x,p,np,counts)
                result['root_only_ablation']=dict(norm_squared_exact=str(ablation_norm2),
                    within_radius=ablation_norm2<=radius*radius,bad_counts=ablation_bad,
                    actual_root_action=int(ablation_actions[rootrow]),target=t,
                    all_state_cached_F64_check=True,full_Actor_PMF_evaluated=False,
                    not_a_root_return_regression_claim=True,
                    delta=c.save(root,prefix+'root_only_delta.f64le',x.astype('<f8').tobytes(),binary=True))
            if norm>float(radius)+cfg['scan_tolerance']:
                reason='minimum_candidate_exceeds_radius';break
            if root_violation<=cfg['scan_tolerance'] and len(violated)==0:
                updated,actions,actual_scores,norm2,bad=actual_candidate(a,x,p,np,counts)
                actual_root=int(actions[rootrow])
                attempt_model=c.save(root,prefix+'actual_attempt_model.json.gz',updated)
                attempt_actions=c.save(root,prefix+'actual_attempt_actions.u8',actions.tobytes(),binary=True)
                result['actual_attempt']=dict(model=attempt_model,actions=attempt_actions,
                    bad_examples={law:np.flatnonzero(mask[np.arange(len(actions)),actions])[:16].tolist() for law,mask in a['bad'].items()})
                result['cached_F64_gate']=dict(norm_squared_exact=str(norm2),
                    radius_squared_exact=str(radius*radius),within_radius=norm2<=radius*radius,
                    root_action=actual_root,target=t,bad_counts=bad,
                    root_min_margin=min(float(actual_scores[rootrow,t]-actual_scores[rootrow,j])
                        for j in np.flatnonzero(a['masks'][rootrow]) if j!=t),
                    belief_bits_unchanged=True,all76984_states_checked=True)
                if norm2<=radius*radius and actual_root==t and not any(bad.values()):
                    result['classification']='TENTATIVE_ACTUAL_CACHED_SAFE'
                    result['model']=attempt_model
                    result['actions']=attempt_actions
                    result['delta']=c.save(root,prefix+'solver_delta.f64le',x.astype('<f8').tobytes(),binary=True)
                    reason='requires_full_Actor_and_exact_PMF_gate';break
                reason='actual_F64_gate_failed';break
            # No constraints are deleted; fixed stable worst-violation cuts only.
            ordered=violated[np.lexsort((ba[violated],ri[violated],-violations[violated]))]
            additions=[]
            for k in ordered:
                spec=('safety',int(ri[k]),int(good[k]),int(ba[k]))
                if spec not in active:
                    additions.append(spec);active.add(spec)
                    if len(additions)==cfg['cuts_per_round']:break
            if not additions:
                reason='no_new_violated_cut_or_root_numerics';break
            if len(specs)+len(additions)>cfg['max_active_rows']:
                reason='active_cut_budget';break
            specs.extend(additions);counts['new_safety_cuts']+=len(additions)
        result['termination_reason']=reason
        if result['classification']!='TENTATIVE_ACTUAL_CACHED_SAFE':
            if last is not None and scales is not None:
                weights,transform=dual.candidate_weights(getattr(last,'multipliers',None),scales)
                result['multiplier_transform']=transform
                # A final cut extension may leave last multipliers attached to a prefix.
                if weights is not None:
                    matched=specs[:len(weights)]
                    certificate=dual.from_specs(matched,H,z0,weights,radius,epsilon,tie)
                    result['bounded_dual_certificate']=certificate
                    counts['exact_dual_products']+=certificate['exact_products']
                    if certificate['verified_exclusion']:
                        result['classification']='EXACT_AFFINE_RADIUS_EXCLUSION'
            if result['classification']=='UNKNOWN':result['classification']='NUMERICAL_OR_BUDGET_UNRESOLVED'
        result.update(completed=True,active_specs=[list(v) for v in specs],
            constraints_never_deleted=True,history=history,
            actual_full_Actor_gate_pending=result['classification']=='TENTATIVE_ACTUAL_CACHED_SAFE')
    except BaseException as error:
        result.update(error=repr(error),traceback=traceback.format_exc(),history=history,
            active_specs=[list(v) for v in specs])
    finally:
        signal.alarm(0)
        result.update(counts=dict(counts),CPU_seconds=time.process_time(),
            wall_seconds=time.monotonic()-START,peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
        c.save(root,prefix+'RESULT.json',result)
        print(c.encoded({k:result[k] for k in ('completed','ordinal','classification','CPU_seconds','wall_seconds','counts')}).decode(),end='',flush=True)
    return 0 if result['completed'] else 1

if __name__=='__main__':raise SystemExit(main())

