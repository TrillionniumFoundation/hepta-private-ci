"""Frozen chronological block-coordinate ridge solves and physical HCSN write."""
import argparse
import itertools
from pathlib import Path
import time
from transfer import np,torch,sha,json,jwrite,load_split,normalized_fit,predict_linear,signs,Physical,direct,batch_scores,stats,C,D,H,T,bases
from scipy.linalg import solve


def ridge_block(X,Y,l2):
    gram=X.T@X
    gram.flat[::len(gram)+1]+=l2
    rhs=X.T@Y
    sol=solve(gram,rhs,assume_a='pos')
    err=np.linalg.norm(gram@sol-rhs)/max(1.,np.linalg.norm(rhs))
    if err>1e-9:raise ValueError(('normal equation residual',err))
    return sol,float(err)


def fit_surrogate(X,y,U):
    mean=X.mean(0);X=X-mean
    goal=np.eye(C)[y];base=goal.mean(0);goal-=base
    U=U.copy();B=np.zeros((T,H,C))
    def objective():
        scores=np.einsum('ntd,dk,tkc->nc',X,U,B,optimize=True)
        return float(np.mean(np.sum((scores-goal)**2,axis=1))+.001*((U**2).sum()+(B**2).sum()))
    records=[{'step':'initial','objective':objective()}]
    for j in range(7):
        start=time.perf_counter()
        if j%2==0:
            A=(X@U).reshape(len(X),-1)
            sol,res=ridge_block(A,goal,len(X)*.001);B=sol.reshape(T,H,C)
        else:
            A=np.einsum('ntd,tkc->ncdk',X,B,optimize=True).reshape(len(X)*C,D*H)
            trial=np.einsum('ntd,dk,tkc->nc',X,U,B,optimize=True)
            assert np.max(abs((A@U.reshape(-1)).reshape(len(X),C)-trial))<1e-11
            sol,res=ridge_block(A,goal.reshape(-1),len(X)*.001);U=sol.reshape(D,H)
        obj=objective()
        if obj>records[-1]['objective']+1e-11:raise ValueError('objective increased')
        records.append({'step':'B' if j%2==0 else 'U','objective':obj,'normal_relative_residual':res,'seconds':time.perf_counter()-start})
    return U,B,mean,base,records


def main(data,original,weighted,out):
    out.mkdir(parents=True,exist_ok=False);t0=time.perf_counter()
    s0=json.loads((original/'seal.json').read_text())
    X,y,u,_=load_split(data,'train');fit=np.isin(u,s0['train_subjects']);dev=np.isin(u,s0['dev_subjects'])
    with np.load(original/'norm.npz') as n:center=n['center'];scale=n['scale']
    def norm(a):return torch.from_numpy(((a-center)/scale).astype(np.float32))
    xt,xd=norm(X[fit]),norm(X[dev]);f=xt.numpy().astype(float);yt=torch.tensor(y[fit])
    teacher=normalized_fit(f,y[fit]);A=(teacher['weight']/teacher['scale'][:,None]).reshape(T,D,C).transpose(1,0,2).reshape(D,T*C)
    frames=f.reshape(-1,D);frames-=frames.mean(0);S=frames.T@frames/len(frames)
    eig,V=np.linalg.eigh(S+.001*np.trace(S)/D*np.eye(D))
    sq=(V*eig**.5)@V.T;inv=(V*eig**-.5)@V.T
    m=np.linalg.svd(sq@A,full_matrices=False)[0][:,:H];u0=signs(np.linalg.qr(inv@m,mode='reduced')[0])
    assert np.max(abs(u0@u0.T-np.load(weighted/'basis.npy')@np.load(weighted/'basis.npy').T))<1e-9
    init_time=time.perf_counter()-t0
    # frames shares storage with f; restore the original per-time, pre-centering input.
    f=xt.numpy().astype(float)
    U,B,xmean,offset,records=fit_surrogate(f,y[fit],u0)
    Q=signs(np.linalg.qr(U,mode='reduced')[0])
    np.savez(out/'surrogate.npz',U=U,B=B,mean=xmean,offset=offset,Q=Q)
    def sur(a):return np.einsum('ntd,dk,tkc->nc',a-xmean,U,B,optimize=True)+offset
    start=time.perf_counter()
    h=normalized_fit(f@Q,y[fit]);np.savez(out/'linear.npz',**h)
    devstats={'optimized_surrogate':stats(sur(xd.numpy()),y[dev],u[dev]),'standardized_linear':stats(predict_linear(xd.numpy()@Q,h),y[dev],u[dev])}; clocks={}
    for port in ('american_put','credit_loss','off'):
        t=time.perf_counter();net=direct(port,Q,xt,yt);torch.save(net.state_dict(),out/(port+'.pt'))
        clocks[port]=time.perf_counter()-t;devstats[port]=stats(batch_scores(net,port,xd),y[dev],u[dev])
    members={p.name:sha(p) for p in out.iterdir() if p.is_file()}
    jwrite(out/'seal.json',{'protocol':sha(Path(__file__).with_name('ALS_PROTOCOL.md')),'members':members,'dev':devstats,'blocks':records,'init_seconds':init_time,'physical_construction_fit_seconds':clocks,'total_fit_and_validation_seconds':time.perf_counter()-t0})
    Xh,yh,uh,_=load_split(data,'test');held=norm(Xh);values={'optimized_surrogate':sur(held.numpy()),'standardized_linear':predict_linear(held.numpy()@Q,h)}
    for port in ('american_put','credit_loss','off'):
        obj=out/(port+'.pt');assert sha(obj)==members[obj.name];net=Physical(port);net.load_state_dict(torch.load(obj,weights_only=True));values[port]=batch_scores(net,port,held)
    rows={k:stats(z,yh,uh) for k,z in values.items()}
    support=json.loads((original/'scores.json').read_text())['per_seed']
    w=json.loads((weighted/'result.json').read_text())['held']['american_put']['by_subject']
    ids=sorted(w);bp={s:np.mean([p['bp']['by_subject'][s] for p in support.values()]) for s in ids}; comp={}
    for label,ref in [('weighted',w),('bp',bp)]:
        delta=np.array([rows['american_put']['by_subject'][s]-ref[s] for s in ids])
        prob=np.mean([abs(np.mean(delta*np.array(v)))>=abs(np.mean(delta))-1e-12 for v in itertools.product((-1,1),repeat=6)])
        comp[label]={'mean':float(delta.mean()),'per_subject':delta.tolist(),'p':float(prob)}
    adj=0
    for j,k in enumerate(sorted(comp,key=lambda k:comp[k]['p'])):
        adj=max(adj,min(1.,(2-j)*comp[k]['p']));comp[k]['holm_p']=float(adj)
    np.savez_compressed(out/'held.npz',y=yh,u=uh,**values)
    jwrite(out/'results.json',{'held':rows,'predictions_sha256':sha(out/'held.npz'),'primary':comp})


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('data','original','weighted','out'):p.add_argument(k,type=Path)
    a=p.parse_args();torch.set_num_threads(1);torch.set_num_interop_threads(1);main(a.data,a.original,a.weighted,a.out)
