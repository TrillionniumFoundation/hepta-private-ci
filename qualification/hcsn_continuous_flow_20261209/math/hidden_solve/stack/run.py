"""Preserve the full empirical basis. Add exactly three supervised quadratic stages."""
from pathlib import Path
import numpy as np
from scipy.special import expit,logit
import json,sys,tempfile
from ..run import digest,data,normal,make_targets,GAIN,CENTER,score
from ..deploy import Lean
from ..table import approximate,library
from ..deep.run import append,slopes,products,proj,compose,ODD,EVEN,RANK,mx,cast32
here=Path(__file__).resolve().parent
base=here.parent.parent
N=256

def train(f,Y):
    n=len(f)
    def regress(Z):
        x=append(Z)
        W,grad=normal(x,Y)
        residual=Y-x@W
        lam=np.linalg.eigvalsh(x.T@x/n)+.001
        loss=(residual*residual).sum()/n+.001*np.sum(W*W)
        out=dict(objective=float(loss),stationarity=grad,
                 condition=float(lam[-1]/lam[0]),effective_dim=float(np.sum(1-.001/lam)))
        return W,residual,out
    m=f.mean(0)
    sd=f.std(0)
    z=(f-m)/sd
    W,r,geom=regress(z)
    layers=[dict(W=W,mu=m,sd=sd)]
    geometry=[geom]
    for k in (1,2,3):
        pool=np.zeros((z.shape[1],z.shape[1]))
        rc=r-r.mean(0)
        for y in rc.T:
            M=z.T@(y[:,None]*z)/n
            M=(M+M.T)*.5
            pool+=M@M
        eig,Q=np.linalg.eigh(pool)
        P=Q[:,-RANK:][:,::-1].copy()
        u=z@P
        radii=np.array([max(1.,mx(z)),max(1.,mx(proj(u)))])
        q=products(u)
        mu=q.mean(0)
        scale=float(np.sqrt(np.mean((q-mu)**2)))
        assert scale>0
        h=(q-mu)/scale
        captured=float(np.sum((h.T@r/n)**2))
        minimum=captured/(.001+np.sum(h**2)/n)
        lower=float(eig[:-RANK].sum())
        projection_loss=float(np.trace(pool)-captured*scale**2)
        assert projection_loss<=2*lower+1e-8
        z=np.c_[z,h]
        W,r,geom=regress(z)
        prev=geometry[-1]['objective']
        assert prev-geom['objective']+1e-10>=minimum
        geom.update(minimum_gain=float(minimum),gain=prev-geom['objective'],total_moment=float(np.trace(pool)),
                    projected_moment=captured*scale**2,lower_projection_error=lower,projection_error=projection_loss,
                    gap=float(eig[-RANK]-eig[-RANK-1]),radii=radii.tolist())
        geometry.append(geom)
        layers.append(dict(W=W,P=P,mu=mu,sd=scale,radii=radii))
    return layers,geometry

def one(ap,H,V,cell,X,y,split,Y,P,style):
    fit=split==0
    if style=='hx':
        a0=cell.physical_logit(CENTER,GAIN)
        fo,fe=slopes(cell)
        def activation(u):return ap(a0+u,H)
    else:
        a0=logit(CENTER)
        fo=CENTER*(1-CENTER)
        fe=fo*(1-2*CENTER)
        def activation(u):return expit(a0+u)-CENTER
    def first(x):
        p=x@P
        return activation(np.c_[p,-p])
    width=2*P.shape[1]
    n=len(X)
    f=np.empty((fit.sum(),width))
    rows=np.flatnonzero(fit)
    for j in range(0,len(rows),N):
        f[j:j+N]=first(X[rows[j:j+N]])
    layers,geometry=train(f,Y)
    del f
    results={}
    def fill(k,mode,b,z,w):
        key=str(k)+'_'+mode
        if key not in results:results[key]=np.empty((n,10))
        results[key][b]=append(z)@w
    err=np.zeros(4)
    quant=np.zeros(4)
    for j in range(0,n,N):
        b=slice(j,j+N)
        first_f=first(X[b])
        h,z=None,None
        for k,L in enumerate(layers):
            w,mu,sd=L['W'],L['mu'],L['sd']
            if k==0:
                z=(first_f-mu)/sd
                h=(cast32(first_f)-mu)/sd
                quant[k]=max(quant[k],mx(cast32(first_f)-first_f))
            else:
                z=np.c_[z,(products(z@L['P'])-mu)/sd]
                so,se=np.array([ODD,EVEN])/L['radii']
                u=np.c_[so*h,se*proj(h@L['P'])]
                plus=activation(u)
                minus=activation(-u)
                a,bm=cast32(plus),cast32(minus)
                quant[k]=max(quant[k],mx(a-plus),mx(bm-minus))
                d=h.shape[1]
                carry=(a[:,:d]-bm[:,:d])/(2*so*fo)
                squares=(a[:,d:]+bm[:,d:])/(se**2*fe)
                h=np.c_[carry,(compose(squares)-mu)/sd]
            err[k]=max(err[k],mx(h-z))
            fill(k,'teacher',b,z,w)
            fill(k,'compiled',b,h,w)
            fill(k,'carry',b,h[:,:width],layers[0]['W'])
    baseline=results['0_teacher']
    pred0=baseline.argmax(1)
    records={}
    export={}
    for k,L in enumerate(layers):
        geo=geometry[k]
        geo.update(peak_hidden_diff=float(err[k]),peak_message_quantization=float(quant[k]),
                   coefficients=int(P.size+sum(t['P'].size for t in layers[1:k+1])+L['W'].size))
        for item,t in L.items():export[str(k)+'_'+item]=t
    for key,A in results.items():
        target=results[key[0]+'_teacher']
        v=ap(A,V)
        pred=v.argmax(1)
        export[key+'_pred']=pred.astype('u1')
        row=dict(peak_teacher_score_diff=mx(A-target),peak_base_score_diff=mx(A-baseline),
                 mean_teacher_score_diff=float(abs(A-target).mean()),
                 head_tie_flip=int((A.argmax(1)!=pred).sum()))
        for i,name in enumerate(('fit','validation','public')):
            ix=split==i
            improved=(pred==y)&(pred0!=y)
            worsened=(pred!=y)&(pred0==y)
            sorted_a=np.partition(A[ix],-2,axis=1)
            gap=sorted_a[:,-1]-sorted_a[:,-2]
            s=score(y[ix],v[ix])
            s.update(disagrees_teacher=int((pred[ix]!=target[ix].argmax(1)).sum()),
                     disagrees_base=int((pred[ix]!=pred0[ix]).sum()),gains=int(improved[ix].sum()),
                     losses=int(worsened[ix].sum()),margin_min=float(gap.min()),margin_median=float(np.median(gap)))
            row[name]=s
        records[key]=row
    return dict(geometry=geometry,models=records),export

def evaluate(folder,work,out):
    pin=here/'SOURCE_MANIFEST.json'
    for path,expected in json.loads(pin.read_bytes())['files'].items():
        assert digest(base/path)==expected,path
    x,y,split=data(folder)
    arr=np.load(here.parent/'WEIGHTS.npz',allow_pickle=False)
    X=append((x/100.-arr['mean'])/arr['sd'])
    ap=library(work)
    cell=Lean()
    H,V,_=approximate(cell)
    tgt=np.array([cell.physical_logit(expit(t),GAIN) for t in (-1.,1.)])
    Y=make_targets(y[split==0],tgt)
    summary=dict(source=digest(pin),arms={})
    arrays={}
    for rank,style,upstream in [(9,'hx','direct'),(9,'sigmoid','sigmoid'),(17,'hx','full'),(17,'sigmoid',None)]:
        P=arr['P_direct' if rank==9 else 'P_full']
        key=style+'_'+str(rank)
        r,params=one(ap,H,V,cell,X,y,split,Y,P,style)
        for name,s in params.items():arrays[key+'_'+name]=s
        if upstream:
            diff=int((params['0_teacher_pred']!=arr['pred_'+upstream]).sum())
            r['original_pred_disagrees']=diff
            assert diff==0
        summary['arms'][key]=r
        print(key,[(m,q['validation']['correct'],q['public']['correct']) for m,q in r['models'].items()],flush=True)
    assert not (out/'STACK.npz').exists()
    np.savez_compressed(out/'STACK.npz',**arrays)
    summary['archive']=digest(out/'STACK.npz')
    with (out/'RESULT.json').open('x') as f:json.dump(summary,f,indent=2,allow_nan=False)

if __name__=='__main__':
    target=Path(sys.argv[2]) if len(sys.argv)>2 else here
    target.mkdir(exist_ok=True,parents=True)
    with tempfile.TemporaryDirectory(dir=here) as tmp:evaluate(Path(sys.argv[1]),Path(tmp),target)

