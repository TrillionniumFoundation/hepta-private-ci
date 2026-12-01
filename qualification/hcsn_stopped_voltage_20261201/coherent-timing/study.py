"""Fit the initial latent count using causal timing scores and global scalar bounds."""
from pathlib import Path
import gzip,hashlib,heapq,json,sys,time
import numpy as np
from scipy.optimize import minimize_scalar
HERE=Path(__file__).resolve().parent;ROOT=HERE.parent
sys.path.insert(0,str(ROOT/'coherent-path'))
from model import raw,sources,filtered,save,sha
from stopped_voltage import read

def fit(J,T,w):
    ids,ix,counts=np.unique(w.donor,return_inverse=True,return_counts=True)
    weights=1/(len(ids)*counts[ix]);H=np.zeros_like(J);H[:,:,1:]=np.cumsum(J,axis=2)[:,:,:-1]
    live=w.t[:,None]>np.arange(0,20,5.)
    # At pi=0 recover actual conditional time NLL under A.
    # r0 = log(L_B(history)/L_A(history)), r1 adds only the current time observation.
    r0=(H[1]-H[0])[live];r1=r0+(T[1]-T[0])[live];t0=T[0][live];t1=T[1][live]
    wg=np.broadcast_to(weights[:,None],live.shape)[live]
    def terms(pi):
        if pi<=0:return -wg*t0
        if pi>=1:return -wg*t1
        lo=np.log1p(-pi);hi=np.log(pi)
        return wg*(-t0-np.logaddexp(lo,hi+r1)+np.logaddexp(lo,hi+r0))
    v0,v1=terms(0.),terms(1.)
    loose=minimize_scalar(lambda p:terms(p).sum(),bounds=(0.,1.),method='bounded',options=dict(xatol=1e-12))
    incumbent,pbest=min((float(v0.sum()),0.),(float(v1.sum()),1.),(float(loose.fun),float(loose.x)))
    # Each current predictive density for fixed observations equals a positive
    # linear-fractional function. Its min and max lie at the interval endpoints.
    # Hence summing lower bounds for each negative log probability is valid even
    # with arbitrary nonmonotonicity of the aggregate objective.
    queue=[];idx=0
    def push(lo,hi,a,b):
        nonlocal idx
        bound=float(np.minimum(a,b).sum());idx+=1
        heapq.heappush(queue,(bound,idx,lo,hi,a,b))
    push(0.,1.,v0,v1);nodes=0
    while incumbent-queue[0][0]>9.8e-6:
        lower,_,lo,hi,l,r=heapq.heappop(queue);mid=(lo+hi)/2;v=terms(mid);value=float(v.sum())
        if value<incumbent:incumbent,pbest=value,mid
        push(lo,mid,l,v);push(mid,hi,v,r);nodes+=1
        if nodes>20000:raise RuntimeError('unresolved timing objective certificate')
    # Rowwise monotonicity additionally receives an independent filtering check.
    calc=filtered(J,T,np.zeros_like(J),w,pbest)['means']['time']
    assert abs(calc-incumbent)<1e-10 and 0<=incumbent-queue[0][0]<=1e-5
    return dict(pi=float(pbest),timing_nll=incumbent,lower=float(queue[0][0]),absolute_global_gap=incumbent-queue[0][0],branch_nodes=nodes,endpoint_nll=[float(v0.sum()),float(v1.sum())],independent_filtered_nll=calc,donors=ids.tolist())
def train():
    w,mid,p=raw('train');ans={}
    for geom,J,T,P,aud in sources(w,mid):
        before=time.perf_counter();ans[geom]=fit(J,T,w);ans[geom]['optimizer_seconds']=time.perf_counter()-before
        print(geom,ans[geom],flush=True)
    save(HERE/'frozen-fit.json',dict(geometries=ans,protocol_sha=sha(HERE/'PROTOCOL.md'),census_sha=sha(HERE/'census.json'),training_paths_sha=sha(p),coherent_full_path_fit_sha=sha(ROOT/'coherent-path/frozen-fit.json')))
def extra(J,P,w,pi,arm):
    ds=w.donor;post=np.zeros((2,len(ds)));post[0]=1-pi;post[1]=pi
    with np.errstate(divide='ignore'):post=np.log(post)
    binary_sum=np.zeros(len(ds));binary_n=np.zeros(len(ds));marg={}
    for k in range(4):
        ix=w.t>5*k;prob=(np.exp(post[:,ix])*P[:,ix,k]).sum(0)
        evt=w.hit[ix]&(w.t[ix]<=5*(k+1))
        binary_sum[ix]+=(prob-evt)**2;binary_n[ix]+=1
        q=post[:,ix]+J[:,ix,k];post[:,ix]=q-np.logaddexp(q[0],q[1])
        marg[str(k)]=dict(observed=int(evt.sum()),expected=float(prob.sum()),at_risk=int(ix.sum()))
    arm['brier_pooled_all_observed_intervals']=float(binary_sum.sum()/binary_n.sum())
    for d,s in arm['donors'].items():
        j=ds==d;s['brier']=float(binary_sum[j].sum()/binary_n[j].sum())
    arm['by_interval']=marg
def test():
    path=HERE/'paths.json.gz';sample=json.load(gzip.open(path));w=read(path,sha(path));mid=np.array([row for d in sorted(sample) for row in sample[d]['mid']],float)
    fitted=json.loads((HERE/'frozen-fit.json').read_bytes());assert fitted['census_sha']==sha(HERE/'census.json')
    old=json.loads((ROOT/'coherent-path/frozen-fit.json').read_bytes());previous=json.loads((ROOT/'coherent-path/prospective-census.json').read_bytes())
    assert not set(w.donor)&({str(v['donor']) for v in previous['ordered']}|set(old['cohorts']['flat']['donors']))
    ds=sorted(set(w.donor));draw=np.random.default_rng(60712026).integers(len(ds),size=(20000,len(ds)))
    ans={'methods':{},'contrasts':{},'source_sha':sha(path),'fit_sha':sha(HERE/'frozen-fit.json'),'donors':ds}
    for geom,J,T,P,aud in sources(w,mid):
        z={};ans['methods'][geom]=z
        for lab,prob in [('time_fitted',fitted['geometries'][geom]['pi']),('path_fitted',old['cohorts'][geom]['pi']),('zero_clock',1.)]:
            arm=filtered(J,T,P,w,prob);extra(J,P,w,prob,arm);z[lab]=arm
    def contrast(a,b):
        out={}
        for key in ('time','path','joint15','time15','brier'):
            gap=np.array([a['donors'][d][key]-b['donors'][d][key] for d in ds])
            out[key]=dict(mean=float(gap.mean()),lohi=np.quantile(gap[draw].mean(1),[.025,.975]).tolist(),negative=int((gap<0).sum()),positive=int((gap>0).sum()))
        for lab in ('predicted','abs_count_error'):
            values=[]
            for k in range(4):
                obs=np.array([a['donors'][d]['observed'][k] for d in ds]);aa=np.array([a['donors'][d]['expected'][k] for d in ds]);bb=np.array([b['donors'][d]['expected'][k] for d in ds])
                if lab=='predicted':diff=(aa-bb)[draw].sum(1);point=(aa-bb).sum()
                else:diff=abs((aa-obs)[draw].sum(1))-abs((bb-obs)[draw].sum(1));point=abs((aa-obs).sum())-abs((bb-obs).sum())
                values.append(dict(pooled=float(point),donor_bootstrap=np.quantile(diff,[.025,.975]).tolist()))
            out[lab]=values
        return out
    for g,arms in ans['methods'].items():
        for c in ('path_fitted','zero_clock'):ans['contrasts'][g+'_timing_minus_'+c]=contrast(arms['time_fitted'],arms[c])
    ans['contrasts']['native_minus_flat_timing_fit']=contrast(ans['methods']['native_prices']['time_fitted'],ans['methods']['flat']['time_fitted'])
    save(HERE/'result.json',ans)
    print(len(ds),len(w.x),int(w.hit.sum()),ans['contrasts']['native_prices_timing_minus_path_fitted'],flush=True)
if __name__=='__main__':
    if sys.argv[1]=='fit':train()
    else:test()
