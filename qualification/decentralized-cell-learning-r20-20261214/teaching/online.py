"""One-pass, owner-local exact maintenance of admissible finite rules."""
from minimize import HERE, training, Suite, stream, pack, model, json, sys, np, hashlib
from time import perf_counter_ns
from collections import Counter

N=76204
TOP=(1<<N)-1
ALL=(TOP,)*14
def both(a,b):
    return tuple(x&y for x,y in zip(a,b,strict=True))
def combine(blocks):
    v=ALL
    for b in blocks:v=both(v,b)
    return v

def choices(feasible):
    return tuple((x&-x).bit_length()-1 if x else -1 for x in feasible)

def header():
    rows=[(l,t) for _,l,t in stream(np.zeros((1,21),int))]
    w=np.zeros((22,N),dtype=np.int8)
    for i,(l,t) in enumerate(rows):
        w[-1,i]=-t
        for j,s in l:
            w[j,i]+=2*s-1
            w[-1,i]+=1-s
    assert len(rows)==N
    return rows,w

def constraint(w,x,y):
    # All dot products have at most 4 signed terms and an integer bias.
    p=pack((x.astype(np.int8)@w[:-1]+w[-1])>=0)
    return tuple(p if a else TOP^p for a in y)

class Core:
    def __init__(self):
        self.items=[]
        self.value=ALL
    def add(self,i,z):
        new=both(self.value,z)
        if new==self.value:return False
        prefix=[ALL]
        for _,b in self.items:prefix.append(both(prefix[-1],b))
        assert prefix[-1]==self.value
        suffix=z
        out=[(i,z)]
        for k in reversed(range(len(self.items))):
            j,b=self.items[k]
            if both(prefix[k],suffix)!=new:
                out.append((j,b))
                suffix=both(b,suffix)
        assert suffix==new
        self.items=out[::-1]
        self.value=new
        return True

def run_order(w,catalog,x,y,g,order,first,truth):
    peers=[Core() for _ in range(4)]
    original=[ALL]*4
    costs=Counter()
    digest=hashlib.sha256()
    old=None
    for i in order:
        owner=g[i]%4
        peek=choices(combine(p.value for p in peers))
        t=perf_counter_ns()
        z=constraint(w,x[i],y[i])
        t1=perf_counter_ns()
        changed=peers[owner].add(i,z)
        t2=perf_counter_ns()
        costs.update(eval_ns=t1-t,reduce_ns=t2-t1,changed=int(changed))
        original[owner]=both(original[owner],z)
        assert original[owner]==peers[owner].value
        # Reconstruct from retained row constraints only at every prefix.
        assert combine(a for _,a in peers[owner].items)==original[owner]
        now=choices(combine(p.value for p in peers))
        costs['new_head']+=int(now!=peek)
        if old is not None:assert old==peek
        old=now
        assert min(now)>=0
        for exclude in (None,0,1,2,3):
            lhs=combine(p.value for j,p in enumerate(peers) if j!=exclude)
            rhs=combine(a for j,a in enumerate(original) if j!=exclude)
            assert lhs==rhs
            digest.update(np.asarray(choices(lhs),dtype='<i4').tobytes())
    for mask in range(1,16):
        states=combine(p.value for j,p in enumerate(peers) if mask&(1<<j))
        code=choices(states)
        assert list(code)==first[str(mask)]['codes']
        head=model(code,catalog)
        assert hashlib.sha256(head.astype('<i8').tobytes()).hexdigest()==first[str(mask)]['sha']
    for j,p in enumerate(peers):
        # Compare all candidates with the independent, column-packed offline oracle.
        lists=[]
        for q in p.value:
            row=[]
            while q:
                bit=q&-q
                row.append(bit.bit_length()-1)
                q^=bit
            lists.append(row)
        assert hashlib.sha256(json.dumps(lists,separators=(',',':')).encode()).hexdigest()==truth[str(j)]['sha']
        # Every remaining row must be essential for at least one column.
        assert all(combine(b for k,b in p.items if k!=i)!=p.value for i,_ in p.items)
    final=[[int(i) for i,_ in p.items] for p in peers]
    sizes=list(map(len,final))
    return dict(retained=final,sizes=sizes,total=sum(sizes),costs=dict(costs),
                packed_bytes=sum((35*n+7)//8 for n in sizes),prefix_digest=digest.hexdigest())

def experiment(s):
    x,y,g=training(s,groups=True)
    first=json.loads((HERE.parent/'telecom/evidence/intersect.json').read_bytes())['panels']
    truth=json.loads((HERE/'extension.json').read_bytes())
    t=perf_counter_ns()
    catalog,w=header()
    elapsed=perf_counter_ns()-t
    n=len(x)
    orders={'forward':np.arange(n),'reverse':np.arange(n-1,-1,-1)}
    orders.update({str(i):np.random.default_rng(i).permutation(n) for i in range(10)})
    results={}
    for label,order in orders.items():
        results[label]=run_order(w,catalog,x,y,g,order,first,truth)
        print(label,results[label]['sizes'],file=sys.stderr,flush=True)
    return dict(orders=results,header_ns=elapsed,catalog_bytes=w.nbytes,rows=n,states=N,
                checks=len(orders)*n*5,final_masks=len(orders)*15)

if __name__=='__main__':
    if not __debug__:raise ValueError('assertions required')
    print(json.dumps(experiment(Suite(sys.argv[1])),indent=1,sort_keys=True))
