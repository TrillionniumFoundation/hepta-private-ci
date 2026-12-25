"""Verify aggregate endpoints, omissions and training-only decision rules."""
import sys
from verify_spoken import require,read,sources
from verify_tower import close

NAMES=("base",)+tuple(k+"_"+m for m in ("edited","head","cached","closed") for k in "FBR")
KEYS=("hard_direct","hard_fixed","hard_budget")
TOL=1.e-12


def phase(name):
    r=read("anchor-"+name+".json")
    sources(r)
    old=read("tower-budget-"+name+".json")
    sources(old)
    require(r["phase"]==name and r["n"]==8 and r["cross_owner_checked"])
    a,b=r["summaries"],r["fixed_law"]
    require(set(a)==set(b)==set(r["pairs"])==set(r["changes"])==set(NAMES))
    for k in NAMES:
        s=a[k]
        c=r["changes"][k]
        require(c["seconds"]>0 and 0<=c["first_changed"]<=min(8,c["changed"]) and
                max(c["changed"],c["invalid"])<=8*19 and max(c["law"],c["against_edit"])<=72)
        if k=="base" or k.endswith("_edited"):
            base=old["scores"][k[0] if k!="base" else k]
            for t in KEYS:
                close(s[t]["ce"],base[t]["ce"])
            require(c["against_edit"]==0)
        if k.endswith(("_closed","_cached")):
            require(c["first_changed"]==0)
            close(s["initial"][0],a["base"]["initial"][0])
        if not c["law"]:
            require(b[k]==s)
        for v in (s,b[k]):
            require(len(v["quality"])==len(v["initial"])==4 and v["worst_text"]>=-TOL and
                    v["hard_budget"]["ce"]<=v["hard_fixed"]["ce"]+TOL)
            close(v["gross"],sum(v["quality"])/8.+(v["quality"][0]-v["worst_text"])/2.)
        q=r["pairs"][k]
        for t in KEYS:
            w=q["contrast"][t]
            close(w["change"],s[t]["ce"]-a["base"][t]["ce"])
            close(w["mean"],s[t]["mean"]-a["base"][t]["mean"])
            require(w["worst"]-TOL<=w["mean"]<=w["best"]+TOL and 0<=w["wins"]<=8-w["losses"]<=8 and
                    w["omission"][0]<=w["omission"][1])
        for d,terms,col in (("direct",KEYS[:1],"initial"),("tree",KEYS[1:],"quality")):
            u=q[d]
            gain=min(q["contrast"][t]["change"] for t in terms)
            worst=min(q["contrast"][t]["worst"] for t in terms)
            delta=[x-y for x,y in zip(s[col],a["base"][col],strict=True)]
            for i,x in enumerate(delta):
                close(u["quality_change"][i],x)
            close(u["minimum_gain"],gain)
            close(u["worst"],worst)
            close(u["extra_fee_limit"],max(0.,gain))
            require(u["admissible"]==(min(delta)>=-TOL and worst>=-TOL and gain>TOL))
    return r


def check():
    training=phase("training")
    records=[training]
    if sys.argv[1:]!=["train"]:
        records.append(phase("evaluation"))
    for key in ("direct","tree"):
        for rule in ("plain","protected"):
            i="base"
            scores=training["pairs"]
            for k in NAMES:
                if rule=="protected" and not scores[k][key]["admissible"]:
                    continue
                if scores[k][key]["minimum_gain"]>scores[i][key]["minimum_gain"]+TOL:
                    i=k
            for r in records:
                require(r["decisions"][key][rule]==i)
                print(r["phase"],key,rule,i,r["pairs"][i][key]["minimum_gain"])


if __name__=="__main__":
    check()
