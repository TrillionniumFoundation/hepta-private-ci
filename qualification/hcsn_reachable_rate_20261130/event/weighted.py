"""Fit and test exactly one pooled-covariance correction to the shared six-dimensional projection."""
from pathlib import Path
import argparse
import itertools
import time
from transfer import np,torch,sha,json,study,jwrite,load_split,normalized_fit,predict_linear,bases,signs,Physical,direct,batch_scores,stats,C,D,H,T


def main(data,base,out):
    out.mkdir(parents=True,exist_ok=False)
    source=json.loads((base/'seal.json').read_text())
    X,y,u,_=load_split(data,'train');fit=np.isin(u,source['train_subjects']);dev=np.isin(u,source['dev_subjects'])
    normal=np.load(base/'norm.npz')
    def norm(x):return torch.from_numpy(((x-normal['center'])/normal['scale']).astype(np.float32))
    xt=norm(X[fit]);xd=norm(X[dev]);yt=torch.tensor(y[fit]);f=xt.numpy().astype(float)
    teacher=normalized_fit(f,yt.numpy()); A=(teacher['weight']/teacher['scale'][:,None]).reshape(T,D,C).transpose(1,0,2).reshape(D,-1)
    frames=f.reshape(-1,D); centered=frames-frames.mean(0)
    S=centered.T@centered/len(frames);lam=.001*np.trace(S)/D
    eig,V=np.linalg.eigh(S+lam*np.eye(D))
    assert eig.min()>0
    M=V@np.diag(eig)@V.T; sqrt=V@np.diag(eig**.5)@V.T; inv=V@np.diag(eig**-.5)@V.T
    L,sv,_=np.linalg.svd(sqrt@A,full_matrices=False)
    Q=signs(np.linalg.qr(inv@L[:,:H],mode='reduced')[0]);std=bases(f,teacher,71)
    report={'ridge_shift':float(lam),'minimum_metric_eigenvalue':float(eig.min()),'svd_lower_bound':float((sv[H:]**2).sum()),'frozen_subspaces':{}}
    teacher_logits=predict_linear(f,teacher)
    for name,U in {'weighted':Q,'unweighted':std['supervised'],'pca':std['pca']}.items():
        Z=U@np.linalg.solve(U.T@M@U,U.T@M@A)
        savings=float((sv**2).sum())
        loss=float(np.trace((A-Z).T@M@(A-Z)))
        approx=np.einsum('ntd,tdc->nc',f,Z.reshape(D,T,C).transpose(1,0,2))
        approx+=teacher_logits.mean(0)-approx.mean(0)
        report['frozen_subspaces'][name]={'metric_loss':loss,'relative_metric_loss':loss/savings,'training_real_score_rmse':float(np.mean((teacher_logits-approx)**2)**.5)}
    assert np.isclose(report['frozen_subspaces']['weighted']['metric_loss'],report['svd_lower_bound'],rtol=1e-9)
    begin=time.perf_counter()
    linear=normalized_fit(f@Q,yt.numpy());np.savez(out/'weighted_linear.npz',**linear);np.save(out/'basis.npy',Q)
    endpoints={'weighted_linear':stats(predict_linear(xd.numpy()@Q,linear),y[dev],u[dev])}
    for port in ('american_put','credit_loss','off'):
        mod=direct(port,Q,xt,yt);torch.save(mod.state_dict(),out/(port+'.pt'))
        endpoints[port]=stats(batch_scores(mod,port,xd),y[dev],u[dev])
    original={f.name:sha(f) for f in out.iterdir() if f.is_file()}
    jwrite(out/'seal.json',{'sources':source['protocol_sha256'],'weighted_protocol':sha(Path(__file__).with_name('WEIGHTED_PROTOCOL.md')),'members':original,'dev':endpoints,'math':report,'direct_fit_validation_seconds_excluding_basis':time.perf_counter()-begin})
    Xh,yh,uh,_=load_split(data,'test')
    assert set(uh)==set(range(24,30));held=norm(Xh)
    values={'weighted_linear':predict_linear(held.numpy()@Q,linear)}
    for port in ('american_put','credit_loss','off'):
        mod=Physical(port);path=out/(port+'.pt');assert sha(path)==original[path.name]
        mod.load_state_dict(torch.load(path,weights_only=True));values[port]=batch_scores(mod,port,held)
    compare={}
    original_scores=json.loads((base/'scores.json').read_text())
    recovered={k:stats(v,yh,uh) for k,v in values.items()}
    for n in ('supervised_american_put','pca_american_put'):
        a=recovered['american_put']['by_subject']
        b=[original_scores['per_seed'][str(s)][n]['by_subject'] for s in (71,137,263)]
        d=np.array([a[i]-np.mean([row[i] for row in b]) for i in a])
        p=np.mean([abs(np.mean(d*v))>=abs(d.mean())-1e-12 for v in itertools.product((-1,1),repeat=6)])
        compare[n]={'subject_differences':d.tolist(),'mean':float(d.mean()),'p':float(p)}
    adj=0
    for j,k in enumerate(sorted(compare,key=lambda k:compare[k]['p'])):
        adj=max(adj,min(1.,(2-j)*compare[k]['p']));compare[k]['holm_p']=float(adj)
    np.savez_compressed(out/'held.npz',y=yh,u=uh,**values)
    jwrite(out/'result.json',{'held':recovered,'pairwise':compare,'math':report,'prediction_sha256':sha(out/'held.npz')})


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('data','original','out'):p.add_argument(k,type=Path)
    a=p.parse_args();torch.set_num_threads(1);torch.set_num_interop_threads(1);main(a.data,a.original,a.out)
