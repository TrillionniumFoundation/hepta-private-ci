"""Read the frozen two watch-axis pairs and test randomized observation on the genuine clock."""
import hashlib
import json
from pathlib import Path
import sys
import numpy as np
from scipy.interpolate import PchipInterpolator
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from random_wall import probability

L=1.5
def load(path):
    lines=path.read_text().splitlines()
    rows=lines[lines.index('@data')+1:]
    fields=[s.split(':') for s in rows if s.strip()]
    X=np.stack([np.array([[float(z) for z in col.split(',')] for col in row[:6]]) for row in fields])
    labels=np.array([row[6] for row in fields])
    assert X.shape==(40,6,100) and len(np.unique(labels))==4
    return X,labels

def observed(rows,scale):
    windows=rows.reshape(len(rows),2,10,10)
    displacement=windows[:,:,:,0,None]-windows
    maxima=np.max(displacement,axis=-1)/(scale[None,:,None]*3)
    return maxima,np.maximum(0.,1-maxima/L)

def permuted(g,labels):
    rng=np.random.default_rng(1294302)
    lhs,rhs=g[:,0],g[:,1]
    idxs=[np.where(labels==k)[0] for k in sorted(set(labels))]
    real=np.mean(lhs*rhs)
    values=[]
    for _ in range(10000):
        order=np.arange(len(g))
        for ix in idxs:order[ix]=rng.permutation(ix)
        values.append(np.mean(lhs*rhs[order]))
    values=np.array(values)
    center=np.mean([np.mean(lhs[ix],axis=0)@np.mean(rhs[ix],axis=0)/10 for ix in idxs])
    assert abs(center-values.mean())<.001
    return dict(measured=real,independent_within_activity_and_window_position=center,difference=real-center,
        two_sided_permutation_p=(1+np.sum(abs(values-center)>=abs(real-center)))/(1+len(values)),
        permutation_quantiles=np.quantile(values,[.025,.975]).tolist())

def discrete_table():
    rng=np.random.default_rng(1294301)
    # Common random numbers across rho; both grid-monotonicity and sampling error are checked.
    z=rng.standard_normal((120000,9))
    x=z.cumsum(1)/3
    y0=rng.standard_normal(z.shape).cumsum(1)/3
    g1=np.maximum(0,1-np.maximum(0,x.max(1))/L)
    rr=np.linspace(-1,1,41);pp=[];se=[]
    for rho in rr:
        y=rho*x+np.sqrt(max(0,1-rho**2))*y0
        g=g1*np.maximum(0,1-np.maximum(0,y.max(1))/L)
        pp.append(g.mean());se.append(g.std(ddof=1)/np.sqrt(len(g)))
    assert min(np.diff(pp))>0
    return rr,np.array(pp),se

def analysis(train_path,test_path):
    X,train_labels=load(train_path);Y,test_labels=load(test_path)
    del train_labels
    rr,pdis,se=discrete_table()
    src=json.loads((Path(__file__).resolve().parents[1]/'results.json').read_bytes())
    rc=np.array(src['calibration']['rho']);pc=np.array(src['calibration']['probabilities'])
    fit={}
    for k,(a,b) in enumerate([(0,1),(3,4)]):
        tr=X[:,[a,b]];te=Y[:,[a,b]]
        ix=lambda v:np.diff(v.reshape(40,2,10,10),axis=-1).transpose(1,0,2,3).reshape(2,-1)
        delta=ix(tr);scale=delta.std(axis=1,ddof=1)
        corr=float(np.corrcoef(delta)[0,1])
        ma0,g0=observed(tr,scale);ma,g=observed(te,scale)
        joint=(g[:,0]*g[:,1]).mean()
        train_joint=(g0[:,0]*g0[:,1]).mean()
        rng=np.random.default_rng(1294303+k)
        survived=np.all(ma<rng.uniform(0,L,size=ma.shape),axis=1)
        forecasts={'training_empirical':float(train_joint),'continuous_at_training_corr':float(PchipInterpolator(rc,pc)(corr)),
            'nine_step_at_training_corr':float(np.interp(corr,rr,pdis))}
        forecasts={a:dict(mean=p,held_bit_brier=np.mean((survived-p)**2)) for a,p in forecasts.items()}
        invs={}
        for name,rx,pp in [('continuous',rc,pc),('nine_step',rr,pdis)]:
            invs[name]=dict(range=[min(pp),max(pp)],rho_from_measured_survival=float(np.interp(joint,pp,rx)) if min(pp)<=joint<=max(pp) else None,
                outside_model_by=max(min(pp)-joint,joint-max(pp),0.))
        fit[str((a,b))]=dict(training_scale=scale.tolist(),training_increment_correlation=corr,
            eval_increment_correlation=float(np.corrcoef(ix(te))[0,1]),train_integrated_bit=train_joint,
            held_integrated_bit=joint,held_single_randomized_bit=int(survived.sum()),held_windows=survived.size,
            forecasts=forecasts,calibration=invs,held_conditional_permutation=permuted(g,test_labels))
    return dict(source_sha256=[hashlib.sha256(p.read_bytes()).hexdigest() for p in [train_path,test_path]],
        source_ref='0a7b3ec1f34aac64bf66ed4f7608f2151242b4b0',protocol_sha256=hashlib.sha256(Path(__file__).with_name('PROTOCOL.md').read_bytes()).hexdigest(),
        discrete_probability_mc_standard_error_max=max(se),results=fit)

if __name__=='__main__':
    folder=Path(sys.argv[1])
    print(json.dumps(analysis(folder/'BasicMotions_TRAIN.ts',folder/'BasicMotions_TEST.ts'),indent=2,allow_nan=False))
