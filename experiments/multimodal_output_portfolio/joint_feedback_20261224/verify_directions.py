"""Check the full-model tangent geometry and all released direction comparisons."""
from math import fsum, sqrt, isfinite
import sys
from verify_tower import close, gradient, search
from verify_spoken import read, require, sources

NAMES = ("base", "F", "B", "R")
METRICS = ("soft_fixed", "soft_budget", "soft_direct", "hard_fixed", "hard_budget", "hard_direct")


def gradients():
    x, ref = gradient()
    frozen = search(x, ref)["full"]
    c = read("tower-budget-gradient.json")
    sources(c)
    y = c["gradient"]
    close(c["fixed"], x["base_ce"])
    require(c["residual"] < 1.e-11 and y["absolute"] < 2.e-6 and y["relative"] < 1.e-5)
    require(all(x[k] == y[k] for k in ("revision","checkpoint","manifest","original","samples","encoders")))
    require(x["derivative"] != y["derivative"] and set(x["groups"]) == set(y["groups"]))
    require(min(y["cotangent_l2"])>0. and y["base_ce"]<=x["base_ce"]+1.e-12)
    for k, row in y["groups"].items():
        t = x["groups"][k]
        require(row["connected"] == t["n"] == row["n"] and 0 < row["nonzero"] <= row["n"]
                and t["tensors"] == row["tensors"] and not row["absent"] and 0 < row["norm"] < float("inf"))
    print("budget", y["base_ce"], y["absolute"], y["relative"])
    return x,y,frozen


def geometry(z,x,y,frozen):
    g = z["geometry"]
    require(set(g["groups"])==set(x["groups"]))
    a = g["coefficient"]
    for k, r in g["groups"].items():
        close(r["xx"], x["groups"][k]["norm"]**2)
        close(r["yy"], y["groups"][k]["norm"]**2)
        require(r["rr"]>=0. and abs(r["xy"])<=sqrt(r["xx"]*r["yy"])+1.e-14)
        close(r["rr"], r["yy"]-2*a*r["xy"]+a*a*r["xx"])
        close(r["xr"], r["xy"]-a*r["xx"])
    xx,yy,xy,xr,rr = (fsum(r[k] for r in g["groups"].values()) for k in ("xx","yy","xy","xr","rr"))
    close(xr,0.)
    close(a,xy/xx)
    close(g["fraction"],sqrt(rr/yy))
    close(g["cosine"],xy/sqrt(xx*yy))
    for k,v in zip("FBR",(xx,yy,rr)):
        close(g["norms"][k],sqrt(v))
    steps = z["steps"]
    names = NAMES if g["fraction"] > 1.e-10 else NAMES[:-1]
    require(z["radius"] == frozen["radius"] == 1./64 and set(steps)==set(names)==set(z["features"]))
    require(steps["base"]["weights"]==x["original"] and steps["base"]["movement"]==0.)
    require(all(steps["F"][k]==frozen[k] for k in ("weights","movement","clamps","changed","suffix","hepta")))
    close(steps["F"]["predicted"]["fixed"],frozen["predicted"])
    require(len({v["weights"] for v in steps.values()})==len(names))
    for k in names[1:]:
        p=steps[k]
        require(p["movement"] > 0 and p["clamps"] >= 0 and set(p["changed"]) == set(g["groups"]))
        require(all(0<=n<=x["groups"][j]["n"] for j,n in p["changed"].items()))
        for m,v in zip(("fixed","budget"),(xx,yy)):
            require(abs(p["predicted"][m])<=p["movement"]*sqrt(v)+1.e-12)
    print("budget projection",a, g["cosine"],g["fraction"])
    return names


def check_pair(p, t, r):
    close(p["change"], t["ce"]-r["ce"])
    close(p["mean"], t["mean"]-r["mean"])
    require(0 <= p["wins"] <= 8-p["losses"] <= 8 and p["omission"][0]<=p["omission"][1])
    require(p["worst"]-1.e-12<=p["mean"]<=p["best"]+1.e-12 and all(isfinite(v) for v in p["omission"]))


def panel(phase,x,y,frozen):
    z = read("tower-budget-"+phase+".json")
    sources(z)
    names = geometry(z,x,y,frozen)
    require(z["n"]==8 and z["phase"]==phase and z["restored"] and
            set(z["scores"])==set(names)==set(z["clock"]) and len(z["cache"])==64)
    ref = read("tower-evaluation.json")["train" if phase=="training" else phase]["scores"]
    scores = z["scores"]
    for k,s in scores.items():
        for q in METRICS:
            require(s[q]["mean"]+2.e-12>=s[q]["ce"])
        for m in ("soft","hard"):
            check_pair(s["repricing"][m],s[m+"_budget"],s[m+"_fixed"])
            require(s["repricing"][m]["best"]<2.e-12)
            if k in ("F","base"):
                for t,raw in (("_fixed",""),("_direct","_direct")):
                    close(s[m+t]["ce"],ref["full" if k=="F" else "base"][m+raw]["ce"])
        require(s["worst_text"]>=-2.e-12 and 0<s["stop"]<1 and len(s["quality"])==4)
        close(s["gross"],fsum(s["quality"])/8+(s["quality"][0]-s["worst_text"])/2)
        require(s["hard_fixed"]["mean"]<=s["gross"]-s["fee"]+2.e-12)
    if phase=="training":
        close(scores["base"]["soft_budget"]["ce"],y["base_ce"])
    require(set(z["pairs"])=={a+"-"+b for i,a in enumerate(names) for b in names[:i]})
    for k, p in z["pairs"].items():
        a,b=k.split("-")
        require(set(p)==set(METRICS))
        for q in METRICS:
            check_pair(p[q],scores[a][q],scores[b][q])
        if b=="base":
            print(phase,k,"soft F,B and hard F,B,direct",*[p[q]["change"] for q in METRICS if q!="soft_direct"])
    return z


if __name__=="__main__":
    g=gradients()
    if sys.argv[1:]!=["gradient"]:
        t=panel("training",*g)
        if not sys.argv[1:]:
            e=panel("evaluation",*g)
            require(all(t[k]==e[k] for k in ("geometry","steps","radius")) and t["cache"]!=e["cache"])
