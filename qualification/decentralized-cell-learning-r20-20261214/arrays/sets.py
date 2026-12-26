"""Group-centered ridge rankers over whole visible subsets and replacement options."""
from run import *
from itertools import combinations
from functools import lru_cache
from math import sqrt
Choice=namedtuple('Choice','order positions x')
MODES2=('base','group','swap','both','stock')
def subsets(n):
    for k in (range(1,n+1) if n<=8 else [1,n]):
        yield from combinations(range(n),k)

def generate(snapshot,graph,two):
    user=snapshot.users
    lookup=Match(user)
    cues=tuple(float(k in lookup.keys)for k in ('all','both','everything','remaining','only','except','other','every'))
    numbers=('zero','one','two','three','four','five','six','seven','eight')
    flags=tuple(float(k in lookup.keys or str(i)in lookup.keys)for i,k in enumerate(numbers))
    by_id={o.id:o for o in snapshot.orders}
    out=[]
    for order in graph:
        if not order.pay:continue
        items=by_id[order.id].items
        n=len(items)
        f=[]
        for item in items:
            name=lookup(tokens(item.name));attr=lookup(options(item.options))
            direct=lookup(tokens(item.id))[2]
            related=float(item.product in snapshot.catalogs)
            f.append((name[0],name[1],name[2],name[3],name[4],attr[0],attr[1],attr[3],attr[4],direct,related,
                      related*name[2],float(item.product==next(reversed(snapshot.catalogs),None))))
        totals=tuple(map(sum,zip(*f)))
        for ix in subsets(n):
            if two and any(not order.members[j].swaps for j in ix):continue
            m=len(ix)
            selected=tuple(map(sum,zip(*(f[j]for j in ix))))
            excluded=tuple(a-b for a,b in zip(totals,selected))
            whole=float(m==n)
            singleton=float(m==1)
            q=(m,m/n,whole,singleton,float(m==2),float(m==n-1),
               flags[m]if m<len(flags)else 0.,flags[n]if n<len(flags)else 0.)
            details=tuple(z for k in [0,2,9,10,11] for z in
                     (float(selected[k]==m),float(excluded[k]==0),float(selected[k]==m and excluded[k]==0)))
            features=(*order.features,*q,*selected,*excluded,*(v/m for v in selected),
                *(v/max(1,n-m)for v in excluded),*details,*(c*u for c in cues for u in q[:5]))
            out.append(Choice(order,ix,features))
    return out

def centered(x,y):
    a=np.array(x,dtype=float);b=np.array(y,dtype=float)
    return (a-a.mean(0))/sqrt(len(a)),(b-b.mean())/sqrt(len(a))

def ridge(blocks):
    if not blocks:return None
    a,b=map(np.concatenate,zip(*blocks))
    return np.linalg.solve(a.T@a+np.eye(a.shape[1]),a.T@b)

def learn_sets(rows,graphs,labels,menus,basic):
    two=basic[0]
    groups=[];options=[]
    for i in rows:
        y=labels[i]
        if template(y)!=(TWO if two else ONE):continue
        pool=menus(i,two)
        required=Counter(y['item_ids'])
        if len(pool)>1:
            truth=[int(c.order.id==y['order_id'] and Counter(c.order.members[j].id for j in c.positions)==required)
                    for c in pool]
            groups.append(centered([c.x for c in pool],truth))
        if two:
            for order in graphs[i]:
                if order.id!=y['order_id']:continue
                for item in order.members:
                    if item.id not in required or len(item.swaps)<2:continue
                    j=y['item_ids'].index(item.id)
                    if j>=len(y['new_item_ids']):continue
                    x,v=zip(*[(features,int(k==y['new_item_ids'][j]))for k,features in item.swaps])
                    options.append(centered(x,v))
    return ridge(groups),ridge(options)

def infer(basic,ratings,graph,pool,mode):
    if mode=='base':return propose(basic,graph)
    two,_,w=basic
    group,swapper=ratings
    if mode=='swap':
        rule=dict(w)
        if swapper is not None:rule['swap']=swapper
        return propose((two,basic[1],rule),graph)
    if not pool or group is None:return None
    c=choose([(c,c.x)for c in pool],group)
    pay=choose(c.order.pay,w.get('pay'))
    if pay is None:return None
    picked=[c.order.members[j]for j in c.positions]
    if 'rank'in w:picked.sort(key=lambda a:a.features@w['rank'])
    result=dict(order_id=c.order.id,payment_method_id=pay,item_ids=[a.id for a in picked])
    if two:
        use=w.get('swap')if mode=='group' or swapper is None else swapper
        new=[]
        for item in picked:
            options=item.swaps
            if mode=='stock':options=[(k,x)for k,x in options if x[1] and not x[2]]
            value=choose(options,use)
            if value is None:return None
            new.append(value)
        result['new_item_ids']=new
    return result

def audit_sets(tau,folds):
    mask,tefold,pred=folds
    snapshots=[];labels=[]
    for messages,frames in events(tau):
        snapshots.extend(frames[:-1])
        for row in calls(messages)[:-1]:
            assert TOOLS[d.y[len(labels)]]==(row[0] if row else '')
            labels.append(answer(row))
    assert len(labels)==len(snapshots)==N
    graphs={i:graph(snapshots[i])for i in np.flatnonzero((np.isin(d.y,IDS)&mask.any(0))|np.isin(pred,IDS))}
    print('graphs ready',file=sys.stderr,flush=True)
    @lru_cache(None)
    def menus(i,two):return generate(snapshots[i],graphs[i],two)
    previous=json.loads((D/'results.json').read_bytes())
    logs=[];hits={k:np.zeros(N,bool) for k in MODES2}
    for f in range(20):
        tr=np.flatnonzero(mask[f]);te=np.flatnonzero(tefold==f)
        records={k:{name:Counter() for name in MODES2} for k in ('all','multiple','paired','route')}
        outputs={};lengths={}
        for cls in IDS:
            rows=tr[d.y[tr]==cls]
            basic=fit(rows,graphs,labels)
            lengths[cls]={len(labels[j]['item_ids'])for j in rows}
            models=learn_sets(rows,graphs,labels,menus,basic)
            for i in te[pred[te]==cls]:
                pool=menus(i,basic[0])
                outputs[i]={mode:infer(basic,models,graphs[i],pool,mode)for mode in MODES2}
        for i in te:
            y=labels[i];t=d.y[i]
            for mode in MODES2:
                out=outputs[i][mode]if i in outputs else None
                records['route'][mode].update(proposed=int(out is not None),wrong=int(out is not None and t!=pred[i]),
                                              waiting=int(out is not None and t==0))
                if t not in IDS:continue
                row=out if t==pred[i] else None
                stats=measures(y,row)
                hits[mode][i]=stats['exact']
                if stats['exact']:assert covered(graphs[i],y)
                r={k:stats[k]for k in METRICS}
                r.update(new_length=int(stats['exact'] and len(y['item_ids'])not in lengths[t]))
                records['all'][mode].update(r)
                if len(y['item_ids'])>1:records['multiple'][mode].update(r)
                if 'new_item_ids'in y:records['paired'][mode].update(r)
        for k in ('all','paired','multiple'):
            assert all(records[k]['base'][m]==previous['folds'][f][k][m] for m in METRICS)
        logs.append(records)
        print(f,file=sys.stderr,flush=True)
    return dict(folds=logs,totals=aggregate(logs),source=[aggregate(logs[i:i+5])for i in range(0,20,5)],
            comparisons={k:paired(hits['base'],hits[k])for k in MODES2[1:]},
            pins={p:sha((D/p).read_bytes())for p in ('sets.py','sets.md','results.json')})
if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    root=Path(sys.argv[1])
    print(json.dumps(audit_sets(root,split(root)),sort_keys=True,indent=2))
