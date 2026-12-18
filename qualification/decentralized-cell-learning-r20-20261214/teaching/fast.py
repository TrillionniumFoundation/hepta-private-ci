"""Exact bit-sliced hypotheses and a deletion filter using private witnesses."""
from online import (HERE, json, np, sys, Suite, training, Core, header, constraint, ALL,
                    TOP, N, both, perf_counter_ns)

class Lanes:
    def __init__(self,catalog):
        # 21 input masks plus the input-zero polarity in each of four lanes.
        lanes=np.zeros((22,4,(N+7)//8),dtype='u1')
        threshold=np.zeros((4,(N+7)//8),dtype='u1')
        for j,(lits,t) in enumerate(catalog):
            pos=j//8
            flag=1<<(j%8)
            threshold[t,pos]|=flag
            for k,(i,bit) in enumerate(lits):
                lanes[i,k,pos]|=flag
                if not bit:lanes[-1,k,pos]|=flag
        self.m=[[int.from_bytes(v,'little') for v in b] for b in lanes]
        self.t=[int.from_bytes(v,'little') for v in threshold]
        self.bytes=lanes.nbytes+threshold.nbytes
        assert sum(self.t)==TOP
    def encode(self,x,y):
        a,b,c,d=self.m[-1]
        for j in np.flatnonzero(x):
            u,v,w,z=self.m[j]
            a^=u
            b^=v
            c^=w
            d^=z
        # Two parallel sorted pairs. A majority of four needs a full pair
        # and a nonempty opposite pair. All candidate thresholds are <=3.
        u,v=a|b,c|d
        w,z=a&b,c&d
        t=self.t
        p=t[0]|(t[1]&(u|v))|(t[2]&(w|z|(u&v)))|(t[3]&((w&v)|(z&u)))
        q=p^TOP
        return tuple(p if b else q for b in y)

def unique(v,new):
    for j,(a,b) in enumerate(zip(v,new)):
        if a!=b:
            bit=a^b
            return j,bit&-bit
    raise AssertionError('no unique witness')

class Filter:
    def __init__(self):
        self.value=ALL
        self.items=[]
        self.skips=0
        self.tests=0
    def add(self,i,z):
        new=both(self.value,z)
        if new==self.value:return False
        survivor=[(i,z,unique(self.value,new))]
        for k in reversed(range(len(self.items))):
            idx,b,(col,flag)=self.items[k]
            self.tests+=1
            if z[col]&flag:
                survivor.append(self.items[k])
                self.skips+=1
                continue
            v=ALL
            for _,data,_ in survivor+self.items[:k]:
                v=both(v,data)
                if v==new:break
            if v!=new:
                survivor.append((idx,b,unique(v,new)))
        self.items=survivor[::-1]
        self.value=new
        return True

def experiment(s):
    x,y,g=training(s,groups=True)
    spec=json.loads((HERE/'online.json').read_bytes())['orders']
    t=perf_counter_ns()
    catalog,w=header()
    elapsed=perf_counter_ns()-t
    t=perf_counter_ns()
    staged=Lanes(catalog)
    table=perf_counter_ns()-t
    checks=0
    # Every local truth table has at most three distinct coordinates.
    # Training inputs, singletons, complements and random controls.
    rng=np.random.default_rng(2031)
    for f in np.vstack([x,np.eye(21,dtype='i8'),1-np.eye(21,dtype='i8'),rng.integers(2,size=(64,21))]):
        label=rng.integers(2,size=14)
        assert staged.encode(f,label)==constraint(w,f,label)
        checks+=1
    n=len(x)
    orders={'forward':np.arange(n),'reverse':np.arange(n-1,-1,-1)}
    orders.update({str(i):np.random.default_rng(i).permutation(n) for i in range(10)})
    results={}
    for name,order in orders.items():
        records={}
        bank={}
        for kind in rng.permutation(['dense','lane','filter']):
            peers=[Filter() if kind=='filter' else Core() for _ in range(4)]
            a=b=0
            seq=[]
            for j in order:
                peer=peers[g[j]%4]
                t=perf_counter_ns()
                z=constraint(w,x[j],y[j]) if kind=='dense' else staged.encode(x[j],y[j])
                k=perf_counter_ns()
                peer.add(j,z)
                end=perf_counter_ns()
                a+=k-t
                b+=end-k
                seq.append(tuple(int(r[0]) for r in peer.items))
            assert [[i[0] for i in p.items] for p in peers]==spec[name]['retained']
            bank[kind]=seq
            records[kind]=dict(evaluation=a,removal=b,combined=a+b)
            if kind=='filter':
                records[kind].update(skipped=sum(p.skips for p in peers),checked=sum(p.tests for p in peers))
        assert bank['dense']==bank['lane']==bank['filter']
        results[name]=records
        print(name,flush=True,file=sys.stderr)
    medians={}
    for key in ['dense','lane','filter']:
        medians[key]={field:float(np.median([v[key][field] for v in results.values()]))
                       for field in ('evaluation','removal','combined')}
        medians[key]['paired']=float(np.median([v['dense']['combined']/v[key]['combined'] for v in results.values()]))
    return dict(controls=checks,independent_decisions=N*checks,header_ns=elapsed,
        lane_ns=table,packed=staged.bytes,orders=results,median_ns=medians)

if __name__=='__main__':
    print(json.dumps(experiment(Suite(sys.argv[1])),indent=2,sort_keys=True))
