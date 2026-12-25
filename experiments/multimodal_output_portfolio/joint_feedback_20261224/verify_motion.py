"""Check identity, original training, masks and paired factors without model files."""
import sys
from statistics import mean
from itertools import product
from verify_spoken import sources,read,require
from verify_fluid import near
from verify_ewt import sha


def train():
    a=read("motion-source.json")
    b=read("motion-compute.json")
    f=read("motion-training.json")
    x=read("tree-cpu.json")
    for t in (a,x):
        sources(t)
    require(sha("motion-training.json")==b["artifact"]["sha256"] and
            b["weights"]["sha256"]==f["checkpoint"] and a["program"]==b["source_sha256"])
    require(b["verified_source_and_output"] and b["compute_succeeded"] and
            b["release"]=="released" and b["adapter_submissions"]==1 and not b["missing"]
            and b["state"]=="COLLECTED" and b["actual_spec"]["accelerator"]=="T4")
    require(f["actual_cuda"] and "T4" in f["device"] and f["peak"]>0 and len(f["final"])==24
            and len(set(f["start"]+f["final"]))==27 and f["start"]==x["start"] and
            f["draw"]==a["array"]==x["draw"] and f["params"]==x["params"]==2246 and f["steps"]==192)
    expected=product((6101,6102,6103),("leak","paired"),("low","high"),("constant","recursive"))
    require(f["fits"]==list(map(list,expected)) and f["thresholds"]==x["thresholds"])
    require(f["cuts"][0][-1]<=f["thresholds"][2]<f["cuts"][1][0] and
            all(len(g)==3 and sorted(g)==g for g in f["cuts"]))
    for name in ("train","dev"):
        p=f[name]
        require(p["coarse"]==x[name]["nodes"] and p["nodes"][:2]==p["coarse"][:2] and p["compatible"]
                and p["prefix"]==0. and min(p["nodes"])>0 and max(p["nodes"])<=1024)
        m=p["checks"]
        require(m["minimum"]>0. and max(m[z]for z in ("explicit","constant","tangent"))<2.e-4)
        for i,r in enumerate(p["on"]):
            require(len(r)==13)
            if f["fits"][i][2]=="low":
                require(p["changed"][i]==0 and r==p["blank"][i])
            for j in range(4,13):
                if j==4 or j>=9:
                    near(r[j],p["off"][i][j])
    print(f["device"],f["steps"],f["seconds"],f["peak"])
    return f


def verify():
    fit=train()
    r=read("motion-evaluation.json")
    sources(r)
    sign=(1.,1.,-1.,-1.,-1.,-1.,-1.)
    for name,z in r["panels"].items():
        q=read("level-evaluation.json")["panels"][name]
        require(z["groups"]==q["groups"] and z["n"]==q["n"] and z["parity"] and z["nodes"][:2]==z["coarse"][:2])
        on,off,blank=[z["models"][k]for k in ("on","off","blank")]
        require(all(len(k)==24 for k in (on,off,blank)))
        for i in range(24):
            if fit["fits"][i][2]=="low":
                require(on[i]==blank[i])
            near(on[i][-1],off[i][-1])
        for j,sgn in enumerate(sign):
            d={k:v[j]for k,v in z["difference"].items()}
            def pair(stride,key):
                return sgn*mean(on[i+stride][j]-on[i][j] for i in range(24)
                                if i&stride==0 and key(i))
            near(d["more"],pair(2,lambda i:True))
            near(d["risk"],pair(1,lambda i:True))
            near(d["paired"],pair(4,lambda i:True))
            near(d["more_leak"],pair(2,lambda i: not i&4))
            near(d["more_paired"],pair(2,lambda i: i&4))
            near(d["more_recursive"],pair(2,lambda i:i&1))
            near(d["more_fixed"],pair(2,lambda i:not i&1))
            near(d["risk_high"],pair(1,lambda i:i&2))
            near(d["risk_low"],pair(1,lambda i:not i&2))
            near(d["risk_more"],d["risk_high"]-d["risk_low"])
            near(d["risk_more"],d["more_recursive"]-d["more_fixed"])
            near(d["paired_more"],d["more_paired"]-d["more_leak"])
            near(d["exchange"],sgn*mean(a[j]-b[j]for a,b in zip(on,off)))
            near(d["use"],sgn*mean(on[i][j]-blank[i][j]for i in range(24) if i&2))
            near(d["use"]+d["retrain"],d["more"])
        for key,a in z["people"].items():
            for k,b in a.items():
                require(b["worst"]-1.e-12<=b["average"]<=b["best"]+1.e-12
                        and b["positive"]+b["negative"]<=z["groups"])
                if key not in ("recursive","constant"):
                    j=("text","image","audio","video","fee").index(key)
                    near(z["difference"][k][j+2],b["average"])
        if name in ("train","dev"):
            for key,s in z["device_gap"].items():
                for j,c in enumerate((3,1,5,6,7,8,4)):
                    near(s[j],max(abs(a[c]-b[j])for a,b in zip(fit[name][key],z["models"][key])))
        print(name, z["difference"]["more"][0],z["people"]["recursive"]["more"])


if __name__=="__main__":
    train() if sys.argv[1:]==["training"] else verify()
