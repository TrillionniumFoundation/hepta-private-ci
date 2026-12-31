"""Synthetic questions built from exact rational witnesses independent of the control words."""
from fractions import Fraction as F
from random import Random
from audit_fields import value,unit
Z=(0,)*6
A=(1,0,0,0,0,0)
B=(0,1,0,0,0,0)
R=(1,-1,0,0,0,0)
H=(8,0,0,0,0,0)

def v(x,u=Z):return str(x),u

def single():
    for rel in range(16):
        k=rel%4
        x,y=A,(A if k<2 else B)
        samples=[(2,3),(-2,3),(F(-1,3),F(5,7)),(2,2),(0,1),(0,0),(3,0),(1,-1)]
        for a,b in samples:
            if k==3 and not b:continue
            a,b=F(a),F(b)
            z=unit(k,x,y)[2]
            c=value(k,a,b)
            src={0:v(a,x),1:v(b,y),2:v(c,z)}
            for blank in range(4):
                facts=[(rel,0,1,2)]
                values={i:entry for i,entry in src.items() if i!=blank}
                goal=blank%3
                # A second possible exact completion demonstrates genuine non-identification.
                ambiguous=(k==2 and ((blank==0 and not b) or (blank==1 and not a)) or
                           k==3 and blank==1 and not a)
                if ambiguous:
                    alternative=F(17,11)
                    assert value(k,alternative if blank==0 else a,alternative if blank==1 else b)==c
                yield (values,facts,goal),None if ambiguous else src[goal],"undefined" if ambiguous else "ok"

def paths():
    # Each edge is bijective in the previous unknown at the chosen nonzero witness.
    rng=Random(714193)
    for n in range(72):
        length=2+n%7
        source={0:v(F(rng.choice((-7,-3,2,5))),A)}
        latent=dict(source)
        facts=[]
        left=0
        for i in range(length):
            rel=rng.randrange(16)
            op=rel%4
            x=F(latent[left][0])
            dx=latent[left][1]
            reverse=rng.randrange(2)
            right=2*i+1
            out=right+1
            while True:
                y=F(rng.choice((-4,-2,-1,1,2,3,4)),rng.choice((1,2,3)))
                z=value(op,y,x) if reverse else value(op,x,y)
                if z:break
            dy=dx if op<2 else rng.choice((A,B,Z))
            dz=unit(op,dy,dx)[2] if reverse else unit(op,dx,dy)[2]
            assert dz is not None
            latent[right]=source[right]=v(y,dy)
            latent[out]=v(z,dz)
            a,b=(right,left) if reverse else (left,right)
            facts.append((rel,a,b,out))
            left=out
        if n%2:
            source[left]=latent[left]
            del source[0]
            goal=0
        else:goal=left
        dims={goal:latent[goal][1]} if n%3 else None
        rng.shuffle(facts)
        yield "chain",(source,facts,goal,dims),latent[goal],"ok"
        yield "permuted",(dict(reversed(list(source.items()))),facts[::-1],goal,dims),latent[goal],"ok"
        # A separately supplied measurement of the output either closes the loop or contradicts it.
        t,dt=latent[goal]
        for delta in (0,1):
            extra={**source,100:v(1,dt),101:v(F(t)+1+delta,dt)}
            with_proof=[(0,goal,100,101)]+facts
            yield ("conflict" if delta else "redundant"),(extra,with_proof,goal,dims),(
                None if delta else latent[goal]),("conflict" if delta else "ok")

def cases():
    inputs={0:v(3,R),1:v(5,B)}
    add=(0,0,1,2)
    product=(6,0,1,2)
    same={0:v(2,A),1:v(3,A)}
    return {
      "typed":((inputs,[product],2,{2:A}),v(15,A),"ok"),
      "inverse":(({1:v(5,B),2:v(15,A)},[product],0),v(3,R),"ok"),
      "dimension_context":(({1:v(5,B),2:v(15,A)},[product],0,{0:A}),None,"unit_mismatch"),
      "declared_conflict":((same,[add],2,{0:B}),None,"unit_mismatch"),
      "two_known_mismatch":((inputs,[add],2),None,"unit_mismatch"),
      "inferred_conflict":(({0:v(1,A),1:v(1,A),3:v(1,B),4:v(1,B)},[add,(0,3,4,2)],2),None,"unit_mismatch"),
      "dimension_only":(({},[add],2,{0:A,1:A,2:B}),None,"unit_mismatch"),
      "overflow":(({0:v(1,H),1:v(1,A)},[product],2),None,"exponent_overflow"),
      "two_paths":(({**same,3:v(7,A),4:v(2,A)},[add,(1,3,4,2)],2),v(5,A),"ok"),
      "disagree":(({**same,3:v(8,A),4:v(2,A)},[add,(1,3,4,2)],2),None,"conflict"),
      "fully_known":(({**same,2:v(7,A)},[add],2),None,"conflict"),
      "disconnected":((same,[add,(0,3,4,5)],2),None,"unresolved"),
      "cycle_solved":(({**same,3:v(1,A)},[add,(1,2,0,1),(0,0,3,1)],2),v(5,A),"ok"),
      "cycle_bad":(({**same,3:v(2,A)},[add,(1,2,0,1),(0,0,3,1)],2),None,"conflict"),
      "cycle_wait":(({0:v(10),1:v(4)},[(0,2,3,0),(1,2,3,1)],2),None,"unresolved"),
      "same_blank":(({0:v(6)},[(0,1,1,0)],1),None,"unresolved"),
      "square":(({0:v(4)},[(2,1,1,0)],1),None,"unresolved"),
      "same_known":(({0:v(6)},[(1,0,0,1)],1),v(0),"ok"),
      "floating_zero":(({0:v(0)},[(2,0,1,0)],1),None,"undefined"),
      "zero_identity":(({0:v(0),2:v(8)},[(2,0,1,0),(1,2,1,0)],1),v(8),"ok"),
      "zero_divisor":(({0:v(2),1:v(0)},[(3,0,1,2)],2),None,"undefined"),
      "zero_conflict":(({0:v(0),1:v(3),2:v(1)},[(2,0,1,2)],0),None,"conflict"),
      "zero_impossible":(({0:v(0),2:v(1)},[(2,0,1,2)],1),None,"undefined"),
      "parse_zero":(({0:v("3/-0")},[],0),None,"zero"),
      "negative_ratio":(({0:v(7,A),2:v("-3/5",R)},[(15,0,1,2)],1),v("-35/3",B),"ok"),
      "no_facts":(({0:v("9/-3")},[],0),v(-3),"ok"),
      "unknown":((same,[add],9),None,"unknown"),
      "only_dimension":(({},[],2,{2:Z}),None,"unresolved"),
      "numeric_limit":(({0:v("9"*64),1:v(1)},[add],2),None,"capacity"),
      "max_graph":(({0:v(1)},[(2,i,0,i+1) for i in range(255)]+[(2,255,0,255)],255),v(1),"ok"),
      "max_id":(({2**31-1:v("-0")},[],2**31-1),v(0),"ok"),
      "too_many_facts":((same,[add]*257,2),None,"capacity"),
      "too_many_ids":((same,[(0,0,i,i+1) for i in range(1,256)],2),None,"capacity"),
      "bad_rel":((same,[(16,0,1,2)],2),None,"invalid"),
      "bad_id":((same,[(2,True,1,2)],2),None,"invalid"),
      "bad_value":(({0:v("3x")},[],0),None,"invalid"),
      "bad_dim":((same,[add],2,{2:(9,)*6}),None,"invalid"),
      "bad_output":((same,[add],False),None,"invalid"),
      "bad_fact":((same,[None],2),None,"invalid"),
      "bad_source":(({True:v(1)},[],0),None,"invalid"),
      "lists":(({0:["1.5",list(A)],1:["-2",list(A)]},[list(add)],2),v("-1/2",A),"ok"),
    }
