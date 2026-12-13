"""Direct discrimination of relative synchrony by raw or transformed boundary traces."""
from sync import prepare,sample,trace,sha,compare,SHIFT,ARM
from pathlib import Path
import numpy as np,sys,json
from scipy.linalg import cho_factor,cho_solve
from threadpoolctl import threadpool_limits
def feat(X,tab):
    a=2*np.tanh(X/2)
    p,e=trace(a,tab)
    n,g=trace(-a,tab)
    return np.stack([X]+[(u-v).transpose(1,0,2) for u,v in zip(p,n)])
def windows(data,tab,train):
    obs,n=data
    samples,idx=sample(data,train)
    def view(i):
        return feat(samples[i].reshape(-1,8,32),tab).reshape(6,-1,5,8,32)
    pos=[view(0),view(1)]
    if train:return pos
    _,clip,t=idx.T
    links=t[:,None,None]+SHIFT[None,:,None]+np.arange(-7,1)
    alt=[feat(mod[(clip^1)[:,None,None],links].reshape(-1,8,32),tab).reshape(6,-1,5,8,32) for mod in obs]
    return pos,alt,idx
def norm(u,center):
    if center:u=u-u.mean(-2,keepdims=True)
    return u/np.maximum(np.sqrt((u*u).sum((-1,-2),keepdims=True)),1e-10)
def write(a,b):
    differences=[]
    for j in [0,1,3,4]:
        differences.append(a[:,2].transpose(0,2,1)@(b[:,2]-b[:,j]))
        differences.append((a[:,2]-a[:,j]).transpose(0,2,1)@b[:,2])
    d=np.concatenate(differences).reshape(-1,1024)
    G=d.T@d
    lam=G.trace()/1024
    G.flat[::1025]+=lam
    v=d.sum(0)
    w=cho_solve(cho_factor(G,lower=True),v)
    e=np.max(abs(d.T@(d@w-1)+lam*w))/max(np.max(abs(v)),1e-12)
    assert e<1e-10
    U,S,V=np.linalg.svd(w.reshape(32,32),full_matrices=False)
    assert np.max(abs((U*S)@V-w.reshape(32,32)))<1e-10
    return U*np.sqrt(S),V.T*np.sqrt(S),float(e),float(lam)
def test(data,i,center,U,V):
    x,y,idx=data
    a,b=[norm(z[i],center) for z in x]
    peak=0.
    score=[]
    for controls in (x,y):
        A,B=[norm(z[i],center) for z in controls]
        for q,c,L,R in ((a[:,2],B,U,V),(b[:,2],A,V,U)):
            left=(q@L).reshape(len(q),-1)
            right=(c@R).reshape(len(q),5,-1)
            z=np.einsum('nd,njd->nj',left,right)
            check=np.sum((q@(L@R.T))[:,None,:,:]*c,axis=(-2,-1))
            peak=max(peak,float(np.max(abs(z-check))))
            score.append(z)
    assert peak<1e-10
    score=np.stack(score).reshape(2,2,len(a),5)
    def top(s):
        diff=s-s[:,:,:,2:3]
        return (diff.max(-1)<=1e-7)/(abs(diff)<=1e-7).sum(-1)
    t=top(score)
    assert np.all(top(score*0)==.2)
    by=np.array([t[:,:,idx[:,0]==j].mean(-1) for j in range(13,25)])
    return by,score,peak
def main(archive,bank,out):
    out.mkdir(exist_ok=False)
    tab=np.load(bank)['table']
    d,mu,sd=prepare(archive)
    train=windows(d[0],tab,True)
    dev=[windows(z,tab,False) for z in d]
    values={};arrays=dict(mu=mu,sd=sd)
    for i,t in enumerate(dev):arrays[f'anchor_{i+1}']=t[2]
    emax=kmax=0.
    for center in (0,1):
        fits=[]
        for i,name in enumerate(ARM[:-1]):
            U,V,kkt,lam=write(*[norm(z[i],center) for z in train])
            fits.append((U,V,lam))
            kmax=max(kmax,kkt)
            arrays[f'U_{center}_{name}']=U;arrays[f'V_{center}_{name}']=V
        for rank in (12,32):
            for j,case in enumerate(dev):
                key=f'center{center}_rank{rank}_statement{j+1}'
                row=[]
                for i,name in enumerate(ARM[:-1]):
                    U,V,_=fits[i]
                    by,score,err=test(case,i,center,U[:,:rank],V[:,:rank])
                    emax=max(err,emax)
                    row.append(by)
                    arrays[key+'_'+name]=score
                r=np.stack(row)
                arrays[key+'_top']=r
                same,alt=r.mean(3).transpose(2,0,1)
                top=same.mean(1)
                values[key]=dict(top1=top.tolist(),by_direction=r[:,:,0,:].mean(1).tolist(),alternate=alt.mean(1).tolist(),
                              matched_minus_alternate=[compare(v) for v in same-alt],
                              exact_minus={ARM[k]:compare(same[5]-same[k]) for k in (0,3,4)},penalties=[lam for _,_,lam in fits])
                print(key,np.round(top,4),flush=True)
    np.savez_compressed(out/'PAIR.npz',**arrays)
    s=dict(study=values,arms=ARM[:-1],score_gap=emax,kkt=kmax,source=sha(Path(__file__).read_bytes()),weights=sha((out/'PAIR.npz').read_bytes()))
    (out/'RESULT.json').write_text(json.dumps(s,indent=2,allow_nan=False))
if __name__=='__main__':
    with threadpool_limits(1):main(*map(Path,sys.argv[1:]))

