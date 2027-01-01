"""Closed-form readout edits and matched minibatch head-backprop controls."""
from fractions import Fraction as F
from pathlib import Path
import argparse
import copy
import json
import math
import resource
import time
import traceback
import numpy as np
import common as c


def objective(h, y, mask, weight, delta, ridge):
    residual = (h @ delta.T - y) * mask
    return float(np.sum(weight[:, None] * residual**2) + ridge*np.sum(delta**2))


def gradient_check(h, y, mask, ridge):
    batch = min(len(h), 256)
    h, y, mask = h[:batch], y[:batch], mask[:batch]
    point = np.random.default_rng(123).normal(size=(3,49)) * .01
    residual = (h @ point.T-y)*mask
    gradient = 2*(residual.T @ h)/batch + 2*ridge*point
    checks = []
    for a in range(3):
        for j in (0,13,48):
            d = np.zeros_like(point); d[a,j] = 1e-6
            up = objective(h,y,mask,np.full(batch,1/batch),point+d,ridge)
            low = objective(h,y,mask,np.full(batch,1/batch),point-d,ridge)
            fd = (up-low)/2e-6
            error = abs(fd-gradient[a,j])
            assert error <= 1e-8*(1+abs(fd)), (a,j,error)
            checks.append(dict(row=a,column=j,analytic=float(gradient[a,j]),finite_difference=fd,absolute_error=error))
    return checks


def write_candidates(folder, name, group, direction, parent_theta, data, protocol, info, result):
    radius = protocol['radius']
    norm = float(np.linalg.norm(direction))
    clip = min(1., radius*(1-2**-40)/norm) if norm else 1.
    for alpha in protocol['alphas']:
        arm = name + '_a' + str(alpha)
        theta = np.ascontiguousarray(parent_theta + alpha*clip*direction, dtype='<f8')
        raw = theta.tobytes()
        restored = np.frombuffer(raw,dtype='<f8').reshape(3,49)
        exact_delta = [F(float(a))-F(float(b)) for a,b in zip(restored.flat,parent_theta.flat)]
        norm2 = sum((v*v for v in exact_delta),F(0))
        passed = bool(norm2 <= F(radius)**2 and np.isfinite(restored).all())
        model_id = c.save(folder/arm/'THETA147.f64le',raw)
        record = dict(info,group=group,alpha=alpha,clip_factor=clip,
                      unscaled_direction_l2=norm,theta=model_id,parameter_budget_pass=bool(passed),
                      actual_delta_l2=math.sqrt(float(norm2)),actual_delta_l2_squared_exact=str(norm2),
                      changed_F64_words=int(np.count_nonzero(restored.view('u8')!=parent_theta.view('u8'))),
                      frozen_representation=True,frozen_Belief=True)
        if passed:
            out, actions = c.actual_forward(data,restored)
            record['actions'] = c.save(folder/arm/'ACTIONS.u8.gz',actions.tobytes())
            record['changed_actions'] = int(np.count_nonzero(actions!=data['actions']))
            record['fixed_action_crossings'] = int(np.count_nonzero((actions!=data['actions']) & np.isin(actions,[0,4,5])))
            record['continuation_action_crossings'] = int(np.count_nonzero((actions!=data['actions']) & np.isin(actions,[1,2,3])))
            record['head_forward_rows'] = len(out)
            result['candidate_head_forward_rows'] += len(out)
        else:
            record['status'] = 'REJECT_PARAMETER_BUDGET'
        c.save(folder/arm/'RESULT.json',record)
        result['candidates'][arm] = record
        print(json.dumps(dict(arm=arm,group=group,changed_actions=record.get('changed_actions'),budget_pass=passed)),flush=True)


def run(expected):
    protocol = c.load(c.HERE/'PROTOCOL.json')
    assert c.pin((c.HERE/'PROTOCOL.json').read_bytes())['sha256'] == expected
    for name,identity in protocol['source_files'].items():c.check(c.HERE/name,identity)
    assert c.pin((c.HERE/'METHOD.zh.md').read_bytes()) == protocol['method']
    c.bounds(protocol['fit_CPU_seconds'],protocol['fit_wall_seconds'])
    folder=c.HERE/'fit_v1';folder.mkdir(exist_ok=False)
    start,cpu=time.monotonic(),time.process_time()
    result=dict(completed=False,protocol_sha256=expected,candidates={},direct_solves=[],gradient_checks={},
                parent_head_forward_rows=0,candidate_head_forward_rows=0,head_BP_steps=0,head_BP_forward_rows=0,
                full_MLP_BP_steps=0,new_worlds=0,independent_law_used=False,production_adoption=False)
    c.save(folder/'START.json',dict(protocol_sha256=expected,start_monotonic=start))
    try:
        data=c.load_inputs(protocol);h=data['H'];mask=data['legal'][:,1:4].astype(float)
        q=data['q'];out=data['out'];a0=data['actions'];s=c.scores(out);idx=np.arange(len(h))
        result['parent_head_forward_rows']=len(h)
        parent_theta=np.column_stack((data['network']['w2'][:3],data['network']['b2'][:3]))
        c.save(folder/'PARENT_MODEL.json.gz',data['model'])
        c.save(folder/'PARENT_THETA147.f64le',parent_theta.astype('<f8').tobytes())
        c.save(folder/'PARENT_ACTIONS.u8.gz',a0.tobytes())
        targets=dict(absolute=q[:,1:4]-out[:,:3],
                     anchor=s[idx,a0,None]+q[:,1:4]-q[idx,a0,None]-out[:,:3])
        for a in range(1,4):targets['anchor'][a0==a,a-1]=0.
        weights=dict(occupancy=data['occupancy']/np.sum(data['occupancy']),
                     uniform=np.concatenate([np.full(x['states'],1/(177*x['states'])) for x in data['cases']]))
        assert all(abs(np.sum(w)-1)<1e-14 for w in weights.values())
        result['mean_parent_calls']=float(np.sum(data['occupancy'])/177)
        for target,y in targets.items():
            for weighting,w in weights.items():
                group=target+'_'+weighting
                for ridge in protocol['ridges']:
                    delta=np.empty((3,49));checks=[]
                    for a in range(3):
                        wa=w*mask[:,a];gram=h.T@(wa[:,None]*h)+ridge*np.eye(49)
                        rhs=h.T@(wa*y[:,a]);chol=np.linalg.cholesky(gram)
                        delta[a]=np.linalg.solve(chol.T,np.linalg.solve(chol,rhs))
                        independent=np.linalg.solve(gram,rhs)
                        residual=float(np.max(np.abs(gram@delta[a]-rhs)))
                        assert residual<=1e-10*(1+float(np.max(np.abs(rhs))))
                        assert np.max(np.abs(delta[a]-independent))<=1e-7*(1+np.max(np.abs(delta[a])))
                        checks.append(dict(row=a,residual=residual,condition=float(np.linalg.cond(gram))))
                    info=dict(method='closed_form',target=target,weighting=weighting,ridge=ridge,
                              objective=objective(h,y,mask,w,delta,ridge),linear_checks=checks)
                    result['direct_solves'].append(info)
                    write_candidates(folder,'direct_'+group+'_r'+str(ridge),group,delta,parent_theta,data,protocol,info,result)
        train_controls(folder,parent_theta,data,protocol,targets['anchor'],mask,weights['occupancy'],result)
        c.save(folder/'READ_INPUTS.json',data['input_reads'])
        result['completed']=True
    except BaseException as error:
        result['failure']=dict(type=type(error).__name__,message=str(error),traceback=traceback.format_exc())
        raise
    finally:
        result.update(CPU_seconds=time.process_time()-cpu,wall_seconds=time.monotonic()-start,
                      peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
        c.save(folder/'RESULT.json',result)


def train_controls(folder,parent_theta,data,protocol,y,mask,weight,result):
    h=data['H'];spec=protocol['adam'];cdf=np.cumsum(weight);cdf[-1]=1.
    for ridge in spec['ridges']:
        result['gradient_checks'][str(ridge)]=gradient_check(h,y,mask,ridge)
        for lr in spec['learning_rates']:
            rng=np.random.default_rng(spec['seed'])
            delta=np.zeros((3,49));first=np.zeros_like(delta);second=np.zeros_like(delta)
            for step in range(1,spec['steps']+1):
                ix=np.searchsorted(cdf,rng.random(spec['batch']),side='right')
                x=h[ix];error=(x@delta.T-y[ix])*mask[ix]
                grad=2*(error.T@x)/spec['batch']+2*ridge*delta
                first=.9*first+.1*grad;second=.999*second+.001*grad*grad
                delta-=lr*(first/(1-.9**step))/(np.sqrt(second/(1-.999**step))+1e-8)
                assert np.isfinite(delta).all()
                result['head_BP_steps']+=1;result['head_BP_forward_rows']+=len(ix)
                if step in spec['checkpoints']:
                    name='adam_anchor_occupancy_r'+str(ridge)+'_lr'+str(lr)+'_s'+str(step)
                    info=dict(method='minibatch_Adam_linear_readout',target='anchor',weighting='occupancy',
                              ridge=ridge,learning_rate=lr,steps=step,seed=spec['seed'],
                              objective=objective(h,y,mask,weight,delta,ridge),
                              actual_gradient_rows_to_checkpoint=step*spec['batch'])
                    write_candidates(folder,name,'adam_anchor_occupancy',delta,parent_theta,data,protocol,info,result)


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--protocol-sha256',required=True)
    run(parser.parse_args().protocol_sha256)

