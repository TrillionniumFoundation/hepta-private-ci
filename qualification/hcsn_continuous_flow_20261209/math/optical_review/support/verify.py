"""Independently reconstruct every transition from saved uint8 prediction arrays."""
from pathlib import Path
import json,os,sys,numpy as np
from hashlib import sha256
if __name__=='__main__': os.sched_setaffinity(0,{2})
HERE=Path(__file__).resolve().parent
sha=lambda p:sha256(p.read_bytes()).hexdigest()
arms=['RBF','CountExact','SmoothExact']

def totals(recs):
    out={k:sum(r[k] for r in recs) for k in recs[0] if not k.startswith(('max_','min_')) and not k.endswith('_max')}
    for k in recs[0]:
        if k.startswith('max_') or k.endswith('_max'):out[k]=max(r[k] for r in recs)
        if k.startswith('min_'):out[k]=min(r[k] for r in recs)
    return out

def check(gpu=None):
    data=json.loads((HERE/'CPU.json').read_bytes())
    raw=HERE/'HELD.npz'
    assert sha(raw)==data['predictions_sha']
    arr=dict(np.load(raw,allow_pickle=False))
    Y=arr.pop('labels')
    n=len(Y)
    assert n==1797 and len(arr)==90 and len(data['folds'])==45 and len(data['details'])==45
    results=dict(cpu_sha=sha(HERE/'CPU.json'),held_sha=sha(raw),seed_order=[271,577,911],
                 folds=45,initial_predictions=0,steps=0,predictions=0,initial_ties=0,post_update_ties=0,
                 matched_margin_min=min(z[0] for z in data['details']),groups={})
    q={}
    for j,r in enumerate(data['folds']):
        start,seed,arm,correct,tie,p0,p1=r
        assert arm==arms[j%3] and seed==[271,577,911][j//15]
        ids=np.array_split(np.arange(n),5)[(j//3)%5]
        assert ids[0]==start
        Yv=Y[ids]
        key=f'{seed}_{start}_{arm}'
        initial=arr[key+'_initial']; preds=arr[key]
        assert preds.shape==(2,4,5,len(ids)) and initial.shape==(len(ids),)
        assert np.sum(initial==Yv)==correct
        results['initial_ties']+=tie
        results['initial_predictions']+=len(initial)
        for h,pairing in enumerate((p0,p1)):
            pairs,inside,report=pairing
            routing,details=data['details'][j][1][h]
            assert sorted(sum(pairs,[]))==list(range(10)) and len(pairs)==5
            if h==0: assert pairs==[[a,a+1] for a in range(0,10,2)]
            perm=np.argsort(sum(pairs,[]))//2
            diff_group=perm[Yv]!=perm[initial]
            across=int(sum(diff_group))
            assert inside+across+correct==len(ids)
            q.setdefault((arm,h),[]).append(dict(start=start,seed=seed,initial=correct,eligible=inside,
                    across=across,routing=routing,states=[]))
            for m,mode in enumerate(data['modes']):
                previous=initial
                counts=[]
                for k,p in enumerate(pairs):
                    now=preds[h,m,k]
                    outside=~np.isin(Yv,p)
                    lost=(previous==Yv)&(now!=Yv)
                    gain=(previous!=Yv)&(now==Yv)
                    a=[(now==Yv).sum(),lost.sum(),gain.sum(),lost[outside].sum(),gain[outside].sum(),
                       (now[outside]!=previous[outside]).sum(),(perm[now]!=perm[initial]).sum()]
                    assert report[k][m]==a
                    if m<3:
                        assert not any(a[i] for i in [3,4,6])
                        assert np.all((previous==now)|np.isin(initial,p))
                        assert not np.any((now==Yv)&diff_group)
                    counts.append(list(map(int,a))+[int((previous!=now).sum())])
                    results['steps']+=1
                    results['predictions']+=len(ids)
                    previous=now
                totals_step=np.sum(np.array(counts),axis=0)
                d=details[m]
                assert totals_step[7]==d['changes']
                assert d['outside_correctness_changed']==totals_step[3]+totals_step[4]
                assert counts[-1][0]-correct==totals_step[2]-totals_step[1]
                assert d['outside']==4*len(ids)
                results['post_update_ties']+=d['ties']
                q[arm,h][-1]['states'].append(dict(final=counts[-1][0],per_step=[c[0] for c in counts],
                    lost=int(totals_step[1]),gained=int(totals_step[2]),outside_lost=int(totals_step[3]),
                    outside_gained=int(totals_step[4]),outside_prediction_changes=int(totals_step[5]),
                    final_changed_group=counts[-1][6],diagnostics=d))
    for (arm,h),items in q.items():
        heading=arm+'_'+data['groups'][h]
        rec={k:sum(r[k] for r in items) for k in ['initial','eligible','across']}
        assert rec['initial']+rec['across']+rec['eligible']==3*n
        rec.update(n=3*n,max_correct=3*n-rec['across'],routing=totals([r['routing'] for r in items]),models={})
        for m,mode in enumerate(data['modes']):
            states=[r['states'][m] for r in items]
            row={k:sum(int(r[k]) for r in states) for k in states[0] if k not in ('per_step','diagnostics')}
            row['per_seed']=[sum(t['final'] for t in states[i:i+5]) for i in range(0,15,5)]
            row['per_step']=np.sum(np.array([r['per_step'] for r in states]),axis=0).tolist()
            row['diagnostics']=totals([s['diagnostics'] for s in states])
            if m<3:
                assert row['final']<=rec['max_correct'] and row['gained']<=rec['eligible']
                assert row['diagnostics']['outside_logits_changed']<=rec['across']
            rec['models'][mode]=row
        results['groups'][heading]=rec
    if gpu:
        provider=json.loads(gpu.read_bytes())
        assert provider['schema']=='hepta.optical.r11' and provider['passed']
        assert provider['input_sha']==data['input'] and provider['root_error']<1e-9
        assert provider['folds']==data['folds']
        results['gpu']=dict(sha=sha(gpu),torch=provider['torch'],hardware=provider['hardware'],
             root_error=provider['root_error'],folds_exact=45,pairings_exact=90,step_rows_exact=1800,
             integer_step_fields_exact=12600,provider_prediction_hashes=False)
    return results

if __name__=='__main__':
    summary=check(Path(sys.argv[1]) if len(sys.argv)>1 else None)
    print({k:v for k,v in summary.items() if k!='groups'})
    for name,r in summary['groups'].items():
        print(name,r['initial'],r['eligible'],r['across'],r['routing'])
        for k,v in r['models'].items():
            d=v['diagnostics']
            print(' ',k,v['final'],v['lost'],v['gained'],v['outside_prediction_changes'],d['outside_nll_up'],
                  d['outside_nll_max'],v['outside_lost'],v['outside_gained'],v['per_seed'])
    (HERE/('RESULT.json' if 'gpu' in summary else 'LOCAL.json')).write_text(json.dumps(summary,indent=2,allow_nan=False)+'\n')

