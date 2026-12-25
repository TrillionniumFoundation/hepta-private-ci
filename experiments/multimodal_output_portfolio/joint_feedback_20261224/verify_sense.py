"""Check causal execution counts and scoring against the two archived runs."""
from native_sense import evidence
from verify_spoken import read,sources,require


def verify():
    image=evidence()
    weights=read("demand-training.json")["checkpoint"]
    baseline=read("sense-single.json")
    fixed=read("sense-results.json")
    for r in (baseline,fixed):
        sources(r)
        for mode in ("early","full"):
            batch=r[mode]
            sources(batch)
            require(batch["mode"]==mode and batch["weights"]==weights and batch["image"]==image["shared"] and
                    batch["tests"]==dict(total=161322,refused=60012))
        require(set(r["panels"])=={"train","dev","train_more","dev_more"})
        for key,data in r["panels"].items():
            a,b=r["early"]["panels"][key],r["full"]["panels"][key]
            n=read("demand-"+key+".json")["n"]
            require(n==a["n"]==b["n"]==data["n"] and b["attempts"]==n*72 and
                    not any(a[z]for z in ("attempts","paid","used","units","later")) and
                    a["early"]==b["early"] and a["early"]>0 and b["later"]>0)
            require(all(data[k]==b[k]for k in ("paid","used","units")) and
                    0<b["used"]<=b["paid"]<=b["attempts"] and b["units"]<=b["paid"]*256)
            require(data["orders"]==n*16*72 and data["early_orders"]==n*8*12 and
                    data["passed"]==(data["absolute"][0]==0. and max(data["absolute"])<1.e-6 and
                                     max(data["gap"])<2.e-12))
            require(data["passed"]==(r is fixed))
    for key in fixed["panels"]:
        require(baseline["full"]["panels"][key]==fixed["full"]["panels"][key])
    for name in ("n","paid","used","units","orders","early_orders"):
        print(name,sum(x[name]for x in fixed["panels"].values()))
    print("max",max(max(q["gap"])for q in fixed["panels"].values()))


if __name__=="__main__":
    verify()
