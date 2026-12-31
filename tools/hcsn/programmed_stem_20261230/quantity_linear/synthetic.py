"""Independent exact witnesses and closed-form oracles for two coupled measurement families."""
from fractions import Fraction as F
from random import Random

Z=(0,)*6
A=(1,0,0,0,0,0)
B=(0,1,0,0,0,0)
R=(1,-1,0,0,0,0)
P=(8,0,0,0,0,0)
M=(-8,0,0,0,0,0)
H="9"*64

def v(number,dim=Z):return str(number),dim

def weights(a,b,x,y,offset=0,reverse=False):
    total=x+y
    cost=a*x+b*y+offset
    known={10:v(a,R),11:v(b,R),12:v(total,B),13:v(cost,A)}
    facts=[(12,0,1,12),(6,10,0,2),(14,1,11,3),(0,2,3,13)]
    dims=None if not reverse else {0:B,3:A}
    if reverse:facts=facts[::-1]
    # Independent closed form. Equal prices leave only a consistency condition.
    if a==b:
        expected=None
        status="inconsistent" if cost!=a*total else "rank_deficient"
    else:
        recovered=(cost-b*total)/(a-b)
        assert recovered==x
        expected=v(recovered,B)
        status="ok"
    return (known,facts,0,dims),expected,status

def ratio(a,b,y,reverse=False):
    # Unknown x in A, y in B and w in A. x/y=a, b*y=w and x+w=total.
    total=(a+b)*y
    known={10:v(a,R),11:v(b,R),12:v(total,A)}
    facts=[(15,0,1,10),(2,11,1,2),(4,0,2,12)]
    if reverse:facts=facts[::-1]
    if a+b==0:expected,status=None,"rank_deficient"
    elif total==0:expected,status=None,"undefined"
    else:
        recovered=total/(a+b)
        assert recovered==y
        expected,status=v(recovered,B),"ok"
    return (known,facts,1),expected,status

def family():
    rng=Random(8234721)
    def draw():return F(rng.choice([-9,-7,-5,-3,-2,1,2,3,6,7,8]),rng.randint(1,7))
    for i in range(48):
        a=draw()
        b=draw()
        while a==b or a+b==0:b=draw()
        x,y=draw(),draw()
        for reverse in (False,True):
            yield ("weights_reordered" if reverse else "weights"),*weights(a,b,x,y,reverse=reverse)
            yield ("ratio_reordered" if reverse else "ratio"),*ratio(a,b,y,reverse)
        if i<12:
            yield "parallel",*weights(a,a,x,y)
            yield "contradiction",*weights(a,a,x,y,offset=F(1,17))
            yield "excluded_zero",*ratio(a,b,F(0))
            yield "parallel_ratio",*ratio(a,-a,y)

def edge_cases():
    core=({10:v(10,A),11:v(4,A)},[(0,0,1,10),(1,0,1,11)])
    passthrough={0:v(1,A),1:v(3,A)}
    relation=(0,0,1,2)
    return {
        "coupled":((*core,0),v(7,A),"ok"),
        "coupled_second":((*core,1),v(3,A),"ok"),
        "coupled_context":((*core,1,{0:B}),None,"unit_mismatch"),
        "coupled_redundant":((core[0],core[1]*2,0),v(7,A),"ok"),
        "coupled_bad":(({**core[0],12:v(11,A)},core[1]+[(0,0,1,12)],0),None,"inconsistent"),
        "triangular":(({9:v(6,A),10:v(1,A)},[(0,1,1,9),(1,1,10,2)],2),v(2,A),"ok"),
        "known_factor":(({10:v(3,R),11:v(1,R),12:v(17,A)},[(1,10,11,2),(2,2,0,1),(0,1,1,12)],0),v("17/4",B),"ok"),
        "bad_scale":(({10:v(3,R),11:v(1,A),12:v(17,A)},[(1,10,11,2),(2,2,0,1),(0,1,1,12)],0),None,"unit_mismatch"),
        "unknown_dimension":(({},[(0,0,1,2)],0),None,"unit_unknown"),
        "power":(({2:v(9)},[(2,0,0,2)],0,{0:Z}),None,"nonlinear"),
        "square_zero":(({2:v(0)},[(2,0,0,2)],0,{0:Z}),None,"nonlinear"),
        "cancel":(({10:v(0)},[(1,1,1,10)],1),None,"rank_deficient"),
        "cancel_conflict":(({10:v(1)},[(1,1,1,10)],1),None,"inconsistent"),
        "zero_price":(({10:v(0,R),12:v(2,A)},[(2,10,0,12)],0),None,"inconsistent"),
        "zero_denominator":(({10:v(0),11:v(3)},[(3,0,10,11)],0),None,"undefined"),
        "crossed_zero":(({10:v(2)},[(3,0,0,10)],0,{0:Z}),None,"undefined"),
        "self_ratio":(({10:v(1)},[(3,0,0,10)],0,{0:Z}),None,"rank_deficient"),
        "nonzero_divisor":(({10:v(5,R),11:v("3/2",A)},[(7,1,10,0),(0,1,1,11)],0),v("3/20",B),"ok"),
        "rank_target_known":(({10:v(6,A),11:v(1,B)},[(0,0,0,10),(0,1,2,11)],0),None,"rank_deficient"),
        "one_step":((passthrough,[relation],2),v(4,A),"ok"),
        "too_many_rows":((core[0],core[1]*17,0),None,"linear_budget"),
        "too_many_unknowns":(({20:v(6,A)},[(0,i,i,20) for i in range(13)],0),None,"linear_budget"),
        "maximum":(({20:v(6,A)},[(0,i,i,20) for i in range(12)]+[(0,9,9,20)]*20,0),v(3,A),"ok"),
        "wide_cancel":weights(F(H),-F(H),F(1,2),F(1,2)),
        "width":(({10:v(H,A),11:v("-"+H,A)},core[1],0),None,"capacity"),
        "exponent":(({10:v(3,P),11:v(4,M),12:v(6,P),13:v(8,M)},
            [(2,10,0,1),(2,11,0,2),(0,1,1,12),(0,2,2,13)],0),None,"exponent_overflow"),
    }
