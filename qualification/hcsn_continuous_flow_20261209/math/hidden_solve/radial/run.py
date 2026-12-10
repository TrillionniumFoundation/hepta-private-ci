"""Convert Gaussian sections into two hidden layers of stationary boundary responses."""
from pathlib import Path
import os
os.sched_setaffinity(0,{0})
import numpy as np
from scipy.special import expit,logit
from scipy.spatial.distance import pdist,cdist
from threadpoolctl import threadpool_info
import sys,json,tempfile
from ..audio.run import data,sha
from ..run import digest,make_targets,GAIN,CENTER
from ..table import library,approximate,N
from ..deploy import Lean
from ..deep.run import ODD,EVEN,mx,cast32,slopes
here=Path(__file__).resolve().parent
base=here.parent.parent
DELTA=1e-7
M3=522.
TAU=(30*DELTA/M3)**(1/3)
SPECS=('identity','fisher','attenuate','scrambled')
PROTOTYPES=('all','class','speaker_class')

def grouped(Z,labels,g=None):
    if g is None:return np.vstack([Z[labels==i].mean(0) for i in range(10)])
    return np.vstack([grouped(Z[g==s],labels[g==s]) for s in np.unique(g)])

def project(Z,y,group,fold,name):
    d=Z.shape[1]
    if name=='identity':return np.eye(d),0
    if name=='fisher':
        means=grouped(Z,y)
        B=Z-means[y]
        W=B.T@B/len(B)
        return np.linalg.solve(W+np.eye(d)*np.trace(W)/d,(means-Z.mean(0)).T),10*d
    t=y.copy()
    if name=='scrambled':
        rng=np.random.default_rng(20261210+fold)
        for j in np.unique(group):t[group==j]=rng.permutation(t[group==j])
    S=len(np.unique(group))
    U=grouped(Z,t,group)-np.tile(grouped(Z,t),(S,1))
    a=np.sum(U**2)/(10*(S-1))
    L,U=np.linalg.eigh(U.T@U/a)
    keep=L>1e-12
    V=U[:,keep]
    P=np.eye(d)+(V*(1/np.sqrt(1+L[keep])-1))@V.T
    return P,int((d+1)*keep.sum())

def solve(X,y,g,T,bw,kind):
    if kind=='all':C=X
    elif kind=='class':C=grouped(X,y)
    else:C=grouped(X,y,g)
    gram=lambda a,b:np.exp(-cdist(a,b,'sqeuclidean')/(2*bw))
    J=gram(X,C)
    G=gram(C,C)
    if kind=='all':
        S=J+len(X)*.001*np.eye(len(C))
        target=T
    else:
        S=J.T@J/len(X)+.001*G
        target=J.T@T/len(X)
    B=np.linalg.solve(S,target)
    grad=mx(S@B-target)
    assert grad<1e-8
    objective=float(np.sum((J@B-T)**2)/len(X)+.001*np.sum(B*(G@B)))
    return C,B,dict(centers=len(C),coefficients=int(C.size+B.size),residual=grad,
                    objective=objective,regularized_condition=float(np.linalg.cond(S)))

def certify(score,error):
    j=score.argmax(1)
    lo=(score-error)[np.arange(len(j)),j]
    hi=score+error
    hi[np.arange(len(j)),j]=-np.inf
    return int((lo>hi.max(1)).sum())

def infer(Q,X,C,W,bw,cell,apply,H,V):
    # Q and X are query and fitting coordinates after a learned linear transform.
    radius=max(1.,mx(X))
    so,se=ODD/radius,EVEN/radius
    D=cdist(Q,C,'sqeuclidean')/(2*bw)
    K=np.exp(-D)
    ref=K@W
    metrics={}
    pred={}
    def record(name,F,**kw):
        score=F@W
        val=apply(score,V)
        assert np.all(score.argmax(1)==val.argmax(1))
        p=val.argmax(1)
        pred[name]=p
        metrics[name]=dict(max_kernel=mx(F-K),max_score=mx(score-ref),
            observed_abs_certificate=certify(ref,abs(F-K)@abs(W)),
            flips=int((p!=ref.argmax(1)).sum()),**kw)
    record('exact',K)
    for logistic in [False,True]:
        if logistic:
            a0=logit(CENTER)
            fo,fe=3/16,-3/32
            activation=lambda x:expit(x)-CENTER
            low,h=-CENTER,1.
        else:
            a0=cell.physical_logit(CENTER,GAIN)
            fo,fe=slopes(cell)
            activation=lambda x:apply(x,H)
            low,h=H[0,0],H[0,1]*N
        u=np.column_stack((so*Q,se*Q))
        a,b=cast32(activation(a0+u)),cast32(activation(a0-u))
        d=Q.shape[1]
        linear=(a[:,:d]-b[:,:d])/(2*fo*so)
        squares=(a[:,d:]+b[:,d:])/(fe*se**2)
        reached=(squares.sum(1)[:,None]-2*linear@C.T+(C*C).sum(1)[None,:])/(2*bw)
        e=abs(reached-D).max(1)
        v=activation(np.log(TAU)-reached)-low
        half=activation(np.log(TAU/2)-reached)-low
        first,second=cast32(v),cast32(half)
        E=(4*second-first)/(TAU*h)
        quant=max(mx(first-v),mx(second-half))
        bound=np.expm1(e)+M3*TAU**2*np.exp(3*e)/(12*h)+5*DELTA/(TAU*h)
        assert np.all(abs(E-K)<=bound[:,None]+1e-12) and quant<DELTA
        proof=certify(ref,bound[:,None]*np.sum(abs(W),axis=0)[None,:])
        record('sigmoid' if logistic else 'hx',E,quantization=quant,
               max_distance=float(e.max()),budget_bound=float(bound.max()),budget_certificate=proof)
        if not logistic:
            record('single',first/(TAU*h))
            A=cell.b*np.exp(cell.cut)+cell.b*cell.den*low
            def physical(f):return (cast32(A+f*(cell.b*cell.den))-A)/(cell.b*cell.den)
            record('absolute32',(4*physical(half)-physical(v))/(TAU*h))
    return pred,metrics

def evaluate(path,folder):
    pin=here/'SOURCE_MANIFEST.json'
    cfg=json.loads(pin.read_bytes())
    for file,h in cfg['files'].items():assert digest(base/file)==h
    assert os.sched_getaffinity(0)=={0} and all(t['num_threads']==1 for t in threadpool_info())
    x,y,g=data(path,cfg)
    apply=library(folder)
    cell=Lean()
    H,V,_=approximate(cell)
    target=np.array([cell.physical_logit(expit(s),GAIN) for s in (-1.,1.)])
    result=dict(manifest=digest(pin),low=float(H[0,0]),tail_derivative=float(N*H[0,1]),
                M3=M3,tau=TAU,delta=DELTA,sets={})
    prior=json.loads((here.parent/'audio/RESULT.json').read_bytes())
    for rep,a in [('flat',x),('centered',x-x.mean(1,keepdims=True))]:
        Z=a.reshape(len(x),-1)
        winners={}
        records={}
        for fold in range(5):
            fit=(g<4)&(g!=fold-1)
            query=(g>=4) if fold==0 else g==fold-1
            standardized=(Z-Z[fit].mean(0))/Z[fit].std(0)
            T=make_targets(y[fit],target)
            for spec in SPECS:
                P,count=project(standardized[fit],y[fit],g[fit],fold,spec)
                X,Q=standardized[fit]@P,standardized[query]@P
                bw=float(np.median(pdist(X,'sqeuclidean')))
                assert bw>0
                for center in PROTOTYPES:
                    key=spec+'_'+center
                    C,W,info=solve(X,y[fit],g[fit],T,bw,center)
                    pred,metrics=infer(Q,X,C,W,bw,cell,apply,H,V)
                    if key not in winners:
                        winners[key]={m:np.full(len(x),-1,dtype=int) for m in pred}
                        records[key]=dict(dev_fit=dict(info,projection_count=count,width=int(P.shape[1]),
                                 squared_bandwidth=bw),dev={},cal_loso={})
                    phase='dev' if fold==0 else 'cal_loso'
                    for tag,v in pred.items():
                        winners[key][tag][query]=v
                        row=records[key][phase].setdefault(tag,{})
                        for m,u in metrics[tag].items():
                            if m.endswith('certificate') or m=='flips':row[m]=row.get(m,0)+u
                            else:row[m]=max(row.get(m,0.),u)
            print(rep,fold,flush=True)
        for phase,k in [('dev',1),('cal_loso',0)]:
            mask=g//4==k
            baseline=winners['identity_all']['exact']
            assert sha(baseline[mask].astype('u1').tobytes())==prior['sets'][rep][phase]['models']['rbf']['winner_hash']
            for key,models in winners.items():
                for name,p in models.items():
                    assert np.all(p>=0)
                    row=records[key][phase][name]
                    cm=np.bincount(10*y[mask]+p[mask],minlength=100).reshape(10,10)
                    row.update(correct=int(cm.trace()),macro_f1=float(np.mean(2*cm.diagonal()/(cm.sum(0)+cm.sum(1)))),
                        group_correct=[int(((p==y)&(g==j)).sum()) for j in range(k*4,k*4+4)],
                        winner_hash=sha(p[mask].astype('u1').tobytes()),
                        wins=int(((p==y)&(baseline!=y)&mask).sum()),losses=int(((p!=y)&(baseline==y)&mask).sum()))
        result['sets'][rep]=records
    return result
if __name__=='__main__':
    out=Path(sys.argv[2]) if len(sys.argv)>2 else here/'RESULT.json'
    with tempfile.TemporaryDirectory(dir=here) as tmp:result=evaluate(Path(sys.argv[1]),Path(tmp))
    with out.open('x') as f:json.dump(result,f,indent=2,allow_nan=False)

