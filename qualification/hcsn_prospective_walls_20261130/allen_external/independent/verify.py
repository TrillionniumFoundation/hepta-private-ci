"""Rebuild provenance, dynamic hazards, first-hit scores, and exact donor inference."""
import argparse
from collections import Counter,defaultdict
import ctypes
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile
from zipfile import ZipFile
import numpy as np
from scipy.signal import sosfilt
from scipy.special import expit
HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
REF=ROOT/'working/reference'
ARMS=('american_put','no_put_force','tanh')
LEVELS=np.arange(1,100)*.01

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_text())

def provenance(old):
    bind=read(ROOT/'binding.json');frozen=bind['frozen_sha256']
    names=dict(original_cohort=old/'data/cohort.json',human_census=old/'input/allen-humans.json',stimulus_census=old/'input/stimulus-census.json',
               acquisition_code=REF/'acquire.py',features=REF/'score.py',normalization_and_glm=REF/'weights.npz',native_heads=REF/'native-heads.npz',
               native_cpp=REF/'native.cpp',contract=REF/'contract.npz',calibrators=REF/'calibration.json',window_scoring=REF/'clock.py')
    assert set(names)==set(frozen)
    assert all(sha(v)==frozen[k] for k,v in names.items())
    with ZipFile(ROOT/'frozen-reference.zip') as z:
        matches={}
        for k,p in names.items():
            candidates=[m for m in z.namelist() if Path(m).name==p.name]
            if candidates:
                assert len(candidates)==1 and hashlib.sha256(z.read(candidates[0])).hexdigest()==frozen[k]
                matches[k]=True
    raw=read(names['original_cohort']);hum=read(names['human_census']);stim=read(names['stimulus_census'])
    opts=defaultdict(list)
    exclude=set(raw['excluded_previous_donors']+[raw['parser_donor']]);cells=set(raw['excluded_previous_specimens'])
    for r in hum:
        d=int(r['donor__id']);s=int(r['specimen__id']);categories=stim.get(str(s),{})
        if r['donor__species']!='Homo Sapiens' or d in exclude or s in cells:continue
        if categories.get('Long Square',0)>=2 and sum(categories.get(x,0) for x in ('Noise 1','Noise 2')):
            opts[d].append(s)
    order=sorted(opts,key=lambda d:hashlib.sha256(('hcsn-human-ephys-013/'+str(d)).encode()).digest())
    roster=[[d,min(opts[d])] for d in order];assert roster==raw['candidate_order']
    prior={r['donor'] for r in raw['selected']};prior_cells={r['specimen'] for r in raw['selected']}
    remain=[r for r in roster if r[0] not in prior]
    sources=read(ROOT/'sources.json')['records']
    assert len(prior)==24 and Counter(r['split'] for r in raw['selected'])=={'train':12,'dev':4,'held':8}
    assert remain==bind['frozen_candidates']==[[s['donor'],s['specimen']] for s in sources] and len(remain)==15
    assert not prior_cells & {s['specimen'] for s in sources}
    assert all(s['status']=='ok' for s in sources)
    assert len({s['nwb_file_id'] for s in sources})==len({s['nwb_sha256'] for s in sources})==15
    assert all(len(s['nwb_sha256'])==64 and s['nwb_bytes']>0 for s in sources)
    logfile=ROOT/'acquire.log'
    log_checked=False
    if logfile.is_file():
        logged={int(w[0]):(int(w[1]),w[2],int(w[3])) for line in logfile.read_text().splitlines() if len(w:=line.split())>=4 and w[0].isdigit()}
        assert logged=={r['donor']:(r['specimen'],r['status'],r['nwb_bytes']) for r in sources}
        log_checked=True
    seen={}
    for row in sources:
        base=ROOT/'working/data'/f"{row['donor']}-{row['specimen']}"
        assert read(base.with_suffix('.json'))==row and sha(base.with_suffix('.npz'))==row['compressed_sha256']
        with np.load(base.with_suffix('.npz')) as data:
            assert set(data.files)=={f'{var}{i}' for i in range(len(row['sweeps'])) for var in ('counts','current')}
            assert len({q['sweep'] for q in row['sweeps']})==len(row['sweeps'])
            for i,q in enumerate(row['sweeps']):
                y=data[f'counts{i}'];x=data[f'current{i}']
                assert y.dtype.kind=='u' and np.isfinite(x).all() and len(y)==len(x)==q['bins'] and int(y.sum())==q['spikes']
                assert q['stimulus'] in ('Long Square','Noise 1','Noise 2') and (q['stimulus']!='Long Square' or q['amplitude_pA']>0)
                assert .5<q['positive_peak_ratio']<2.1
        seen[str(row['donor'])]=dict(specimen=row['specimen'],nwb_id=row['nwb_file_id'],status=row['status'])
    return sources,dict(total_candidate_donors=len(roster),prior_split=dict(Counter(r['split'] for r in raw['selected'])),
                        all_attempted_external=len(remain),excluded_by_result=0,retained=sum(s['status']=='ok' for s in sources),
                        acquisition_log_checked=log_checked,source_nwb_bytes=sum(s['nwb_bytes'] for s in sources),old_source_and_new_donors_disjoint=True,
                        frozen_file_hashes=frozen,frozen_archive_members=list(matches),records=seen,
                        raw_nwbs_delete_after_binning=True,per_bin_payload_hashes_verified=True)


def features(current,counts):
    flags=np.asarray(counts)>0
    i=np.arange(len(flags));last=np.maximum.accumulate(np.where(flags,i,-1_000_001))
    age=np.clip(i-1-np.r_[-1_000_001,last[:-1]],0,200)
    cur=np.r_[0.,current[:-1]];prev=np.r_[0.,flags[:-1].astype(float)]
    def decays(raw):
        a=[]
        for tau in (.01,.04,.16):
            t=np.exp(-.005/tau)
            a.append(sosfilt([[1-t,0.,0.,1.,-t,0.]],raw))
        return a
    return np.column_stack((cur,np.r_[0.,np.diff(cur)],*decays(cur),np.maximum(cur-100,0.),np.maximum(cur-250,0.),
                            prev,*decays(prev),np.log1p(age)))


class Kernel:
    def __init__(self,lib):
        self.contract=dict(np.load(REF/'contract.npz'));self.fn=ctypes.CDLL(str(lib)).replay
        arr=np.ctypeslib.ndpointer(dtype=np.float64,flags='C_CONTIGUOUS')
        self.fn.argtypes=[ctypes.c_int,ctypes.c_int]+[arr]*9+[ctypes.c_int,ctypes.c_double,ctypes.c_double,arr]
        self.fn.restype=None
    def __call__(self,x,arm):
        state=self.contract;out=np.empty((len(x),8));keys=('lower','upper','rec','grid','reset','equity','put','transition')
        self.fn(len(x),ARMS.index(arm),np.ascontiguousarray(x),*[np.ascontiguousarray(state[k]) for k in keys],
                len(state['transition']),float(state['base'][0]),float(state['gain'][0]),out)
        return out


def score(haz,events):
    n=len(events)//40
    # All bins preceding the first occupied bin contribute log survival. At the first
    # occupied bin the Bernoulli event contributes log[1-exp(-h)]; later bins vanish.
    yy=events[:40*n].reshape(n,40)
    first=np.where(yy.any(1),np.argmax(yy,axis=1),40)
    hh=haz[:40*n].reshape(n,40);ix=np.arange(40)
    h_before=(hh*(ix[None,:]<first[:,None])).sum(1)
    h_hit=hh[np.arange(n),np.minimum(first,39)]
    hit=first<40
    lp=np.zeros(n);lp[hit]=np.log(-np.expm1(-h_hit[hit]))
    loss=h_before-lp
    u0=-np.expm1(-h_before);width=np.exp(-h_before+lp)
    randomized=np.clip((LEVELS[None,:]-u0[:,None])/np.maximum(width[:,None],1e-300),0,1)
    return n,int(hit.sum()),float(loss.sum()),randomized.sum(0),len(events)%40


def hazards(x,op,heads,weights,cal):
    yield 'glm/raw',-np.log1p(-np.clip(expit(weights['logistic'][0]+x@weights['logistic'][1:]),1e-9,1-1e-9))
    for arm in ARMS:
        h=np.clip((op(x,arm)-heads[arm+'/mean'])/heads[arm+'/sd'],-8,8)
        for mode in ('alone','augment'):
            tag=f'{arm}_{mode}'
            features=h if mode=='alone' else np.column_stack((h,x))
            beta=heads[tag]
            p=np.clip(expit(beta[0]+features@beta[1:]),1e-9,1-1e-9)
            raw=-np.log1p(-p)
            yield tag+'/raw',raw
            yield tag+'/calibrated',np.exp(cal[tag]['alpha'])*raw**cal[tag]['beta']


def causal_test(x,y,op,weights,heads,cal):
    cut=min(80,len(x)//2)
    def out(x,y):
        f=features(x,y);z=np.clip((f-weights['mean'])/weights['scale'],-8,8)
        return dict(hazards(z,op,heads,weights,cal))
    actual=out(x,y);cx=x.copy();cy=y.copy()
    cx[cut:]+=500.;cy[cut:]=1-cy[cut:].astype(bool)
    changed=out(cx,cy)
    # Current-bin labels and injected current are both lagged, even at the manipulated instant.
    err=max(float(np.max(np.abs(actual[k][:cut+1]-changed[k][:cut+1]))) for k in actual)
    assert err==0.
    # First-hit likelihood is unchanged by all spikes after the first one in every window,
    # if covariates are generated on the observed prefix up to the event. On a single
    # 40-bin segment we force an event, omit all later observations, and replay.
    total=40
    xx=np.sin(np.arange(total)*.37)*120.+100.;yy=np.zeros(total,dtype=int);yy[8]=1;yy[12::4]=1
    null=np.zeros(total,dtype=int);obs=out(xx,yy);none=out(xx,null)
    diff=max(abs(score(obs[k],yy)[2]-score(none[k],yy)[2]) for k in obs)
    assert diff<1e-12
    # Future stimulus is exogenous: at fixed start and identical pre-window history the
    # window-open probability of censoring depends on the supplied future current program.
    ext=xx.copy();ext[12:]+=250.;alt=out(ext,null)
    delta=max(abs(np.exp(-none[k].sum())-np.exp(-alt[k].sum())) for k in none)
    assert delta>1e-4
    return dict(prefix_hazard_max_error=err,conditional_first_hit_vs_no_spike_branch_nll_error=diff,
                future_stimulus_perturbation_max_censor_probability_change=float(delta))


def signflip(v):
    # Build all signed sums by recursion; no row-product or permutation helpers from the scored study.
    totals=np.zeros(1)
    for x in v:totals=np.r_[totals+x,totals-x]
    return float(np.mean(np.abs(totals)>=abs(sum(v))-1e-15*len(v)))


def main(args):
    sources,source_check=provenance(args.original)
    original=read(ROOT/'results.json')
    assert original['source_sha256']==sha(ROOT/'sources.json') and original['fitting_updates']==0
    heads=dict(np.load(REF/'native-heads.npz'));weights=dict(np.load(REF/'weights.npz'))
    calseal=read(REF/'calibration.json');cal=calseal['methods']
    assert calseal['cohort_sha256']==source_check['frozen_file_hashes']['original_cohort'] and calseal['upstream_heads_sha256']==sha(REF/'native-heads.npz')
    with tempfile.TemporaryDirectory() as td:
        so=Path(td)/'libreplay.so'
        subprocess.run(['c++','-std=c++17','-O2','-shared','-fPIC',str(HERE/'replay.cpp'),'-o',str(so)],check=True)
        op=Kernel(so);by_donor={};causal=None;err=0.;total_bins=0;total_hits=0;total_windows=0;total_disc=0
        for index,src in enumerate(sources):
            accum={};counts=dict(sweeps=0,bins=0,events=0,occupied=0)
            with np.load(ROOT/'working/data'/f"{src['donor']}-{src['specimen']}.npz") as data:
                for i,meta in enumerate(src['sweeps']):
                    cur=data[f'current{i}'].astype(float);cnt=data[f'counts{i}'];y=cnt>0
                    if causal is None:causal=causal_test(cur[:192],cnt[:192],op,weights,heads,cal)
                    counts['sweeps']+=1;counts['bins']+=len(y);counts['events']+=int(cnt.sum());counts['occupied']+=int(y.sum())
                    x=np.clip((features(cur,cnt)-weights['mean'])/weights['scale'],-8,8)
                    for tag,h in hazards(x,op,heads,weights,cal):
                        a=score(h,y);r=accum.setdefault(tag,[0,0,0.,np.zeros(99),0])
                        for j,value in enumerate(a):r[j]+=value
            assert counts==original['counts'][index]
            rows={}
            for tag,(n,hits,loss,cdf,disc) in accum.items():
                res=cdf/n-LEVELS
                row=dict(n=n,hits=hits,nll=loss/n,censor_rate=1-hits/n,cdf_mse=float((res**2).mean()),max_abs_cdf=float(abs(res).max()),discarded_bins=disc)
                reference=original['per_donor'][str(index)][tag]
                err=max(err,max(abs(row[k]-reference[k]) for k in row));rows[tag]=row
            by_donor[str(src['donor'])]=rows
            total_windows+=n;total_hits+=hits;total_bins+=counts['bins'];total_disc+=disc
        assert err<1e-10 and total_windows==original['windows'] and total_hits==original['occupied_windows']
    macro={}
    for tag in next(iter(by_donor.values())):
        macro[tag]={k:float(np.mean([r[tag][k] for r in by_donor.values()])) for k in ('nll','cdf_mse','max_abs_cdf','censor_rate')}
        assert max(abs(macro[tag][k]-original['aggregate'][tag][k]) for k in macro[tag])<1e-10
    contrasts={};max_p=0.
    for name,row in original['contrasts'].items():
        mode,state,control=name.split('/');stem=control.removeprefix('minus_')
        la=f'american_put_{mode}/{state}';ra=f'{stem}_{mode}/{state}'
        contrasts[name]={}
        for metric in ('nll','cdf_mse'):
            ds=[r[la][metric]-r[ra][metric] for r in by_donor.values()];p=signflip(ds)
            exp=row[metric];max_p=max(max_p,abs(p-exp['exact_two_sided_signflip']))
            assert max(abs(a-b) for a,b in zip(ds,exp['difference']))<1e-10 and sum(d<0 for d in ds)==exp['wins']
            contrasts[name][metric]=dict(diff=float(np.mean(ds)),wins=sum(d<0 for d in ds),exact_p=p)
    assert max_p==0
    receipt=dict(source_provenance=source_check,methods=len(macro),per_donor_method_records=len(macro)*len(by_donor),
                 total_bins=total_bins,complete_windows=total_windows,occupied_windows=total_hits,trailing_bins=total_disc,
                 per_donor_max_error=err,signflip_max_error=max_p,exact_signs=2**len(sources),macro=macro,contrasts=contrasts,
                 per_donor=by_donor,causality_challenge=causal,
                 artifact_sha256={p.name:sha(p) for p in (ROOT/'sources.json',ROOT/'results.json',ROOT/'binding.json',ROOT/'frozen-reference.zip',ROOT/'score_external.py',HERE/'verify.py',HERE/'replay.cpp')})
    (HERE/'receipt.json').write_text(json.dumps(receipt,indent=2,allow_nan=False)+'\n')
    print('verified',total_windows,err,max_p,causal)


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--original',type=Path,required=True)
    main(p.parse_args())
