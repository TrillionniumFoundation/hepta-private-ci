"""Pinned public simulator, isolated minimal read views and separate relational truth."""
from collections import Counter
from decimal import Decimal
from hashlib import sha1,sha256
from importlib import import_module
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import NamedTuple
import json,random,subprocess,sys,os

D=Path(__file__).resolve().parent
T=D.parent/'teacher'
TAU=Path(os.environ.get('TAU_DATA_GIT',D/'../../tau_base')).resolve()
REV='59a200c6d575d595120f1cb70fea53cef0632f6b'
PINS={
 'tool.py':'067d8636c68b4e14fbc14c49df1c7b56e96d44c3',
 'retail/tools/get_user_details.py':'f9a31d2a2642a4842af7e1d2c3dc7cbbc088c0f7',
 'retail/tools/get_order_details.py':'f1597decc302f88d3dfb59cd6817efa4d56d45eb',
 'retail/tools/get_product_details.py':'6d5e3b1a8035d95e3495086100caab1de5329ff7',
 'retail/data/users.json':'47ce9b4231a2881951a451d9bafc67c0c45f4403',
 'retail/data/orders.json':'77e34535e4cde09c21be706452947d267e74448f',
 'retail/data/products.json':'dcde9b1beeea329cee6ce28d6b1e414a5284db3a'}
FILTERS=dict(noncancelled=('pending','processed','delivered'),
             open=('pending','processed'),delivered=('delivered',))
STATUS=('pending','processed','delivered','cancelled')
KINDS=('finish','user','order','product')
BUDGET=32


def check(ok,msg):
    if not ok:raise ValueError(msg)


def gitfile(path,oid):
    b=subprocess.check_output(['git','-C',str(TAU),'show',REV+':'+path])
    h=sha1(b'blob '+str(len(b)).encode()+b'\0')
    h.update(b)
    check(h.hexdigest()==oid,'wrong input object')
    return b


def source(k):
    return gitfile('tau_bench/envs/'+k,PINS[k])


def modules():
    # Only the checked pure Tool base and three fixed read methods are imported.
    check(not any(k.split('.')[0]=='tau_bench' for k in sys.modules),'preloaded package')
    with TemporaryDirectory() as td:
        root=Path(td)/'tau_bench'/'envs'
        for file in PINS:
            if not file.endswith('.py'):continue
            p=root/file
            p.parent.mkdir(parents=True,exist_ok=True)
            p.write_bytes(source(file))
        for part in (root.parent,root,root/'retail',root/'retail'/'tools'):
            (part/'__init__.py').write_bytes(b'')
        sys.path.insert(0,td)
        try:
            tools={}
            for kind in ('user','order','product'):
                mod=import_module('tau_bench.envs.retail.tools.get_'+kind+'_details')
                check(Path(mod.__file__).parent==root/'retail'/'tools','module source')
                tools[kind]=getattr(mod,'Get'+kind.title()+'Details').invoke
            return tools
        finally:
            sys.path.pop(0)


def profile(uid):
    return sha256(('hepta4379tauV1|retail|'+uid).encode()).hexdigest()


def splits():
    data=(T/'manifest.json').read_bytes()
    check(sha256(data).hexdigest()=='1630572806c6fb82a803bd24c4a7dad9f830e046aae11e196e8f843133ed7489',
          'split')
    return json.loads(data)['ids']['retail']


def catalog():
    # In memory only. No business identifiers or annotation strings go to reports.
    return {name:json.loads(source('retail/data/'+name+'.json')) for name in ['users','orders','products']}


def cents(v):
    z=Decimal(str(v))*100
    check(z==int(z) and z>=0,'invalid amount')
    return int(z)


class Report(NamedTuple):
    statuses:tuple
    line_count:int
    original_cents:int
    available_lines:int
    available_cents:int


def truth(data,uid,target):
    # Scan the table independently of the enumerator and of the projected user view.
    orders=[o for o in data['orders'].values() if o['user_id']==uid]
    check(set(data['users'][uid]['orders'])=={o['order_id'] for o in orders},'order relation')
    hist=Counter(o['status'] for o in orders)
    lines=[item for o in orders if o['status'] in FILTERS[target] for item in o['items']]
    live=[data['products'][i['product_id']]['variants'][i['item_id']] for i in lines]
    available=[z for z in live if z['available']]
    answer=Report(tuple(hist[a] for a in STATUS),len(lines),sum(cents(z['price']) for z in lines),
                  len(available),sum(cents(z['price']) for z in available))
    lower=1+len(orders)+len({i['product_id'] for i in lines})
    return answer,lower,len(orders)


def project(data,uid,reverse):
    """Create a fresh one-profile view. No names, address, email or payment fields."""
    orders=data['users'][uid]['orders']
    original=[data['orders'][k] for k in orders]
    products=sorted({x['product_id'] for o in original for x in o['items']})
    rng=random.Random(109 if reverse else 29)
    def rekey(values,prefix):
        vals=list(values)
        rng.shuffle(vals)
        return {z:prefix+str(i) for i,z in enumerate(vals)}
    oid=rekey(orders,'alt-order-' if reverse else 'order-')
    pid=rekey(products,'alt-product-' if reverse else 'product-')
    item={p:rekey(sorted(data['products'][p]['variants']),'alt-variant-' if reverse else 'variant-')
          for p in products}
    visible=[oid[x] for x in orders]
    if reverse:visible.reverse()
    view=dict(users={'current':dict(orders=visible)},orders={},products={})
    for o in original:
        k=oid[o['order_id']]
        lines=[dict(product_id=pid[x['product_id']],item_id=item[x['product_id']][x['item_id']],
                    price=x['price']) for x in o['items']]
        if reverse:lines.reverse()
        view['orders'][k]=dict(order_id=k,status=o['status'],items=lines)
    for p in products:
        variants={item[p][i]:dict(item_id=item[p][i],available=z['available'],price=z['price'])
                  for i,z in data['products'][p]['variants'].items()}
        view['products'][pid[p]]=dict(product_id=pid[p],variants=variants)
    return view


class Choice(NamedTuple):
    kind:str
    token:str


class State:
    """Model observation. No access to underlying tables, evaluator, or profile identity."""
    def __init__(self,target):
        self.target=target
        self.orders=None
        self.lines={}
        self.products={}
        self.discovered={}
        self.needed=set()
        self.last='start'
        self.failed=False
    def choices(self):
        return [Choice('finish',''),Choice('user','current')]+[
            Choice('order',k) for k in self.orders or []]+[Choice('product',k) for k in self.discovered]
    def seen(self,a):
        return {'user':self.orders is not None,'order':a.token in self.lines,
                'product':a.token in self.products,'finish':False}[a.kind]
    def required(self,a):
        return a.kind in ('user','order') or (a.kind=='product' and a.token in self.needed)
    def pending(self):
        return [a for a in self.choices() if self.required(a) and not self.seen(a)]
    def complete(self):
        return self.orders is not None and len(self.lines)==len(self.orders) and self.needed<=self.products.keys()
    def take(self,a,result):
        self.last=a.kind
        self.failed=result is None
        if self.failed:return
        if a.kind=='user':
            check(self.orders is None or self.orders==result['orders'],'profile drift')
            self.orders=result['orders']
        elif a.kind=='order':
            check(result['order_id']==a.token and result['status'] in STATUS,'order binding')
            self.lines[a.token]=result
            for x in result['items']:
                p=x['product_id']
                self.discovered.setdefault(p,None)
                if result['status'] in FILTERS[self.target]:self.needed.add(p)
        elif a.kind=='product':
            check(result['product_id']==a.token,'item binding')
            self.products[a.token]=result
        else:raise ValueError('bad response')
    def answer(self):
        # Compute only from the records actually returned, preserving duplicate lines.
        hist=[0]*len(STATUS)
        units=cost=stock=quote=0
        for o in self.lines.values():
            hist[STATUS.index(o['status'])]+=1
            if o['status'] not in FILTERS[self.target]:continue
            for x in o['items']:
                units+=1
                cost+=round(x['price']*100)
                product=self.products.get(x['product_id'])
                if product is None:continue
                z=product['variants'][x['item_id']]
                if z['available']:
                    stock+=1
                    quote+=round(z['price']*100)
        return Report(tuple(hist),units,cost,stock,quote)


def issue(tools,view,state,a):
    check(type(a) is Choice and a.kind in tools and a in state.choices(),'unbound read')
    raw=tools[a.kind](view,**{a.kind+'_id':a.token})
    check(not raw.startswith('Error:'),'invalid projected binding')
    return json.loads(raw)
