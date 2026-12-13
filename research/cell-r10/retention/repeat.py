"""Fresh, non-overlapping test records. Same q as shift, plus lexical contrast."""
from shift import *
from sklearn.feature_extraction.text import CountVectorizer
from sklearn.naive_bayes import ComplementNB

def batch(cl,repo):
    train,valid,primary=prepare(cl,repo)
    all_rows=read(cl,'train',True)
    orig=load(cl,'data_full',FULL)
    seen=set()
    for k in vocabulary(cl):
        a=[t for t,c in orig['train'] if c==k]
        seen.update(map(norm,random.Random(321).sample(a,2)))
        if k in EXPOSED:
            seen.update(map(norm,random.Random(449).sample(a,12)))
    held=set()
    for k in vocabulary(cl):
        a=sorted([t for t,c in all_rows if c==k and t not in seen],key=key)
        held.update(a[36:66])
    assert len(held)==4500
    train=[(t,k,g)for t,k,g in train if g!='known']
    train.extend((t,k,'known')for t,k in all_rows if t not in held and k!='oos')
    test=[(t,k,'known')for t,k in all_rows if t in held]
    blocked=set(read(cl,'extra'))|{norm(s)for v in orig.values()for s,k in v}
    pool=defaultdict(set)
    for source in SOURCE:
        for fold in ('train','valid','test'):
            def rows(file):
                target=ALT+':Datasets/'+source+'/'+fold+'/'+file
                return subprocess.check_output(['git','-C',repo,'show',target],text=True).splitlines()
            for s,k in zip(rows('seq.in'),rows('label'),strict=True):
                s=norm(s)
                if s and s not in blocked:
                    pool[s].add((source,k))
    for src,(_,q) in SOURCE.items():
        candidates=sorted([t for t,m in pool.items() if len(m)==1 and next(iter(m))[0]==src and next(iter(m))[1] in q.split()],key=key)
        test.extend((t,'oos',src)for t in candidates[283:283+(334 if src=='HWU64'else 333)])
    assert len(test)==5500 and len({s for s,t,g in test+train+valid})==len(test+train+valid)
    assert not {t for t,k,g in test}&({t for t,k,g in primary}|seen)
    return [sorted(v,key=lambda r:uid(r[0]))for v in (train,valid,test)]

def lexical(tr,y):
    vec=CountVectorizer(ngram_range=(1,2),binary=True)
    nb=ComplementNB(alpha=1.).fit(vec.fit_transform(tr),np.asarray(y)!='oos')
    def score(rows):
        data=vec.transform(rows)
        d=nb.predict_log_proba(data)
        return ((d[:,1]-d[:,0])/np.sqrt(np.maximum(1,data.getnnz(axis=1))))[:,None]
    return score

def run(cl,repo):
    train,valid,test=batch(cl,repo)
    tr,y,_=zip(*train); va,val,_=zip(*valid)
    text=np.array([s for s,k,g in test])
    known=np.array(val)!='oos'
    fit=(~known)|np.array([int(uid(t)[-1],16)%2==0 for t in va])
    dev=~fit
    (base,_),(target,pred),memory,review=features(tr,y,va,text)
    def learn(x):
        return make_pipeline(StandardScaler(),LogisticRegression(C=1,class_weight='balanced',random_state=19,max_iter=500)).fit(x[fit],known[fit].astype(int))
    fast=learn(base)
    a=fast.decision_function(base); b=fast.decision_function(target)
    auto=b<cut(a,dev,.005)
    candidate=np.flatnonzero(~auto)
    queue=candidate[np.argsort(b[candidate],kind='stable')[:COST]]
    assert len(queue)==COST
    support=np.hstack([base,memory()])
    query=np.hstack([target[queue],review(queue)])
    nb=lexical(tr,y)
    keep={'fast':auto}
    for k,devx,revx in [('repeat',support,query),('contrast',np.hstack([support,nb(va)]),np.hstack([query,nb(text[queue])]))]:
        audit=learn(devx)
        reject=auto.copy()
        reject[queue]=audit.decision_function(revx)<cut(audit.decision_function(devx),dev,.01)
        keep[k]=reject
    labels=np.array([t for s,t,g in test])
    src=np.array([g for s,t,g in test])
    oracle=auto.copy()
    oracle[queue]=labels[queue]=='oos'
    keep['oracle']=oracle
    outcome={}
    for k,mask in keep.items():
        counts=Counter(labels[mask])
        bad={str(t):n for t,n in counts.items()if t!='oos'and n>3}
        misses=1000-counts['oos']
        outcome[k]=dict(violations=bad,missed=misses,known_false=int(mask.sum())-counts['oos'],
            worst=max([0]+[v for t,v in counts.items()if t!='oos']),
            unknown_missed_by_source=dict(Counter(map(str,src[(~mask)&(labels=='oos')]))),
            lost=int((mask&(labels==pred)).sum()),goal=not bad and misses<=248,
            queries=0 if k=='fast'else COST)
    fields=['label','total','paid']+list(keep)
    lines=[','.join(fields)]
    for t in sorted(set(labels)):
        group=labels==t
        rec=[t,str(group.sum()),str(group[queue].sum())]+[str((group&mask).sum())for mask in keep.values()]
        lines.append(','.join(rec))
    files={'repeat.csv':'\n'.join(lines)+'\n','repeat.json':json.dumps(dict(test=uid(''.join(uid(t)for t in text)),outcome=outcome),sort_keys=True,indent=2)+'\n'}
    for k,data in files.items():
        path=HERE/k
        if '--init' in sys.argv and not path.exists():
            path.write_text(data)
        else:
            assert path.read_text()==data
    print(files['repeat.json'])

if __name__=='__main__':
    run(*sys.argv[1:3])
