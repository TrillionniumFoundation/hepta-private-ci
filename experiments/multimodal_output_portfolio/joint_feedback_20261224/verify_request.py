"""Offline arithmetic and dependency audit of the request experiment, no media required."""
from math import hypot
from statistics import mean
from verify_spoken import read,sources,require
from verify_tower import close
from request_book import FEES


def verify():
    d=read("request-evaluation.json")
    sources(d)
    c=d["compile"]
    require(c["prefixes"]==[8,52,520,1280] and c["new_combinations"]==40 and
            c["plan"]==d["sources"]["origin-plans.json"] and d["used_dev"] and
            c["weight"]==read("origin-training.json")["final"][5])
    charges=0
    for key in ("live","forced"):
        x=d[key]["simulation"]
        ref=d[key]["reference"]
        require(x["force"]==(key=="forced") and x["host"]=="memory simulator" and
                x["lib"]==read("sense-build.json")["shared"] and
                x["ack"]==x["n"]==84 and x["prefix_reads"]==336 and
                x["settlement_calls"]==84+x["paid_reads"] and sum(x["bought"])==x["paid_reads"])
        require(all(0<=a<=b<=14 for a,b in zip(x["sent"],x["bought"],strict=True)))
        cost=sum(f*k for f,k in zip(FEES,x["bought"],strict=True))
        require(x["retained"]==84*256-cost and ref["terms"]==84*10*43 and ref["periods"]==336 and
                ref["ticks"]==84*16 and ref["levels"]==84*12 and len(ref["roots"])==6)
        fees=ref["maxima"]
        require(max(fees.values())<1.e-6 and fees["order"]==fees["cost"]==0. and
                fees["levels"]<1.e-12 and fees["categories"]<2.e-14)
        u=lambda y:y-.45*(hypot(y-.6,.35)-.35)
        close(u(ref["ce"]),mean(map(u,ref["roots"])))
        if key=="live":
            charges=cost
            muted=[a-b for a,b in zip(x["bought"],x["sent"])]
            require(sum(muted)==d["effect"]["suppressed"] and sum(x["sent"])==d["effect"]["changed"] and
                    sum(f*k for f,k in zip(FEES,muted))==d["effect"]["paid_but_muted"])
        else:
            require(x["paid_reads"]==0)
    a,b=d["live"]["reference"],d["forced"]["reference"]
    close(a["costs"]-b["costs"],charges/(256*2*84))
    close(a["means"]-b["means"],d["effect"]["mean"])
    close(a["ce"]-b["ce"],d["effect"]["ce"])
    print("84 pairs",charges,d["effect"]["ce"])


if __name__=="__main__":
    verify()
