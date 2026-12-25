"""Synthetic inventory only. Every deployment decision uses origin, destination, date and returned observations."""
from learner import *
from itertools import permutations
from typing import Any,Dict
assert sha((D/'flight_plan.json').read_bytes())=='92f2529210e7f0fbdf2934990413dd391c7314cdeb0fd9ab43070f77ea444f12'
def load_inventory():
    f=json.loads(source('tau_bench/envs/airline/data/flights.json'))
    cities=sorted(set(t['origin'] for t in f.values()))
    assert len(cities)==20 and len(f)==300
    return dict(flights=f),cities
def original(name,expected):
    body=source('tau_bench/envs/airline/tools/'+name+'.py')
    assert sha(body)==expected
    # Exactly two prior-reviewed pinned pure queries. Only replace base class with an empty marker.
    env={'json':json,'Dict':Dict,'Any':Any,'Tool':object}
    custom=body.decode().replace('from tau_bench.envs.tool import Tool','')
    exec(compile(custom,name,'exec'),env)
    return env[''.join(x.title() for x in name.split('_'))].invoke
direct_query=original('search_direct_flight','ca64bab422da436c0ab9e3a77135f786ca934e8cb917d502f0dbab2847716c78')
connection_query=original('search_onestop_flight','205b32a28de70bff29f8846c875964af78c6d6d94685bf79579861b3308efa3d')
def query(inventory,k,route):
    offers=json.loads((direct_query if k==0 else connection_query)(inventory,*route))
    prices=[]
    for row in offers:
        legs=row if isinstance(row,list) else [row]
        if all(l['available_seats']['economy']>=1 for l in legs):
            prices.append(sum(l['prices']['economy'] for l in legs))
    return (min(prices) if prices else None,len(prices))
def orders(cities,split):
    for a,b in permutations(cities,2):
        rem=int(sha('route4379|'+a+'|'+b),16)%5
        for day in range(16,30):
            part=('test' if rem==0 else ('dev' if rem==1 else 'fit'))+('_future' if day>=23 else '')
            if part==split:yield (a,b,'2024-05-'+str(day))
def win(a,b):return int(a[0] is not None and (b[0] is None or a[0]<=b[0]))
def token(a):return -1 if a is None else int(a)
def state(r,obs,k):
    a,b,date=r; price,n=obs
    return [1.,float(price is None),min(n,8)/5,(price or 0)/500.,
          *[float((price or 0)>=v) for v in range(100,801,50)]]
def info(r,obs,k):
    a,b,date=r
    return {'a='+a:1.,'b='+b:1.,'f='+a+b:1.,'w='+str(int(date[-2:])%7):.5}
def basis(routes,obs,k):
    g=np.array([state(r,y,k) for r,y in zip(routes,obs)])
    u=FeatureHasher(n_features=128,alternate_sign=True).transform(info(r,y,k)for r,y in zip(routes,obs)).toarray()
    return np.c_[g,u,u*g[:,1,None],u*g[:,3,None]]
def matrix(rows,k):
    x=[r for r,v in rows];f=[v[k] for r,v in rows];s=[v[1-k]for r,v in rows]
    y=np.array([int(b[0] is not None and not win(a,b))for a,b in zip(f,s)])
    return basis(x,f,k),y
def build(rows):
    fits={}
    for k in [0,1]:
        X,y=matrix(rows,k)
        cuts=[-1]+sorted(set(v[k][0] for r,v in rows if v[k][0] is not None))+[10**6]
        p=np.array([v[k][0] or 10**8 for r,v in rows])
        for empty in [False,True]:
            def use(cut):return np.where(p==10**8,empty,p>cut)
            c=max(cuts,key=lambda cut:float(use(cut)@(y-.12)))
            fits[f'threshold_{k}_{int(empty)}']=(k,('threshold',c,empty))
        for name,d in [('local',19),('full',X.shape[1])]:
            A=X[:,:d]
            for lam in (.25,4.,64.):
                W=direct(A.T@A,A.T@y,lam)
                fits[f'edit_{name}_{k}_{lam}']=(k,('linear',W))
        for name in ['first','ifempty','both']:
            fits[f'{name}_{k}']=(k,(name,))
    return fits

def second(z,r,a,k,Z=None):
    if z[0]=='threshold':return np.array([z[2] if p is None else p>z[1] for p,n in a])
    if z[0]=='linear':
        B=basis(r,a,k) if Z is None else Z
        return B[:,:len(z[1])]@z[1]>.12
    if z[0]=='both':return np.ones(len(r),bool)
    if z[0]=='first':return np.zeros(len(r),bool)
    assert z[0]=='ifempty'
    return np.array([p is None for p,n in a])
def judge(rows,which,more):
    res=[]
    for (r,ob),i,fetch in zip(rows,which,more):
        w=win(ob[i],ob[1-i]);best=max(w,win(ob[1-i],ob[i])) if fetch else w
        n=1+int(fetch)
        res.append((r[:2],n,best,best-n*.12))
    return dict(n=len(res),hits=sum(int(x[2]) for x in res),calls=sum(x[1] for x in res),
       value=float(np.mean([x[-1] for x in res])),by={''.join(r):float(np.mean([x[-1]for x in res if x[0]==r])) for r in sorted(set(v[0]for v in res))})
def assess(rows,fits):
    r=[e[0] for e in rows]
    pred={}
    for k in (0,1):
        a=[v[k]for _,v in rows];X=basis(r,a,k)
        for name,(i,z) in fits.items():
            if i==k:pred[name]=judge(rows,[k]*len(r),second(z,r,a,k,X))
    pred['never']=dict(n=len(r),hits=0,calls=0,value=0.,by={''.join(rr[:2]):0. for rr in r})
    return pred
def logless(x):return {k:{s:v for s,v in row.items()if s!='by'}for k,row in x.items()}
def optimal(table,prefixes):
    names=[k for k in table if k.startswith(prefixes)]
    return max(names,key=lambda name:(table[name]['value'],-table[name]['calls']))
def panel(inventory,cities,part):
    return [(r,[query(inventory,k,r)for k in range(2)])for r in orders(cities,part)]
def develop():
    inv,city=load_inventory()
    train=panel(inv,city,'fit')
    dev=panel(inv,city,'dev')
    fits=build(train);v=assess(dev,fits);t=assess(train,fits)
    sel={'capacity':optimal(v,('edit_full',)),'price_only':optimal(v,('edit_local',)),
         'rule':optimal(v,('threshold','ifempty','both','first','never'))}
    print(sel,{k:(round(t[k]['value'],5),round(v[k]['value'],5))for k in sorted(set(sel.values())|{'both_0','ifempty_0','ifempty_1'})})
    (D/'flight_dev.json').write_text(json.dumps(dict(selected=sel,train=logless(t),dev=logless(v)),sort_keys=True,indent=1)+'\n')
if __name__=='__main__':develop()
