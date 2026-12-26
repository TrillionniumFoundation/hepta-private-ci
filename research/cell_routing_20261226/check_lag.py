"""Rebuild the second platform record and check the costs and counts without training."""
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent


def require(ok):
    if not ok:
        raise ValueError("inconsistent memory report")


def read(name):
    return json.loads((HERE/name).read_bytes())


def body(x):
    return sha256((json.dumps(x,sort_keys=True,separators=(",",":"))+"\n").encode()).hexdigest()


def validate():
    rows = 0
    for phase in ("dev","test"):
        info = read(f"mem_{phase}_device.json")
        for domain,k,count in (("airline",15,40),("retail",16,92)):
            name = f"mem_{phase}_{domain}.json"
            data = read(name)
            extra = info[domain]
            require(extra["exact_decisions"] and len(set(extra["predictions"]))==1)
            require(sha256((HERE/name).read_bytes()).hexdigest()==extra["body"][0]==body(data))
            prior = read(f"mem_dev_{domain}.json")
            prior_info = read("mem_dev_device.json")[domain]
            require(extra["second_weights"]==prior_info["second_weights"])
            for view,bits in dict(base=64,lag=128,clock=80,actions=128,both=192).items():
                a = data[view]
                d = bits+1
                p = a["profile"]
                require(p==prior[view]["profile"] and p["recursive_ticks"]==0)
                require(p["bytes_per_source"]==8*d*(d+k) and p["coefficients"]==d*k)
                for i,entry in enumerate(extra["timing"]):
                    require(len(entry[view]["cpu_ns"])==6 and all(v>0 for v in entry[view]["cpu_ns"]))
                second = extra["second_weights"][view]
                for key in p["weights"]:
                    require((key=="direct")== (p["weights"][key]==second[key]))
                p["weights"] = second
                require(len(a["coverage"])==(3 if phase=="dev" else 4))
                for j,(n,states,pairs,bound,clashes,old) in enumerate(a["coverage"]):
                    require(0<=old<=n and 0<states<=pairs<=n and states<=bound<=n)
                    require(0<=clashes<=count and (view!="clock" or clashes==0))
                    for model in ("bp51","bp52","bp53","direct","vote"):
                        t = a["metrics"][model]["source"][j]
                        hit,exact,mean,top,full,avg,feedback,kept,back,changes = t[:10]
                        require(0<=exact<=count-clashes and exact<=full<=count and 0<=kept<=count)
                        require(0<=hit<=bound and hit<=top<=n and abs(hit-feedback)<=changes<=n)
                        require(0<=Fraction(mean)<=Fraction(avg)<=1 and 0<=Fraction(back)<=1)
                        if view in ("base","lag","clock"):
                            require(t[:3]==t[6:9] and not changes)
                        if view!="base":
                            base = data["base"]["metrics"][model]["source"][j]
                            require(Fraction(t[13])==Fraction(mean)-Fraction(base[2]))
                            require(sum(t[10:13])==count//4 and 0<=Fraction(t[14])<=1)
                        rows += n
            require(body(data)==extra["body"][1])
    return rows


if __name__=="__main__":
    print(validate())
