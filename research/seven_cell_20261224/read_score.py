"""Score the paired lookup protocol and reconstruct Q22 native answers offline."""
from collections import Counter
from pathlib import Path
import sys

from room_data import check,digest,encode
from site_data import read,HERE
from read_audit import scores,ROOT_PIN
from read_data import CSV,Q
from forecast_cold import vote
from forecast_audit import U,ref

NAMES=("live","frozen","first","latest","persistence","half","held")
D=1<<24


def visit(meta):
    rows=meta["rows"]
    check(0<len(rows)<=10 and (len(rows)==10 or rows[-1][2] is None),"length")
    old=[0]*9
    first=rows[0][1]
    sparse=rows[0][0]*U
    a=Counter()
    for i,(f,w,y,frozen,live,c,b,k) in enumerate(rows):
        ps=scores(sparse,first,w)
        check(frozen==vote([0]*9,ps) and live==vote(old,ps),"reconstruct votes")
        check(all(x in (0,1) for x in (c,b)) and k==1+int(y!=b),"read accounting")
        check(all(p==U//2 or int(p>U//2)==action for p,action in [(frozen,c),(live,b)]),"choice")
        check(i==0 or rows[i-1][2] is not None and f==1+2*rows[i-1][2],"visible time")
        check(f in (1,2,3) and 0<=w<=Q and y in (0,1,None),"observations")
        probs=(live*4,frozen*4,first,w,(f-1)*D//2,D//2,sparse)
        a["attempted"]+=1
        a["switches"]+=int(b!=c)
        a["probability_changes"]+=int(live!=frozen)
        for j,(name,p) in enumerate(zip(NAMES,probs,strict=True)):
            action=(b,c)[j] if j<2 else int(2*p>=D)
            a[name+"_ties"]+=int(2*p==D)
            a[name+"_reads"]+=1+int(action!=y)
            if y is not None:
                a[name+"_hits"]+=int(action==y)
                a[name+"_loss"]+=(p-D*y)**2
        if y is None:
            a["pending"]+=1
            continue
        a["verified"]+=1
        a["positive"]+=y
        a["good_changes"]+=int(c!=b and b==y)
        a["bad_changes"]+=int(c!=b and c==y)
        old=[ref("update",v,p,y) for v,p in zip(old,ps,strict=True)]
    t,v=a["attempted"],a["verified"]
    check(meta["memory"]==1+4*t and meta["calls"]==2*t+v and
          meta["scalar"]==dict(term=270*t,sum=36*t,vote=2*t,update=9*v),"invocations")
    for key in ("memory","mem_ns","calls","files","bytes"):
        a[key]=meta[key]
    a["scalar"]=sum(meta["scalar"].values())
    return a


def score(doc):
    check((doc["csv"],doc["inputs"])==(CSV,ROOT_PIN),"source")
    batches=doc["batches"]
    check([(b["start"],b["end"],b["status"]) for b in batches]==[(i,i+6,0) for i in range(0,24,6)],"runs")
    blocks=list(map(visit,doc["records"]))
    check(len(blocks)==24,"months")
    a=sum(blocks,Counter())
    v=a["verified"]
    check(v>0,"denominator")
    methods={k:dict(hits=a[k+"_hits"],misses=v-a[k+"_hits"],reads=a[k+"_reads"],
                    per_verified=a[k+"_reads"]/v,ties=a[k+"_ties"],
                    squared_q48=a[k+"_loss"],brier=a[k+"_loss"]/(v*D*D)) for k in NAMES}
    for m in methods.values():
        check(m["hits"]+m["reads"]==2*a["attempted"],"actual and hypothetical costs")
    def pair(k):
        return [[b["verified"],b["live_reads"]-b[k+"_reads"],b["live_loss"]-b[k+"_loss"]] for b in blocks]
    passed=v>=216 and all(methods["live"][k]<methods[name][k] for k in ("reads","squared_q48")
                          for name in ("frozen","latest"))
    keep=("attempted","verified","positive","pending","switches","good_changes","bad_changes",
          "probability_changes","memory","mem_ns","calls","scalar","files","bytes")
    return dict(protocol="8b760a9ad4a2aad548a0db8bc249b9fa89cab4d9",log=digest(encode(doc)),
                n=240,omitted=240-a["attempted"],counts={k:a[k] for k in keep},methods=methods,
                months={k:pair(k) for k in ("latest","frozen")},passed=passed)


if __name__=="__main__":
    sys.stdout.buffer.write(encode(score(read(Path(sys.argv[1]) if len(sys.argv)>1 else HERE/"read_log.json"))))
