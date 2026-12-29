"""Exhaustive two-stage control with fixed dynamics and uncertain common cost.

This synthetic experiment has no inputs from the archived five-fit simulator.
Use integer returns in units of 1/128, including the 1.5x stress check.
"""
import itertools
import json

import numpy as np

DENOMINATOR = 128
GRID = np.array(list(itertools.product(*(((-2,0,2),)*3 + ((2,4,6),)*3))),dtype=np.int64)
POLICIES = np.array(list(itertools.product(range(3),range(2),range(2))),dtype=np.int64)
FEES_X2 = (2,3,4,6)


def require(ok):
    if not ok:
        raise ArithmeticError("control mismatch")


def table(multiplier_x2):
    """Last axis indexes legal actions. Root: stop, first route, reversed route."""
    r,l,h,p,q,s = GRID.T[:,:,None]
    scale = DENOMINATOR//8
    # Leaves stop or act. Acting gives +/-1 with the specified probability.
    left = np.stack((l*scale,(2*q-8)*scale-8*multiplier_x2),axis=-1)
    right = np.stack((h*scale,(2*s-8)*scale-8*multiplier_x2),axis=-1)
    u = left[:,0,POLICIES[:,1]]
    v = right[:,0,POLICIES[:,2]]
    forward = p*u+(8-p)*v
    backward = (8-p)*u+p*v
    require(np.all(forward%8==0) and np.all(backward%8==0))
    first = forward//8 - 8*multiplier_x2
    second = backward//8 - 16*multiplier_x2
    root = np.stack((np.broadcast_to(r*scale,first.shape),first,second),axis=-1)
    return [root, np.broadcast_to(left,(*u.shape,2)), np.broadcast_to(right,(*v.shape,2))]


def actual(x2,policy):
    """Reprice a committed policy directly, including changed downstream actions."""
    cost_unit = 8*x2
    a,b,c = np.moveaxis(policy,-1,0)
    r,l,h,p,q,s = GRID.T[:,:,None,None]
    l_actual = np.where(b,(2*q-8)*16-cost_unit,l*16)
    h_actual = np.where(c,(2*s-8)*16-cost_unit,h*16)
    left_mass = np.where(a==1,p,8-p)
    total = left_mass*l_actual+(8-left_mass)*h_actual
    require(np.all(total%8==0))
    root = np.where(a,total//8-a*cost_unit,r*16)
    return np.stack(np.broadcast_arrays(root,l_actual,h_actual),axis=-1)


def gate(name,low,high,incumbent,proposed):
    out = []
    for i,(q1,q2) in enumerate(zip(low,high,strict=True)):
        rows = np.arange(len(POLICIES))
        b1 = q1[:,rows,POLICIES[:,i]][:,:,None]
        b2 = q2[:,rows,POLICIES[:,i]][:,:,None]
        if name.startswith('plan'):
            score = q1-b1 if name=='plan_single_fee' else np.minimum(q1-b1,q2-b2)
            target = score.argmax(axis=-1,keepdims=True)
            ok = score.max(axis=-1,keepdims=True)>0
        else:
            target = proposed[None,None,:,i]
            d1 = q1[:,:,proposed[:,i]]
            d2 = q2[:,:,proposed[:,i]]
            if name=='single_fee':
                ok = d1>b1
            elif name=='separate_bounds':
                ok = np.minimum(d1,d2)>np.maximum(b1,b2)
            elif name=='paired_bounds':
                ok = np.minimum(d1-b1,d2-b2)>0
            else:
                raise ValueError(name)
        out.append(np.where(ok,target,incumbent[...,i]))
    return np.stack(out,axis=-1)


def summary(delta):
    return dict(positive=int((delta>0).sum()),zero=int((delta==0).sum()),
                negative=int((delta<0).sum()),total_numerator=int(delta.sum()),
                worst_numerator=int(delta.min()),mean=float(delta.mean()/DENOMINATOR))


def run():
    base = np.broadcast_to(POLICIES[None,:,None,:],(len(GRID),len(POLICIES),1,3))
    q1,q2 = table(2),table(4)
    roots = {x:actual(x,base) for x in FEES_X2}
    for k in (2,4):
        for i,q in enumerate(q1 if k==2 else q2):
            require(np.array_equal(roots[k][:,:,0,i],q[:,np.arange(len(POLICIES)),POLICIES[:,i]]))
    arms = {'raw':np.broadcast_to(POLICIES[None,None,:,:],(len(GRID),12,12,3))}
    for label in ('single_fee','separate_bounds','paired_bounds',
                  'plan_single_fee','plan_paired_bounds'):
        arms[label] = gate(label,q1,q2,base,POLICIES)
    independent = arms['separate_bounds'] != base
    paired = arms['paired_bounds'] != base
    ordinary = arms['single_fee'] != base
    require((~independent|paired).all() and (~paired|ordinary).all())
    result = {}
    for label,decision in arms.items():
        diff = {k:actual(k,decision)-roots[k] for k in FEES_X2}
        require(np.array_equal(diff[2]+diff[4],2*diff[3]))
        if label!='raw':
            require(diff[2].min()>=0)
        if label.endswith('bounds'):
            require(min(diff[k].min() for k in (2,3,4))>=0)
        ratios = {str(k/2):summary(delta[...,0]) for k,delta in diff.items()}
        item = dict(policy_comparisons=int(np.prod(decision.shape[:-1])),
                    states_changed=int((decision!=base).sum()),root_by_fee=ratios)
        if label=='single_fee':
            i,j,k = np.unravel_index(np.argmin(diff[4][...,0]),diff[4].shape[:-1])
            item['worst_at_double_fee'] = dict(grid=GRID[i].tolist(),base=POLICIES[j].tolist(),
                candidate=POLICIES[k].tolist(),accepted=decision[i,j,k].tolist(),
                root_advantage_units=[int(diff[x][i,j,k,0]) for x in FEES_X2])
        result[label]=item
    return dict(phase='synthetic',denominator=DENOMINATOR,worlds=len(GRID),
                incumbent_policies=len(POLICIES),candidate_policies=len(POLICIES),
                fee_multipliers=[x/2 for x in FEES_X2],arms=result)


if __name__=='__main__':
    print(json.dumps(run(),indent=2,sort_keys=True,allow_nan=False))
