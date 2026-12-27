"""Offline consistency of the published finite-rounding bounds and word diagnostics."""
from fractions import Fraction as F
import sys

from room_data import check,digest,encode
from site_data import HERE,read
from e96_words import G,data,prepare

S=1<<224


def review():
    rows=read(HERE/"e96_slots.json")
    clamps=words=0
    count=0
    minimum=G
    checks=[]
    for summary,(m,src,proof) in zip(rows,data(),strict=True):
        check(proof["rows"]==2048 and proof["residual"]==96 and proof["matrix"]==src["data"]
              and summary["rows"]==16384 and summary["seed"]==m["seed"],"coverage")
        lo,hi=proof["target"]
        check(F(lo,S)>=F(src["lower"],G) and F(hi,S)<=F(src["upper"],G)
              and 0<=F(src["gap"],G)<F(5,10**14)
              and src["gap"]==src["upper"]-src["lower"],"uniform bound")
        w=proof["worst"]
        limiting=min(w,key=lambda k:F(w[k]["slack"],w[k]["norm"]))
        rho=F(w[limiting]["slack"],w[limiting]["norm"])
        check(proof["limiting"]==limiting and float(rho)==proof["margin"],"uniform margin")
        computed=prepare(m,src,proof)
        for (stats,delta),r in zip(computed,summary["slots"],strict=True):
            check(all(r[k]==v for k,v in stats.items()),"actual words")
            k=r["k"]
            e=proof["baseline_log2"][k]
            step=F(1,2**(4+k))
            def can(exp):
                return (F(2)**exp+step)/2**52+F(1,2**1074)<rho*step
            check(can(e) and not can(e+1),"maximum sufficient exponent")
            t=F(int(r["numerator"],16),int(r["denominator"],16))
            norm=F(w["objective"]["norm"],S)
            error=max(abs(F(a,b)-step*F(x,y)) for (a,b),(x,y) in
                      zip(delta,src["point"],strict=True))
            check(F(lo,S)*step-error*norm<=t<=F(hi,S)*step+error*norm and
                  float(t)==r["objective"] and float(t/4)==r["threshold"] and t>0,
                  "stored objective envelope")
            for g,(margin,i) in enumerate(r["worst"]):
                check(g*512<i<=(g+1)*512 and margin>0,"group minimum")
                minimum=min(minimum,margin)
            clamps+=r["inward"]
            words+=r["changed"]
            count+=2048
        checks.append(dict(seed=m["seed"],groups=proof["products"],smallest_e=min(proof["baseline_log2"])))
    check(len(rows)==3 and count==49152,"complete")
    return dict(binding=digest(encode(rows)),seeds=checks,stored_rows=count,inward=clamps,
                changed=words,smallest_lower=float(F(minimum,G)),model_calls=0)


if __name__=="__main__":
    sys.stdout.buffer.write(encode(review()))
