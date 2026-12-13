"""Third disjoint batch. Disclose 549 historical negatives as supervision, not free reviews."""
from repeat import *

def prepare3(cl,repo):
    train,valid,first=prepare(cl,repo)
    # Prior supervised negatives and known examples available before this batch.
    known=read(cl,'train',True)
    full=load(cl,'data_full',FULL)
    display=set()
    held=set()
    for c in vocabulary(cl):
        a=[t for t,k in full['train']if k==c]
        display.update(map(norm,random.Random(321).sample(a,2)))
        if c in EXPOSED:
            display.update(map(norm,random.Random(449).sample(a,12)))
        remaining=sorted([s for s,k in known if k==c and s not in display],key=key)[66:]
        supplement=sorted([s for s,k,g in valid if k==c],key=key)
        held.update((remaining+supplement)[:30])
    assert len(held)==4500
    train=[r for r in train if r[2]!='known']+[(s,k,'known')for s,k in known if k!='oos' and s not in held]
    test=[(s,k,'known')for s,k in known+read(cl,'val',True) if s in held]
    valid=[r for r in valid if r[0] not in held]
    ignored={norm(s)for v in full.values()for s,k in v}|set(read(cl,'extra'))
    pool=defaultdict(set)
    for src in SOURCE:
        for f in ('train','valid','test'):
            def rows(file):
                return subprocess.check_output(['git','-C',repo,'show',f'{ALT}:Datasets/{src}/{f}/{file}'],text=True).splitlines()
            for s,k in zip(rows('seq.in'),rows('label'),strict=True):
                if norm(s) and norm(s)not in ignored:
                    pool[norm(s)].add((src,k))
    aux=[];dev=[]
    for src,(_,q) in SOURCE.items():
        a=sorted([s for s,v in pool.items()if len(v)==1 and next(iter(v))[0]==src and next(iter(v))[1]in q.split()],key=key)
        n=334 if src=='HWU64' else 333
        test.extend((s,'oos',src)for s in a[283+n:283+2*n])
        aux.extend((s,'oos',src)for s in a[:150])
        dev.extend((s,'oos',src)for s in a[150:183])
    assert len(aux)+len(dev)==549 and {s for s,k,g in aux+dev}<={s for s,k,g in first}
    assert len(test)==5500
    allrows=train+valid+test+aux+dev
    assert len({s for s,k,g in allrows})==len(allrows)
    assert not {s for s,k,g in test}&{s for s,k,g in first}
    return train,valid,test,aux,dev

def go(cl,repo):
    train,valid,test,aux,dev=prepare3(cl,repo)
    test.sort(key=lambda r:uid(r[0]))
    te=np.array([s for s,t,g in test])
    masks={};models={}
    for mode,x,y in [('cold',train,valid),('updated',train+aux,valid+dev)]:
        tx,lab,_=zip(*sorted(x,key=lambda r:uid(r[0])))
        vx,vl,_=zip(*sorted(y,key=lambda r:uid(r[0])))
        known=np.asarray(vl)!='oos'
        fit=(~known)|np.array([int(uid(t)[-1],16)%2==0 for t in vx])
        (a,_),(b,pred),_,_=features(tx,lab,vx,te)
        reg=make_pipeline(StandardScaler(),LogisticRegression(C=1,class_weight='balanced',random_state=19,max_iter=500)).fit(a[fit],known[fit].astype(int))
        masks[mode]=reg.decision_function(b)<cut(reg.decision_function(a),~fit,.005)
        models[mode]=pred
    lab=np.array([t for s,t,g in test])
    src=np.array([g for s,t,g in test])
    outcome={}
    for k,mask in masks.items():
        counts=Counter(lab[mask])
        bad={str(t):n for t,n in counts.items()if t!='oos'and n>3}
        miss=1000-counts['oos']
        outcome[k]=dict(missed=miss,known_false=int(mask.sum())-counts['oos'],violations=bad,
            worst=max([0]+[v for t,v in counts.items()if t!='oos']),
            unknown_missed_by_source=dict(Counter(map(str,src[(~mask)&(lab=='oos')]))),
            lost=int((mask&(lab==models[k])).sum()),history_labels=549 if k=='updated'else 0,
            batch_queries=0,goal=miss<=248 and not bad)
    rows=['label,total,cold,updated']
    for label in sorted(set(lab)):
        group=lab==label
        rows.append(','.join([label,str(group.sum())]+[str((group&v).sum())for v in masks.values()]))
    out={'adapt.csv':'\n'.join(rows)+'\n','adapt.json':json.dumps(dict(test=uid(''.join(uid(s)for s in te)),outcome=outcome),indent=2,sort_keys=True)+'\n'}
    for k,v in out.items():
        dst=HERE/k
        if '--init' in sys.argv and not dst.exists():
            dst.write_text(v)
        else:
            assert dst.read_text()==v
    print(out['adapt.json'])
if __name__=='__main__':
    go(*sys.argv[1:3])
