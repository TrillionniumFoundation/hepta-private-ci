"""Two different binary processes with identical two-observation laws. Exact cohort risks."""
from hashlib import sha256
from itertools import product
import json
from math import comb
from pathlib import Path
import sys

from lineage_arithmetic import sealed_load
from lineage_source import check,digest,wire

Q=1<<32
M=1<<28
BAD=2**64-1
HERE=Path(__file__).resolve().parent


def nearest(x,n):
    return (x+n//2)//n


def load(folder):
    raw=(folder/"manifest.json").read_bytes()
    check(raw==(HERE/"reg59_native.json").read_bytes())
    check(sha256(raw).hexdigest()=="8eb143bea5f13ec98f5b0315f1144c9462b84d2868a98352390f32107d5c7cfc")
    owned=[]
    fn={}
    for name,it in json.loads(raw)["artifacts"].items():
        check(sha256((HERE/it["source"]).read_bytes()).hexdigest()==it["source_sha256"])
        fn.update(sealed_load(folder/(name+".so"),it,owned,{name:2}))
    return owned,fn["regstep"],fn["regread"]


def model():
    # Exact masses out of 128 for the first triple. Success rates out of 56.
    out=[]
    pair_d=[0]*4
    pair_s=[0]*4
    for a,b,c in product(range(2),repeat=3):
        d=(5 if a==b else 3)*(5 if b==c else 3)
        k=a+b+c
        s=3**k+3**(3-k)
        # Conditional fourth-bit probabilities for both latent regimes.
        pd=(5 if c else 3)*7
        ps=nearest(14*(3**(k+1)+3**(3-k)),s)
        check(s*ps==14*(3**(k+1)+3**(3-k)))
        pair_d[2*a+b]+=d
        pair_s[2*a+b]+=s
        out.append([d,s,pd,ps])
    check(pair_d==pair_s==[40,24,24,40])
    check(out[1]==[15,12,35,21])
    return out


def distribution(n):
    # All equal, alternating, one switch. Counts include all permutations.
    for i in range(n+1):
        for j in range(n+1-i):
            k=n-i-j
            order=comb(n,i)*comb(n-i,j)
            yield order,50**i*18**j*60**k,56**i*24**j*48**k


def evaluate(n,rows,step,read):
    total=2*128**(n+1)
    base=56*Q*Q*total
    keys=("gate","exact","wrong","fixed","current","stable","last","Jeffreys","oracle","hard")
    sums={k:0 for k in keys}
    one=[{k:0 for k in keys} for _ in range(2)]
    errors=0
    worst=0
    switches=0
    trials=0
    seen=0
    trace=sha256()
    for order,md,ms in distribution(n):
        prior=nearest(M*md,md+ms)
        other=nearest(M*ms,md+ms)
        for i,(d,s,pd,ps) in enumerate(rows):
            w,z=md*d,ms*s
            post=step(prior,i)
            num=prior*d
            denom=num+(M-prior)*s
            check(post==nearest(M*num,denom))
            score=read(post,i)
            check(score==nearest(16*(post*pd+(M-post)*ps),56))
            direct=nearest(Q*(w*pd+z*ps),56*(w+z))
            reset=read(step(M//2,i),i)
            alt=read(step(other,i),i)
            a=nearest(pd*Q,56)
            b=nearest(ps*Q,56)
            v=dict(gate=score,exact=direct,wrong=alt,fixed=nearest((pd+ps)*Q,112),current=reset,
                   stable=b,last=a,Jeffreys=(2*i.bit_count()+1)*Q//8,hard=a if w>z else b)
            trials+=1
            worst=max(worst,abs(score-direct))
            errors+=int(score!=direct)
            switches+=order*(w+z)*int((score>Q//2)!=(reset>Q//2))
            seen+=order*(w+z)
            for r,(weight,p,oracle) in enumerate(((w,pd,a),(z,ps,b))):
                mass=order*weight
                for key,value in {**v,"oracle":oracle}.items():
                    cost=mass*((56-p)*value**2+p*(Q-value)**2)
                    sums[key]+=cost
                    one[r][key]+=cost
            trace.update(wire([i,prior,post,score,direct,alt]))
    check(trials==8*comb(n+2,2) and seen==total)
    check(sums["oracle"]<=sums["exact"]<=min(sums[k] for k in keys if k!="oracle"))
    check(worst<=8)
    def rate(cost,den=base):
        return nearest(cost*10**15,den)
    return dict(n=n,labels=3*(n+1),trials=trials,table=digest([base,sums,one]),
                all={k:rate(t) for k,t in sums.items()},
                regimes=[{k:rate(2*t) for k,t in row.items()} for row in one],
                error_patterns=errors,max_ticks=worst,trace=trace.hexdigest(),
                changed=rate(switches,total))


def run(folder):
    owned,step,read=load(folder)
    check(owned)
    rejected=tested=0
    for p,i in product((0,1,M//2,M-1,M,M+1,BAD),(*range(10),BAD)):
        if i>7 or p>M:
            check(step(p,i)==read(p,i)==BAD)
            rejected+=2
        else:
            d,s,x,y=model()[i]
            check(step(p,i)==nearest(p*d*M,p*d+(M-p)*s))
            check(read(p,i)==nearest(16*(p*x+(M-p)*y),56))
            tested+=2
    rows=model()
    tests=[evaluate(n,rows,step,read) for n in (0,1,2,4,8,16,32,64,128)]
    check(all(t["all"]["oracle"]==tests[0]["all"]["oracle"] for t in tests))
    check(all(a["all"]["exact"]>b["all"]["exact"] for a,b in zip(tests,tests[1:])))
    return dict(scale=10**15,raw=rows,tests=tests,boundary=tested,rejected=rejected)


if __name__=="__main__":
    sys.stdout.buffer.write(wire(run(Path(sys.argv[1]))))
