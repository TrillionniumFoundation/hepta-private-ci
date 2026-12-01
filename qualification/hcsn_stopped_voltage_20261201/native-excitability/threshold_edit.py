"""Certify finite direct control of the genuine global firing-onset fold."""
import json

from fold_certificate import HILL, LEFT, RIGHT, RESET, Q, cells, field, minmax_hull, prices, root_bracket

A_LO,A_HI=Q(".599"),Q(".601")
X_LO,X_HI=Q(".402"),Q(".406")


def sensitivities(x,alpha):
    basis=prices.basis(x)
    _,_,_,eax,_,n0x,_,nax=basis
    (_,l),((_,ea),(lx,la))=prices.evaluate(basis,alpha)
    principal=prices.p0+prices.dp*(alpha-prices.a0)
    lxa=(nax*prices.p0-n0x*prices.dp)/principal**2
    denom=l*l+HILL
    hp=2*HILL*l/denom**2
    hpp=2*HILL*(HILL-3*l*l)/denom**3
    ha=ea/10+Q(".6")*hp*la
    hxa=eax/10+Q(".6")*(hpp*la*lx+hp*lxa)
    return ha,hxa


def threshold(alpha):
    x=root_bracket(X_LO,X_HI,alpha=alpha,steps=78)
    return x,field(x,False,alpha)


def solve_target(target):
    # The fold value decreases strictly in alpha throughout the certified interval.
    lo,hi=A_LO,A_HI
    assert threshold(lo)[1]>target and threshold(hi)[1]<target
    for _ in range(50):
        mid=((lo+hi)/2).mid()
        val=threshold(mid)[1]
        if val>target:lo=mid
        elif val<target:hi=mid
        else:raise ArithmeticError("Indeterminate bisection sign")
    return lo.union(hi)


def run():
    alphas=A_LO.union(A_HI)
    outside=minmax_hull(field(x,False,alphas) for a,b in ((Q(0),LEFT),(RIGHT,RESET)) for x in cells(a,b,1024))
    curvature=minmax_hull(field(x,alpha=alphas)[2] for x in cells(LEFT,RIGHT,384))
    left=field(X_LO,alpha=alphas)[1]
    right=field(X_HI,alpha=alphas)[1]
    testpoint=field(Q(".404"),False,alphas)
    assert outside>testpoint and outside<Q(1)
    assert curvature>Q(10) and left<0<right
    # The unique root for all these alphas lies in [X_LO,X_HI].
    ha=minmax_hull(sensitivities(x,alphas)[0] for x in cells(X_LO,X_HI,64))
    assert ha<Q("-.20") and ha>Q("-.4")
    x,uc=threshold(prices.a0)
    center_ha,hxa=sensitivities(x,prices.a0)
    slope_x=-hxa/field(x)[2]
    edits=[]
    for change in (Q("-.0001"),Q(".0001")):
        alpha=solve_target(uc+change)
        shift=alpha-prices.a0
        edits.append({"requested_shift":change.str(8),"unique_alpha":alpha.str(23),
                      "coupon":(prices.c0+prices.dc*shift).str(23),"principal":(prices.p0+prices.dp*shift).str(23),
                      "fixed_u_equals_original_fold":"repetitive_firing" if change>0 else "rest_from_reset"})
    return {"alpha_domain":[".599",".601"],"uniform_x_bracket":[".402",".406"],
            "outer_H_lower":outside.lower().str(17),"trial_H_upper":testpoint.upper().str(17),
            "uniform_local_curvature_lower":curvature.lower().str(17),
            "branch_slope_enclosure":prices.text_bounds(ha),"central_du_dalpha":center_ha.str(30),
            "central_dx_dalpha":slope_x.str(30),"edits":edits}


if __name__=="__main__":
    print(json.dumps(run(),indent=2,allow_nan=False))
