"""Arb proof of the unique interior minimum for the strict two-price neuron."""
from pathlib import Path
import json
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "contract-edit"))
import certificate_jacobian as prices

Q = prices.Q
D = prices.sigma**2/2
HILL = Q("0.03")**2
RESET = Q("0.65")
REFRACTORY = Q("0.05")
LEFT, RIGHT = Q("0.37"), Q("0.44")


def second_passage(terms,x):
    pieces=[]
    for p,v in terms:
        z=(v-x)/prices.sigma
        normal=prices.phi(z)
        pieces.append((p*x).exp()*(p**2*prices.cdf(z)-2*p*normal/prices.sigma-z*normal/prices.sigma**2))
    return sum(pieces)


def field(x, derivatives=True, alpha=prices.a0):
    basis=prices.basis(x)
    (e,loss),((ex,_),(lx,_))=prices.evaluate(basis,alpha)
    denom=loss**2+HILL
    h=x+e/10+Q("0.6")*loss**2/denom
    if not derivatives:
        return h
    hill1=2*HILL*loss/denom**2
    hill2=2*HILL*(HILL-3*loss**2)/denom**3
    h1=1+ex/10+Q("0.6")*hill1*lx
    shift=alpha-prices.a0
    a,hcash=prices.aa+prices.da*shift,prices.hh+prices.dh*shift
    principal,coupon=prices.p0+prices.dp*shift,prices.c0+prices.dc*shift
    bond=a+hcash-principal*loss
    source=prices.delta*x.exp()+bond-(1-prices.tax)*coupon-principal
    exx=(prices.r*e-prices.mu*ex-source)/D
    lxx=(hcash*second_passage(prices.fg[0],x)+(a-alpha)*second_passage(prices.fg[1],x))/principal
    h2=exx/10+Q("0.6")*(hill2*lx**2+hill1*lxx)
    return h,h1,h2


def cells(a,b,n):
    nodes=[a+(b-a)*i/n for i in range(n+1)]
    return [u.union(v) for u,v in zip(nodes,nodes[1:])]


def minmax_hull(items):
    merged=None
    for z in items:
        merged=z if merged is None else merged.union(z)
    return merged


def root_bracket(left=LEFT,right=RIGHT,sign=1,alpha=prices.a0,steps=110):
    assert sign*field(left,alpha=alpha)[1]<0 and sign*field(right,alpha=alpha)[1]>0
    for _ in range(steps):
        center=((left+right)/2).mid()
        slope=sign*field(center,alpha=alpha)[1]
        if slope<0:
            left=center
        elif slope>0:
            right=center
        else:
            raise ArithmeticError("Inconclusive slope sign; increase precision")
    return left.union(right)


def report():
    outer=minmax_hull(field(x,False) for dom in ((Q(0),LEFT),(RIGHT,RESET)) for x in cells(*dom,2048))
    curvature=minmax_hull(field(x)[2] for x in cells(LEFT,RIGHT,512))
    crit=root_bracket()
    uc,_,h2=field(crit)
    K=Q(2).sqrt()*prices.Q.pi()/h2.sqrt()
    turns={}
    for a,b,order,key in (("0",".15",1,"left_increasing"),(".15",".20",2,"maximum_window_curvature"),
            (".20",".37",1,"middle_decreasing"),(".44",".75",1,"right_increasing")):
        turns[key]=minmax_hull(field(x)[order] for x in cells(Q(a),Q(b),512))
    maximum=root_bracket(Q(".15"),Q(".20"),-1)
    return {**turns, "upper_fold_x":maximum,"upper_fold_u":field(maximum,False),"outside":outer,"curvature":curvature,"critical_x":crit,"critical_u":uc,
            "critical_hpp":h2,"period_prefactor":K,"wall_value":field(Q(0),False),
            "reset_value":field(RESET,False),"bracket_left_slope":field(LEFT)[1],
            "bracket_right_slope":field(RIGHT)[1]}


def run():
    result=report()
    assert result["outside"]>Q(".51509") and result["critical_u"]<Q(".506")
    assert result["curvature"]>Q("11.50")
    assert abs(result["critical_x"]-Q(".4040690554094795"))<Q("4e-17")
    assert abs(result["critical_u"]-Q(".5054776060880159"))<Q("2e-17")
    assert abs(result["period_prefactor"]-Q("1.089969885744494"))<Q("2e-16")
    assert result["left_increasing"]>Q(".29") and result["maximum_window_curvature"]<Q("-8.83")
    assert result["middle_decreasing"]<Q("-.268") and result["right_increasing"]>Q(".507")
    assert result["critical_u"]<result["wall_value"]<result["upper_fold_u"]<result["reset_value"]<Q(".75")
    return {"turn_partition_cells_each":512,"maximum_window":[".15",".20"],"right_extension":".75",
            "domain":["0",".65"],"convex_window":[".37",".44"],"outer_cells_each":2048,
            "inner_cells":512,"root_refinements":110,"bits":prices.ctx.prec,
            "enclosures":{k:prices.text_bounds(v) for k,v in result.items()},
            "point_balls":{k:v.str(36) for k,v in result.items() if k.startswith("critical_") or k.startswith("upper_fold_") or k=="period_prefactor"}}


if __name__=="__main__":
    print(json.dumps(run(),indent=2))
