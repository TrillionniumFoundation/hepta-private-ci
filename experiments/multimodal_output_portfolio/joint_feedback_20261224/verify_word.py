"""Public checks on payment bounds. No raw model loading."""
import sys
from verify_fluid import transform,near
from verify_spoken import sources,read,require


def check(split):
    prefix="two" if split else "fluid"
    r=read(prefix+"-word.json")
    training=read(prefix+"-training.json")
    mixed=read(prefix+"-separation.json")
    for t in (r,training,mixed):
        sources(t)
    require(len(r["rows"])==len(mixed["reports"])==len(training["reports"])==24 and r["split"]==split)
    gaps=[]
    for row,a,b in zip(r["rows"],training["reports"],mixed["reports"],strict=True):
        pieces=row["supports"]
        for k,v in pieces.items():
            require(v["charge"]>=0 and v["linear"]>=0 and v["margin"]>0 and
                    0<=v["rounding_allowance"]<=v["linear"]+1.e-11)
            if split:
                require(v["rounding_allowance"]==0.)
            near(v["upper"],v["value"][1]+v["charge"]+v["linear"])
            near(transform(v["ce_upper"]),v["upper"])
            old=b["proof"]["value"] if k=="joint" else a["controls"][k]["proof"]["discounted"]
            require(v["value"][0]-2.e-12<=old<=v["value"][1]+2.e-12)
            if k!="joint":
                require(v["integer_ce_gap"]>=0.)
                near(transform(v["ce_upper"]-v["integer_ce_gap"]),v["integer"][k][0])
                gaps.append(v["integer_ce_gap"])
                for t in ("constant","recursive"):
                    price=transform(a["scores"][k+"_integer"][t])
                    lo,hi=v["integer"][t]
                    require(lo<=hi and lo-2.e-12<=price<=hi+2.e-12 and hi<=pieces[t]["upper"]+1.e-12)
                require(sum(u[1] for u in v["integer"].values())/2 <= pieces["joint"]["upper"]+1.e-12)
        near(row["margin"],sum(pieces[k]["integer"][k][0] for k in ("recursive","constant"))/2-
             pieces["joint"]["upper"])
        require(row["resolved"]==(row["margin"]>0.))
        near(1.45*row["regret"],2.*row["margin"])
    print(prefix,"positive",sum(v["resolved"] for v in r["rows"]),
          "minimum separation",min(v["margin"] for v in r["rows"]),"largest gap",max(gaps))


if __name__=="__main__":
    check(False)
    if sys.argv[1:]==["split"]:
        check(True)
