"""Blockwise audit using the independent CostOracle/bisection reference."""
from pathlib import Path
import json,sys,numpy as np
from ..audit import sha,setup,raw_data,read,peak
here=Path(__file__).resolve().parent

def audit(root):
    src=read(here/'RESULT.json')
    for p,h in read(here/'SOURCE_MANIFEST.json')['files'].items():assert sha(here.parent.parent/p)==h
    w=np.load(here/'DEEP.npz',allow_pickle=False)
    assert sha(here/'DEEP.npz')==src['archive_sha256']
    x,y,split=raw_data(root)
    bisect,phys=setup()
    gain=(.25,.25)
    cal=src['calibration']
    assert abs(cal['second']-phys['curvature'])<1e-10
    sample=bisect(np.array([[phys['center_a']-1.e-4,phys['center_a']+1.e-4]]),gain)[0]
    assert abs((sample[0,1]-sample[0,0])/2e-4-cal['first'])<1e-8
    fit=split==0
    z=(x/100.-w['mean'])/w['std']
    Y=np.where(y[:,None]==np.arange(10),*phys['targets'][::-1])
    add=lambda a: np.column_stack((a,np.ones(len(a))))
    gram=add(z[fit])
    n=len(gram)
    W=np.linalg.solve(gram.T@gram+n*.001*np.eye(17),gram.T@Y[fit])
    names=('P','mu','sd','radii','W')
    layers=[{p:w[p+'_'+str(i)] for p in names} for i in range(1,5)]
    checks=[]
    records={}
    for i,layer in enumerate(layers,1):
        d=layer['P'].shape[0]
        M=d+29
        checks.append(dict(moment=np.zeros((10,d,d)),target=np.zeros((10,)),
             second=np.zeros((d,d)),prev_W=W,grad=np.zeros((M,10)),err=0.,sumx=np.zeros(28),sumx2=0.))
        W=layer['W']
        records[str(i)]=dict(physical_roots=0,max_residual=0.,teacher_diff=0,compiled_diff=0,score_max=0.)
    for j in range(0,len(x),512):
        b=slice(j,j+512)
        a=z[b]
        h=a.copy()
        mask=fit[b]
        T=Y[b][mask]
        for i,(layer,c) in enumerate(zip(layers,checks),1):
            P=layer['P']
            rec=records[str(i)]
            metric=src['candidates']['teacher_'+str(i)]['geometry']
            af=a[mask]
            residual=T-add(af)@c['prev_W']
            c['target']+=residual.sum(0)
            c['second']+=af.T@af
            c['moment']+=np.array([af.T@(r[:,None]*af) for r in residual.T])
            p=a@P
            prod=np.column_stack([p[:,r]*p[:,l]*(1. if l==r else np.sqrt(2.)) for r in range(7) for l in range(r,7)])
            c['sumx']+=prod[mask].sum(0)
            c['sumx2']+=float((prod[mask]**2).sum())
            a=np.c_[a,(prod-layer['mu'])/layer['sd']]
            score=add(a)@layer['W']
            err=score[mask]-T
            c['grad']+=add(a[mask]).T@err
            c['err']+=float((err**2).sum())
            rec['teacher_diff']+=int((score.argmax(1)!=w['pred_teacher_'+str(i)][b]).sum())
            p=h@P
            mixed=np.column_stack([p[:,r] if l==r else (p[:,r]+p[:,l])/np.sqrt(2.)
                                   for r in range(7) for l in range(r,7)])
            so,se=metric['scales']
            drive=np.c_[so*h,se*mixed]
            f,_,res=bisect(np.c_[drive,-drive]+cal['a0'],gain)
            plus,minus=np.hsplit(f.astype('f4').astype(float),2)
            d=h.shape[1]
            old=(plus[:,:d]-minus[:,:d])/(2*so*cal['first'])
            sq=(plus[:,d:]+minus[:,d:])/(se**2*cal['second'])
            raw=sq[:,[0,7,13,18,22,25,27]]
            k=0
            for r in range(7):
                for l in range(r,7):
                    if r!=l:sq[:,k]=(2*sq[:,k]-raw[:,r]-raw[:,l])/np.sqrt(2.)
                    k+=1
            h=np.c_[old,(sq-layer['mu'])/layer['sd']]
            a0=add(h)@layer['W']
            _,v,vr=bisect(a0,gain)
            rec['physical_roots']+=int(v.size+f.size)
            rec['max_residual']=max(rec['max_residual'],res,vr)
            rec['compiled_diff']+=int((v.argmax(1)!=w['pred_centered32_'+str(i)][b]).sum())
            rec['score_max']=max(rec['score_max'],peak(a0-score))
        if j%2048==0:print('streamed',min(j+512,len(x)),flush=True)
    for i,(c,layer) in enumerate(zip(checks,layers),1):
        g=src['candidates']['teacher_'+str(i)]['geometry']
        W=layer['W'];P=layer['P']
        C=(c['moment']-c['target'][:,None,None]*c['second']/n)/n
        l,Q=np.linalg.eigh(np.einsum('cik,cjk->ij',C,C))
        projector=peak(P@P.T-Q[:,-7:]@Q[:,-7:].T)
        difference=float(np.sum((C-P@(P.T@C@P)@P.T)**2))
        lower=float(l[:-7].sum())
        err=float(c['err']/n+.001*(W**2).sum())
        grad=peak(c['grad']/n+.001*W)
        assert abs(err-g['objective'])<1e-9 and grad<1e-8
        assert abs(difference-g['projection_residual'])<1e-8 and difference<=2*lower+1e-8
        assert projector<1e-8
        assert peak(c['sumx']/n-layer['mu'])<1e-9
        assert abs(((c['sumx2']/n-(layer['mu']**2).sum())/28)**.5-layer['sd'])<1e-9
        rec=records[str(i)]
        rec.update(projector_difference=projector,stationarity=grad,objective=err,
                   projection_residual=difference,opt_lower=lower)
        assert rec['teacher_diff']==0 and rec['max_residual']<1e-9
    return dict(models=records,roots=sum(q['physical_roots'] for q in records.values()),
                all_winners_match=all(q['compiled_diff']==0 for q in records.values()),
                archive_sha256=sha(here/'DEEP.npz'),script=sha(Path(__file__)))

if __name__=='__main__':
    r=audit(Path(sys.argv[1]))
    print(r)
    if len(sys.argv)>2:
        with Path(sys.argv[2]).open('x') as f:json.dump(r,f,indent=2)

