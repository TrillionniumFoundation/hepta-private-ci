"""Verify all outer decisions against the source archive and recompute policy outcomes."""
from collections import Counter
from benefit import (COSTS,INDEX,TH,SCALES,SEEDS,ARMS,HERE,REF,Path,X,y,d,np,
                     csv,json,digest,base64,zlib,sys,choose,decisions,nested)


def independent(val,target):
    ans = []
    for c in COSTS:
        totals = []
        for k in INDEX[c]:
            pred = np.where(val[:,1]>k,val[:,0],0)
            totals.append(int((pred==target).sum())-c*int(((target==0)&(pred!=0)).sum()))
        ans.append(totals.index(max(totals)))
    return ans


def read(path):
    raw = zlib.decompress(base64.b64decode(path.read_bytes()))
    return np.frombuffer(raw,dtype='u1')


def policy_inputs(out):
    orig = read(REF/'matched.z.b64').reshape(3,5,len(y))
    with (REF/'matched.csv').open() as f:
        prior = {(int(r['seed']),int(r['fold']),r['name']):r for r in csv.DictReader(f)}
    raw = read(out/'scores.z.b64').reshape(-1,2)
    assert raw[:,0].min()>=1 and raw[:,0].max()<=26 and raw[:,1].max()<len(TH)
    alias = np.unique(X,axis=0,return_inverse=True)[1].ravel()
    folds = list(d.splits(True))
    assert sorted(np.concatenate([te for _,_,te in folds]))==list(range(len(y)))
    grid = ('raw','fixed','nested')
    preds = {(arm,mode,c):np.full((3,len(y)),255,'u1') for arm in ARMS for mode in grid for c in COSTS}
    freq = {(arm,c):Counter() for arm in ARMS for c in COSTS}
    elapsed = {(arm,seed):Counter() for arm in ARMS for seed in SEEDS}
    with (out/'cpu.csv').open() as f:
        rows = list(csv.DictReader(f))
    used = set()
    offset = 0
    for row in rows:
        arm = row.pop('arm')
        t = {k:int(v) for k,v in row.items()}
        assert all(v>0 for k,v in t.items() if k.endswith('_ns'))
        seed,f = t['seed'],t['fold']
        key = seed,f,arm
        assert key not in used and key in prior
        used.add(key)
        elapsed[arm,seed].update({k:v for k,v in t.items() if k.endswith('_ns')})
        _,blocks,test = folds[f]
        tr = np.concatenate(blocks)
        inner,valid = nested(f,tr,alias)
        assert [len(z) for z in (tr,test,inner,valid)]==[t[k] for k in
                   ('train','test','inner_train','validation')]
        val = raw[offset:offset+len(valid)]
        offset += len(valid)
        chosen = choose(val,y[valid])
        assert chosen==independent(val,y[valid])
        p = raw[offset:offset+len(test)]
        offset += len(test)
        base = np.where(p[:,1]>0,p[:,0],0)
        j = SEEDS.index(seed)
        assert np.array_equal(base,orig[j,2+ARMS.index(arm),test])
        assert digest(base.astype('<i8').tobytes())==prior[key]['prediction']
        fixed = decisions(p,[0]*len(COSTS))
        tuned = decisions(p,chosen)
        assert all(np.all((u==0)|(u==base)) for u in fixed+tuned)
        for i,c in enumerate(COSTS):
            freq[arm,c][str(SCALES[chosen[i]])] += 1
            for k,choice in zip(grid,(base,fixed[i],tuned[i])):
                preds[arm,k,c][j,test] = choice
    assert len(used)==120 and offset==len(raw)
    assert all((p<27).all() for p in preds.values())
    return preds,freq,elapsed


def costs(elapsed,arm):
    result = {}
    for seed in SEEDS:
        t = elapsed[arm,seed]
        train = t['fit_ns']
        fixed = train+t['predict_ns']+t['fixed_ns']
        inner = t['inner_fit_ns']+t['inner_predict_ns']+t['split_ns']+t['tune_ns']
        nested = train+t['predict_ns']+t['chosen_ns']+inner
        for key,x in {'outer_fit':train,'fixed':fixed,'inner_total':inner,'nested':nested}.items():
            result.setdefault(key,[]).append(x)
    return {k:round(float(np.median(ns))/1e6,3) for k,ns in result.items()}


def boundaries():
    for cost in COSTS:
        assert TH[INDEX[cost][0]]==np.log1p(float(cost)) or abs(TH[INDEX[cost][0]]-np.log1p(float(cost)))<1e-15
        assert TH[INDEX[cost][-1]]==np.inf and 0 in INDEX[cost]
    values = np.concatenate([np.nextafter(TH[:-1],-np.inf),TH[:-1],np.nextafter(TH[:-1],np.inf)])
    rank = np.searchsorted(TH,values,side='left')
    for k in range(len(TH)):
        assert np.array_equal(rank>k,values>TH[k])
    examples = np.array([[7,1],[2,1],[15,len(TH)-1],[15,len(TH)-1]],dtype='u1')
    for targets in ([0,0,0,0],[7,2,15,15],[7,0,0,15]):
        assert choose(examples,np.array(targets))==independent(examples,np.array(targets))


def report(out):
    boundaries()
    p,freq,timing = policy_inputs(out)
    owners,group = np.unique(d.owner,return_inverse=True)
    draws = np.random.default_rng(15173).integers(len(owners),size=(10000,len(owners)))
    counts = np.bincount(group)
    denom = counts[draws].sum(1)
    def compare(diff):
        gain = np.bincount(group,weights=diff.mean(0))
        boot = gain[draws].sum(1)/denom
        return dict(mean_total=round(float(diff.sum()/3),3),per_thousand=[
            round(float(v)*1000,4) for v in [diff.mean(),*np.quantile(boot,[.025,.975])]])
    n0 = int((y==0).sum())
    result = dict(n=len(y),owners=len(owners),all_empty_hits=n0,
                  median_cpu_ms={a:costs(timing,a) for a in ARMS},
                  inputs={f.name:digest(f.read_bytes()) for f in
                          [REF/'matched.z.b64',REF/'matched.csv',out/'scores.z.b64',out/'cpu.csv']})
    for c in COSTS:
        values = {}
        scores = {}
        for a in ARMS:
            for k in ('raw','fixed','nested'):
                pred = p[a,k,c]
                spurious = (pred!=0)&(y==0)
                hit = (pred==y)
                active = hit&(y!=0)
                score = hit.astype('i2')-c*spurious
                assert np.array_equal(score-(y==0).astype(int),active.astype(int)-(c+1)*spurious)
                scores[a,k] = score
                row = dict(utility=score.sum(1).tolist(),correct_nonempty=active.sum(1).tolist(),
                           false_send=spurious.sum(1).tolist(),
                           wrong_nonempty=((pred!=0)&(y!=0)&~hit).sum(1).tolist(),
                           mean_gain_over_empty=round(float(score.sum()/3-n0),3))
                if k!='raw':
                    row['minus_raw'] = compare(score-scores[a,'raw'])
                if k=='nested':
                    row['scale_counts'] = dict(freq[a,c])
                    row['minus_fixed'] = compare(score-scores[a,'fixed'])
                values[a+'_'+k] = row
        values['gate4_minus_cold16'] = {k:compare(scores['gate4',k]-scores['cold16',k])
                                        for k in ('raw','fixed','nested')}
        result[str(c)] = values
    return result


if __name__=='__main__':
    out = Path(sys.argv[1]) if len(sys.argv)>1 and sys.argv[1]!='--verify' else HERE
    text = json.dumps(report(out),sort_keys=True,indent=2)+'\n'
    if '--verify' in sys.argv:
        assert text==(out/'results.json').read_text()
        print('OK: 120 outer argmax archives and 120 purged validation decisions')
    else:
        print(text,end='')
