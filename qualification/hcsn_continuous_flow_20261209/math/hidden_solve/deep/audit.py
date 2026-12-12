"""Independent checks of progress, retained projections and actual uncompressed HX roots."""
from pathlib import Path
import json,sys,numpy as np
from ..audit import sha,setup,raw_data,read,peak
from scipy.special import expit
here=Path(__file__).resolve().parent

def replay(root):
    out=read(here/'RESULT.json')
    assert sha(here/'SOURCE_MANIFEST.json')==out['pins']
    for p,h in read(here/'SOURCE_MANIFEST.json')['files'].items():assert sha(here.parent.parent/p)==h
    assert sha(here/'DEEP.npz')==out['archive_sha256']
    w=np.load(here/'DEEP.npz',allow_pickle=False)
    x,y,split=raw_data(root);fit=split==0
    Z=(x/100.-w['mean'])/w['std']
    Y=np.where(y[fit,None]==np.arange(10),*read(here.parent/'RESULT.json')['targets'][::-1])
    bisection,phys=setup()
    cal=out['calibration']
    assert peak(np.array(phys['targets'])-read(here.parent/'RESULT.json')['targets'])<1e-10
    assert abs(cal['second']-phys['curvature'])<1e-10
    gain=(.25,.25)
    sample=bisection(np.array([[phys['center_a']-1e-4,phys['center_a']+1e-4]]),gain)[0]
    slope=sample[0,1]-sample[0,0]
    assert abs(slope/2e-4-cal['first'])<1e-8
    hidden=Z.copy()
    summary={}
    one=np.ones((len(x),1))
    def augment(z):return np.hstack((z,one))
    x0=augment(Z)[fit]
    W=np.linalg.lstsq(np.vstack((x0,np.sqrt(.001*fit.sum())*np.eye(x0.shape[1]))),
        np.vstack((Y,np.zeros((x0.shape[1],10)))),rcond=None)[0]
    for stage in range(1,5):
        st=str(stage)
        teacher=out['candidates']['teacher_'+st]['geometry']
        data={p:w[p+'_'+st] for p in ('P','mu','sd','radii','W')}
        P=data['P']
        X=augment(Z)[fit]
        R=Y-X@W
        centered=R-R.mean(0)
        C=np.einsum('ni,nc,nj->cij',Z[fit],centered,Z[fit],optimize=True)/fit.sum()
        pool=np.einsum('cik,cjk->ij',C,C)
        val,vec=np.linalg.eigh(pool)
        projection_diff=peak(P@P.T-vec[:,-7:]@vec[:,-7:].T)
        assert projection_diff<1e-8
        AA=P.T@C@P
        loss=float(((C-P@AA@P.T)**2).sum())
        floor=float(val[:-7].sum())
        assert loss<2*floor+1e-9 and abs(loss-teacher['projection_residual'])<1e-8
        z=Z@P
        original=np.column_stack([z[:,i]*z[:,j]*(1 if i==j else np.sqrt(2.)) for i in range(7) for j in range(i,7)])
        assert peak(original[fit].mean(0)-data['mu'])<1e-10
        assert abs(np.sqrt(((original[fit]-data['mu'])**2).mean())-data['sd'])<1e-10
        E=(original-data['mu'])/data['sd']
        Z=np.c_[Z,E]
        W=data['W']
        T=augment(Z)
        residual=T[fit]@W-Y
        kkt=peak(T[fit].T@residual/fit.sum()+.001*W)
        obj=float((residual**2).sum()/fit.sum()+.001*(W*W).sum())
        assert kkt<1e-9 and abs(obj-teacher['objective'])<1e-9
        assert teacher['previous_objective']-obj>=teacher['guaranteed_min_decrease']-1e-10
        assert np.array_equal((T@W).argmax(1),w['pred_teacher_'+st])
        # No fitted production table or root iterates are reused in this forward path.
        pr=hidden@P
        combined=np.column_stack([pr[:,i] if i==j else (pr[:,i]+pr[:,j])/np.sqrt(2.)
                                  for i in range(7) for j in range(i,7)])
        so,se=teacher['scales']
        drive=np.c_[so*hidden,se*combined]
        ff=np.empty((len(drive),drive.shape[1]*2))
        res=0.
        for k in range(0,len(drive),256):
            r=drive[k:k+256]
            f,_,err=bisection(np.c_[r,-r]+cal['a0'],gain)
            ff[k:k+256]=f.astype('f4')
            res=max(res,err)
        plus,minus=np.hsplit(ff,2)
        l=hidden.shape[1]
        old=(plus[:,:l]-minus[:,:l])/(2*so*cal['first'])
        square=(plus[:,l:]+minus[:,l:])/(se*se*cal['second'])
        D=np.array([square[:,j] for j in np.cumsum([0,7,6,5,4,3,2])]).T
        off=0
        for i in range(7):
            for j in range(i,7):
                if i!=j:square[:,off]=(2*square[:,off]-D[:,i]-D[:,j])/np.sqrt(2.)
                off+=1
        hidden=np.c_[old,(square-data['mu'])/data['sd']]
        a=augment(hidden)@W
        _,v,output_res=bisection(a,gain)
        p=v.argmax(1)
        n=int((p!=w['pred_centered32_'+st]).sum())
        summary[st]=dict(physical_roots=int(ff.size+v.size),max_residual=max(res,output_res),
            projector_diff=projection_diff,projection_residual=loss,opt_lower=floor,head_gradient=kkt,
            score_error_vs_teacher=peak(a-T@W),disagrees_with_stored=n,
            public_correct=int((p[split==2]==y[split==2]).sum()))
        print(st,summary[st],flush=True)
        del ff,plus,minus,old,drive,D,X,T,pr,square,E,combined,original,r,f
    return dict(models=summary,all_winners_match=all(m['disagrees_with_stored']==0 for m in summary.values()),
           digest=sha(Path(__file__)),archive_sha256=sha(here/'DEEP.npz'))
if __name__=='__main__':
    r=replay(Path(sys.argv[1]))
    if len(sys.argv)>2:
        with Path(sys.argv[2]).open('x') as f:json.dump(r,f,indent=2)

