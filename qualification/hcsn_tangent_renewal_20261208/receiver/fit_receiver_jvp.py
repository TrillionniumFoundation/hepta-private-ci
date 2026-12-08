"""Low-intrusion direct-editor adapter using exact forward sensitivities.

Import this beside the original AudioMNIST fit.py, receiver.py and law table.
Only the directional-Jacobian construction changes relative to the existing
direct arm. It keeps the same directions, ridge, cap, line search, calibration
target, development selection, and budget enforcement.
"""
import time
import numpy as np
from receiver_jvp import scores_jvp


def fit_direct_jvp(seed,budget,p,law,cal,dv,base,*,original_fit,
                   clock='process',jacobian='jvp',max_rounds=None):
    if clock not in ('process','wall') or jacobian not in ('jvp','finite_difference'):
        raise ValueError('invalid clock or Jacobian method')
    started_cpu=time.process_time();started_wall=time.perf_counter()
    elapsed=(lambda:time.process_time()-started_cpu) if clock=='process' else (lambda:time.perf_counter()-started_wall)
    k=np.concatenate([cal['new'][0],cal['old'][0]])
    n=len(cal['new'][0]);d=p['W'].shape[1]
    old_target=original_fit.scores(cal['old'][0],p['W'],p,law)[0]
    target=np.concatenate([np.eye(10)[cal['new'][1]],old_target])
    chosen=p['W'].copy();chosen_score=None;history=[];admissible=0;pick=None
    score_calls=1;jvp_calls=0;rounds=0

    def evaluate(w):
        nonlocal score_calls
        score_calls+=1
        return original_fit.scores(k,w,p,law)[0]

    def consider(w,info):
        nonlocal chosen,chosen_score,pick,admissible,score_calls
        if elapsed()>=budget:return
        val=original_fit.dev_metrics(dv,w,p,law);score_calls+=len(dv)
        duration=elapsed();new=val['new'][0];old=val['old'][0]
        ok=duration<=budget and new>=base['new'][0]+.02-1e-12 and old>=base['old'][0]-.02-1e-12
        history.append({**info,'budget_elapsed':duration,'new_acc':new,'old_acc':old,
                        'new_brier':val['new'][1],'eligible':bool(ok)})
        rank=(new,old,-val['new'][1])
        if ok:
            admissible+=1
            if chosen_score is None or rank>chosen_score:
                chosen=w.copy();chosen_score=rank;pick=len(history)-1

    vec=original_fit.direction_bank(cal['old'][0],cal['new'][0])
    w=p['W'].copy();iteration=0
    while elapsed()<budget and (max_rounds is None or iteration<max_rounds):
        group=np.array([(3*iteration+j)%len(vec) for j in range(4)])
        cols=np.array([(4*iteration+j)%d for j in range(4)])
        dirs=[]
        for j in group:
            for col in cols:
                delta=np.zeros_like(w);delta[:,col]=vec[:,j];dirs.append(delta)
        dirs=np.asarray(dirs)
        if jacobian=='jvp':
            initial,j=scores_jvp(k,w,p,law,dirs);jvp_calls+=1
            J=j.reshape(-1,len(dirs))
        else:
            initial=evaluate(w);jacs=[]
            for delta in dirs:
                if elapsed()>=budget:break
                h=.018
                jacs.append(((evaluate(w+h*delta)-evaluate(w-h*delta))/(2*h)).ravel())
            if len(jacs)!=len(dirs):break
            J=np.stack(jacs,axis=1)
        if elapsed()>=budget:break
        cov=J.T@J/len(J)
        rhs=J.T@(target-initial).ravel()/len(J)
        coeff=np.linalg.solve(cov+np.eye(len(cov))*(.02*np.trace(cov)/len(cov)+1e-7),rhs)
        delta=np.einsum('g,gij->ij',coeff,dirs)
        norm=np.linalg.norm(delta);delta*=min(1,1.5/max(norm,1e-12))
        for scale in (.25,.5,1.):consider(w+scale*delta,{'iter':iteration,'scale':scale})
        if elapsed()>=budget:break
        candidates=[w,w+.25*delta,w+.5*delta,w+delta]
        w=min(candidates,key=lambda v:np.mean((evaluate(v)-target)**2))
        iteration+=1;rounds+=1
    return chosen,{'seed':seed,'budget':budget,'clock':clock,'arm':'direct_'+jacobian,
                   'cpu':time.process_time()-started_cpu,'wall':time.perf_counter()-started_wall,
                   'selected':pick,'admissible':admissible,'history':history,
                   'changed':int(np.count_nonzero(chosen!=p['W'])),
                   'completed_rounds':rounds,'primal_score_calls':score_calls,'jvp_calls':jvp_calls,
                   'reverse_calls':0,'finite_difference_step':.018 if jacobian=='finite_difference' else None}
