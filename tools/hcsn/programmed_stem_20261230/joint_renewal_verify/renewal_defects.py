"""Integer Bellman residuals, original proof audit and post-hoc block proofs."""
from renewal_data import Q,S,K,F,ce,hi,lo,check,sha
import json


def dot(a,b):
    return sum(x*y for x,y in zip(a,b,strict=True))


def transform(a,f):
    return [dot(row,f) for row in a]


def envelope(low,high):
    return [max(-l,h) for l,h in zip(low,high,strict=True)]


def verify_defects(proof,a,r,eps,eta):
    """Keep both signs before applying the original per-state absolute bound."""
    v = proof["reference"]
    kernels = proof["transitions"]
    m = len(a)
    prior = [0]*m
    residuals = [None]
    terms = [None]
    accumulation = 0
    for t in range(1,len(v)):
        oldlo,oldhi = zip(*v[t-1])
        rawlo,rawhi = zip(*v[t])
        low = [Q*rawlo[i]-S*r[i]-dot(row,oldhi) for i,row in enumerate(a)]
        high = [Q*rawhi[i]-S*r[i]-dot(row,oldlo) for i,row in enumerate(a)]
        check(all(l<=h for l,h in zip(low,high)))
        residuals.append((low,high))
        current = proof["defect"][t-1]
        check(len(current)==m)
        for i,row in enumerate(a):
            rhs = dot(row,prior)+max(-low[i],high[i])
            check(type(current[i])==int and (current[i]-1)*Q<rhs<=current[i]*Q,
                  ("Bellman ceiling",t,i))
        prior = current
        # Check every row with the local monotone envelope, including the R0 age term.
        old = proof["limits"][t-1]
        raw = max(dot(old,[p[1] for p in z[:-1]]) for z in kernels)
        accumulation += ce(raw,S)
        quantization = t*eta+eps*(t*(t-1)//2)
        parts = proof["parts"][t-1]
        check(parts["cells"]==hi(F(accumulation,S)) and parts["storage"]==hi(F(quantization,S)))
        terms.append(accumulation+quantization)
    return residuals,terms


def blocks(a,residuals,length):
    """Accumulate signed residuals over a fixed number of steps before abs."""
    out = {}
    low = high = [0]*len(a)
    for k,(left,right) in enumerate(residuals[1:],1):
        offset = (k-1)%length
        if not offset:
            low,high = left,right
        else:
            oldlo,oldhi = transform(a,low),transform(a,high)
            low = [x*Q**offset+y for x,y in zip(left,oldlo)]
            high = [x*Q**offset+y for x,y in zip(right,oldhi)]
        if k%length==0:
            out[k] = (low,high,envelope(low,high))
    return out


def certificates(t,occupancy,grouped):
    """Compute all bounds from local blocks alone. No endpoint values are arguments."""
    denominator = 4*S*Q**t
    results = {}
    single = {}
    for size in (1,2,4):
        check(t%size==0)
        rows = []
        total = [0,0,0,0]
        for k in range(size,t+1,size):
            low,high,mag = grouped[size][k]
            w = occupancy[t-k]
            shift = 48*(k-size)
            left = dot(w,low)<<shift
            right = dot(w,high)<<shift
            state = dot(w,mag)<<shift
            scalar = max(-left,right)
            check(left<=right and 0<=scalar<=state)
            if size==1:
                single[k] = left,right
            else:
                check((left,right)==tuple(sum(single[j][b] for j in range(k-size+1,k+1))
                                          for b in (0,1)),"signed chain identity")
            total = [x+y for x,y in zip(total,(left,right,state,scalar),strict=True)]
            rows.append([k,lo(F(left,denominator)),hi(F(right,denominator)),
                         hi(F(state,denominator)),hi(F(scalar,denominator))])
        results[size] = (tuple(F(x,denominator) for x in total),rows)
    for i in (2,3):
        check(results[4][0][i]<=results[2][0][i]<=results[1][0][i],"triangle nesting")
    return results


def audit_point(t,occupancy,grouped,arith,endpoint,official):
    computed = certificates(t,occupancy,grouped)
    low,high = computed[1][0][:2]
    check(low<=endpoint[0]<=endpoint[1]<=high,"signed telescoping")
    check(computed[1][0][2]+arith<=official,"raw vs propagated")
    points = {}
    for size,(value,rows) in computed.items():
        check((low,high)==value[:2])
        points[str(size)] = dict(state=hi(value[2]+arith),projection=hi(value[3]+arith),
            blocks_sha=sha(json.dumps(rows,separators=(",",":")).encode()),
            blocks=rows)
    return dict(signed_hull=[lo(low),hi(high)],post_hoc=points)
