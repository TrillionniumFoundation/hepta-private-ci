"""Sharp two-question evidence bound for a predeclared direction. Independent exact fractions."""
from fractions import Fraction as Q
from itertools import product
import json

from ..student_teacher_liftnoise import analyze as a

check=a.check
P0,P1,R=a.NULL,a.ALTERNATIVE,a.FLOOR
SIZE_ZERO=1-(1-P0)*R**2
SIZE_ONE=P1*(1-(1-R)**2)
KEYS=("FF","FL","LF","LL")
MODES=("worst","symmetric")


def probabilities(triple,truth):
    """Each triple gives Pr(first-mentioned answer) initially, after F, after L."""
    left,right=(R,1) if truth=="F" else (0,1-R)
    check(len(triple)==3 and all(left<=x<=right for x in triple))
    i,j,k=triple
    return (i*j,i*(1-j),(1-i)*k,(1-i)*(1-k))


def mixture(share,f,l):
    x=probabilities(f,"F")
    y=probabilities(l,"L")
    mass=tuple(share*u+(1-share)*v for u,v in zip(x,y,strict=True))
    check(min(mass)>=0 and sum(mass)==1)
    return mass


def witness(mode):
    """Make the non-LL conditional transcript exactly the same for both population shares."""
    check(mode in MODES)
    yes=(R,Q(97,100),R) if mode=="worst" else (R,)*3
    no=(Q(0),)*3 if mode=="worst" else (1-R,)*3
    alt=mixture(P1,yes,no)
    first=1-alt[-1]
    check(first==(SIZE_ONE if mode=="worst" else Q(91,100)))
    bad_l=(1-R,)*3
    bad_l_path=probabilities(bad_l,"L")
    want=tuple(x*SIZE_ZERO/first for x in alt[:3])+(1-SIZE_ZERO,)
    bad_f_path=tuple((z-(1-P0)*y)/P0 for z,y in zip(want,bad_l_path,strict=True))
    b=bad_f_path[0]+bad_f_path[1]
    bad_f=(b,bad_f_path[0]/b,bad_f_path[2]/(1-b))
    check(bad_f_path[3]==0 and probabilities(bad_f,"F")==bad_f_path)
    null=mixture(P0,bad_f,bad_l)
    check(null==want and first>SIZE_ZERO)
    check(all(u*first==v*SIZE_ZERO for u,v in zip(null[:3],alt[:3],strict=True)))
    tv=sum(abs(x-y) for x,y in zip(null,alt,strict=True))/2
    check(tv==first-SIZE_ZERO)
    return dict(null_first=list(map(str,bad_f)),null_last=list(map(str,bad_l)),
                alt_first=list(map(str,yes)),alt_last=list(map(str,no)),null=list(map(str,null)),
                alt=list(map(str,alt)),conditional=list(map(str,[x/first for x in alt[:3]])),tv=str(tv))


def enumerate_filters():
    """Extrema are at the eight endpoint channels for each actual direction."""
    result={}
    for bits in product((0,1),repeat=4):
        def bounds(truth):
            endpoints=(R,Q(1)) if truth=="F" else (Q(0),1-R)
            outcomes=[]
            for rates in product(endpoints,repeat=3):
                row=probabilities(rates,truth)
                outcomes.append(sum(u*v for u,v in zip(row,bits,strict=True)))
            return min(outcomes),max(outcomes)
        lo_f,hi_f=bounds("F")
        lo_l,hi_l=bounds("L")
        zero=max(hi_l,P0*hi_f+(1-P0)*hi_l)
        one=min(lo_f,P1*lo_f+(1-P1)*lo_l)
        follow_f=bits[0]!=bits[1]
        follow_l=bits[2]!=bits[3]
        result["".join(map(str,bits))]=dict(max_null=str(zero),min_alt=str(one),gap=str(one-zero),
            need_first=len(set(bits))>1,follow_f=follow_f,follow_l=follow_l)
    check(max(Q(v["gap"]) for v in result.values())==SIZE_ONE-SIZE_ZERO)
    check(Q(result["1110"]["gap"])==SIZE_ONE-SIZE_ZERO)
    return result


def failures():
    # Perfectly copied replies leave single-answer evidence, even if each marginal is 0.9.
    copied=a.channel(R,P1)
    check(copied<SIZE_ZERO)
    # Under the viable null, retaining only F first replies produces apparent unanimous support.
    retain=P0*R+(1-P0)*(1-R)
    # Shared intent across all households breaks a conditional share bound.
    latent=P0
    return dict(copied_alt=str(copied),copied_indistinguishable=a.boundary(),
                conditioned_on_F=dict(kept=str(retain),reported="1"),shared_null=str(latent))


if __name__=="__main__":
    print(json.dumps(dict(witness={k:witness(k) for k in MODES},filters=enumerate_filters(),
                          failures=failures()),indent=2,sort_keys=True))
