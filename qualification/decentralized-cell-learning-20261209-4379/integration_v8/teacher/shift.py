"""Read-only exogenous service shocks. The original database remains unchanged."""
from monotone import *
def recover(R,k=4,feedback=True,omit=0):
    I=set();out=[]
    for t,m in enumerate(R):
        if (omit>>t)&1:out.append({});continue
        if t%k==0:
            v={0:m[0]}
            if m[0][0] is None:v[1]=m[1]
            I.update(a for a,z in v.items() if z[0]!=None)
        else:
            v={a:m[a]for a in I}
            if feedback and v and all(z[0]==None for z in v.values()):
                for a in [0,1]:
                    if a not in v:v[a]=m[a]
        out.append(v)
    return out
def diff(v,b):
    lost=b['hits']-v['hits']
    saved=b['calls']-v['calls']
    return dict(lost=lost,saved=saved,surplus_100=12*saved-100*lost,
                cutoff=(lost/saved if saved>0 else None))

def run():
    inv,c=load_inventory()
    gold=dict(panel(inv,c,'dev_future'))
    keys=sorted(set(r[:2]for r in gold))
    R={}
    for suffix in (False,True):
        counts=defaultdict(Counter);worst=defaultdict(list);checks=0;cases=0
        for key in keys:
            original=[gold[key+('2024-05-'+str(t),)] for t in range(23,30)]
            perkey=defaultdict(list)
            for start in range(7):
                for k0 in range(2):
                    # Intervene only in hypothetical return of a frozen read-only arm.
                    P=[[(None,0) if (t==start or (suffix and t>start)) and k==k0 else v
                           for k,v in enumerate(row)]for t,row in enumerate(original)]
                    base=item(P,recover(P,k=1))
                    counts['fallback'].update(base);cases+=1
                    for name,recovery in [('sticky',False),('recover',True)]:
                        tape=recover(P,feedback=recovery)
                        result=item(P,tape)
                        counts[name].update(result)
                        perkey[name].append(diff(result,base)['surplus_100'])
                        for mask in range(128):
                            assert recover(tape,feedback=recovery,omit=mask)==recover(P,feedback=recovery,omit=mask)
                            checks+=1
            for name,l in perkey.items():worst[name].append(min(l))
        output={}
        for name in ('sticky','recover'):
            output[name]=dict(**diff(counts[name],counts['fallback']),
                worst_route_sum_100=sum(worst[name]),negative_possible=sum(x<0 for x in worst[name]))
        r=dict(variants=output,cases=cases,counters=counts,verified=checks)
        R['suffix' if suffix else 'day']=r
        print(suffix,output,checks)
    (D/'shift_result.json').write_text(json.dumps(R,sort_keys=True,indent=1)+'\n')
if __name__=='__main__':run()
