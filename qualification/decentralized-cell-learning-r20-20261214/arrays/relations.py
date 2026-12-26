"""Causal typed retail graph. Only the observed session is eligible as a value source."""
from pathlib import Path
import sys,json,re
from collections import namedtuple
D=Path(__file__).resolve().parent
A=D.parent/'arguments'
if not A.is_dir():A=D.parent/'cand_arguments20'
sys.path.insert(0,str(A))
from guard import Bound
from spans import calls,leaves
from experiment import Counter,split,d,N,np,TOOLS,sha,meta,aggregate,paired,modal
NAMES=('return_delivered_order_items','exchange_delivered_order_items','modify_pending_order_items')
IDS=tuple(TOOLS.index(k) for k in NAMES)
Record=namedtuple('Record','users orders catalogs methods')
User=namedtuple('User','words last')
Order=namedtuple('Order','id status items pay')
Item=namedtuple('Item','id product name options price')
Swap=namedtuple('Swap','id options price available')
WORD=re.compile('[a-z0-9]+')
def words(s):return WORD.findall(s.lower())

def stream(messages):
    history=[];orders={};catalogs={};methods={}
    for row in messages:
        if row['role']=='tool':
            try:v=json.loads(row['content'])
            except ValueError:continue
            if not isinstance(v,dict):continue
            if 'order_id'in v and 'items'in v and 'payment_history'in v:
                items=tuple(Item(x['item_id'],x['product_id'],x['name'],x['options'],x['price']) for x in v['items'])
                pay=tuple(x['payment_method_id'] for x in v['payment_history'])
                orders.pop(v['order_id'],None)
                orders[v['order_id']]=Order(v['order_id'],v['status'],items,pay)
            if 'variants'in v and 'product_id'in v:
                catalogs.pop(v['product_id'],None)
                catalogs[v['product_id']]=tuple(Swap(x['item_id'],x['options'],x['price'],x['available'])
                                          for x in v['variants'].values())
            if 'payment_methods'in v and 'orders'in v:
                methods={x['id']:x['source']for x in v['payment_methods'].values()}
        elif row['role']=='user':
            recent=words(row['content'])
            history+=recent
            yield Record(User(tuple(history),frozenset(recent)),tuple(orders.values()),dict(catalogs),dict(methods))

def events(tau):
    for _,item in sorted(meta['archives'].items()):
        raw=(tau/item['path']).read_bytes()
        assert sha(raw)==item['sha256']
        for sim in json.loads(raw)['simulations']:
            messages=sim['messages']
            barrier=Bound(messages)
            it=stream(barrier)
            snapshots=[]
            for i,m in enumerate(messages):
                if m['role']=='user':
                    barrier.end=i
                    snapshots.append(next(it))
            stripped=[m for m in messages if m['role'] in ('user','tool')]
            assert snapshots==list(stream(stripped))
            yield messages,snapshots

def pos(idx,n):
    return (float(idx==0),float(idx==n-1),idx/max(n-1,1),1/n)
def tokens(t):return tuple(words(str(t)))
class Match:
    def __init__(self,user):
        self.latest=user.last
        self.lookup={}
        for i,w in enumerate(user.words):self.lookup[w]=(i+1)/len(user.words)
        self.keys=self.lookup.keys()
    def __call__(self,seq):
        if not seq:return (0.,)*5
        seen=[self.lookup[k] for k in seq if k in self.lookup]
        return (float(bool(seen)),len(seen)/len(seq),float(len(seen)==len(seq)),
                max(seen,default=0.),sum(w in self.latest for w in seq)/len(seq))

def options(data):
    return [v for val in data.values() for v in tokens(val)]
def union(seq):
    return tuple(dict.fromkeys(seq))
def payment_features(m,order,r):
    rows=[]
    candidates=union((*order.pay,*r.methods))
    for i,p in enumerate(candidates):
        src=r.methods.get(p,'')
        name=tokens(p)
        source=tokens(src)
        via=float(p in order.pay)
        mentioned=tuple(float(w in m.keys)for w in ('original','same','gift','card','paypal','credit','refund'))
        pflags=tuple(float(w in source or w in name)for w in ('gift','credit','paypal'))
        rows.append((p,(1.,via,float(p in r.methods),*pos(i,len(candidates)),*m(source),*m(name),*m(name[-1:]),
                     *(via*x for x in mentioned),*pflags,*(x*y for x in pflags for y in mentioned))))
    return rows

def swap_features(m,item,entries):
    rows=[]
    base=item.options
    by_price=sorted(x.price for x in entries)
    if not entries:return rows
    for i,x in enumerate(entries):
        changed=[k for k in x.options if x.options[k]!=base.get(k)]
        choices=[m(tokens(x.options[k])) for k in changed]
        delta=x.price-item.price
        feats=(1.,float(x.available),float(x.id==item.id),len(changed),float(len(changed)==1),
            *m(tokens(x.id)),*m(options(x.options)),*pos(i,len(entries)),
            *m(options({k:x.options[k]for k in changed})),
            *m(options({k:base[k]for k in changed if k in base})),
            sum(q[2] for q in choices),sum(q[1] for q in choices),
            max((q[3]for q in choices),default=0.),sum(1-q[0]for q in choices),
            float(delta<0),float(delta>0),delta/(1+item.price),
            float(x.price==by_price[0]),float(x.price==by_price[-1]))
        rows.append((x.id,feats))
    return rows

Link=namedtuple('Link','id features members pay')
Member=namedtuple('Member','id features swaps flat')
def graph(r,mute=False,unlinked=False):
    if not r.orders:return ()
    m=Match(User((),frozenset()) if mute else r.users)
    result=[]
    flat=tuple(v for rows in r.catalogs.values() for v in rows)
    for i,order in enumerate(r.orders):
        if not order.items:continue
        n=len(order.items)
        names=[m(tokens(v.name))for v in order.items]
        product=list(r.catalogs)
        statuses=tuple(float(flag in words(order.status))for flag in ('pending','delivered','cancelled','requested'))
        votes=[float(x.product in r.catalogs) for x in order.items]
        matches=[v[2]for v in names]
        common=(1.,*pos(i,len(r.orders)),*m(tokens(order.id)),*statuses,n,sum(votes),sum(matches),
                max(votes),max(matches),sum(votes)/n,sum(matches)/n,float('all'in m.keys),float('both'in m.keys))
        members=[]
        for j,x in enumerate(order.items):
            linked=r.catalogs.get(x.product,())
            place=pos(product.index(x.product),len(product)) if linked else (0.,)*4
            vf=(1.,*pos(j,n),n,votes[j],*place,*names[j],*m(options(x.options)),*m(tokens(x.id)),*m(tokens(x.product)),
                votes[j]*matches[j],sum(matches),sum(votes),float('all'in m.keys),float('both'in m.keys),
                votes[j]*sum(votes),matches[j]*sum(matches),*statuses)
            members.append(Member(x.id,vf,swap_features(m,x,linked),swap_features(m,x,flat) if unlinked else None))
        result.append(Link(order.id,common,members,payment_features(m,order,r)))
    return result
