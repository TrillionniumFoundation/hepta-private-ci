"""Verify target indexing, score aggregation and bootstrap by alternate arithmetic."""
import argparse
from collections import defaultdict
import math
import json
from pathlib import Path
from sensors import blob, catalog, check, np, sha, METHODS, HORIZONS, AXES, OUT, PLAN
from judge import ISSUED, EPS, SEED, SPLITS, frozen


def pass_one(records,split,root,predictions,expected):
    ids=list(map(int,blob(records,root,split+'/subject_'+split+'.txt').split()))
    seen=defaultdict(int)
    used=[]
    teams=[]
    for j,id_ in enumerate(ids):
        if seen[id_]%3==0:
            used.append(j)
            teams.append(id_)
        seen[id_]+=1
    check(len(used)==len(predictions),'length')
    fields=[]
    for axis in AXES:
        entries=blob(records,root,split+'/Inertial Signals/'+axis+'_'+split+'.txt').splitlines()
        fields.append([[float(entries[j].split()[t]) for t in (96,103,127)] for j in used])
    true=np.array(fields).transpose(1,2,0).reshape(len(used),3,2,3)
    check(sha(true.tobytes())==expected['target_sha256'],'target pin')
    sumsq=np.zeros((len(set(ids)),6,len(METHODS)))
    # Independent scalar squared-error totals, arranged in a single task dimension.
    for j,member in enumerate(sorted(set(teams))):
        rows=[i for i,k in enumerate(teams) if k==member]
        for t in range(6):
            lead,sensor=divmod(t,2)
            for k in range(len(METHODS)):
                sumsq[j,t,k]=math.fsum((float(predictions[i,lead,sensor,k,c])-fields[3*sensor+c][i][lead])**2
                                       for i in rows for c in range(3))
    return sumsq


def review(repo,paths,private):
    scored=(OUT/'RESULT.json').read_bytes()
    ref=json.loads(scored)
    check(ref['issued']==ISSUED and ref['plan']==PLAN,'identity')
    methods=ref['score']['methods']
    rec=catalog(repo)
    _,forecasts=frozen(private)
    sse=np.concatenate([pass_one(rec,k,source,forecasts[k],ref['parts'][k])
                        for k,source in zip(SPLITS,paths,strict=True)])
    rmse=np.sqrt(sse.sum(axis=0)/sum(len(v)*3 for v in forecasts.values()))
    rel=sse/np.maximum(sse[:,:,3,None],1e-12)
    risk=rel.mean(axis=1)
    # Bootstrap recomputation with a draw-count matrix rather than array sampling.
    rng=np.random.default_rng(SEED)
    counts=np.stack([np.bincount(rng.integers(0,30,size=30),minlength=30) for _ in range(20000)])
    differences=[]
    for j,k in enumerate(METHODS):
        y=methods[k]
        differences.extend([abs(float(risk[:,j].mean())-y['loss']),
            abs(rmse[:,j]-np.ravel(y['rmse'])).max(),
            abs(rel[:,:,j].mean(axis=0)-np.ravel(y['by_task'])).max(),
            abs(risk[:21,j].mean()-y['by_split'][0]),
            abs(risk[21:,j].mean()-y['by_split'][1])])
        if j:
            d=risk[:,j]-risk[:,0]
            c=y['comparison']
            samples=np.sort((counts@d)/30)
            # n=20000, linear quantiles at ranks 499.975 and 19499.025.
            interval=[samples[499]*.025+samples[500]*.975,
                      samples[19499]*.975+samples[19500]*.025]
            omit=min(np.delete(d,i).mean() for i in range(30))
            differences.extend([np.max(abs(d-c['participant_differences'])),
                                np.max(abs(np.array(interval)-c['bootstrap95'])),
                                abs(omit-c['min_excluding_one'])])
            wins=int((d>EPS).sum())
            check(wins==c['wins'] and (wins>=16 and d.mean()>EPS and omit>EPS)==c['passes'],'gate')
    peak=float(max(differences))
    check(peak<1e-12,'arithmetic')
    return dict(result=sha(scored),targets=sum(p['windows']*18 for p in ref['parts'].values()),
                error_terms=sum(p['windows']*18*len(METHODS) for p in ref['parts'].values()),
                bootstrap_rows=len(counts),discrepancy=peak,verified=True)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for key in ('repo','train','test','private'):
        p.add_argument(key,type=Path)
    a=p.parse_args()
    print(json.dumps(review(a.repo,[a.train,a.test],a.private),indent=2,sort_keys=True,allow_nan=False))
