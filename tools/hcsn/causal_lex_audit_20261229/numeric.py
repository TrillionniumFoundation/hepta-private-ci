"""Independent arithmetic checks for the lexical cumulative interpolation kernel."""
from pathlib import Path
import sys
import struct
import json
from hashlib import sha256
import numpy as np
from collections import Counter
HERE=Path(__file__).resolve().parent
LEX=HERE.parent/'causal_lexical_20261229'
LAG2=HERE.parent/'causal_lag2_20261229'
sys.path[:0]=[str(LEX),str(LAG2)]
import runtime as rt

Q=2**48
B=256
F=Q-B
LIMIT=4096


def must(ok,reason):
    if not ok:
        raise AssertionError(reason)


def digest(b):
    return sha256(b).hexdigest()


def reject(fn,*args):
    try:
        fn(*args)
    except ValueError:
        return
    raise AssertionError('invalid numerical input accepted')


def oracle(row,hist,g):
    # Reconstruct individual masses before pooling. Python integers do not wrap.
    prior=[int(x) for x in row]
    denom=g+sum(hist.values())
    total=last=0
    result=[]
    for rank,value in enumerate(prior,1):
        weight=value-last
        last=value
        must(weight>=1,'malformed prior')
        total+=(weight-1)*g+F*hist.get(rank-1,0)
        result.append(rank+divmod(total,denom)[0])
    must(total==F*denom and result[-1]==Q,'integer total')
    return np.array(result,dtype='<u8')


def boundary(op):
    rank=np.arange(1,B+1,dtype='<u8')
    balanced=rank*(1<<40)
    priors=[balanced,rank+F,rank.copy()]
    priors[2][-1]=Q
    rng=np.random.default_rng(271828)
    count=0
    max_numerator=0
    total_error=0.
    h=sha256()
    def submit(u,c,g):
        nonlocal max_numerator,total_error,count
        ref=oracle(u,c,g)
        got=rt.update(u,c,g,op)
        must(np.array_equal(ref,got),'oracle/numpy/native')
        mass=np.diff(got.astype('i8'),prepend=0)
        must(mass.min()>=1 and sum(map(int,mass))==Q,'positive masses')
        old=np.diff(u.astype('i8'),prepend=0)
        n=sum(c.values())
        hist=np.zeros(256,dtype=np.int64)
        for y,v in c.items():
            hist[y]=v
        # All terms in these signed comparisons are below 2^61.
        diff=mass*(g+n)-old*g-hist*Q
        must((np.abs(diff)<256*(g+n)).all(),'probability bound')
        if n==0:
            must(np.array_equal(got,u),'no-op')
        max_numerator=max(max_numerator,F*(g+n))
        total_error=max(total_error,int(np.max(np.abs(diff)))/(g+n)/Q)
        count+=1
        h.update(got.tobytes())
    for n in range(LIMIT+1):
        submit(priors[n%3],{n%256:n} if n else {},1+n%256)
    for y in range(B):
        row=rank.copy()
        row[y:]+=F
        submit(row,{(y+1)%256:4096},256)
        submit(row,{y:4096},1)
    for _ in range(2048):
        u=rank.copy()
        u[:-1]+=np.sort(rng.integers(0,F+1,size=255,dtype='<u8'))
        u[-1]=Q
        n=int(rng.integers(0,4097))
        hist=rng.multinomial(n,np.full(B,1/B))
        submit(u,{i:int(x) for i,x in enumerate(hist) if x},int(rng.integers(1,257)))
    return dict(cases=count,entries=count*256,peak_numerator=max_numerator,
                max_probability_error=total_error,digest=h.hexdigest())


def numerical_rejections(op):
    row=np.arange(1,257,dtype='<u8')*(1<<40)
    counts=np.arange(1,257,dtype='<u8')
    reasons=Counter()
    def invalid(tag,g,n,u,v):
        packet=struct.pack('<QQ',g,n)+u.tobytes()+v.tobytes()
        must(len(packet)==4112,'layout')
        status,body=op.raw(packet)
        must(status==1 and body==b'?'*2048,'numerical rejection '+tag)
        reasons[tag]+=1
    for g in (0,257,2**64-1):
        invalid('gain',g,256,row,counts)
    for total in (0,255,257,4097,2**64-1):
        invalid('total',64,total,row,counts)
    for j in range(256):
        u=row.copy()
        u[j]=u[j-1] if j else 0
        invalid('non_increasing_prior',8,256,u,counts)
        if j:
            v=counts.copy()
            v[j]=v[j-1]-1
            invalid('decreasing_count',8,256,row,v)
    for end in (Q-1,Q+1,2**64-1):
        u=row.copy()
        u[-1]=end
        invalid('prior_end',2,256,u,counts)
    host=[]
    for current in (None,op):
        cases=[]
        for g in (0,257,-1,True,1.5):
            cases.append((row,{},g))
        for hist in ({0:0},{0:4097},{1:4096,0:1},{-1:1},{256:1},{True:1},{0:True},{1:1.5},{0:np.nan}):
            cases.append((row,hist,256))
        for x in (row[:-1],row.astype('i8'),row.astype(float),row.tolist(),row[::-1],row+1,
                  row.reshape(2,128),np.zeros(256,dtype='<u8')):
            cases.append((x,{1:1},4))
        for u,c,g in cases:
            reject(rt.update,u,c,g,current)
        host.append(len(cases))
    return dict(raw=dict(reasons),raw_total=sum(reasons.values()),python_numpy=host[0],python_native=host[1])


def sparse():
    # Each bad stream has its own correct digest. The check concerns semantics.
    def packed(steps,rows):
        parts=[struct.pack('<8sII',b'HCSNLEX1',steps,len(rows))]
        for key,c in rows:
            parts.append(struct.pack('<BH',len(key),len(c))+key)
            parts.extend(struct.pack('<BH',y,n) for y,n in c)
        return b''.join(parts)
    cases={
        'missing_suffix':(2,[(b'a',[(27,2)]),(b'xy',[(27,1)])]),
        'wrong_byte':(2,[(b'a',[(3,2)]),(b'ba',[(4,1)])]),
        'siblings_overflow':(2,[(b'a',[(3,1),(4,1)]),(b'ba',[(3,1)]),(b'ca',[(3,1)])]),
        'duplicate_value':(2,[(b'z',[(1,1),(1,1)])]),
        'duplicate_key':(2,[(b'z',[(1,1)]),(b'z',[(2,1)])]),
        'order':(2,[(b'z',[(2,1),(1,1)])]),
        'bad_steps':(2,[(b'a',[(1,1)])]),
        'excess_order':(1,[(b'abcdef',[(1,1)])]),
        'zero_mass':(1,[(b'a',[(1,0)])])}
    for args in cases.values():
        b=packed(*args)
        reject(rt.Head.unpack,b,digest(b))
    # One reachable state at the full budget with a dense successor row.
    examples=[b'',b'x',b'0'*4097,np.random.default_rng(73).bytes(4097)]
    positive=[]
    for raw in examples:
        h=rt.Head()
        if raw:
            h.support(raw)
        b=h.pack()
        must(rt.Head.unpack(b,digest(b)).pack()==b,'weight round trip')
        positive.append([h.steps,len(h.v),len(b)])
    h=rt.Head()
    for i in range(4096):
        h.learned(b'abcde',i%256)
    b=h.pack()
    must(rt.Head.unpack(b,digest(b)).pack()==b,'all successors')
    positive.append([h.steps,len(h.v),len(b)])
    reject(h.learned,b'a',0)
    reject(rt.Head().learned,b'',1)
    reject(rt.Head().learned,b'a',256)
    reject(rt.Head().learned,b'a',True)
    reject(rt.Head().support,b'1'*4098)
    return dict(negative=list(cases),round_trips=positive,transition_errors=5)


def check_kernel():
    op=rt.Kernel()
    result=dict(kernel=op.identity,positive=boundary(op),rejections=numerical_rejections(op),
                weights=sparse(),checked_calls=op.calls)
    return result


if __name__=='__main__':
    print(json.dumps(check_kernel(),indent=2))
