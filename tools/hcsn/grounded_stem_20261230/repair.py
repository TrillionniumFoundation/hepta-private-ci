"""Controlled structural follow-up. New observation budget, new devices, same costs per arm."""
from itertools import product
import json
import numpy as np
from motor import FAMILIES, PROBES, GRID, device, features, command, fit_select, solve, table

DOMAINS = FAMILIES + ('cubic','quantized')


def emulator(family,seed):
    if family in FAMILIES:
        return device(family,seed)
    base=device('uncoupled',seed)
    if family=='quantized':
        return lambda u: 4*np.rint(base(u)/4).astype(int)
    if family!='cubic':
        raise ValueError(family)
    w=np.random.default_rng(seed+991).uniform(-6,6,(2,2))
    def f(u):
        z=(u-[80,130])/64
        return base(u)+np.rint((z**3)@w.T).astype(int)
    return f


def physical(rows):
    u,y=rows[:,:2],rows[:,2:]
    x=features(u)
    if np.linalg.matrix_rank(x)<6:
        raise ValueError('not observable')
    return np.linalg.lstsq(x,y-u,rcond=None)[0]


def inverse(goal,b):
    """Solve l = c + phi(c)B, then evaluate integer neighbours.
    The rectangle is the model's numerical working domain only.
    """
    if not np.isfinite(b).all() or b.shape!=(6,2):
        raise ValueError('invalid coefficients')
    def clip(x):
        return np.clip(x,[-32,15],[192,245])
    c=goal.copy()
    for _ in range(12):
        c=clip(goal-features(c)@b)
    square=np.array(list(product([-1,0,1],repeat=2)))
    offsets=square[np.argsort((square**2).sum(1),kind='stable')]
    candidates=clip(np.rint(c[:,None,:]).astype(int)+offsets)
    flat=candidates.reshape(-1,2)
    predicted=(flat+features(flat)@b).reshape(candidates.shape)
    gap=np.linalg.norm(predicted-goal[:,None],axis=2)
    return candidates[np.arange(len(c)),np.argmin(gap,axis=1)]


def proposals(obs,p,goal):
    u,y=obs[:,:2],obs[:,2:]
    delta=y-u
    const=bool((delta[:4]==delta[0]).all())
    affine4=command(goal,solve(obs[:4],None))
    edited4=command(goal,solve(obs[:4],p))
    direct=command(goal,np.linalg.lstsq(features(y),-delta,rcond=None)[0].T)
    physical_cmd=inverse(goal,physical(obs))
    return dict(identity=goal,translation4=goal-np.rint(delta[:4].mean(0)).astype(int),
                affine4=affine4,edited4=edited4,
                gate4=goal-delta[0] if const else edited4,
                affine12=command(goal,solve(obs,None)),
                frozen12=command(goal,solve(obs,25*np.eye(12))),
                edited12=command(goal,solve(obs,p)),inverse12=direct,forward12=physical_cmd,
                early_exit=goal-delta[0] if const else physical_cmd),const


def study(p,code,family):
    store={}
    stopped=0
    for i in range(128):
        plant=emulator(family,10000+1000*code+i)
        obs=table(plant)
        targets,stop=proposals(obs,p,GRID)
        stopped+=int(stop)
        for name,commands in targets.items():
            loss=((plant(commands)-GRID)**2).sum(1)
            store.setdefault(name,[]).append(loss)
    out={}
    ref=np.array(store['early_exit']).sum(1)
    for name,all_losses in store.items():
        v=np.array(all_losses)
        d=ref-v.sum(1)
        out[name]=dict(mse=float(v.mean()),p95_px=float(np.quantile(np.sqrt(v),.95)),
                       maximum_px=float(np.sqrt(v.max())),wins=int((d<0).sum()),
                       ties=int((d==0).sum()),regressions=int((d>0).sum()),
                       device_sse=v.sum(1).tolist())
    return dict(early_exits=stopped,mean_probe_budget=12-8*stopped/128,results=out)


def example():
    # A distortion that completely vanishes on the original four probes.
    def plant(u):
        return u+np.c_[np.rint(((u[:,0]-80)**2-44**2)/320).astype(int),np.zeros(len(u),int)]
    obs=table(plant)
    targets,stop=proposals(obs,25*np.eye(12),GRID)
    assert stop and (obs[:4,:2]==obs[:4,2:]).all()
    return {name:int(((plant(cmd)-GRID)**2).sum()) for name,cmd in targets.items()}


if __name__=='__main__':
    priors,errors,k=fit_select()
    out={f:study(priors[k],j,f) for j,f in enumerate(DOMAINS)}
    print(json.dumps(dict(results=out,collision_sse=example()),separators=(',',':')))
