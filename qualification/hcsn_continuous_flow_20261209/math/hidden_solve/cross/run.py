"""All balanced four-speaker cross-partitions with a compact discriminant identity."""
from pathlib import Path
import os
os.sched_setaffinity(0,{0})
import numpy as np,itertools,json,sys,tempfile,time,hashlib
from scipy.special import expit,logit
from scipy.spatial.distance import pdist,cdist
from threadpoolctl import threadpool_info
from ..audio.run import data,sha
from ..run import digest,make_targets,GAIN,CENTER,normal
from ..table import library,approximate,N
from ..deploy import Lean
from ..deep.run import ODD,EVEN,append,mx,cast32,slopes
from ..radial.run import project,grouped,TAU,infer,solve
here=Path(__file__).resolve().parent
base=here.parent.parent
def encode(X,y):
    means=grouped(X,y)
    m=X.mean(0)
    U=(means-m).T
    B=X-means[y]
    S=B.T@B/len(X)
    S+=np.eye(S.shape[0])*np.trace(S)/S.shape[0]
    A=np.linalg.solve(S,U)
    return U,A,m

def lda(X,U,A,m):
    return (X-m)@A-.5*np.sum(U*A,axis=0)

def discriminant(U,A):
    L,V=np.linalg.eigh((U.T@A+A.T@U)/2)
    keep=L>L[-1]*1.e-12
    return A@(V[:,keep]/np.sqrt(L[keep]))

def targets(cell,y):
    return make_targets(y,np.array([cell.physical_logit(expit(s),GAIN) for s in (-1.,1.)]))

def standardized(Z,Q):
    m=Z.mean(0)
    s=Z.std(0)
    return (Z-m)/s,(Q-m)/s

def full(X,Q,Y):
    width=2*np.median(pdist(X,'sqeuclidean'))
    K=np.exp(-cdist(X,X,'sqeuclidean')/width)
    B=np.linalg.solve(K+len(X)*.001*np.eye(len(X)),Y)
    return np.exp(-cdist(Q,X,'sqeuclidean')/width)@B

def cross(x,y,g,cell,ap,H,V):
    prior=json.loads((here.parent/'radial/RESULT.json').read_bytes())
    output={}
    for rep,z in [('flat',x),('centered',x-x.mean(1,keepdims=True))]:
        Z=z.reshape(len(x),-1)
        total={}
        error=0.
        shifts=0
        ranks=set()
        for fold,indices in enumerate(itertools.combinations(range(8),4)):
            mask=np.isin(g,indices)
            X,Q=standardized(Z[mask],Z[~mask])
            t=y[mask]
            T=targets(cell,t)
            pred={}
            pred['linear']=(append(Q)@normal(append(X),T)[0]).argmax(1)
            pred['full']=full(X,Q,T).argmax(1)
            U,A,m=encode(X,t)
            direct=lda(Q,U,A,m)
            pred['lda']=direct.argmax(1)
            P=discriminant(U,A)
            ranks.add(P.shape[1])
            dist=-.5*cdist(Q@P,grouped(X@P,t),'sqeuclidean')
            error=max(error,mx((dist-dist[:,0:1])-(direct-direct[:,0:1])))
            shifts+=int((direct.argmax(1)!=dist.argmax(1)).sum())
            pred['lda_distance']=dist.argmax(1)
            perm=t.copy()
            rng=np.random.default_rng(20261210+fold)
            for j in indices:
                gm=g[mask]==j
                perm[gm]=rng.permutation(perm[gm])
            fake=encode(X,perm)[1]
            atten=project(X,t,g[mask],fold,'attenuate')[0]
            for label,F in [('fisher',A),('discriminant',P),('permuted',fake),('primary',atten)]:
                Xp=X@F
                Qp=Q@F
                bw=np.median(pdist(Xp,'sqeuclidean'))
                C,W,_=solve(Xp,t,g[mask],T,bw,'speaker_class' if label=='primary' else 'class')
                if label=='fisher':pred['fisher_nearest']=cdist(Qp,C,'sqeuclidean').argmin(1)
                p,_=infer(Qp,Xp,C,W,bw,cell,ap,H,V)
                for tag in ('exact','hx','sigmoid'):pred[label+'_'+tag]=p[tag]
            if fold==0:
                for k,i,j in [('fisher_hx','fisher_class','hx'),('primary_hx','attenuate_speaker_class','hx'),
                              ('full','identity_all','exact')]:
                    assert sha(pred[k].astype('u1').tobytes())==prior['sets'][rep][i]['dev'][j]['winner_hash']
            for key,v in pred.items():
                if key not in total:
                    total[key]=dict(counts=[],totals=np.zeros(8,dtype=int),hash=hashlib.sha256(),
                                    reference_flips=0)
                row=total[key]
                row['hash'].update(v.astype('u1').tobytes())
                correct=(v==y[~mask])
                row['counts'].append(int(correct.sum()))
                row['totals']+=np.bincount(g[~mask][correct],minlength=8)
                if key.endswith(('_hx','_sigmoid')):
                    row['reference_flips']+=int((v!=pred[key.split('_')[0]+'_exact']).sum())
            if fold%20==0:print(rep,fold,flush=True)
        assert shifts==0 and error<1e-9
        for key,row in total.items():
            row['hash']=row['hash'].hexdigest()
            row['totals']=row['totals'].tolist()
            counts=np.array(row['counts'])
            row.update(minimum=int(counts.min()),maximum=int(counts.max()),mean=float(counts.mean()),
                accuracy=float(counts.sum()/(480*70)),by_speaker=(np.array(row['totals'])/4200).tolist())
            row['versus']={}
            for name in ('full','lda','fisher_nearest','fisher_hx'):
                delta=counts-np.array(total[name]['counts'])
                row['versus'][name]=dict(wins=int((delta>0).sum()),ties=int((delta==0).sum()),losses=int((delta<0).sum()))
        output[rep]=dict(lda_error=error,lda_disagreements=shifts,ranks=sorted(ranks),models=total)
    return output

def timed(name,z,q,y,cell,ap,H,V):
    X,Q=standardized(z,q)
    T=targets(cell,y)
    if name=='full':
        score=full(X,Q,T)
    elif name=='lda':
        U,A,m=encode(X,y)
        return lda(Q,U,A,m).argmax(1)
    else:
        U,A,m=encode(X,y)
        Z=X@A
        P=Q@A
        C=grouped(Z,y)
        bw=2*np.median(pdist(Z,'sqeuclidean'))
        K=np.exp(-cdist(Z,C,'sqeuclidean')/bw)
        G=np.exp(-cdist(C,C,'sqeuclidean')/bw)
        W=np.linalg.solve(K.T@K/len(Z)+.001*G,K.T@T/len(Z))
        if name=='fisher_exact':
            score=np.exp(-cdist(P,C,'sqeuclidean')/bw)@W
        else:
            if name=='fisher_hx':
                a0=cell.physical_logit(CENTER,GAIN)
                fo,fe=slopes(cell)
                activation=lambda v:ap(v,H)
                low,h=H[0,0],H[0,1]*N
            else:
                a0=logit(.75)
                fo,fe=3/16,-3/32
                activation=lambda v:expit(v)-CENTER
                low,h=-.75,1.
            radius=max(1.,mx(Z))
            so,se=ODD/radius,EVEN/radius
            drives=np.c_[so*P,se*P]
            a,b=cast32(activation(a0+drives)),cast32(activation(a0-drives))
            linear=(a[:,:10]-b[:,:10])/(2*so*fo)
            squared=(a[:,10:]+b[:,10:])/(se**2*fe)
            D=(squared.sum(1)[:,None]-2*linear@C.T+np.sum(C*C,axis=1)[None,:])/bw
            v=cast32(activation(np.log(TAU)-D)-low)
            w=cast32(activation(np.log(TAU/2)-D)-low)
            score=((4*w-v)/(TAU*h))@W
    return ap(score,V).argmax(1)

def benchmark(x,y,g,cell,ap,H,V,table):
    z=x[g<4].reshape(480,-1)
    q=x[g>=4].reshape(480,-1)
    t=y[g<4]
    truth=y[g>=4]
    rng=np.random.default_rng(20261210)
    names=['full','lda','fisher_exact','fisher_sigmoid','fisher_hx']
    traces=[]
    for i in range(-2,20):
        row={}
        for name in rng.permutation(names):
            start=time.perf_counter_ns()
            process=time.process_time_ns()
            p=timed(name,z,q,t,cell,ap,H,V)
            cpu=(time.process_time_ns()-process)/1e6
            wall=(time.perf_counter_ns()-start)/1e6
            assert (p==truth).sum()==table[name]['counts'][0]
            row[str(name)]=dict(wall_ms=wall,process_ms=cpu,winner_digest=sha(p.astype('u1').tobytes()))
        if i>=0:traces.append(row)
    for name in names:assert len({r[name]['winner_digest'] for r in traces})==1
    median={name:{clock:float(np.median([q[name][clock] for q in traces]))
             for clock in ['wall_ms','process_ms']} for name in names}
    return dict(traces=traces,median=median)

def run(path,folder):
    pin=here/'SOURCE_MANIFEST.json'
    cfg=json.loads(pin.read_bytes())
    for f,h in cfg['files'].items():assert digest(base/f)==h
    assert os.sched_getaffinity(0)=={0} and all(t['num_threads']==1 for t in threadpool_info())
    x,y,g=data(path,cfg)
    ap=library(folder)
    cell=Lean()
    H,V,_=approximate(cell)
    table=cross(x,y,g,cell,ap,H,V)
    bench=benchmark(x,y,g,cell,ap,H,V,table['flat']['models'])
    return dict(manifest=digest(pin),cross=table,benchmark=bench)
if __name__=='__main__':
    out=Path(sys.argv[2]) if len(sys.argv)>2 else here/'RESULT.json'
    with tempfile.TemporaryDirectory(dir=here) as tmp:r=run(Path(sys.argv[1]),Path(tmp))
    with out.open('x') as f:json.dump(r,f,indent=2,allow_nan=False)

