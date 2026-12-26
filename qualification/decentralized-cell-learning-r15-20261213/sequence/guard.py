"""Apply legality checks before state changes, or decode from locally learned run dictionaries."""
from run import *
from itertools import groupby

def valid(m,t):
    if not t:return True
    k=CODE[t]
    if k=='?':return False
    if k in 'EOCPNL' and m.dom=='R':return False
    if k in 'RBDH' and m.dom=='O':return False
    return any(v not in m.used[k] for v in m.items(k))

def choose(m,z,hard):
    if hard:
        t=int(z.argmax())
        return t if valid(m,t) else 0
    return next(int(a) for a in np.argsort(-z,kind='stable') if valid(m,int(a)))

def constrained(rows,z0,models,kind,hard,wait):
    for j,m in windows(rows):
        z=z0[j].copy()
        z[0]*=wait
        calls=[]
        while len(calls)<LIMIT:
            t=choose(m,z,hard)
            if not t:break
            calls.append(m.enter(t))
            if t not in models or kind=='once':break
            _,local,full=models[t]
            if kind=='local':
                z=base[j]@local
            else:
                z=np.concatenate((base[j],m.context()))@full
        assert all(a is not None for _,a in calls)
        yield j,calls

def word(s):
    if any(CODE[t]=='?' for t in s):return None
    return tuple(t if len(list(g))==1 else -t for t,g in groupby(s))

def train_dict(rows,test,model):
    words=[word(seq[j]) for j in rows]
    vocab=sorted(set(words)-{None})
    assert vocab
    target=np.zeros((len(rows),len(vocab)))
    index={v:k for k,v in enumerate(vocab)}
    for p,v in enumerate(words):
        if v is not None:target[p,index[v]]=1.
    out=np.zeros((len(test),len(vocab)))
    for dom,(ids,_) in enumerate(model):
        tr=w.X[rows,47]==dom
        te=w.X[test,47]==dom
        u=w.feat(w.X[rows[tr]],ids)
        h=w.ridge(u.T@u,u.T@target[tr])
        out[te]=w.feat(w.X[test[te]],ids)@h
    return vocab,out

def dispatch(rows,vocab,scores,weight):
    codes=np.array([abs(v[0]) if v else 0 for v in vocab])
    for i,(j,m) in enumerate(windows(rows)):
        assert j==rows[i]
        z=scores[i].copy()
        z[codes==0]*=weight
        p=next(vocab[k] for k in np.argsort(-z,kind='stable') if valid(m,int(codes[k])))
        calls=[]
        for a in p:
            t=abs(a)
            if not valid(m,t) or len(calls)>=LIMIT:break
            calls.append(m.enter(t))
            if a<0:
                while valid(m,t) and len(calls)<LIMIT:
                    calls.append(m.enter(t))
        assert all(v is not None for _,v in calls)
        yield j,calls

def trial():
    a=defaultdict(lambda:np.zeros((N,len(KEYS)),int))
    counts=[]
    for f,groups,test in w.splits(True):
        tr=np.sort(np.concatenate(groups))
        seen={seq[z] for z in tr}
        def save(name,pred,s):
            for j,calls in pred:
                a[name][j]=score(j,calls,s)
        angles=[.5,.75,1.,1.25,1.5,2.]
        shards=[]
        row={}
        for arm,rows in [('pool',tr)]+[('source'+str(i),tr[w.source[tr]==s]) for i,s in enumerate(sorted(set(w.source[tr])))]:
            first=w.rebuild(rows)
            heads=train_dict(rows,test,first)
            row[arm]=len(heads[0])
            if arm!='pool':
                shards.append(heads)
                save(arm,dispatch(test,*heads,1.),{seq[j] for j in rows})
                continue
            z0=np.zeros((N,27))
            z0[test]=w.scores(first,test)
            models=fit(rows)
            for kind in ('once','local','state'):
                save('stop_'+kind,constrained(test,z0,models,kind,True,1.),seen)
            for weight in angles:
                save('valid_'+str(weight),constrained(test,z0,models,'state',False,weight),seen)
                save('runs_'+str(weight),dispatch(test,*heads,weight),seen)
            union=heads[0]
        assert sorted({u for voc,_ in shards for u in voc})==union
        avg=np.zeros((len(test),len(union)))
        for voc,out in shards:
            avg[:,[union.index(u) for u in voc]]+=out/3
        save('state',dispatch(test,union,avg,1.),seen)
        counts.append(row)
        print(f,file=sys.stderr,flush=True)
    assert all((v[:,0]==1).all() and (v[:,14]==0).all() for v in a.values())
    out=report(a)
    out['rename']={'state':'independent_run_average'}
    out['dictionary']=counts
    return out

if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable assertions')
    print(json.dumps(trial(),sort_keys=True,indent=2))
