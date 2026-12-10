"""Four stages of task-dependent spectral transfer. No gradient updates."""
from pathlib import Path
import numpy as np
from scipy.special import expit,logit
import sys,json,time,tempfile
from ..run import digest,data,normal,make_targets,GAIN,CENTER
from ..deploy import Lean
from ..table import approximate,library
here=Path(__file__).resolve().parent
base=here.parent.parent
RANK=7
D=1.e-7
ODD=(3*D/12)**(1/3)
EVEN=(24*D/110)**.25
idx_i,idx_j=np.triu_indices(RANK)
diag=np.flatnonzero(idx_i==idx_j)
off=np.flatnonzero(idx_i!=idx_j)
sqrt2=np.sqrt(2.)

def read(p):return json.loads(p.read_bytes())
def mx(x):return float(abs(x).max())
def append(Z):return np.c_[Z,np.ones(len(Z))]
def solve(Z,fit,Y):
    A=append(Z[fit])
    W,s=normal(A,Y)
    residual=Y-A@W
    loss=(residual*residual).sum()/len(Y)+.001*np.sum(W*W)
    return W,residual,float(loss),s

def products(p):
    return p[:,idx_i]*p[:,idx_j]*np.where(idx_i==idx_j,1.,sqrt2)

def proj(p):
    v=(p[:,idx_i]+p[:,idx_j])/sqrt2
    v[:,diag]=p
    return v

def compose(squared):
    q=squared[:,diag]
    squared[:,off]=sqrt2*(squared[:,off]-.5*(q[:,idx_i[off]]+q[:,idx_j[off]]))
    return squared

def teacher(z,fit,Y,mode):
    rot=np.eye(10)
    if mode=='label_rotated':rot=np.linalg.qr(np.random.default_rng(20261210).normal(size=(10,10)))[0]
    Y=Y@rot
    rng=np.random.default_rng(20261212 if mode=='random' else 20261211)
    W,R,prev,kkt=solve(z,fit,Y)
    for k in range(1,5):
        f=z[fit]
        rc=R-R.mean(0)
        matrices=np.array([f.T@(r[:,None]*f)/len(f) for r in rc.T])
        matrices=(matrices+matrices.transpose(0,2,1))*.5
        pool=(matrices@matrices).sum(0)
        eig,vec=np.linalg.eigh(pool)
        P=vec[:,-RANK:][:,::-1]
        if mode=='random':P=np.linalg.qr(rng.normal(size=(P.shape[0],RANK)))[0]
        if mode=='basis_rotated':P=P@np.linalg.qr(rng.normal(size=(RANK,RANK)))[0]
        cut=P.T@matrices@P
        cover=float(np.sum(cut*cut))
        total=float(np.sum(matrices*matrices))
        captured=float(np.trace(P.T@pool@P))
        upper=float(np.sum(eig[-RANK:]))
        u=z@P
        q=products(u)
        mu=q[fit].mean(0)
        sd=float(np.sqrt(np.mean((q[fit]-mu)**2)))
        assert sd>0
        extra=(q-mu)/sd
        cross=extra[fit].T@R/len(R)
        gain_lower=np.sum(cross*cross)/(.001+np.sum(extra[fit]**2)/len(R))
        capture_check=abs(float(np.sum(cross*cross))-cover/sd**2)
        assert capture_check<1e-8
        radii=np.array([max(1.,mx(z[fit])),max(1.,mx(proj(u[fit])))])
        scale=np.array([ODD,EVEN])/radii
        old=z
        z=np.c_[z,extra]
        W,R,loss,kkt=solve(z,fit,Y)
        diag_info=dict(previous_objective=prev,objective=loss,guaranteed_min_decrease=float(gain_lower),
            observed_decrease=prev-loss,stationarity=kkt,rank_gap=float(eig[-RANK]-eig[-RANK-1]),
            moment_energy=total,one_sided_optimum=upper,one_sided_capture=captured,
            captured_energy=cover,projection_residual=total-cover,
            optimum_residual_lower_bound=total-upper,cross_check=capture_check,
            radii=radii.tolist(),scales=scale.tolist(),
            out_of_radius_linear_rows=int((abs(old[~fit]).max(1)>radii[0]).sum()),
            out_of_radius_square_rows=int((abs(proj(u[~fit])).max(1)>radii[1]).sum()))
        diag_info['theory_check']=bool(prev-loss+1e-10>=gain_lower and (mode=='random' or total-cover<=2*(total-upper)+1e-10))
        prev=loss
        yield k,z,P,mu,sd,radii,W@rot.T,diag_info

def slopes(cell):
    c=cell.cut
    k,e,n,r=cell.values(c,slice(None))
    kc=-r*(2.5*cell.b*np.exp(c)+7*cell.D*np.exp(2*c))/1.5
    dB=.25*(cell.s/cell.t*n.item()*kc+n.item()*1.5/r)
    A=kc/(cell.d*CENTER*(1-CENTER))-dB
    return float(cell.mid/A),float(cell.curvature(GAIN))

def cast32(x):return x.astype('f4').astype(float)
def deploy_layer(cell,ap,H,z,P,mu,sd,radii,kind,cal):
    scales=(np.ones(2) if kind=='large' else np.array([ODD,EVEN]))/radii
    so,se=scales
    a0=cal['a0']
    fo,fe=cal['first'],cal['second']
    u=z@P
    v=np.c_[so*z,se*proj(u)]
    if kind=='logistic':
        a0=logit(CENTER);fo=CENTER*(1-CENTER);fe=fo*(1-2*CENTER)
        a=expit(a0+v)-CENTER
        b=expit(a0-v)-CENTER
    else:
        a=ap(a0+v,H);b=ap(a0-v,H)
    quant=0.
    if kind in ('centered32','physical32'):
        if kind=='physical32':
            reference=cell.b*np.exp(cell.cut)
            def rounded(x):return (cast32(cell.b*cell.den*x+reference)-reference)/(cell.b*cell.den)
        else:rounded=cast32
        xx,yy=rounded(a),rounded(b)
        quant=max(mx(xx-a),mx(yy-b))
        a,b=xx,yy
    j=z.shape[1]
    linear=(a[:,:j]-b[:,:j])/(2*so*fo)
    square=(a[:,j:]+b[:,j:])/(se**2*fe)
    extra=(compose(square)-mu)/sd
    return np.c_[linear,extra],dict(quantization=quant,peak_preactivation_shift=mx(v))

def evaluate(data_dir,tmp,out):
    pin=here/'SOURCE_MANIFEST.json'
    for p,h in read(pin)['files'].items():assert digest(base/p)==h,p
    x,y,split=data(data_dir)
    fit=split==0
    mean=(x[fit]/100.).mean(0)
    std=(x[fit]/100.).std(0)
    initial=(x/100.-mean)/std
    cell=Lean()
    ap=library(tmp)
    H,V,_=approximate(cell)
    slope,curv=slopes(cell)
    cal=dict(first=slope,second=curv,a0=cell.physical_logit(CENTER,GAIN))
    tgt=np.array([cell.physical_logit(expit(s),GAIN) for s in (-1.,1.)])
    Y=make_targets(y[fit],tgt)
    result=dict(calibration=cal,pins=digest(pin),candidates={},input_sha256=read(base/'label_boundary/SOURCE_MANIFEST.json')['files']['label_boundary/PROTOCOL.md'])
    arrays=dict(mean=mean,std=std)
    reference={}
    def record(name,a,k,**extra):
        assert np.isfinite(a).all()
        v=ap(a,V)
        p=v.argmax(1)
        if name=='teacher':
            reference[k]=a.copy()
        primary=reference[k]
        r=dict(peak_score_error=mx(a-primary),score_mae=float(abs(a-primary).mean()),
               output_table_vs_prelogit=int((p!=a.argmax(1)).sum()),**extra)
        for j,s in enumerate(('fit','validation','public')):
            mask=split==j
            truth=y[mask]
            pp=p[mask]
            winner=primary[mask].argmax(1)
            cm=np.bincount(truth.astype(int)*10+pp,minlength=100).reshape(10,10)
            r[s]=dict(correct=int((pp==truth).sum()),disagrees=int((winner!=pp).sum()),
                macro_f1=float(np.mean(2*cm.diagonal()/(cm.sum(0)+cm.sum(1)))))
        if name in ('teacher','centered32','centered32_refit'):
            arrays['pred_'+name+'_'+str(k)]=p.astype('u1')
        result['candidates'][name+'_'+str(k)]=r
        print(name,k,*(r[s]['correct'] for s in ('fit','validation','public')),r['peak_score_error'],flush=True)
    kinds=['centered32','physical32','double','logistic','large']
    states={kind:initial for kind in kinds}
    for mode in ('teacher','label_rotated','basis_rotated','random'):
        for k,target,P,mu,sd,radii,W,metrics in teacher(initial,fit,Y,mode):
            record(mode,append(target)@W,k,geometry=metrics)
            if mode!='teacher':continue
            for key,item in dict(P=P,mu=mu,sd=sd,radii=radii,W=W).items():
                arrays[f'{key}_{k}']=item
            for kind in kinds:
                states[kind],info=deploy_layer(cell,ap,H,states[kind],P,mu,sd,radii,kind,cal)
                z=states[kind]
                record(kind,append(z)@W,k,peak_hidden_error=mx(z-target),**info)
                if kind in ('centered32','large'):
                    U,_,loss,kkt=solve(z,fit,Y)
                    arrays[kind+'_refit_'+str(k)]=U
                    record(kind+'_refit',append(z)@U,k,objective=loss,stationarity=kkt)
    assert not (out/'DEEP.npz').exists()
    np.savez_compressed(out/'DEEP.npz',**arrays)
    result['archive_sha256']=digest(out/'DEEP.npz')
    with (out/'RESULT.json').open('x') as f:json.dump(result,f,indent=2,allow_nan=False)
if __name__=='__main__':
    target=Path(sys.argv[2]) if len(sys.argv)>2 else here
    target.mkdir(exist_ok=True,parents=True)
    with tempfile.TemporaryDirectory(dir=here) as f:evaluate(Path(sys.argv[1]),Path(f),target)

