"""Direct fixed-backbone head construction for known finite token boundaries."""
import hashlib
import time
import numpy as np

def array_sha(array):
    return hashlib.sha256(np.ascontiguousarray(array).tobytes()).hexdigest()

def minimum_margin_change(logits, target, margin):
    a=np.asarray(logits,dtype=np.float64)
    mask=np.arange(len(a))!=int(target)
    others=a[mask]+margin
    order=np.sort(others)[::-1]
    t=float(a[target]);active=0;total=t
    for value in order:
        if value<=t:
            break
        active+=1;total+=float(value);t=total/(active+1)
    delta=np.zeros_like(a)
    delta[mask]=np.minimum(0.,t-others)
    delta[target]=t-a[target]
    edited=a+delta
    slack=edited[target]-edited[mask]-margin
    multipliers=-delta[mask]
    kkt={'active':active,'minimum_margin':float(np.min(slack)+margin),
         'stationarity_error':float(abs(delta[target]-multipliers.sum())),
         'complementarity_error':float(np.max(np.abs(multipliers*slack))),
         'minimum_multiplier':float(np.min(multipliers)),
         'l2_change':float(np.linalg.norm(delta))}
    return delta,kkt

def construct(parent_head, target_hidden, targets, protection_hidden, settings):
    wall,cpu=time.perf_counter(),time.process_time()
    w=np.asarray(parent_head,dtype=np.float64)
    h=np.asarray(target_hidden,dtype=np.float64).T
    p=np.asarray(protection_hidden,dtype=np.float64).T
    if not (np.isfinite(w).all() and np.isfinite(h).all() and np.isfinite(p).all()):
        raise ValueError('nonfinite frozen input')
    left,s,_=np.linalg.svd(p,full_matrices=False)
    cutoff=settings['svd_relative_rank_tolerance']*(s[0] if len(s) else 0.)
    protection_rank=int(np.count_nonzero(s>cutoff))
    q=left[:,:protection_rank]
    u=h-q@(q.T@h)
    ul,us,uv=np.linalg.svd(u,full_matrices=False)
    reference_scale=max(float(np.linalg.norm(h,ord=2)),float(us[0]))
    rank=int(np.count_nonzero(us>settings['svd_relative_rank_tolerance']*reference_scale))
    if rank!=h.shape[1] or us[-1]<=0:
        raise ValueError('NUMERICAL_PROJECTED_RANK_GUARD')
    condition=float(us[0]/us[-1])
    if condition>settings['maximum_projected_condition']:
        raise ValueError('PROJECTED_CONDITION_GUARD')
    uplus=(uv.T/us)@ul.T
    initial=w@h
    changes=[];kkt=[]
    for column,target in enumerate(targets):
        delta,check=minimum_margin_change(initial[:,column],int(target),settings['margin'])
        changes.append(delta);kkt.append(check)
    d=np.stack(changes,axis=1)
    dw=d@uplus
    equality=float(np.max(np.abs(dw@h-d)))
    protection=float(np.max(np.abs(dw@p)))
    range_error=float(np.max(np.abs(dw-(dw@ul)@ul.T)))
    if max(equality,protection)>settings['equality_atol']:
        raise ValueError('F64_EQUALITY_GUARD: '+repr((equality,protection)))
    edited=np.asarray(w+dw,dtype=np.float32)
    if not np.isfinite(edited).all():
        raise ValueError('NONFINITE_DEPLOYED_HEAD_GUARD')
    rounded=edited.astype(np.float64)-w
    info={'method':'finite_boundary_water_filling_and_svd',
          'target_hidden_rank':rank,'protection_hidden_rank':protection_rank,
          'projected_singular_values':us.tolist(),'projected_condition':condition,
          'target_equality_error':equality,'protection_equality_error':protection,
          'minimum_norm_range_error':range_error,'column_margin_kkt':kkt,
          'delta_frobenius':float(np.linalg.norm(dw)),
          'deployed_delta_frobenius':float(np.linalg.norm(rounded)),
          'weight_rounding_max':float(np.max(np.abs(rounded-dw))),
          'construction_wall_seconds':time.perf_counter()-wall,
          'construction_cpu_seconds':time.process_time()-cpu,
          'gradient_calls':0,'optimizer_steps':0,
          'numpy_parent_head_score_matmul_calls':1,
          'numpy_parent_head_score_rows':int(h.shape[1]),
          'score_matmul_cost_included_in_construction':True,
          'parent_head_sha256':array_sha(np.asarray(parent_head,dtype=np.float32)),
          'edited_head_sha256':array_sha(edited),
          'minimality_scope':'Minimum Frobenius equality patch for chosen D; independent minimum Euclidean D columns, not jointly minimum-norm margin inequalities.',
          'numeric_errors_are_interval_bounds':False}
    return edited,{'D':d,'U_plus':uplus,'projected_hidden':u,'protection_basis':q},info

def row_metrics(parent_logits, edited_logits, labels, tasks):
    a=np.asarray(parent_logits,dtype=np.float64)
    b=np.asarray(edited_logits,dtype=np.float64)
    la=a-a.max(axis=1,keepdims=True);lb=b-b.max(axis=1,keepdims=True)
    la-=np.log(np.exp(la).sum(axis=1,keepdims=True))
    lb-=np.log(np.exp(lb).sum(axis=1,keepdims=True))
    ii=np.arange(len(a))
    delta=la[ii,labels]-lb[ii,labels]
    kl=(np.exp(la)*(la-lb)).sum(axis=1)
    rows=[]
    for task in np.unique(tasks):
        take=tasks==task
        rows.append({'task':int(task),'delta_nll':float(delta[take].mean()),
                     'parent_nll':float(-la[ii,labels][take].mean()),
                     'edited_nll':float(-lb[ii,labels][take].mean()),
                     'kl':float(kl[take].mean())})
    tail_count=max(1,len(rows)//4)
    changes=sorted((x['delta_nll'] for x in rows),reverse=True)
    return {'task_rows':rows,'mean_delta_nll':float(np.mean(changes)),
            'worst_quarter_delta_nll':float(np.mean(changes[:tail_count])),
            'worst_delta_nll':max(changes),'improved_tasks':sum(x<0 for x in changes),
            'worsened_tasks':sum(x>0 for x in changes),
            'mean_kl':float(np.mean([x['kl'] for x in rows])),
            'argmax_changes':int(np.count_nonzero(a.argmax(1)!=b.argmax(1))),
            'max_logit_change':float(np.max(np.abs(a-b)))}
