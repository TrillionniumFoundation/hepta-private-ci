"""First tool and exact typed parameters. Evaluation on public simulations only."""
from folds import D,R,Path,np,d,sys,TOOLS,N,json,hashlib,split
from spans import calls,visible,canonical
from collections import defaultdict,Counter
from fractions import Fraction
from prefix import meta,sha

METHODS=('modal','slots','now','users','full','cut')
BANDS=('all','unseen','new_value','combination','new_shape','single','multi','arrays','no_fields')
def key(row):return tuple(p for p,v in row)

def load(tau):
    rows=[];targets=[];pool={};names=set()
    def intern(value):return pool.setdefault(value,len(pool)+1)
    def process(sim):
        answers=calls(sim)
        for obs,gold in zip(visible(sim),answers,strict=True):
            if gold is None:continue
            candidates={str(i)+k:intern(v) for i,p in enumerate(obs) for k,v in p.items()}
            names.update(candidates)
            rows.append(candidates)
            if gold:
                assert TOOLS[int(d.y[len(targets)])]==gold[0]
                targets.append(tuple((p,intern(v))for p,v in gold[1]))
            else:
                assert d.y[len(targets)]==0
                targets.append(None)
    for tag,item in sorted(meta['archives'].items()):
        raw=(tau/item['path']).read_bytes()
        assert sha(raw)==item['sha256']
        for sim in json.loads(raw)['simulations']:process(sim['messages'])
    assert len(rows)==len(targets)==N
    names=sorted(names)
    idx={k:j for j,k in enumerate(names)}
    x=np.zeros((N,len(names)),np.int32)
    for i,v in enumerate(rows):
        for k,value in v.items():x[i,idx[k]]=value
    groups=np.array([int(k[0])for k in names])
    return x,groups,targets

def modal(v):return Counter(v).most_common(1)[0][0]

def rules(x,y):
    # Exact rational ordering with 3 supporting hits before a selector can fire.
    count=np.count_nonzero(x,axis=0)
    hit=(x==np.asarray(y)[:,None]).sum(0)
    base=modal(y)
    rank=[(Fraction(1+y.count(base),2+len(y)),len(y),-1)]
    for j in np.flatnonzero(hit>=3):
        rank.append((Fraction(int(hit[j])+1,int(count[j])+2),int(count[j]),int(j)))
    keys=sorted(rank,key=lambda z:(-z[0],-z[1],z[2]))
    order=[v[2]for v in keys]
    return base,order[:order.index(-1)]

def extract(x,groups,train,targets):
    labels=[targets[j]for j in train]
    common=modal(labels)
    shape=modal([key(row) for row in labels])
    support=[j for j in train if key(targets[j])==shape]
    model=[]
    active=x[support]
    for i,path in enumerate(shape):
        y=[targets[j][i][1]for j in support]
        constant,order=rules(active,y)
        model.append((path,constant,order))
    def solve(vec,mode):
        if mode=='modal':return common
        out=[]
        for path,base,order in model:
            value=base
            if mode!='slots':
                for j in order:
                    if groups[j]==2 and mode!='full':continue
                    if groups[j]==1 and mode=='now':continue
                    if vec[j]:
                        value=int(vec[j]);break
            out.append((path,value))
        return tuple(out)
    return solve

def paired(before,after):
    _,ids=np.unique(d.owner,return_inverse=True)
    delta=after.astype(int)-before.astype(int)
    values=np.bincount(ids,weights=delta)
    sizes=np.bincount(ids)
    draw=np.random.default_rng(20261215).integers(len(sizes),size=(10000,len(sizes)))
    pp=100*values[draw].sum(1)/sizes[draw].sum(1)
    return dict(gain=int(sum(delta>0)),loss=int(sum(delta<0)),better=int(sum(values>0)),
        worse=int(sum(values<0)),ties=int(sum(values==0)),pp=np.quantile(pp,[.025,.975]).round(5).tolist())

def fit(x,groups,targets,train,te,pred):
    answers={k:{}for k in METHODS}
    for tool in range(1,len(TOOLS)):
        rows=train[d.y[train]==tool]
        test=te[pred[te]==tool]
        if not len(rows):continue
        fn=extract(x,groups,rows,targets)
        for j in test:
            for m in METHODS:
                if m=='cut':
                    v=x[j].copy();v[groups==2]=0
                    ans=fn(v,'full')
                else:ans=fn(x[j],m)
                answers[m][j]=ans
    # Ranking is per candidate; removing a channel commutes with reranking the survivors.
    assert answers['users']==answers['cut']
    return answers

def evaluate(x,groups,targets,train,te,pred,answers,hits):
    seen=defaultdict(set);shapes=defaultdict(set);known=defaultdict(set)
    for i in train:
        if d.y[i]==0:continue
        y=targets[i];t=int(d.y[i])
        seen[t].add(y);shapes[t].add(key(y))
        for path,v in y:known[t,path].add(v)
    rows={k:Counter()for k in BANDS}
    waiting=Counter();entries=Counter()
    for i in te:
        t=int(d.y[i])
        if not t:
            waiting.update(n=1,correct=int(pred[i]==0),false=int(pred[i]!=0))
            for m in METHODS:hits[m][i]=not pred[i]
            continue
        y=targets[i];paths=key(y)
        empty=paths==((),)
        cats=['all',('no_fields' if empty else ('single' if len(y)==1 else 'multi'))]
        if any(type(item)==int for p in paths for item in p):cats.append('arrays')
        unseen=y not in seen[t]
        new=any(v not in known[t,p] for p,v in y)
        if unseen:cats.append('unseen')
        if new:cats.append('new_value')
        if paths not in shapes[t]:cats.append('new_shape')
        elif unseen and not new:cats.append('combination')
        features=[set(x[i,groups<=s]) for s in range(3)]
        hit=pred[i]==t
        counts=dict(n=1,matched_name=int(hit))
        if not empty:
            for p,v in y:
                fresh=v not in known[t,p]
                entries.update(n=1,new=int(fresh),cover=int(v in features[2]),
                               new_cover=int(fresh and v in features[2]))
            for h,name in zip(features,('now_cover','users_cover','full_cover')):
                possible=all(v in h for p,v in y)
                counts[name]=int(possible)
                counts[name+'_matched']=int(possible and hit)
        possible=paths in shapes[t] and all(v in features[2] or v in known[t,p] for p,v in y)
        counts['ceiling']=int(hit and possible)
        for m in METHODS:
            correct=hit and answers[m].get(i)==y
            assert not correct or possible
            assert not (m=='modal' and unseen and correct)
            hits[m][i]=correct
            counts[m]=int(correct)
        for c in cats:rows[c].update(counts)
    return dict(wait=waiting,bands=rows,leaves=entries)

def aggregate(recs):
    if not isinstance(recs[0],dict):return sum(recs)
    return {k:aggregate([v.get(k,0) for v in recs]) for k in sorted(set().union(*[set(v)for v in recs]))}

def run(tau,folds):
    trmask,tefold,pred=folds
    x,groups,targets=load(tau)
    logs=[]
    hits={k:np.zeros(N,bool)for k in METHODS}
    for f in range(20):
        tr=np.flatnonzero(trmask[f]);te=np.flatnonzero(tefold==f)
        assert not np.intersect1d(d.owner[tr],d.owner[te]).size
        assert not np.intersect1d(d.source[tr],d.source[te]).size
        answers=fit(x,groups,targets,tr,te,pred)
        logs.append(evaluate(x,groups,targets,tr,te,pred,answers,hits))
        print(f,file=sys.stderr,flush=True)
    total=aggregate(logs)
    assert total['wait']['correct']+total['bands']['all']['matched_name']==11298
    for k in METHODS:assert int(sum(hits[k]))==total['wait']['correct']+total['bands']['all'][k]
    pins=[D/s for s in ('folds.py','design.md','spans.py','experiment.py')]+[R/'sequence/train.py',R/'views/words.py',R/'views/prefix.py']
    return dict(folds=logs,totals=total,teacher_groups=[aggregate(logs[i:i+5])for i in range(0,20,5)],
        contrast={k:paired(hits[k],hits['full'])for k in METHODS if k!='full'},
        pins={p.name:sha(p.read_bytes()) for p in pins})

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    tau=Path(sys.argv[1])
    print(json.dumps(run(tau,split(tau)),sort_keys=True,indent=2))
