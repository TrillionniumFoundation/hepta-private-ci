"""Standard-library checker for the WIDE score and timing summaries."""
from fractions import Fraction as F
from hashlib import sha256
import json
from math import comb
from pathlib import Path

ROOT=Path(__file__).resolve().parent
PINS={"hold":"746167eeea63ca6f750698184fbcb8199258e4405fc43bfb79a1188aca85a927",
      "choice":"25eb2b326fc819266fb8610d03175d17506e23669ac76f74cec4b317a406cd2c",
      "scores":"be2c3b5543008433660345dd6af0c4753d303496fa180e2c0292e48e36a6bd2f",
      "bench":"ddc17ef83fd856e17341d433861b8e33b84eb6ff82f9086aea9030e2623356e8"}
PANELS={"A0":("four","six"),"A3":("four","six"),"B0":("b",),"B3":("b",),"C10":("c",)}
SIZES={"four":(6400,1600),"six":(9600,1600),"b":(1152,150),"c":(3080,77)}
CONTROLS={"prior","fixed","linear","bp"}


def check(ok,what):
    if not ok:
        raise ValueError(what)


def read():
    out={}
    for key,pin in PINS.items():
        raw=(ROOT/f"wide_{key}.json").read_bytes()
        check(sha256(raw).hexdigest()==pin,key)
        out[key]=json.loads(raw)
    return out


def panel(row,n,c):
    h=row["hits"]
    check(set(h)==CONTROLS|{"edit"} and set(row["effects"])==CONTROLS,"controls")
    check(row["clusters"]==c and 0<row["active_clusters"]<=min(c,row["n"]) and
          c-row["active_clusters"]<=n-row["n"] and
          all(type(x) is int and 0<=x<=row["n"] for x in h.values()),"sample")
    for k,d in row["effects"].items():
        w,l,t,u,v=[d[i] for i in ("wins","losses","ties","rescued","lost")]
        check(all(type(i) is int and i>=0 for i in (w,l,t,u,v)) and w+l+t==c
              and w+l<=row["active_clusters"] and w<=u<=min(h["edit"],row["n"]-h[k])
              and l<=v<=min(h[k],row["n"]-h["edit"]) and
              u-v==h["edit"]-h[k]==d["gain"],"paired bounds")
        p=F(sum(comb(w+l,j) for j in range(l+1)),2**(w+l))
        check(str(p)==d["tail"] and d["meets"] is (p*140<=1),"paired tail")
    ok=h["edit"]>h["bp"] and h["edit"]>=max(h["fixed"],h["prior"]) and row["effects"]["bp"]["meets"]
    check(row["gate"] is ok,"joint rule")
    return ok


def validate(hold,choice,scores,bench):
    for doc,mode in ((scores,"evaluate"),(bench,"time")):
        check(doc["held"]==PINS["hold"] and doc["choice"]==PINS["choice"] and doc["mode"]==mode
              and doc["threshold"]=="1/140" and set(doc["cases"])==set(PANELS),"design")
    quality={}
    fast=[]
    for k,names in PANELS.items():
        s=scores["cases"][k]
        t=bench["cases"][k]
        params=choice[k] if k=="C10" else {a:v["params"] for a,v in choice["choices"][k]["best"].items()}
        check(params==s["params"] and set(s["panels"])==set(names) and
              s["first256"]==t["actions"] and set(t["actions"])=={"edit","bp"},"choice and timing")
        check(set(t["median_ns"])==set(t["raw_ns"])=={"edit","bp"},"timing arms")
        for method,rows in t["raw_ns"].items():
            check(len(rows)==31 and all(len(r)==2 and all(type(x) is int for x in r) and
                  0<r[0]<r[1] for r in rows),"timings")
            check(t["median_ns"][method]==[sorted(r)[15] for r in zip(*rows,strict=True)],"median")
        speed=all(a<b for a,b in zip(t["median_ns"]["edit"],t["median_ns"]["bp"],strict=True))
        check(t["faster"] is speed,"speed")
        for mode in ("all","clean"):
            total=0
            for name in names:
                n,c=SIZES[name]
                p=s["panels"][name]
                check(set(p)=={"all","clean"} and p["all"]["n"]==n,"split")
                x,y=p["all"],p["clean"]
                check(all(0<=v-y["hits"][a]<=n-y["n"] for a,v in x["hits"].items()),"subset")
                for a,d in x["effects"].items():
                    u=y["effects"][a]
                    diffs=[d[j]-u[j] for j in ("lost","rescued")]
                    check(min(diffs)>=0 and sum(diffs)<=n-y["n"],"paired subset")
                quality[k,name,mode]=panel(p[mode],n,c)
                total+=p[mode]["n"]
            check(total==hold[k[0].lower()]["count" if mode=="all" else mode],"total")
        if speed and all(v for key,v in quality.items() if key[0]==k):
            fast.append(k)
    passed=[(k,name) for k,parts in PANELS.items() for name in parts
            if quality[k,name,"all"] and quality[k,name,"clean"]]
    return dict(panels=passed,quality_and_speed=fast,all=len(passed)==7)


if __name__=="__main__":
    print(validate(**read()))
