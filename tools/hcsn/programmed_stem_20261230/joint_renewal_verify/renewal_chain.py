"""Independent powers, integer visit counts and binary64 reconstruction."""
from renewal_data import Q,S,K,F,ce,hi,lo,check,sha,initial,grid
from renewal_defects import dot,transform,audit_point
import json
import math


def mass_product(w,a):
    # Scatter mass by source, independent of the upstream transposed-column loop.
    new = [0]*len(a)
    for value,row in zip(w,a,strict=True):
        if value:
            for j,p in enumerate(row):
                if p:
                    new[j] += value*p
    return new


def float_product(u,v):
    # Same Python binary64 product and sum semantics, no matrix helper imports.
    return sum([u[i]*v[i] for i in range(len(u))])


def binary_step(w,y,score,weights,reward,start):
    step = float_product(w,reward)
    score += step
    next_mass = [float_product(w,col) for col in zip(*weights)]
    next_value = [bias+float_product(row,y) for row,bias in zip(weights,reward)]
    back = float_product(start,next_value)/4
    return next_mass,next_value,score,back,step


def tail_constraint(previous,parts,base,err):
    # ceil(K*((base+theta)/S + err)) == parts
    lo0 = (F(parts-1,K)-err)*S-base
    hi0 = (F(parts,K)-err)*S-base
    low = max(previous[0],math.floor(lo0)+1)
    high = min(previous[1],math.floor(hi0))
    check(low<=high,"incompatible rounded tail")
    return [low,high]


def verify_one(meta,proof,a,r,terms,tails,grouped,tag):
    L = meta["L"]
    key = meta["key"]
    size = len(a)
    n = size-L-1
    start = initial(L,tag)
    steps = (L,3*L,6*L)
    run = proof["runs"][tag]
    view = meta["evaluations"][tag]
    check(run["initial"]==tag==view["initial"])
    check(len(run["rows"])==6*L)
    check(view["metrics"]==[z for z in run["rows"] if z["metric"]])
    check(run["backward_ns"]==view["backward_ns"] and run["forward_ns"]==view["forward_ns"])
    cutoff = F(1,50 if L==4 else 100)
    occupancy = [start]
    # Probability to be in the first refractory state at exactly step t.
    visit = [int(i==n) for i in range(size)]
    value = [0]*size
    accumulated = 0
    weights = [[math.ldexp(v,-48) for v in row] for row in a]
    reward = [math.ldexp(v,-48) for v in r]
    state = [v/4 for v in start]
    backward = [0.]*size
    score = 0.
    passed = True
    points = []
    max_float = [0]*3
    checked = []
    for t,row in enumerate(run["rows"],1):
        check(row["k"]==t and row["metric"]==(t in steps))
        occupancy.append(mass_product(occupancy[-1],a))
        mass = occupancy[-1]
        denominator = 4*Q**t
        check(sum(mass)==denominator and min(mass)>=0,"forward mass")
        visit = transform(a,visit)
        check(mass[n]==dot(start,visit),"single event duality")
        accumulated = accumulated*Q+mass[n]
        prev = value
        value = [Q*b+c for b,c in zip(prev,visit)]
        check(value==[u*Q**(t-1)+dot(p,prev) for p,u in zip(a,r)],"backward recurrence")
        check(dot(start,value)==accumulated,"forward / backward identity")
        exact = F(accumulated,denominator)
        state,backward,score,back,inc = binary_step(state,backward,score,weights,reward,start)
        check(min(state)>=0 and min(backward)>=0)
        for name,val in dict(step_reward=inc,forward=score,backward=back,
                             tail=state[-1],mass=math.fsum(state)).items():
            check(val.hex()==row[name].hex(),(name,t,key))
        fwd = abs(F(score)-exact)
        rev = abs(F(back)-exact)
        distance = sum(abs(F(x)-F(z,denominator)) for x,z in zip(state,mass))
        errors = [hi(y) for y in (fwd,rev,distance)]
        check(errors==[row["float_forward"],row["float_back"],row["mass_l1"]])
        max_float = list(map(max,max_float,errors))
        data = proof["reference"][t]
        ref_lo,ref_hi = (F(dot(start,side),4*S) for side in zip(*data))
        check(row["reference"]==[lo(ref_lo),hi(ref_hi)],"reference projection")
        deviation = max(abs(ref_lo-F(score)),abs(ref_hi-F(score)))
        original = F(dot(start,proof["defect"][t-1]),4*S)+fwd
        check(row["deviation"]==hi(deviation) and row["total"]==hi(original))
        check(deviation<=original and hi(deviation)<=row["parts"],"original enclosure")
        tails = tail_constraint(tails,row["parts"],terms[t],fwd)
        check(deviation<=F(terms[t]+tails[0],S)+fwd,"all compatible tails enclose")
        # The measured threshold is an integer in the published decimal scale.
        observed = min(row["total"],row["parts"])<=K*cutoff
        check(observed==row["inside"],"threshold")
        if t in steps:
            passed &= observed
            endpoints = (ref_lo-exact,ref_hi-exact)
            point = audit_point(t,occupancy,grouped,fwd,endpoints,original)
            # The raw denominator is 2^(48t+2). Preserve the unreduced count.
            point.update(step=t,event_numerator=accumulated,denominator_pow2=48*t+2,
                analytic_minus_stored=[lo(endpoints[0]),hi(endpoints[1])],
                original_total=row["total"],original_parts=row["parts"],original_inside=observed,
                binary64_deviation=row["deviation"],binary64_arithmetic=hi(fwd))
            points.append(point)
        checked.append([t,accumulated,denominator,mass[n],mass[-1],*value])
    check(passed==run["passed"]==view["passed"])
    return dict(tag=tag,steps=len(checked),original_passed=passed,max_binary64=max_float,
                exact_trace_sha=sha(json.dumps(checked,separators=(",",":")).encode()),points=points),tails
