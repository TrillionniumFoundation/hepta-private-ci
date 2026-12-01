"""Locked no-fit scoring of an unseen Allen donor panel with whole-donor paired inference."""
from pathlib import Path
import gzip,hashlib,json,sys
import numpy as np

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'fractional-telemetry'))
from stopped_voltage import read,coordinates,scoring,survival
from rolling_scores import age_scores


def hfile(path):return hashlib.sha256(path.read_bytes()).hexdigest()

def hazard22(rec,b):
    a=np.array(rec['rows']);x,i,phase,t,ev,y,si,v2,v8=a.T
    cov=np.column_stack((i,phase,i*phase,x-1,(x-1)**2,v2,v8))
    time=np.array([-.75,-.25,.25,.75]);time/=np.sqrt(np.mean(time*time));quadr=time*time-1;quadr/=np.sqrt(np.mean(quadr*quadr))
    e=b[None,:4]+(cov@b[4:11])[:,None]+(cov@b[11:18])[:,None]*time[None,:]+(cov[:,[3,4,5,6]]@b[18:])[:,None]*quadr[None,:]
    rate=np.exp(e);j=np.clip(np.ceil(t/5).astype(int)-1,0,3);exp=np.clip(t[:,None]-5*np.arange(4),0,5);ll=np.sum(rate*exp,axis=1)-ev*e[np.arange(len(a)),j]
    logsurv=-5*rate.sum(1);p=-np.expm1(logsurv)
    return dict(time=float(ll.mean()),binary=float(-np.where(ev.astype(bool),np.log(p),logsurv).mean()),expected=float(np.sum(p)),observed=int(ev.sum()),windows=len(t))

def bootstrap(draws,gaps):
    gap=np.asarray(gaps,dtype=float);x=gap[draws].mean(1)
    return dict(equal_donor_mean=float(gap.mean()),percentile95=np.quantile(x,[.025,.975]).tolist(),donors_negative=int((gap<0).sum()),donors_positive=int((gap>0).sum()),donors_equal=int((gap==0).sum()),leave_one_out_range=[float(np.min((gap.sum()-gap)/(len(gap)-1))),float(np.max((gap.sum()-gap)/(len(gap)-1)))])

def summary_hazard(tab):
    return dict(time_nll_equal_donor=float(np.mean([r['time'] for r in tab.values()])),binary_nll_equal_donor=float(np.mean([r['binary'] for r in tab.values()])),expected=sum(r['expected'] for r in tab.values()),observed=sum(r['observed'] for r in tab.values()),windows=sum(r['windows'] for r in tab.values()),donors=tab)

def run():
    ids=json.loads((HERE/'census.json').read_bytes());frozen=json.loads((HERE/'frozen-inputs.json').read_bytes());fitpath=HERE.parent/'fractional-telemetry/results.json';hpath=HERE/'upstream/hazard_fitted.json'
    for k,p in [('census',HERE/'census.json'),('protocol',HERE/'PROTOCOL.md'),('published_physical',fitpath),('hazard',hpath)]:assert hfile(p)==frozen[k]
    path=HERE/'landmarks.json.gz';z=json.load(gzip.open(path));eligible=[d for d,r in z.items() if r['qc']['eligible'] and r['rows']];assert len(eligible)>=2 and len(z)==24
    prior=set(map(str,ids['excluded_ids']));assert not prior&set(z) and set(z)=={str(r['donor']) for r in ids['ordered'] if r['role']=='primary'}
    work=HERE/'analysis-inputs.json.gz';rows={d:rec for d,rec in z.items() if d in eligible};work.write_bytes(gzip.compress(json.dumps(rows,separators=(',',':'),allow_nan=False).encode(),mtime=0))
    w=read(work,hfile(work));mid=[m for d in sorted(rows) for m in rows[d]['mid']];assert len(w.x)==len(mid);donors=sorted(rows)
    first=json.loads(fitpath.read_bytes());hz=json.loads(hpath.read_bytes());select=hz['fits']['ph22']['selected'];beta=np.array(hz['fits']['ph22']['options'][select]['theta']);assert len(beta)==22
    # Independently reconstruct all original fitting donors' 22-parameter score using persisted frozen values.
    origdata=Path(sys.argv[1]);otrain=json.load(gzip.open(origdata/'history_train.json.gz'));past={d:hazard22(r,beta) for d,r in otrain.items()}
    err=max(abs(new[k]-hz['by_donor']['ph22'][d][k]) for d,new in past.items() for k in ('time','binary'));assert err<5e-10,err
    nh={d:hazard22(rows[d],beta) for d in donors};allrows={};age={};gg=np.random.default_rng(20261201);indices=gg.integers(len(donors),size=(20000,len(donors)),dtype=np.int32);contrasts={}
    for geo in ('flat','native_prices'):
        g=coordinates(geo);allrows[geo]={}
        for f in ('0.0','0.1','1.0'):
            a=np.array(first[geo]['fits'][f]['parameters']);physical=scoring(w,g,a);p=-np.expm1(survival(a[0]*g[0](w.x),w.design@a[1:],np.full(len(w.t),20.)));bl=-np.where(w.hit,np.log(p),np.log1p(-p))
            physical['binary_nll_equal_donor']=float(np.mean([bl[w.donor==d].mean() for d in donors]));physical['binary_by_donor']={d:float(bl[w.donor==d].mean()) for d in donors}
            allrows[geo][f]=physical
            contrasts[f'{geo}_{f}_minus_ph22_time']=bootstrap(indices,[physical['donors'][d][1]-nh[d]['time'] for d in donors])
            contrasts[f'{geo}_{f}_minus_ph22_binary']=bootstrap(indices,[physical['binary_by_donor'][d]-nh[d]['binary'] for d in donors])
        par=[np.array(first[geo]['fits'][f]['parameters']) for f in ('0.0','1.0')];age[geo]=age_scores(w,mid,g,par,10)
        for k,t in [('joint',0),('time',1)]:contrasts[f'{geo}_10ms_transport_minus_restart_{k}']=bootstrap(indices,[age[geo]['transport']['donors'][d][t]-age[geo]['restart']['donors'][d][t] for d in donors])
    for f in ('0.0','0.1','1.0'):
        for k,i in [('joint',0),('time',1)]:contrasts[f'native_minus_flat_{f}_{k}']=bootstrap(indices,[allrows['native_prices'][f]['donors'][d][i]-allrows['flat'][f]['donors'][d][i] for d in donors])
    frozen_commission=ids['ordered'][:24];report=dict(source_sha256=hfile(path),inputs=frozen,primary_contrast='native_prices_0.0_minus_ph22_time',total_selected=len(z),analyzed_donors=len(donors),original_qc_failures=[d for d in z if d not in eligible],nwindows=len(w.x),hits=int(w.hit.sum()),prefix_hits=np.sum([r['prefix_hits'] for r in rows.values()],axis=0).tolist(),twenty_ms_hazard=summary_hazard(nh),twenty_ms_price_heads=allrows,ten_ms_conditional=age,paired_donor_contrasts=contrasts,bootstrap_draw_sha256=hashlib.sha256(indices.astype('<i4').tobytes()).hexdigest(),original_hazard_score_replay_abs=err,sources={d:{k:z[d]['source'][k] for k in ('specimen','nwb_file_id','sha256','url')} for d in donors})
    dst=HERE/'results.json';dst.write_text(json.dumps(report,indent=2,allow_nan=False)+'\n')
    print(len(z),len(donors),len(w.x),w.hit.sum(),report['twenty_ms_hazard']['time_nll_equal_donor'],allrows['native_prices']['0.0']['time_nll'],contrasts[report['primary_contrast']],flush=True)

if __name__=='__main__':run()
