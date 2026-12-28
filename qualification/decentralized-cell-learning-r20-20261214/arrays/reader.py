"""Independent ridge sufficient statistics for one visible prefix and one training fold."""
from relations import *

def answer(row):
    if not row or row[0] not in NAMES:return None
    out={}
    for path,v in row[1]:
        if len(path)==1:out[path[0]]=json.loads(v)
        else:
            assert len(path)==2 and type(path[1])==int and path[1]==len(out.get(path[0],[]))
            out.setdefault(path[0],[]).append(json.loads(v))
    assert tuple(leaves(out))==row[1]
    return out

def template(label):
    return tuple(sorted((k,type(v)==list)for k,v in label.items()))
ONE=(('item_ids',True),('order_id',False),('payment_method_id',False))
TWO=tuple(sorted((*ONE,('new_item_ids',True))))
def examples(graph,y,pair):
    old=y.get('item_ids',[]);new=y.get('new_item_ids',[])
    for order in graph:
        right=order.id==y['order_id']
        yield 'order',order.features,int(right)
        for p,f in order.pay:yield 'pay',f,int(p==y['payment_method_id'])
        for item in order.members:
            used=right and item.id in old
            yield 'member',item.features,int(used)
            if used:
                i=old.index(item.id)
                yield 'rank',item.features,i/max(len(old)-1,1)
                if pair and i<len(new):
                    for p,f in item.swaps:yield 'swap',f,int(p==new[i])

def fit(rows,graphs,labels):
    schema=modal([template(labels[i]) for i in rows])
    if schema not in (ONE,TWO):return None
    keep=[i for i in rows if template(labels[i])==schema]
    length=modal([len(labels[i]['item_ids']) for i in keep])
    arrays={}
    for i in keep:
        for role,f,y in examples(graphs[i],labels[i],schema==TWO):
            x,values=arrays.setdefault(role,([],[]));x.append(f);values.append(y)
    weights={}
    for role,(x,y) in arrays.items():
        z=np.asarray(x,dtype=float)
        weights[role]=np.linalg.solve(z.T@z+np.eye(z.shape[1]),z.T@np.array(y))
    return schema==TWO,length,weights

def choose(rows,w):
    if not rows or w is None:return None
    return rows[int(np.argmax(np.asarray([f for _,f in rows])@w))][0]

def propose(model,graph,mode='full'):
    if not model or not graph:return None
    two,length,weights=model
    order=choose([(o,o.features) for o in graph],weights.get('order'))
    if order is None or 'member' not in weights:return None
    payment=choose(order.pay,weights.get('pay'))
    if payment is None:return None
    features=np.asarray([item.features for item in order.members])
    score=features@weights['member']
    take=length if mode=='fixed' else max(1,int((score>.5).sum()))
    selected=sorted(np.argsort(-score,kind='stable')[:take])
    if mode!='preserve' and 'rank' in weights:
        rank=features@weights['rank']
        selected.sort(key=lambda j:rank[j])
    picked=[order.members[j]for j in selected]
    out=dict(order_id=order.id,payment_method_id=payment,item_ids=[a.id for a in picked])
    if two:
        new=[choose(a.flat if mode=='flat' else a.swaps,weights.get('swap'))for a in picked]
        if None in new:return None
        out['new_item_ids']=new
    return out

def covered(graph,y):
    # Retain multiplicity and require a distinct old position for every pair.
    from scipy.optimize import linear_sum_assignment
    old=y['item_ids']
    new=y.get('new_item_ids')
    if not old or (new is not None and len(new)!=len(old)):return False
    for order in graph:
        if order.id!=y['order_id'] or not any(y['payment_method_id']==k for k,_ in order.pay):continue
        if len(old)>len(order.members):continue
        compatible=np.array([[int(v==a.id and (new is None or any(p==new[i]for p,_ in a.swaps)))
                     for a in order.members]for i,v in enumerate(old)])
        idx=linear_sum_assignment(-compatible)
        if compatible[idx].sum()==len(old):return True
    return False

def measures(y,h):
    if h is None:return Counter()
    a,b=y['item_ids'],h['item_ids']
    c,e=y.get('new_item_ids'),h.get('new_item_ids')
    base=h['order_id']==y['order_id'] and h['payment_method_id']==y['payment_method_id']
    named=template(y)==template(h)
    members=Counter(a)==Counter(b)
    new=named and (c is None or Counter(c)==Counter(e))
    plain=members and new and base
    pairs=plain and (c is None or (len(a)==len(c) and Counter(zip(a,c))==Counter(zip(b,e))))
    exact=tuple(leaves(y))==tuple(leaves(h))
    assert not exact or pairs
    return Counter(proposed=1,order=int(h['order_id']==y['order_id']),pay=int(h['payment_method_id']==y['payment_method_id']),
        length=int(len(a)==len(b)),members=int(members),member_order=int(a==b),exact=int(exact),
        bags=int(plain),pairs=int(pairs),new_members=int(new and c is not None))
