"""Censor-aware first-occupied-bin forecast diagnostics on a frozen donor cohort."""
import argparse
import hashlib
import itertools
import json
from pathlib import Path
import time
import numpy as np
from scipy.optimize import minimize

ARMS=('american_put','no_put_force','tanh')
MODES=('alone','augment')
METHODS=tuple(a+'_'+m for m in MODES for a in ARMS)
U=np.arange(1,100)/100.
COHORT='f0996854d02b6f77aa8ec57a53e118bb6ea62bcd39494b6741f084f25532ed50'

def read(p):return json.loads(p.read_text())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def dump(p,x):p.write_text(json.dumps(x,indent=2,allow_nan=False)+'\n')

def layout(base,split):
    c=base/'ephys/data/cohort.json';assert sha(c)==COHORT
    meta=read(c);blocks=[];ys=[];groups=[];position=0
    for r in meta['selected']:
        if r['split']!=split:continue
        f=c.parent/f"{r['donor']}-{r['specimen']}.npz"
        assert sha(f)==r['compressed_sha256']
        with np.load(f) as arrays:
            for i,sweep in enumerate(r['sweeps']):
                y=arrays[f'counts{i}']>0
                assert len(y)==sweep['bins']
                blocks.append((r['donor'],sweep['sweep'],position,position+len(y),sweep['stimulus']))
                ys.append(y);groups.append(np.full(len(y),r['donor']));position+=len(y)
    return blocks,np.concatenate(ys),np.concatenate(groups)

def log_hazard(p):
    if not np.all(np.isfinite(p)) or not np.all((0<p)&(p<1)):raise ArithmeticError('invalid archived p')
    return np.log(-np.log1p(-p))

def calibrate(x,y,g):
    w=np.empty(len(y))
    donors=np.unique(g)
    for donor in donors:
        take=g==donor;w[take]=1/(len(donors)*take.sum())
    def objective(v):
        h=np.exp(v[0]+v[1]*x)
        p=-np.expm1(-h)
        value=np.where(y,-np.log(p),h)
        slope=w*np.where(y,-h*np.exp(-h)/p,h)
        return w@value,np.array([slope.sum(),slope@x])
    t=time.perf_counter()
    r=minimize(objective,[0.,1.],method='L-BFGS-B',jac=True,bounds=((-4,4),(.25,4)),
               options={'ftol':1e-14,'gtol':1e-10,'maxiter':180})
    if not r.success:raise ArithmeticError(r.message)
    return dict(alpha=float(r.x[0]),beta=float(r.x[1]),dev_bin_nll=float(r.fun),
                dev_raw_bin_nll=float(objective((0,1))[0]),fit_seconds=time.perf_counter()-t,
                iterations=int(r.nit),gradient_norm=float(np.linalg.norm(r.jac)))

def fit(a):
    blocks,y,g=layout(a.base,'dev')
    root=a.base/'ephys-followup/results'
    upstream=read(root/'native-fit.json')
    assert upstream['cohort_sha']==COHORT
    pred=root/'native-dev.npz';assert sha(pred)==upstream['dev_predictions']
    head=root/'native-heads.npz';assert sha(head)==upstream['heads']
    pin=read(root/'native-held.json')['predictions']
    out={}
    with np.load(pred) as z:
        for arm in METHODS:
            t=time.perf_counter();raw=z[arm];assert len(raw)==len(y)
            r=calibrate(log_hazard(raw),y,g);u=upstream['fits'][arm]
            r.update(upstream_readout_parameters=u['fitted_parameters'],original_two_ridge_fit_seconds=sum(v['s'] for v in u['fits']),
                     original_shared_train_dev_encoder_seconds=u['train_plus_dev_encoding_s'],
                     dev_read_setup_and_calibrate_seconds=time.perf_counter()-t)
            out[arm]=r
    assert len(np.unique(g))==4
    dump(a.out/'seal.json',dict(cohort_sha256=COHORT,dev_predictions_sha256=sha(pred),
        prior_held_predictions_sha256=pin,upstream_heads_sha256=sha(head),upstream_fit_sha256=sha(root/'native-fit.json'),
        analysis_program_sha256=sha(Path(__file__)),dev_bins=len(y),dev_sweeps=len(blocks),own_new_parameters_per_method=2,methods=out))

def windows(h,y,n):
    k=len(y)//n
    if k==0:return None
    hh=h[:n*k].reshape(k,n);yy=y[:n*k].reshape(k,n)
    hits=yy.any(1);where=yy.argmax(1)
    c=np.cumsum(hh,axis=1);hit_h=hh[np.arange(k),where]
    before=np.where(hits,c[np.arange(k),where]-hit_h,c[:,-1])
    probability=np.where(hits,-np.expm1(-hit_h),1.)
    low=-np.expm1(-before);width=np.exp(-before)*probability
    nll=before-np.log(probability)
    return low,width,nll,hits

def summarize(h,y,blocks,n):
    rows={}
    for d,_,start,end,stim in blocks:
        z=windows(h[start:end],y[start:end],n)
        if z is None:continue
        low,width,loss,hits=z
        # CDF of a uniform on the observed/censored interval, conditioning out its artificial jitter.
        f=np.clip((U[None,:]-low[:,None])/np.maximum(width[:,None],1e-300),0,1).sum(0)
        r=rows.setdefault(d,dict(n=0,hits=0,nll=0.,cdf=np.zeros(len(U)),discarded_bins=0))
        r['n']+=len(loss);r['hits']+=int(hits.sum());r['nll']+=float(loss.sum());r['cdf']+=f;r['discarded_bins']+=(end-start)%n
    for v in rows.values():
        v['nll']/=v['n'];v['censor_rate']=1-v['hits']/v['n'];v['cdf']=v['cdf']/v['n']
        residual=v['cdf']-U
        v['cdf_mse']=float(np.mean(residual**2));v['max_abs_cdf']=float(abs(residual).max())
        v['cdf_residual_at_10_50_90']=residual[[9,49,89]].tolist();v['cdf']=v['cdf'].tolist()
    return rows

def paired(left,right,metric):
    keys=sorted(left);dv=np.array([left[k][metric]-right[k][metric] for k in keys])
    signs=np.array(list(itertools.product((-1,1),repeat=len(keys))))
    flips=signs@dv/len(keys)
    return dict(donors=keys,difference=dv.tolist(),mean=float(dv.mean()),wins=int((dv<0).sum()),
                exact_two_sided_signflip=float(np.mean(abs(flips)>=abs(dv.mean())-1e-15)),
                delete_one_mean_range=[float(np.min((dv.sum()-dv)/(len(dv)-1))),float(np.max((dv.sum()-dv)/(len(dv)-1)))])

def evaluate(a):
    seal=read(a.out/'seal.json');assert seal['analysis_program_sha256']==sha(Path(__file__))
    root=a.base/'ephys-followup/results';pred=root/'native-held.npz'
    assert sha(pred)==seal['prior_held_predictions_sha256']
    blocks,y,g=layout(a.base,'held');assert len(np.unique(g))==8
    outcomes={};summary={};contrasts={};gates={}
    with np.load(pred) as z:
        for arm in METHODS:
            t=time.perf_counter();x=log_hazard(z[arm]);assert len(x)==len(y)
            w=seal['methods'][arm];outcomes[arm]={};summary[arm]={}
            for state,params in [('raw',(0.,1.)),('calibrated',(w['alpha'],w['beta']))]:
                h=np.exp(params[0]+params[1]*x);outcomes[arm][state]={};summary[arm][state]={}
                for n in (10,40,100):
                    ds=summarize(h,y,blocks,n);outcomes[arm][state][n]=ds
                    summary[arm][state][n]={k:float(np.mean([v[k] for v in ds.values()])) for k in ('nll','cdf_mse','max_abs_cdf','censor_rate')}
            summary[arm]['all_held_analysis_seconds']=time.perf_counter()-t
    for mode in MODES:
        for state in ('raw','calibrated'):
            good=True
            for ctrl in ('no_put_force','tanh'):
                aa=outcomes['american_put_'+mode][state][40];bb=outcomes[ctrl+'_'+mode][state][40]
                name=f'{mode}-{state}-minus-{ctrl}';contrasts[name]={k:paired(aa,bb,k) for k in ('nll','cdf_mse')}
                n=contrasts[name]['nll'];m=contrasts[name]['cdf_mse']
                good=good and n['mean']<0 and n['wins']>=6 and m['mean']<=0
            gates[mode+'-'+state]=bool(good)
    dump(a.out/'summary.json',dict(seal_sha256=sha(a.out/'seal.json'),held_bins=len(y),held_sweeps=len(blocks),
        held_donors=sorted(np.unique(g).astype(int).tolist()),methods=summary,primary_comparisons=contrasts,
        selective_price_feedback_gate=gates))
    dump(a.out/'donor-curves.json',outcomes)

def oracle(a):
    rng=np.random.default_rng(390298);n=32000;t=40
    hazards=np.zeros((n,t));yes=np.zeros((n,t),dtype=bool)
    history=rng.integers(0,3,n)
    for j in range(t):
        p=np.where(history>=2,.055+.028*np.sin(j/4),.006)
        hazards[:,j]=-np.log1p(-p);yes[:,j]=rng.random(n)<p
        history=np.where(yes[:,j],0,history+1)
    row=[(1,0,0,n*t,'synthetic')]
    u=hazards.reshape(-1);y=yes.reshape(-1)
    a0=summarize(u,y,row,t)[1];a1=summarize(2*u,y,row,t)[1]
    assert a0['max_abs_cdf']<.012 and a1['max_abs_cdf']>.15 and a0['nll']<a1['nll']
    # Finite categorical masses for a predeclared hazard vector sum to one, including no event.
    h=np.array([.1,.3,.002,1.]);p=-np.expm1(-h)
    masses=np.r_[np.exp(-np.r_[0.,np.cumsum(h)[:-1]])*p,np.exp(-h.sum())]
    assert abs(masses.sum()-1)<1e-15
    dump(a.out/'oracle.json',dict(fixed_windows=n,known_dynamic_hazard=a0,double_hazard=a1,finite_event_law_sum=float(masses.sum())))

def main():
    p=argparse.ArgumentParser();p.add_argument('mode',choices=('fit','held','oracle'));p.add_argument('--base',type=Path,required=True)
    p.add_argument('--out',type=Path,required=True);a=p.parse_args();a.out.mkdir(exist_ok=True,parents=True)
    {'fit':fit,'held':evaluate,'oracle':oracle}[a.mode](a)
if __name__=='__main__':main()
