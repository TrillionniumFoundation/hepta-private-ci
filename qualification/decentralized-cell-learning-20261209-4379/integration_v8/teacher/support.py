"""One-sided public topology over-approximation for the frozen offline inventory."""
from shift import *
def prune(inventory,include_time=True):
    # Strip dates, inventory, prices and all demand fields before deriving possible edges.
    graph=[(f['origin'],f['destination'],f['scheduled_arrival_time_est'],f['scheduled_departure_time_est'])
           for f in inventory['flights'].values()]
    direct={(a,b)for a,b,_,_ in graph}
    transfers={(a,b)for a,u,t,_ in graph for v,b,_,s in graph if u==v and (not include_time or t<=s)}
    return direct,transfers
def support(p,q,phase):
    if p not in (0,1) or q not in (0,1) or phase not in (0,1):return 0
    if phase==0 and p:return 1
    return 2 if q else 0
def policy(possible,query_arm):
    first=support(*possible,0)
    if first==0:return {}
    calls={first-1:query_arm(first-1)}
    if first==1 and calls[0][0] is None:
        after=support(*possible,1)
        if after:calls[after-1]=query_arm(after-1)
    return calls

def run():
    inv,city=load_inventory()
    gs=[prune(inv,False),prune(inv,True)]
    metrics={}
    for part in ['fit','fit_future','dev','dev_future','test','test_future']:
        store=panel(inv,city,part)
        M={}
        for name,g in zip(('baseline','cities','time'),[None,*gs]):
            rows=[]
            for r,pair in store:
                ok=(1,1) if g is None else tuple(int(r[:2] in s)for s in g)
                assert all(ok[j] or pair[j]==(None,0)for j in range(2))
                live=policy(ok,lambda j:query(inv,j,r))
                reference=policy((1,1),lambda j:pair[j])
                assert {j:v for j,v in live.items()if v[0]!=None}=={j:v for j,v in reference.items()if v[0]!=None}
                rows.append(live)
            M[name]=item([z for r,z in store],rows)
        metrics[part]=M
        print(part,M['baseline']['hits'],[p['calls']for p in M.values()],flush=True)
    (D/'support_result.json').write_text(json.dumps(metrics,sort_keys=True,indent=1)+'\n')
if __name__=='__main__':run()
