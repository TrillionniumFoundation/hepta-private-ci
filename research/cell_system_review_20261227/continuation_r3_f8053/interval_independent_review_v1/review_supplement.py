"""Independent, finite review checks; not training or a replacement proof."""
from decimal import Decimal, Context, localcontext
from fractions import Fraction
from itertools import product
from pathlib import Path
import hashlib
import json
import math
import time

import frozen_profile as frozen
from interval_forward import Interval as I, matrices, scalar, objective, Q, D, L, HEADS, PARAMETERS, C, PHI_TAIL

counter = 0
def require(condition, label):
    global counter
    counter += 1
    if not condition:
        raise AssertionError(label)

def contains(interval, value, label):
    require(interval.lo <= value <= interval.hi, label)

def clip(value):
    return min(Decimal(1), max(Decimal(0), value))

def independent_scalar(drive, clock, gate, b0, ready0):
    # Algebraically equivalent real affine flow. It uses the difference of two
    # exponentials / lambda gap, not the tested phi polynomial or its coefficients.
    k = {name: value.lo for name, value in C.items()}
    c = k["threshold"] - drive
    y = max(Decimal(0), c)
    z = (-y).exp()
    call = clip((1-z)**2*(k["call_a"]*(2+z)+k["call_u"]*(3+2*z+z*z))
                +k["call_w"]*(y*z**4-(1-z)))
    put = clip((1+3*y)*(-3*y).exp())
    hit = clip((Decimal(5)/8+y/2)*(-2*y).exp() if c >= 0
               else 1-Decimal(3)/8*(2*c).exp())
    dt = k["dt_floor"] + k["dt_range"]/(1+(-clock).exp())
    lam = Decimal(1)/2+hit
    equilibrium = Decimal(1)/2/lam
    steady = (3*call+9*put+4*equilibrium*hit)/16
    db = (-Decimal(3)/4*dt).exp()
    da = (-lam*dt).exp()
    coupling = Decimal(3)/16*hit*((db-da)/(lam-Decimal(3)/4)
                                 if lam != Decimal(3)/4 else dt*db)
    b = steady+db*(b0-steady)+coupling*(ready0-equilibrium)
    ready = equilibrium+da*(ready0-equilibrium)
    return b, ready, 6*(b-Decimal(3)/8)/(1+(-gate).exp())

def main():
    started=time.perf_counter_ns()
    layouts=frozen.layout()
    mapped=matrices(list(range(PARAMETERS)))
    for name,(weights,bias,rows,columns) in mapped.items():
        start,r,c=layouts[name]
        start-=frozen.PARAM_START
        require((rows,columns)==(r,c), "frozen matrix shape")
        require([Fraction(v)*Q for v in weights]==list(range(start,start+r*c)),
                "every frozen row-major weight position")
        require([Fraction(v)*Q for v in bias]==list(range(start+r*c,start+r*c+r)),
                "every frozen bias position")
    require(sum(len(w)+len(b) for w,b,_,_ in mapped.values())==PARAMETERS,
            "complete 37212 layout")
    require(tuple(frozen.FAMILIES)==("PERC","MEM","PRED","CTRL","VERIFY","ACT","LEARN"),
            "frozen head order")
    exact_dt=Fraction(.05)+Fraction(.95)
    require(exact_dt==1-Fraction(3,2**56), "exact binary64 time-step sum")
    exact_tail=Fraction(3,4)**65/math.factorial(66)/(1-Fraction(3,4)/67)
    require(Fraction(PHI_TAIL)>=exact_tail, "tail is outward")
    require(Fraction(PHI_TAIL)<Fraction(1,10**99), "tail scale")
    for left,right in [
        (I("-5","-2"),I("-4","-1")),
        (I("-3","2"),I("1","7")),
        (I("-3","2"),I("-7","-1")),
        (I("0","2"),I("-1","3")),
    ]:
        for a,b in product((left.lo,left.hi),(right.lo,right.hi)):
            contains(left*right,a*b,"wide product corner")
            if not right.lo<=0<=right.hi:
                contains(left/right,a/b,"wide quotient corner")

    threshold=C["threshold"].lo
    drives=[Decimal(-4),Decimal(0),threshold-Decimal("1e-50"),
            threshold,threshold+Decimal("1e-50"),Decimal(2),Decimal(4)]
    scalar_cases=0
    for drive,clock,gate,(b0,r0) in product(
        drives,[Decimal(-8),Decimal(0),Decimal(8)],[Decimal(-3),Decimal(3)],
        [(Decimal(0),Decimal(1)),(Decimal(1)/2,Decimal(1)/2),(Decimal(1),Decimal(0))]
    ):
        got=scalar(I(drive),I(clock),I(gate),I(b0),I(r0))
        expected=independent_scalar(drive,clock,gate,b0,r0)
        for interval,value in zip(got,expected):
            contains(interval,value,"real affine flow scalar high-precision cross-check")
        scalar_cases+=1
    # Hit branch hull with the threshold strictly inside the interval.
    region=I(threshold-Decimal("0.1"),threshold+Decimal("0.1"))
    got=scalar(region,I("-2","2"),I("-1","1"),I(0,1),I(0,1))
    for drive,clock,gate,b0,r0 in product(
        [region.lo,threshold,region.hi],[-2,0,2],[-1,1],[0,1],[0,1]
    ):
        expected=independent_scalar(drive,Decimal(clock),Decimal(gate),Decimal(b0),Decimal(r0))
        for interval,value in zip(got,expected):
            contains(interval,value,"threshold-crossing hull")

    # Sparse but genuinely nonlinear full network. Both RMS denominators feed
    # drive/time/gate; recurrent output enters both residual coordinates and all
    # seven readouts. Manual reference evaluates only the two nonzero coordinates.
    parameters=[0]*PARAMETERS
    def weight(name,row,col,numerator,denominator):
        at,rows,cols=layouts[name]
        parameters[at-frozen.PARAM_START+row*cols+col]=Q*numerator//denominator
    def bias(name,row,numerator,denominator):
        at,rows,_=layouts[name+".bias"]
        parameters[at-frozen.PARAM_START+row]=Q*numerator//denominator
    weight("input",0,0,1,4);weight("input",1,1,-1,8)
    bias("input",0,1,32);bias("input",1,-1,64)
    for layer in range(L):
        prefix=f"layer{layer}."
        weight(prefix+"drive",0,0,1,4);bias(prefix+"drive",0,layer,8)
        weight(prefix+"drive",1,1,-1,8);bias(prefix+"drive",1,1,16)
        weight(prefix+"time",0,1,-1,8);bias(prefix+"time",0,-1,4)
        weight(prefix+"time",1,0,1,16);bias(prefix+"time",1,1,8)
        weight(prefix+"gate",0,0,3,16);weight(prefix+"gate",1,1,-1,8)
        weight(prefix+"out",0,0,1,16);weight(prefix+"out",1,1,-1,32)
    for family,name in enumerate(frozen.FAMILIES):
        for h in range(4):
            weight("head."+name,h,h%2,family+1,16)
            bias("head."+name,h,h-2,32)
    features=[(Q//2,-Q//4),(-Q//8,3*Q//8),(Q//4,Q//8),(0,-Q//2)]
    rows=[(int(t==2),[a,b]+[0]*30) for t,(a,b) in enumerate(features)]
    targets=[[(h+t)%5*Q//32-Q//16 for h in range(HEADS)] for t in range(4)]
    initial=[Q//4]*(2*L*D)
    result=objective(parameters,rows,initial,targets)
    state=[Decimal(1)/4]*(2*L*D)
    manual_loss=Decimal(0)
    for event,((reset,features),target) in enumerate(zip(rows,targets)):
        if reset:state=[Decimal(1)/2]*(2*L*D)
        x=[Decimal(features[0])/Q/4+Decimal(1)/32,
           -Decimal(features[1])/Q/8-Decimal(1)/64]
        for layer in range(L):
            rms=((x[0]*x[0]+x[1]*x[1])/D+C["epsilon"].lo).sqrt()
            norm=[v/rms for v in x]
            drive=[norm[0]/4+Decimal(layer)/8,-norm[1]/8+Decimal(1)/16]
            clock=[-norm[1]/8-Decimal(1)/4,norm[0]/16+Decimal(1)/8]
            gate=[3*norm[0]/16,-norm[1]/8]
            mix=[]
            for channel in range(D):
                at=2*D*layer+channel
                d,t,g=(drive[channel],clock[channel],gate[channel]) if channel<2 else (Decimal(0),)*3
                b,r,m=independent_scalar(d,t,g,state[at],state[at+D])
                state[at],state[at+D]=b,r
                if channel<2:mix.append(m)
            x=[x[0]+C["residual"].lo*mix[0]/16,x[1]-C["residual"].lo*mix[1]/32]
        heads=[x[h%2]*(family+1)/16+Decimal(h-2)/32 for family in range(7) for h in range(4)]
        for index,(value,desired) in enumerate(zip(heads,target)):
            bound=result["heads"][event][index]
            contains(I(bound["lower"],bound["upper"]),value,"nonlinear full-network head")
            manual_loss+=(value-Decimal(desired)/Q)**2
    manual_loss/=2*len(rows)
    loss=result["loss"]
    contains(I(loss["lower"],loss["upper"]),manual_loss,"nonlinear complete objective")
    for value,bound in zip(state,result["state"]):
        contains(I(bound["lower"],bound["upper"]),value,"complete final state")
    return {
        "schema":"hepta.interval-independent-review-supplement.v1",
        "passed":True,"checks":counter,"scalar_point_cases":scalar_cases,
        "full_network_events":len(rows),"source_commit":"8d1179de0844ccc3346f11e626189c4807286c42",
        "interval_source_sha256":hashlib.sha256(Path("interval_forward.py").read_bytes()).hexdigest(),
        "frozen_layout_parameters":PARAMETERS,
        "binary64_constants_hex":{k:float(v.lo).hex() for k,v in C.items()},
        "exact_dt_sum_minus_one":str(exact_dt-1),
        "nonlinear_loss":loss,"high_precision_loss":str(manual_loss),
        "elapsed_ns":time.perf_counter_ns()-started,
        "scope":"Independent layout/branch/algebraic finite checks using 240-digit alternative affine flow; no training, model callback, threshold change, or independent proof of Decimal.",
    }

if __name__=="__main__":
    with localcontext(Context(prec=240)):
        result=main()
    raw=json.dumps(result,indent=2,sort_keys=True)+"\n"
    Path("INDEPENDENT_INTERVAL_SUPPLEMENT_V1.json").write_text(raw)
    print(raw,end="")
