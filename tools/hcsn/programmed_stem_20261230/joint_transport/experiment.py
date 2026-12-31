"""Frozen hand coefficients and quadratic diagnostics. No fitting or ridge solve."""
from coordinates import require,name,sha,responses
from exact import pair,collision,patch,rank_certificate
from functools import reduce
import numpy as np

def closeness(r,s):
    n=np.linalg.norm(np.asarray(r)-np.asarray(s))
    return float(n/max(1.,np.linalg.norm(s)))

def moments(s,h,d):
    R=s.r
    G=s.rhs
    return max(closeness(R.T@R,h.T@h),closeness(R.T@G,h.T@d),
               closeness((G*G).sum()+s.residual_squared,(d*d).sum()))

def probe(B,k):
    # No data-dependent fitting. Scaling, a one-column difference and a fixed patterned field.
    p=np.zeros(B.shape)
    p[-1]=B[-1]
    i,j=np.indices((len(B),B.shape[1]//2))
    pattern=pair(((5*i+3*j+1)%7-3).astype("f8")/8)
    return [B,k*B,p,pattern,np.zeros(B.shape)]

def check(M,s,h,d,fields):
    mr=moments(s,h,d)
    err=0.
    for B in fields:
        raw=float(((h@B-d)**2).sum())
        err=max(err,abs(M.objective(s,B.T)-raw)/max(1.,raw))
    require(mr<1.e-10 and err<1.e-9,"quadratic mismatch")
    return dict(moments_relative=mr,objective_relative=err,
                number_count=int(s.r.size+s.rhs.size+1),
                numbers_bytes=int(s.r.nbytes+s.rhs.nbytes+8),
                identity_count=len(s.row_ids),orthogonal_loss=s.residual_squared)

def attempted(fn):
    try:fn()
    except ValueError:return True
    raise AssertionError("rejection failed")

def moved(T,old,transform,dst):
    return T.transport(old,transform,source_coordinate_id=old.coordinate_id,
                       target_coordinate_id=dst)[0]

def split_projection(M,T,x,d,old,id_for):
    n,p=x.shape
    # Both child features expose the old columns; two output blocks can differ.
    I=np.eye(p)
    B=pair(I)
    L=pair(np.roll(I,1,axis=1))*.25
    A=np.column_stack((I,I))
    J=np.vstack((B/2+L,B/2-L))
    require(np.array_equal(A@J,B) and np.array_equal(x@A@J,d))
    target=id_for("two-copies")
    copy,info=T.transport(old,A,source_coordinate_id=old.coordinate_id,
                          target_coordinate_id=target)
    require(info["zero_padding_rows"]==p)
    out=check(M,copy,x@A,d,probe(J,2))
    shards=[];originals=[]
    for indices in np.array_split(np.arange(n),11):
        part=M.leaf(x[indices],d[indices],indices,old.coordinate_id)
        shards.append(moved(T,part,A,target))
        originals.append(part)
    merged=reduce(M.merge,shards)
    prior=reduce(M.merge,originals)
    reverse=moved(T,prior,A,target)
    out.update(added_rows=info["zero_padding_rows"],actual_new_observations=0,
               raw_loss=int(((x@A@J-d)**2).sum()),
               objective=M.objective(copy,J.T),
               child_norm_squared=float((J*J).sum()),
               simple_copy_norm_squared=float((B*B).sum())/2,
               old_norm_squared=float((B*B).sum()),
               equal_metric_norm_squared=float(((A@J)**2).sum()),
               mapped_shards=check(M,merged,x@A,d,probe(J,2)),
               merged_shards=check(M,reverse,x@A,d,probe(J,2)))
    require(copy.row_ids==merged.row_ids==reverse.row_ids==old.row_ids)
    drift=x@A
    drift[::2,p:]=0
    out["untied_loss"]=float(((drift@J-d)**2).sum())
    require(out["untied_loss"]>0)
    # Coarsen to 27 axes. No coefficient matrix can retain the rank-28 paired readout.
    C=I[:,:-1]
    P=moved(T,old,C,id_for("project-27"))
    Bp=C.T@B
    projected=check(M,P,x@C,d,probe(Bp,2))
    projected.update(hand_loss=float(((x@C@Bp-d)**2).sum()),
                     omit_residual_for_same_hand=float(((P.r@Bp-P.rhs)**2).sum()))
    require(projected["orthogonal_loss"]>0)
    require(abs(projected["hand_loss"]-projected["omit_residual_for_same_hand"]-
                projected["orthogonal_loss"])<1.e-7)
    return out,projected,dict(stale=attempted(lambda:T.transport(old,I,
                    source_coordinate_id="stale",target_coordinate_id=target)),
               duplicate=attempted(lambda:M.merge(originals[0],originals[0])),
               incompatible=attempted(lambda:M.merge(shards[0],originals[1])))

def changed(M,T,x,y,id_for):
    n,p=x.shape
    d=pair(x)
    B=pair(np.eye(p))
    ids=tuple(range(n))
    orig=M.leaf(x,d,ids,id_for("old"))
    split,drop,rejections=split_projection(M,T,x,d,orig,id_for)
    active,u,v,certificate=rank_certificate(x,y)
    fixed=id_for("new-observation-same-target")
    aug=T.augmented_leaf(x,u,d,ids,id_for("old-plus-drift"))
    updated,meta=T.transport_augmented(aug,np.eye(p),v,source_coordinate_id=aug.coordinate_id,
                                        target_coordinate_id=fixed)
    stats=check(M,updated,y,d,probe(B,2))
    require(updated.row_ids==orig.row_ids)
    baseline=M.leaf(y,d,ids,fixed)
    expected=M.objective(baseline,B.T)
    naive=moved(T,orig,np.eye(p),fixed)
    naive_loss=M.objective(naive,B.T)
    # A coordinate string can agree and the actual feature relation can still be false.
    require(naive_loss<1.e-15 and abs(expected-928.)<1.e-7)
    # Reversibility requires retained [X,U]; Y-only summaries generally do not suffice.
    joint_reverse=T.augmented_leaf(y,u,d,ids,id_for("new-plus-drift"))
    restored,_=T.transport_augmented(joint_reverse,np.eye(p),-v,
                     source_coordinate_id=joint_reverse.coordinate_id,target_coordinate_id=orig.coordinate_id)
    restored_info=check(M,restored,x,d,probe(B,2))
    # Orthogonal residual and bound for a fixed field. No optimized parameters.
    epsilon=float(np.linalg.norm(y-x,"fro"))
    pred=float(np.linalg.norm((y-x)@B,"fro"))
    cert=T.perturbation_bound(orig,B.T,ridge=1.,drift_spectral_bound=epsilon,
                       evidence_scope="full 2560 rows; signed flip Frobenius envelope",prior=B.T)
    observed=float(np.linalg.norm(y.T@(y@B-d),"fro"))
    require(cert["true_stationarity_upper_bound"]>=observed)
    require(pred<=epsilon*np.linalg.norm(B,2)+1.e-10)
    # Explicit old collision even if the actual new design is supplied after compression.
    coll,field,ob=collision(x,y)
    left,right=[M.leaf(x,sgn*coll,ids,id_for("two-worlds-rule")) for sgn in [1,-1]]
    ob["qr_summary_old_G_linf_difference"]=float(abs(left.rhs-right.rhs).max())
    ob["qr_summary_residual_difference"]=abs(left.residual_squared-right.residual_squared)
    require(ob["qr_summary_old_G_linf_difference"]<1.e-12)
    # No stale IDs are required for the information loss. The theorem concerns fixed
    # objective semantics across different possible unavailable row values.
    return dict(rank=certificate,hand_patch=patch(x,y,active),collision=ob,split=split,
                projection=drop,validation=rejections,old=check(M,orig,x,d,probe(B,2)),
                augmented=check(M,aug,np.column_stack((x,u)),d,
                     probe(np.vstack((B,np.zeros((u.shape[1],B.shape[1])))),2)),
                transported=stats,direct=check(M,baseline,y,d,probe(B,2)),
                fixed_target_loss=expected,wrong_identity_map_loss=naive_loss,
                restored=restored_info,perturbation=cert,observed_stationarity=observed,
                eps_fro=epsilon,observed_prediction_shift=pred,
                frobenius_times_field_spectral=float(epsilon*np.linalg.norm(B,2)))

def clock(M,T,layout,x,coef,id_for):
    U=layout.U
    n=len(x)
    held=pair(x)
    S=np.repeat(U,128,axis=0)
    ids=tuple(range(n))
    root=id_for("theta0.35")
    summary=M.leaf(S,held,ids,root)
    I=np.eye(len(U))
    # A concrete pair of manually wired readouts, independent of any target statistics.
    j,k=np.indices((20,28))
    B=pair(((3*j+7*k+1)%13-6)/16.)
    # At uniform duration the same coordinate transform works on every row.
    output=[]
    for lag in (0.,.35,.7,2.,8.,64.):
        U1=responses(layout,lag)
        transform=layout.inv@U1
        forecast=U1@coef
        flips=int(((forecast.reshape(x.shape)>0)!=(x>0)).sum())
        G=np.repeat(U1,128,axis=0)
        s=moved(T,summary,transform,id_for("uniform-"+str(lag)))
        record=dict(lag=lag,relation_residual=closeness(S@transform,G),
                    condition=float(np.linalg.cond(U1)),numeric_rank=int(np.linalg.matrix_rank(U1)),
                    unchanged_field_bit_errors=flips,objective=check(M,s,G,held,probe(B,2)))
        if record["condition"]<1.e6:
            inv=np.linalg.inv(U1)
            adjusted=inv@U@coef
            raw=U1@adjusted
            record.update(compensated_bit_errors=int(((raw.reshape(x.shape)>0)!=(x>0)).sum()),
                         max_compensated_score_error=float(abs(raw-U@coef).max()),
                         coefficient_ratio=float(np.linalg.norm(adjusted)/np.linalg.norm(coef)))
            require(record["compensated_bit_errors"]==0)
        output.append(record)
    # A timing change conditional on the preexisting query bit cannot in general
    # be reconstructed by one map of the repeated source responses.
    lag=2.
    U1=responses(layout,lag)
    T1=layout.inv@U1
    delta=T1-I
    rows=np.arange(n)
    mask=(rows%128>=64)[:,None]
    H1=mask*S
    G=np.where(mask,np.repeat(U1,128,axis=0),S)
    require(closeness(S+H1@delta,G)<1.e-12)
    aug=T.augmented_leaf(S,H1,held,ids,id_for("query-conditioned-clock-basis"))
    transformed,_=T.transport_augmented(aug,I,delta.T,source_coordinate_id=aug.coordinate_id,
                                      target_coordinate_id=id_for("query-conditioned-clock"))
    cm=check(M,transformed,G,held,probe(B,2))
    mean=S@((T1+I)/2)
    lower=float(32*np.linalg.norm(U1-U,"fro")**2)
    require(abs(float(((G-mean)**2).sum())-lower)<1.e-9)
    new=np.where(mask,(U1@coef).reshape(x.shape),(U@coef).reshape(x.shape))
    # Apply a two-arm correction at the already existing query-bit boundary.
    previous=U@coef
    repair=np.where(mask,(U1@np.linalg.inv(U1)@previous).reshape(x.shape),previous.reshape(x.shape))
    cm.update(minimum_uniform_squared_error=lower,
              old_input_pairs=1280,changed_row_count=int(mask.sum()),
              drift_rank=int(np.linalg.matrix_rank(U1-U)),
              joint_rank=int(np.linalg.matrix_rank(np.column_stack((S,G)))),
              unchanged_field_bit_errors=int(((new>0)!=(x>0)).sum()),
              two_arm_bit_errors=int(((repair>0)!=(x>0)).sum()))
    require(cm["two_arm_bit_errors"]==0 and lower>0)
    return dict(uniform=output,query_conditioned=cm)
