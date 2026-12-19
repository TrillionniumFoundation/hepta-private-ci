"""Lift the two-cell certificate to one source and four downstream cells."""
import sys
sys.dont_write_bytecode=True
import json
from collections import Counter
import sampled as s
from continuous import I, S, HERE, check, d, zero, bounds

limits = [
    ((-280,-190),(-20,20),(-25,-8)),
    ((-160,-10),(25,77),(-28,-15)),
    ((20,190),(63,91),(-27,-2)),
    ((130,240),(40,102),(-25,19)),
]
regions = [tuple(s.interval(*v) for v in block) for block in limits]
negative_steps = [5,7,11,15]
positive_steps = [16,18,20,22]


def tick(state,pulse=False):
    x,u,blocks = state
    x,u = s.update(x,u,s.source,I(3,38) if pulse else zero)
    incoming = x
    new = []
    for m,y,b in blocks:
        y,b = s.update(y,b,s.target,I(45,100)*s.activation(m))
        m = I(35,100)*m+I(26,10)*(incoming-d)+s.error
        new.append((m,y,b))
        incoming = y
    return x,u,new


def inside(state):
    x,u,blocks = state
    if not s.inside((x,u,*blocks[0])):
        return False
    return all(r.lo<=v.lo and v.hi<=r.hi
               for block,region in zip(blocks,regions) for v,r in zip(block,region))


def entry():
    state = d,zero,[(zero,d,zero)]*4
    maybe, sure = {}, {}
    for t in range(1,39):
        state = tick(state,t==1)
        for i,x in enumerate([state[0], *[b[1] for b in state[2]]]):
            if x.lo<=0:
                maybe.setdefault(i+1,t)
            if x.hi<0:
                sure.setdefault(i+1,t)
    check(len(sure)==5,"entry negative")
    check(inside(state),"chain entry")
    return [[maybe[j],sure[j]] for j in range(1,6)]


def discharge(noise):
    """After disconnecting the source, a monotone scalar majorant for receivers."""
    eta = I(92,100)
    check((eta*eta-I(84,100)).lo>0,"norm upper bound")
    max_e,max_m = I(175,100),I(63,10)
    xmax,umax = I(157,100),I(43,100)
    check((max_e*max_e-xmax*xmax-3*umax*umax).lo>0,"initial norm")
    check((max_m-I(35,100)*max_m-I(26,10)*xmax-noise).lo>0,"message invariant")
    first = {}
    e,m = [max_e]*4,[max_m]*4
    for t in range(1,501):
        e2,m2 = [],[]
        for j in range(4):
            # Clip at the proved invariant rectangle. Each formula maps
            # nonnegative upper bounds monotonically into upper bounds.
            stim = min((I(205,100)*m[j-1]).hi,S) if j>0 else 0
            en = eta*e[j]+I(171,1000)*I.raw(stim,stim)+2*noise
            v = min(en.hi,max_e.hi)
            en = I.raw(v,v)
            mn = I(35,100)*m[j]+I(26,10)*en+noise
            v = min(mn.hi,max_m.hi)
            mn = I.raw(v,v)
            check(en.hi<=e[j].hi and mn.hi<=m[j].hi,"monotone envelope")
            if en.hi<d.lo:
                first.setdefault(j+2,t)
            e2.append(en)
            m2.append(mn)
        e,m = e2,m2
    check(len(first)==4,"eventual silence")
    return dict(noise_upper=noise.hi, last_possible_down_before=first,
                norm_upper_at_500=[v.hi for v in e])


def verify():
    arrivals = entry()
    dist = Counter()
    neg = [-S]*4
    pos = [S]*4
    for x in s.split(s.region[0],8):
        for u in s.split(s.region[1],100):
            state = (x,u,regions)
            for t in range(1,26):
                state = tick(state)
                for j,(_,y,_) in enumerate(state[2]):
                    if t==negative_steps[j]:
                        neg[j]=max(neg[j],y.hi)
                    if t==positive_steps[j]:
                        pos[j]=min(pos[j],y.lo)
                if t==15:
                    check(state[0].lo>0,"source up")
                if t>=23 and inside(state):
                    dist[t]+=1
                    break
            else:
                raise ArithmeticError(("joint return failed",bounds(x),bounds(u),
                    [[bounds(v) for v in block] for block in state[2]]))
    check(max(neg)<0 and min(pos)>0, f"down/up failed {neg}, {pos}")
    return dict(scale=S, blocks_hundredths=limits, first_down=arrivals,
                disconnect=[discharge(zero),discharge(I(1,10**7))],
                source_boxes=800, returns=dict(dist), receiver_down_steps=negative_steps,
                receiver_down_upper=neg, receiver_up_steps=positive_steps,receiver_up_lower=pos)


if __name__=="__main__":
    result = verify()
    print(result)
    (HERE/"chain.json").write_text(json.dumps(result,indent=2)+"\n")
