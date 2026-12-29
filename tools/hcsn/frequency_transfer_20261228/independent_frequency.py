"""Independent offline audit of a two-observation update and rollback rule.

No import from the evaluator, model controller or sampling module.
The archived F32 states are taken as inputs, not regenerated from the body.
"""
import argparse
from collections import Counter, defaultdict
from datetime import datetime
from hashlib import sha256
from itertools import groupby
import json
import math
from pathlib import Path

import numpy as np


NEW = ('pytorch/pytorch','huggingface/transformers','jax-ml/jax','apache/arrow',
       'apache/spark','dask/dask','pola-rs/polars','pydantic/pydantic','pytest-dev/pytest',
       'fastapi/fastapi','astral-sh/ruff','astral-sh/uv','psf/requests','encode/httpx',
       'scikit-image/scikit-image','sympy/sympy','ipython/ipython','jupyterlab/jupyterlab',
       'pydata/xarray','pypa/pip')
OLD = ('numpy/numpy','scipy/scipy','pandas-dev/pandas','matplotlib/matplotlib',
       'python/cpython','scikit-learn/scikit-learn','rust-lang/rust','golang/go',
       'microsoft/TypeScript','nodejs/node','django/django','pallets/flask')
BASIS = ('parent','live','frozen','compact_live','compact_gate','six_live','ema','jeffreys')
EXTRA = ('compact_frozen','six_frozen','compact_with_parent','compact_parent')
SIZES = {'0.1B':1024,'0.5B':2048,'1B':2560}
EPS = 1.e-10


def check(ok,msg):
    if not ok:
        raise ValueError(msg)


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def derive(raw, repos):
    check(set(raw)==set(repos) and len(raw)==len(repos),'missing or extra repository')
    total = Counter()
    counts = {}
    panel = []
    for repo in repos:
        pages = raw[repo]
        check(1 <= len(pages) <= 8 and all(len(g)==100 for g in pages[:-1])
              and (len(pages)==8 or len(pages[-1])<100) and len(pages[-1])<=100,
              'incomplete pages')
        stats = Counter(pages=len(pages),raw=sum(map(len,pages)))
        valid = []
        seen = {}
        for group in pages:
            for row in group:
                run,wf,t,tag = row
                check(type(run) is int and run>0 and type(wf) is int and wf>0
                      and tag in ('other','success','failure'), 'metadata')
                dt = datetime.strptime(t,'%Y-%m-%dT%H:%M:%SZ')
                check(dt.strftime('%Y-%m-%dT%H:%M:%SZ') == t, 'timestamp')
                if run in seen:
                    stats['duplicate_rows'] += 1
                    stats['duplicate_conflicts'] += int(row!=seen[run])
                    continue
                seen[run] = row
                if tag == 'other':
                    stats['other'] += 1
                    continue
                valid.append((wf, t, run, int(tag=='success')))
        ranked = []
        for wf,events in groupby(sorted(valid),key=lambda x:x[0]):
            retained = []
            for _,ties in groupby(events,key=lambda x:x[1]):
                same = list(ties)
                if len(same)>1:
                    stats['removed_ties'] += len(same)
                else:
                    retained.append(same[0])
            if len(retained)>=48:
                ranked.append((len(retained),wf,retained))
            else:
                stats['short_stream_rows'] += len(retained)
        stats['eligible'] = len(ranked)
        for idx,(num,wf,rows) in enumerate(sorted(ranked,key=lambda r:(-r[0], r[1]))):
            if idx>=2:
                stats['outside_two'] += num
                continue
            series = rows[-128:]
            _,times,runs,y = zip(*series)
            check(len(set(times))==len(series) and tuple(sorted(times))==times,'order')
            stats['discarded_prefix'] += num-len(series)
            stats['workflows'] += 1
            stats['constant'] += int(len(set(y))==1)
            stats['events'] += len(series)
            stats['scored'] += len(series)-8
            stats['failures_scored'] += y[8:].count(0)
            panel.append(dict(repo=repo,workflow=wf,t=list(times),run_ids=list(runs),y=list(y)))
        check(stats['raw']==sum(stats[key] for key in ('duplicate_rows','other','removed_ties',
                'short_stream_rows','outside_two','discarded_prefix','events')), 'row accounting')
        total.update(stats)
        counts[repo] = dict(stats)
    return panel,dict(total=dict(total),per_repository=counts)


def compact_clock(t,drive):
    # Closed forms for the two drive signs. Both are below the .825 boundary.
    y = .825-drive
    z = math.exp(-y)
    call = ((1-z)**2*(469/2474*(2+z)+2944/11133*(3+2*z+z*z))
            +640/3711*(y*z**4-(1-z)))
    call = min(1.,max(0.,call))
    put = (1+3*y)*math.exp(-3*y)
    hit = (.625+.5*y)*z*z
    lam = .5+hit
    steady = .5/lam
    target = (3*call+9*put+4*steady*hit)/16
    db,da = math.exp(-.75*t), math.exp(-lam*t)
    cross = .1875*hit*(db-da)/(lam-.75)
    return db,da,cross,steady,target


PARAMS = {(dt,sgn):compact_clock(dt,.4*sgn) for dt in (.91,.135) for sgn in (-1,1)}


def clocks(obs):
    out = []
    for dt in (.91,.135):
        both = []
        for sign in (1,-1):
            boundary = ready = .5
            trace = []
            for bit in obs:
                db,da,cross,steady,target = PARAMS[dt,sign*(2*bit-1)]
                boundary = target+db*(boundary-target)+cross*(ready-steady)
                ready = steady+da*(ready-steady)
                trace.append(boundary)
            both.append(np.array(trace))
        out.append(.5+1.5*(both[0]-both[1])/.7285917876150405)
    return np.column_stack(out)


def nongated(obs):
    # Incremental transition table, exponential average and two renewal hazards.
    totals = np.full((2,2),.5)
    ema = .5
    ages = np.ones((2,1))
    hazard = np.array([1/128,1/16])
    counts = np.zeros(1)
    successes = 0
    result = []
    for i,z in enumerate(obs):
        successes += int(z)
        if i:
            totals[obs[i-1],z] += 1
        ema += .2*(z-ema)
        bern = (counts+.5)/np.arange(1,len(counts)+1)
        likelihood = bern if z else 1-bern
        updated = ages*likelihood
        updated /= updated.sum(axis=1,keepdims=True)
        ages = np.column_stack((hazard,updated*(1-hazard[:,None])))
        counts = np.r_[0,counts+z]
        short,long = ages@((counts+.5)/np.arange(1,len(counts)+1))
        result.append(((successes+.5)/(i+2),totals[z,1]/sum(totals[z]),ema,short,long,
                       .99 if z else .01))
    return np.array(result)


def posterior(obs,experts):
    n,k = experts.shape
    out = np.empty((n,k))
    out[0].fill(1/k)
    for i in range(1,n):
        p = np.clip(experts[i-1],.001,.999)
        mass = out[i-1]*(p if obs[i] else 1-p)
        out[i] = ((i+7)*mass/mass.sum()+1/k)/(i+8)
    return out


def mixture(y,h,mem,learn):
    x = nongated(y)
    c = clocks(y)
    # Re-evaluate dense clocks with F64 summation, allowing F32 accumulation error.
    projection = np.stack(((mem+learn)*.5,mem*.5)).astype(np.float64)
    d = .5+h.astype(float)@projection.T
    w = posterior(y,np.column_stack((x,d)))
    a = w[:,6:]
    coeff = a@projection
    bias = (w[:,:6]*x).sum(axis=1)+.5*a.sum(axis=1)
    fused = np.column_stack((x,c))
    wc = posterior(y,fused)
    live = (fused*wc).sum(axis=1)
    six = (x*posterior(y,x)).sum(axis=1)
    return dict(weight=coeff,bias=bias,mass=a,compact=c.mean(axis=1),
                compact_mix=live,no_stem=six,constant=x[:,0],ema=x[:,2],
                inside=(w*np.column_stack((x,d))).sum(axis=1),
                c=c,c_mass=wc[:,6:],c_other=(x*wc[:,:6]).sum(axis=1))


def choose(candidate,parent,y):
    check(len(candidate)==len(parent)==len(y)>0,'gate lengths')
    current = True
    picks = []
    valid = []
    for t in range(0,len(y),2):
        j = slice(t,t+2)
        valid.append(current)
        x = candidate[j]
        v = parent[j]
        picks.extend(x if current else v)
        current = float(np.sum((x-y[j])**2)) < float(np.sum((v-y[j])**2))
    return np.array(picks),np.array(valid)


def clamp(q):
    return np.clip(np.asarray(q,dtype=np.float64),0.,1.)


def maxe(a,b):
    d = float(np.max(np.abs(a-b)))
    check(np.isfinite(d),'nonfinite result')
    return d


def heads(width,z):
    pos = np.arange(width)
    k = np.arange(32,40)[:,None]
    c = np.cos((np.pi/width)*(pos+.5)*k)
    c[((2*pos+1)*k)%(2*width)==width] = 0.
    v = c*np.sqrt(2./width)/(math.sqrt(width)/8)
    short,long = v[:4],v[4:]
    check(np.array_equal(long.astype('<f4'),z['mem']), 'MEM projection')
    check(np.array_equal((short-long).astype('<f4'),z['learn']), 'LEARN projection')
    pred = (long+short)*.25
    err = maxe(z['base'],z['h'].astype(float)@pred.T+.5)
    check(err<2e-6,'PRED does not match hidden state')
    return err


def gate_summary(values,truth,repos,order):
    all_repos = sorted(set(repos))
    by_repo = {}
    scores = {}
    target = np.concatenate(truth)
    failures = target==0
    for key in order:
        parts = [float(np.mean((obs-pred)**2)) for obs,pred in zip(truth,values[key],strict=True)]
        sums = [float(np.mean([v for name,v in zip(repos,parts,strict=True) if name==r]))
                for r in all_repos]
        by_repo[key] = np.array(sums)
        predicted_failure = np.concatenate(values[key])<.5
        tp = int(np.sum(predicted_failure & failures))
        fp = int(np.sum(predicted_failure & ~failures))
        scores[key] = dict(repository_mean=float(np.mean(sums)),correct_failure=tp,
            missed_failure=int(failures.sum())-tp,false_alarm=fp,
            failure_recall=tp/int(failures.sum()) if failures.any() else None,
            false_alarm_rate=fp/int((~failures).sum()) if (~failures).any() else None)
    ok = len(all_repos)>=6
    for key in order[1:]:
        delta = by_repo['gated']-by_repo[key]
        count = int(np.sum(delta < -EPS))
        bad = int(np.sum(delta > EPS))
        maximum = max(float(np.mean(np.delete(delta,i))) for i in range(len(delta)))
        passes = count*2>len(delta) and maximum < -EPS and delta.mean() < -EPS
        scores[key].update(wins=count,losses=bad,ties=len(delta)-count-bad,
                           worst_leave_one_out=maximum,gate_component=bool(passes))
        if key in BASIS:
            ok = ok and passes
    return dict(scores=scores,passed=bool(ok),repository_order=all_repos,
                gated_by_repo=by_repo['gated'].tolist())


def decomposition(values,truth,repos,constant):
    # Retrospective decomposition. Never enters the frozen gate.
    out = {}
    for label,keep in [('all',np.ones(len(constant),bool)),
                       ('variable',~np.array(constant)),('constant',np.array(constant))]:
        indices = np.flatnonzero(keep)
        names = sorted(set(repos[i] for i in indices))
        if not names:
            continue
        means = {}
        for key in ('gated','parent','live','compact_live','compact_gate','compact_with_parent',
                    'compact_same_decisions','six_live','frozen','compact_decisions_dense_fallback',
                    'dense_on_compact','dense_rows_dense_decisions'):
            per_stream = {i:float(np.mean((values[key][i]-truth[i])**2)) for i in indices}
            means[key] = float(np.mean([np.mean([v for i,v in per_stream.items()
                                          if repos[i]==name]) for name in names]))
        out[label] = dict(repos=len(names),flows=len(indices),
            targets=sum(len(truth[i]) for i in indices),
            gated_minus_live=means['gated']-means['live'],
            within_selected_change=means['gated']-means['compact_same_decisions'],
            decision_change=means['compact_same_decisions']-means['compact_decisions_dense_fallback'],
            reference_change=means['compact_decisions_dense_fallback']-means['compact_gate'],
            reverse_within=means['dense_on_compact']-means['compact_gate'],
            reverse_decision=means['dense_rows_dense_decisions']-means['dense_on_compact'],
            reverse_reference=means['gated']-means['dense_rows_dense_decisions'],
            total=means['gated']-means['compact_gate'],means=means)
    return out



def crosscheck(folder,size,panel_digest,manifest,values,coefficients,final):
    # Look at the other implementation's results only after independent scoring.
    mapping = dict(gated='gated',parent='parent',live='live',frozen='always',
        compact_live='compact_live',compact_gate='compact_gated',six_live='no_stem_live',
        ema='ema',jeffreys='constant',compact_frozen='compact_always',six_frozen='no_stem_always',
        compact_with_parent='compact_same_parent')
    receipt = json.loads((folder/(size+'.json')).read_bytes())
    archive = folder/(size+'.npz')
    check(receipt['size']==size and receipt['panel']==panel_digest and
          receipt['drive']==manifest['manifest'] and receipt['parent']==manifest['parent']
          and receipt['measured_sha256']==digest(archive),'comparison id')
    summary = receipt['all']
    check(final['passed']==summary['passes'],'gate decision')
    peak = {}
    with np.load(archive,allow_pickle=False) as check_data:
        delta = maxe(check_data['coefficients'],np.vstack(coefficients))
        check(delta<5.e-6,'three-scalar rewrite')
        for key,ref in mapping.items():
            ours = np.concatenate(values[key])
            refv = check_data[ref]
            peak[key] = maxe(ours,refv)
            check(peak[key]<1e-12,'per-event comparison '+key)
            m = final['scores'][key]
            r = summary['by_method'][ref]
            check(abs(m['repository_mean']-r['brier'])<1.e-12
                  and m['missed_failure']==r['missed'] and m['correct_failure']==r['hits']
                  and m['false_alarm']==r['false_alarms'],'pooled decision count')
            if key!='gated':
                check(m['wins']==r['wins'] and m['losses']==r['losses']
                      and abs(m['worst_leave_one_out']-r['largest_loo'])<1e-12,'paired comparison')
            if ref in ('always','gated'):
                other = check_data['hia_'+ref]
                peak['hia_'+ref] = maxe(ours,other)
                check(peak['hia_'+ref]<5.e-6 and np.array_equal(ours<.5,other<.5),'HIA replay')
    return dict(archive=receipt['measured_sha256'],max_abs_difference=peak,
                three_coefficient_max_abs=delta)


def verify(size,path,panel,panel_digest,manifest,compare):
    width = SIZES[size]
    with np.load(path/(size+'.npz'),allow_pickle=False) as saved:
        z = {k:saved[k] for k in saved.files}
    receipt = json.loads((path/(size+'.json')).read_bytes())
    check(receipt['size']==size and receipt['parent']==manifest['parent'] and
          receipt['pin']==manifest['manifest'] and receipt['panel']==panel_digest,
          'model or panel mismatch')
    check({k:sha256(v.tobytes()).hexdigest() for k,v in z.items()}==receipt['outputs'],
          'array identity')
    count = sum(len(s['y'])-1 for s in panel)
    scored = count-7*len(panel)
    check(z['h'].shape==(len(panel),128,width) and z['base'].shape==(len(panel),128,4)
          and z['weight'].shape==(count,width) and z['bias'].shape==(count,)
          and z['mass'].shape==(count,2) and all(np.isfinite(v).all() for v in z.values())
          and all(z[k].dtype==np.float32 for k in ('h','base','weight','bias','mem','learn')),
          'parameter arrays')
    errors = {'pred':heads(width,z)}
    values = defaultdict(list)
    truth = []
    off = 0
    start = 0
    names = []
    counters = Counter()
    used_prefix = []
    choices = []
    coefficients = []
    constant = []
    for i,seq in enumerate(panel):
        lane = i%4
        names.append(seq['repo'])
        obs = np.array(seq['y'][:-1],int)
        y = np.array(seq['y'][8:],int)
        truth.append(y)
        constant.append(len(set(seq["y"]))==1)
        n = len(obs)
        t = slice(start,start+len(y))
        block = slice(off,off+n)
        h = z['h'][i,:n]
        mem = z['mem'][lane]
        learn = z['learn'][lane]
        r = mixture(obs,h,mem,learn)

        def test(k,a,b,tol):
            d = maxe(a,b)
            errors[k] = max(errors.get(k,0.),d)
            check(d < tol,k+' drift '+str(d))

        for key in ('weight','mass','bias'):
            test(key,r[key],z[key][block],5.e-6)
        for key in ('constant','ema','compact','compact_mix','no_stem','inside'):
            test(key,clamp(r[key][7:]),z[key][t],5.e-6 if key=='inside' else 1.e-11)
        # A single midpoint perturbation per stream. In particular nothing after
        # input k may influence the forecast for the outcome at position k+1.
        cut = n//2
        hh,oo = h.copy(),obs.copy()
        hh[cut:] *= -1
        oo[cut:] = 1-oo[cut:]
        test_alt = mixture(oo,hh,mem,learn)
        for key in ('weight','bias','mass','compact_mix','no_stem'):
            test('prefix_'+key,test_alt[key][:cut],r[key][:cut],1.e-12)
        used_prefix.append(cut)
        v = z['weight'][block]
        b = z['bias'][block]
        def direct(k):
            return clamp(np.sum(v[k]*h[7:],axis=1,dtype=np.float32)+b[k])
        step = np.arange(len(y))+7
        k = step-(step-7)%2
        base = clamp(z['base'][i,7:n,lane])
        m0 = r['mass'][7::2]
        coefficients.append(np.column_stack((.5*m0.sum(axis=1),.5*m0[:,0],r['bias'][7::2])))
        active = direct(step)
        frozen = direct(k)
        test('saved_live',active,z['inside'][t],1e-13)
        test('saved_parent',base,z['unmodified'][t],1e-13)
        test('frozen64',clamp(np.sum(r['weight'][k]*h[7:],axis=1)+r['bias'][k]),frozen,5.e-6)
        compact = clamp(r['c_other'][k]+np.sum(r['c_mass'][k]*r['c'][7:],axis=1))
        compact_parent = clamp(r['compact'][7:])
        dense,used = choose(frozen,base,y)
        thin,small_used = choose(compact,compact_parent,y)
        common,common_used = choose(compact,base,y)
        same_choices = np.where(np.repeat(used,2)[:len(y)],compact,base)
        compact_decisions_dense_fallback = np.where(np.repeat(small_used,2)[:len(y)],compact,base)
        dense_on_compact = np.where(np.repeat(small_used,2)[:len(y)],frozen,compact_parent)
        dense_rows_dense_decisions = np.where(np.repeat(used,2)[:len(y)],frozen,compact_parent)
        dense64,used64 = choose(clamp(np.sum(r['weight'][k]*h[7:],axis=1)+r['bias'][k]),base,y)
        counters['independent_f64_decision_mismatches'] += int((used!=used64).sum())
        counters['independent_f64_class_mismatches'] += int(((dense>=.5)!=(dense64>=.5)).sum())
        counters['shared_reference_mismatches'] += int((used!=common_used).sum())
        other = y.copy()
        pos = len(y)//2
        other[pos:] = 1-other[pos:]
        check(np.array_equal(choose(frozen,base,other)[0][:pos+1],dense[:pos+1]),
              'current outcome leaked into decision')
        counters.update(blocks=len(used),dense_selected=int(used.sum()),
            compact_selected=int(small_used.sum()),disagreements=int((used!=small_used).sum()),
            dense_switches=int(np.sum(used[1:]!=used[:-1])),odd_tails=len(y)%2)
        choices.extend(used.tolist())
        outputs = dict(gated=dense,parent=base,live=active,frozen=frozen,
            compact_live=clamp(r['compact_mix'][7:]),compact_gate=thin,
            six_live=clamp(r['no_stem'][7:]),ema=clamp(r['ema'][7:]),
            jeffreys=clamp(r['constant'][7:]),compact_frozen=compact,
            six_frozen=clamp(r['no_stem'][k]),compact_with_parent=common,
            compact_parent=compact_parent, compact_same_decisions=same_choices,
            compact_decisions_dense_fallback=compact_decisions_dense_fallback,
            dense_on_compact=dense_on_compact,dense_rows_dense_decisions=dense_rows_dense_decisions)
        for name,arr in outputs.items():
            values[name].append(arr)
        start += len(y)
        off += n
    check(off==count and start==scored and scores_consistent(receipt,count,scored),
          'unequal coverage')
    final = gate_summary(values,truth,names,('gated',)+BASIS+EXTRA)
    if compare:
        final['crosscheck'] = crosscheck(compare,size,panel_digest,manifest,values,coefficients,final)
    return dict(size=size,parent=manifest['parent'],drive=manifest['manifest'],scored=scored,
        unscored_history=count-scored,verified_rows=count,arrays=len(z),
        max_abs_error=errors,perturbed_prefix_inputs=sum(used_prefix),block_counts=dict(counters),
        decisions_sha256=sha256(bytes(choices)).hexdigest(),
        diagnostic=decomposition(values,truth,names,constant),**final)


def scores_consistent(receipt,rows,scored):
    return receipt['n']==scored and receipt['proposals']==rows


def run(root,study,ledger,replays,sizes,old,compare):
    raw = json.loads(root.read_bytes())
    new_panel,stats = derive(raw,OLD if old else NEW)
    panel_path = study/'panel.json'
    check(json.loads(panel_path.read_bytes())==new_panel,'panel mismatch')
    collection = json.loads((study/'collection.json').read_bytes())
    frozen = ('983373ab0a9351fc70d33f41c4e973d5110bbfdb' if old else
              '0ca3046b8a77065d6cccfed6a6f072fd4f76aa14')
    check(collection['freeze']==frozen and set(collection['pages'])==set(raw),'freeze mismatch')
    for name,blocks in raw.items():
        lengths = list(map(len,blocks))
        expected = ([dict(page=i+1,received=n) for i,n in enumerate(lengths)]
                    if old else lengths)
        check(collection['pages'][name]==expected,'page metadata')
    pins = {v['size']:v for v in map(json.loads,ledger.read_text().splitlines())}
    meta = dict(panel=digest(panel_path),minimized=digest(root),frozen=frozen,**stats)
    print(json.dumps(meta,sort_keys=True,allow_nan=False),flush=True)
    for size in sizes:
        result = verify(size,replays,new_panel,meta['panel'],pins[size],compare)
        print(json.dumps(result,sort_keys=True,allow_nan=False),flush=True)


if __name__=='__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    for key in ('runs','study','ledger','replays'):
        ap.add_argument(key,type=Path)
    ap.add_argument('sizes',nargs='+',choices=SIZES)
    ap.add_argument('--old',action='store_true')
    ap.add_argument('--compare',type=Path)
    opts = ap.parse_args()
    run(opts.runs,opts.study,opts.ledger,opts.replays,opts.sizes,opts.old,opts.compare)
