"""Independent rational score and interval-certified conditional permutation tail bound."""
import argparse
from collections import Counter
from fractions import Fraction as Q
import itertools
import json
import math
from pathlib import Path

import mpmath as mp
import numpy as np

HERE=Path(__file__).resolve().parent
mp.iv.dps=42


def iv(n):
    n=Q(n)
    return mp.iv.mpf(n.numerator)/n.denominator


def row_mgf(d,weight,lam,exact=False):
    """Coefficient of t^k u^q tracking plus positions and optional neutral position."""
    m=len(d)
    k,q=divmod(m,2)
    mean=Q(sum(d),m)
    # Centering all intervals cancels because plus and minus counts coincide.
    factors=[lam*weight*(value-mean)/(k*mean) for value in d]
    # Last minus/plus choices preserve mass after dividing by the label count.
    if exact:
        plus=[mp.iv.exp(iv(z)) for z in factors]
        minus=[1/v for v in plus]
        dp=[[mp.iv.mpf(0) for _ in range(k+1)] for _ in range(q+1)]
        dp[0][0]=mp.iv.mpf(1)
        for high,low in zip(plus,minus):
            new=[[dp[h][a]*low for a in range(k+1)] for h in range(q+1)]
            for h in range(q+1):
                for a in range(1,k+1):
                    new[h][a]+=dp[h][a-1]*high
                if h:
                    for a in range(k+1):
                        new[h][a]+=dp[h-1][a]
            dp=new
        coeff=dp[q][k]
    else:
        x=np.array([float(v) for v in factors])
        dp=np.zeros((q+1,k+1))
        dp[0,0]=1
        for high in np.exp(x):
            new=dp/high
            new[:,1:]+=dp[:,:-1]*high
            if q:
                new[1:]+=dp[:-1]
            dp=new
        coeff=dp[q,k]
    return coeff/(math.comb(m,k)*math.comb(m-k,k))


def enumerated_fixture():
    tests=[]
    for d in [(5,13,20,22),(5,13,20,22,29)]:
        m=len(d)
        k=m//2
        weight=Q(1,3)
        lam=7
        total=mp.iv.mpf(0)
        for p in itertools.permutations(d):
            s=Q(sum(p[-k:])-sum(p[:k]),k)/Q(sum(d),m)
            total+=mp.iv.exp(iv(lam*weight*s))
        direct=total/math.factorial(m)
        derived=row_mgf(d,weight,lam,True)
        intersection=bool(direct.a<=derived.b and derived.a<=direct.b)
        assert intersection
        tests.append({"length":m,"permutations":math.factorial(m),"direct":str(direct),
                      "coefficient":str(derived),"overlapping_intervals":intersection})
    return tests


def verify(panel,results,out):
    trials=json.loads(panel.read_text())["trials"]
    raw={(t["donor"],t["sweep"]):t for t in trials}
    result=json.loads(results.read_text())
    certificate={"postscore_supplement":True,"decimal_interval_digits":mp.iv.dps,
                 "small_group_exhaustive_checks":enumerated_fixture(),"endpoints":{}}
    for name,target in result["endpoints"].items():
        assert not target["boundary_ambiguities"]
        chosen=[]
        for row in result["candidate_rows"]:
            if "excluded" in row:
                continue
            lo,hi=row["windows"][name]
            t=raw[(row["donor"],row["sweep"])]
            spikes=[tick for tick in t["grid"] if lo<=tick<hi]
            if name=="burn2":
                spikes=spikes[2:]
            if len(spikes)>=6:
                chosen.append((row["donor"],[b-a for a,b in zip(spikes,spikes[1:])]))
        counts=Counter(donor for donor,d in chosen)
        obs,err,perm,var=Q(0),Q(0),Q(0),Q(0)
        design=[]
        for donor,d in chosen:
            w=Q(1,len(counts)*counts[donor])
            m=len(d)
            k=m//2
            mean=Q(sum(d),m)
            si=Q(sum(d[-k:])-sum(d[:k]),k)/mean
            den=mean-Q(2,m)
            obs+=w*si
            err+=w*(Q(4,k)+abs(si)*Q(2,m))/den
            perm+=w*(4+Q(2,k))/den
            v=sum((value-mean)**2 for value in d)/m
            var+=w*w*Q(2*m,k*(m-1))*v/(mean*mean)
            design.append((d,w))
        assert abs(float(obs)-target["donor_equal_contrast"])<5e-15
        assert abs(float(err)-target["observed_clock_error_bound"])<5e-15
        assert abs(float(perm)-target["permutation_clock_error_bound"])<5e-15
        cut=abs(obs)-err-perm
        assert cut>0 and var>0
        # Each candidate is a permissible proof. Select one by a low-cost float estimate,
        # then recompute every factor, the exact rational cutoff, and exp at interval precision.
        scale=cut/var
        slopes=sorted({max(1,round(scale*factor)) for factor in (Q(1,4),Q(1,2),Q(3,4),1,Q(3,2),2,3)})
        def objective(lam):
            return -lam*float(cut)+sum(math.log(row_mgf(d,w,lam)) for d,w in design)
        lam=min(slopes,key=objective)
        bound=2*mp.iv.exp(-iv(lam*cut))
        for d,w in design:
            bound*=row_mgf(d,w,lam,True)
        rounded_up=min(1.,float(np.nextafter(float(bound.b),float("inf"))))
        assert rounded_up>=0
        certificate["endpoints"][name]={"observed_exact_rational":str(obs),"permutation_variance":float(var),
                    "exact_null_sd":math.sqrt(var),"mc_null_sd":target["permutation_null_sd"],
                    "guarded_threshold":float(cut),"chernoff_lambda":lam,
                    "two_sided_chernoff_bound_interval":str(bound),
                    "complete_group_guarded_p_upper":rounded_up}
    out.write_text(json.dumps(certificate,indent=2)+"\n")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("panel",type=Path)
    parser.add_argument("--results",type=Path,default=HERE/"results.json")
    parser.add_argument("--out",type=Path,default=HERE/"certificate.json")
    args=parser.parse_args()
    verify(args.panel,args.results,args.out)
