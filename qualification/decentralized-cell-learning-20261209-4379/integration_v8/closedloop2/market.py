"""Synthetic, typed, read-only enquiry world and independent raw-table oracle."""
from collections import namedtuple,defaultdict
from fractions import Fraction
from hashlib import sha256
from pathlib import Path
import json,sys
HERE=Path(__file__).resolve().parent
ROOT=HERE.parent/'closedloop'
check_files={
 'retail_world.py':'7bd8cb5960a9aff8df6745bcff8e521dadecf7ce32b8a0fd7e59c658519af064',
 'REPORT.json':'eb1547b8584134694990371c1b9406e322600814bb2c2ea8a884cca701130855'}
for filename,h in check_files.items():assert sha256((ROOT/filename).read_bytes()).hexdigest()==h
sys.path.insert(0,str(ROOT))
from retail_world import FILTERS,STATUS,catalog,splits,cents,modules,Choice,State,issue,profile,check,gitfile

BUDGETS=(25,50,100)
Quote=namedtuple('Quote','product item amount')
Request=namedtuple('Request','status percentile cap lines quantities line_order')
Gold=namedtuple('Gold','status cap candidates labels prices receipt')
Outcome=namedtuple('Outcome','answer status consulted calls')
Collection=namedtuple('Collection','public prefix requests')


def tok(k):
    # Stable across profiles, opaque to the policy. Nothing is exported.
    return sha256(('product:'+k).encode()).hexdigest()


def sku(p,j):
    return sha256(('variant:'+p+'|'+j).encode()).hexdigest()


def view_for(raw,uid):
    source=raw['users'][uid]['orders']
    view=dict(users={'current':{'orders':[]}},orders={},products={})
    for i,v in enumerate(source):
        o=raw['orders'][v]
        serial='order-'+str(i)
        view['users']['current']['orders'].append(serial)
        lines=[]
        for line in o['items']:
            p=line['product_id']
            j=line['item_id']
            lines.append(dict(product_id=tok(p),item_id=sku(p,j),price=line['price']))
            if tok(p) not in view['products']:
                view['products'][tok(p)]=dict(product_id=tok(p),variants={
                    sku(p,key):dict(item_id=sku(p,key),price=z['price'],available=z['available'])
                    for key,z in raw['products'][p]['variants'].items()})
        view['orders'][serial]=dict(order_id=serial,status=o['status'],items=lines)
    return view


def prefix(tools,view):
    """Observed profile receipt and order line scope. Catalogue never inspected here."""
    state=State('noncancelled')
    a=Choice('user','current')
    state.take(a,issue(tools,view,state,a))
    for k in state.orders:
        a=Choice('order',k)
        state.take(a,issue(tools,view,state,a))
    status=tuple(sum(z['status']==label for z in state.lines.values()) for label in STATUS)
    requests=[]
    for filt,eligible in FILTERS.items():
        by={}
        counts=defaultdict(int)
        prices=[]
        order=[]
        for record in state.lines.values():
            if record['status'] not in eligible:continue
            for v in record['items']:
                p,j=v['product_id'],v['item_id']
                price=round(v['price']*100)
                by.setdefault(p,{})[j]=min(price,by.get(p,{}).get(j,price))
                order.append(p)
                counts[p]+=1
                prices.append(price)
        prices.sort()
        for pct in BUDGETS:
            pos=(len(prices)*pct+99)//100-1
            cap=prices[pos] if prices else 0
            requests.append(Request((filt,status),pct,cap,by,dict(counts),tuple(order)))
    return Collection(state,1+len(state.orders),requests)


def truth(raw,uid):
    # Direct relational scan over the original public tables. Results go to the
    # scorer, never to the ordering policy, termination test or learner.
    records=[o for o in raw['orders'].values() if o['user_id']==uid]
    statuses=tuple([z['status'] for z in records].count(s) for s in STATUS)
    out=[]
    for name,eligible in FILTERS.items():
        items=[z for row in records if row['status'] in eligible for z in row['items']]
        old=sorted(cents(z['price']) for z in items)
        for pct in BUDGETS:
            cap=old[-(-len(items)*pct//100)-1] if old else 0
            labels=set()
            candidate=set()
            comparable=0
            equal=0
            for z in items:
                p,j=z['product_id'],z['item_id']
                variant=raw['products'][p]['variants'][j]
                price=cents(variant['price'])
                comparable+=1
                equal+=price==cents(z['price'])
                candidate.add(tok(p))
                if variant['available'] and price<=cap:labels.add(Quote(tok(p),sku(p,j),price))
            out.append(Gold((name,statuses),cap,candidate,labels,(equal,comparable),len(records)+1))
    return out


def receive(tools,view,frame,p):
    a=Choice('product',p)
    result=issue(tools,view,frame.public,a)
    check(result['product_id']==p,'receipt id')
    return {k:(z['available'],round(z['price']*100)) for k,z in result['variants'].items()}


def winner(query,p,receipt):
    ok=[Quote(p,j,receipt[j][1]) for j in query.lines[p]
        if receipt[j][0] and receipt[j][1]<=query.cap]
    return min(ok,key=lambda x:x.amount) if ok else None


def oracle(g):
    m=len(g.candidates)
    h=len({x.product for x in g.labels})
    return (1 if h else m), (Fraction(m+1,h+1) if h else Fraction(m))


def score(query,g,o):
    check(query.status==g.status and query.cap==g.cap and set(query.lines)==g.candidates,
          'scope consistency')
    check(o.status==g.status and set(o.consulted)<=g.candidates,'observations')
    if o.answer is not None:
        check(o.answer in g.labels and o.consulted[-1]==o.answer.product,'incorrect witness')
    else:check(not g.labels and set(o.consulted)==g.candidates,'incomplete absence')
    good={x.product for x in g.labels}
    check(not any(x in good for x in o.consulted[:-1]),'delayed stop')
