"""Fit one exploratory margin-preserving penalty from old training-query ranks alone."""
import json
from pathlib import Path
import sys
from time import perf_counter
import numpy as np
from scipy.linalg import solve_triangular,cho_solve
from scipy.optimize import minimize
import torch
from edit import HERE,SEEDS,POSITIONS,digest


def solve_old(train, old_train, edit, old, texts, target, margin):
    n,d=train.shape
    F=np.linalg.cholesky(train.T@train/n)
    X=solve_triangular(F,train.T,lower=True).T
    A=solve_triangular(F,edit.T,lower=True).T
    sim=old_train@texts.T
    top=np.argpartition(sim,-2,axis=1)[:,-2:]
    value=np.take_along_axis(sim,top,axis=1)
    top=np.take_along_axis(top,np.argsort(-value,axis=1),axis=1)
    direction=texts[top[:,0]]-texts[top[:,1]]
    norms=np.linalg.norm(direction,axis=1)
    good=norms>0
    direction[good]/=norms[good,None]
    direction[~good]=0.
    # Flatten B by input/output index. X@B is the vector of changed raw outputs.
    Z=(X[:,:,None]*direction[:,None,:]).reshape(n,-1)
    M=np.eye(d*d)+(d/n)*(Z.T@Z)
    chol=np.linalg.cholesky(M)
    D=np.kron(A,np.eye(d))
    transport=cho_solve((chol,True),D.T)
    G=D@transport
    L=np.linalg.cholesky((G+G.T)/2)
    dif=texts[target,None,:]-texts[None,:,:]
    h=margin[:,None]-np.einsum("ik,ijk->ij",old,dif)
    z=np.zeros(len(edit)*d)
    active=set()
    for it in range(100):
        res=(L@z).reshape(old.shape)
        violation=h-np.einsum('ik,ijk->ij',res,dif)
        violation[np.arange(len(edit)),target]=-np.inf
        if violation.max()<1e-9*max(1.,np.linalg.norm(old,axis=1).max()):break
        for i in range(len(edit)):
            for j in np.argsort(violation[i])[-3:]:
                if violation[i,j]>1e-10:active.add((i,int(j)))
        pair=np.array(sorted(active))
        coef=np.einsum('ni,nij->nj',dif[pair[:,0],pair[:,1]],L.reshape(len(edit),d,-1)[pair[:,0]])
        length=np.linalg.norm(coef,axis=1)
        C=coef/length[:,None]
        rhs=h[pair[:,0],pair[:,1]]/length
        sol=minimize(lambda x:(.5*(x@x),x),z,jac=True,method='SLSQP',
            constraints=dict(type='ineq',fun=lambda x:C@x-rhs,jac=lambda x:C),
            options={'maxiter':400,'ftol':2e-13})
        z=sol.x
    else:raise ArithmeticError("old-margin projection did not converge")
    dual=sol.multipliers.clip(0)
    primal=.5*(z@z)
    bound=dual@rhs-.5*np.linalg.norm(dual@C)**2
    B=(transport@solve_triangular(L.T,z,lower=False)).reshape(d,d)
    step=solve_triangular(F.T,B,lower=False).T
    actual=edit@step.T
    old_change=train@step.T
    directional=np.sum(old_change*direction,axis=1)**2
    obj=.5*(np.mean(np.sum(old_change**2,axis=1))+d*np.mean(directional))
    assert abs(primal-obj)<1e-8 and np.max(abs(actual-(L@z).reshape(old.shape)))<1e-8
    return step,dict(primal=primal,dual=bound,native_dimension=d,positive_old_directions=int(good.sum()),
        full_violation=float(violation.max()),constraints_in_active_set=len(active),
        max_stationarity=float(np.max(abs(z-dual@C))),iterations=it,
        relative_primal_dual_gap=float((primal-bound)/max(1e-12,primal)))


@torch.inference_mode()
def main(root):
    sys.path.insert(0,str(root/'independent/alphaedit'))
    from study import load_inputs
    torch.set_num_threads(1)
    seal=json.loads((HERE/'fit_seal.json').read_text())
    with np.load(root/'working/train_dev.npz') as data:
        ids=data['owners']>=2048
        gallery=torch.as_tensor(data['captions'][ids].astype(np.int64))
    oldheads=np.load(HERE/'heads.npz')
    heads={}
    details={}
    for seed in SEEDS:
        c=load_inputs(seed,True)
        model=c['model'];layer=model.img.readout
        text=torch.cat([model.txt(group) for group in gallery.split(64)]).numpy()
        assert np.array_equal(text[c['targets']],c['text'].numpy())
        train_raw=layer(c['keys'][:2048]).numpy()
        t=perf_counter()
        step,info=solve_old(c['train'],train_raw.astype('f8'),c['keys'][-8:].double().numpy(),
                    c['base_raw'].double().numpy(),text.astype('f8'),c['targets'],
                    np.array(seal['seeds'][str(seed)]['raw_margins']))
        info['weak_solve_seconds']=perf_counter()-t
        heads[f's{seed}_weak']=(layer.weight.double().numpy()+step).astype('f4')
        saved=layer.weight.clone()
        win=(train_raw@text.T).argmax(axis=1)
        info['train_argmax_changed']={}
        for arm in ('base','equal','rank','weak'):
            w=(saved if arm=='base' else torch.from_numpy(
                heads[f's{seed}_weak'] if arm=='weak' else oldheads[f's{seed}_{arm}']))
            layer.weight.copy_(w)
            current=(layer(c['keys'][:2048]).numpy()@text.T).argmax(axis=1)
            info['train_argmax_changed'][arm]=int(np.sum(current!=win))
        details[seed]=info
        print(seed,info,flush=True)
    np.savez_compressed(HERE/'weak_heads.npz',**heads)
    (HERE/'weak_seal.json').write_text(json.dumps(dict(source_sha256=digest(Path(__file__)),
         protocol_sha256=digest(HERE/'RETENTION_PROTOCOL.md'),heads_sha256=digest(HERE/'weak_heads.npz'),
         primary_sha256=digest(HERE/'fit_seal.json'),seeds=details),indent=2,allow_nan=False)+'\n')


if __name__=='__main__':main(Path(sys.argv[1]).resolve())
