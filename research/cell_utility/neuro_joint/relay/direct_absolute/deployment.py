"""Exploratory cost screen for a sustained stream with known topic/role mix."""
from fractions import Fraction

from .report import MODES,bytes_per_path,profile,read


def setup(clock,name):
    key = name.split("_")[0]
    build = clock["build"]
    # Generate one image and load it once in the measured host.
    return build["children_cpu"][key]+sum(x[1] for x in build[key].values())


def screen(data,clocks,mode,method,rate):
    old,new = [bytes_per_path(data,mode,k) for k in ("raw","absolute")]
    gain = [Fraction((a["total"]-b["total"])*8000,rate) for a,b in zip(old,new,strict=True)]
    pairs = []
    for clock in clocks:
        a,b = [profile(clock,mode,k,1) for k in ("raw",method)]
        pairs.append([g+x["codec"]-y["codec"] for g,x,y in zip(gain,a,b,strict=True)])
    value = min(sum(row)/len(row) for row in pairs)
    cold = max(setup(c,method) for c in clocks)
    return dict(startup_ms=round(cold/1e6,5),mean_ms=round(float(value/10**6),5),
                minimum_trajectories=int(cold//value)+1 if value>0 else None,
                both_win=sum(min(row)>0 for row in zip(*pairs,strict=True)),
                both_lose=sum(max(row)<0 for row in zip(*pairs,strict=True)))


if __name__=="__main__":
    data = read("results.json")
    clocks = [read(k) for k in ("timing.json","timing_repeat.json")]
    for mode in MODES:
        for method in ("hia_once","c_once"):
            for rate in (Fraction(1,10),1,10,100):
                print(mode,method,float(rate),screen(data,clocks,mode,method,rate))
