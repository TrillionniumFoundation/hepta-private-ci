"""Value the specific cache candidate against observations strictly before the current request."""
from datetime import datetime
from pathlib import Path
import sys

from cache_tasks import require
from delayed_actor import NAMES,key,load,remember,run,step

SIZES = {"type":48,"hour":24,"weekday":168,"errors":48}
ALL = NAMES+"D raw pooled weekly four median latest past self".split()


def restore(raw,pin):
    d = load(raw,pin)
    if d["index"]==0:
        require("local" not in d,"initial")
        d["local"] = {k:[[] for _ in range(n)] for k,n in SIZES.items()}
    bank = d["local"]
    require(set(bank)==set(SIZES),"state")
    for name,size in SIZES.items():
        require(len(bank[name])==size,"calendar dimension")
        for row in bank[name]:
            require(isinstance(row,list) and len(row)<=16 and
                    all(type(x)==int and 0<=x<=10**6 for x in row),"reservoir")
    return d


def proposals(bank,t,x,p,bit):
    h = t.hour
    j = h+24*(t.weekday()>=5)
    w = h+24*t.weekday()
    seq = bank["type"][j]
    def risk(errors):
        value = bit(len(errors),sum(errors),p)
        require(value in (0,1),"native decision")
        return value
    def dist(items):
        return [abs(z-x) for z in items]
    direct = dist(seq)
    tail = sorted(direct)[1:]
    out = [risk(tail),risk(direct),risk(dist(bank["hour"][h])),
           risk(dist(bank["weekday"][w])),risk(direct[-4:]),
           risk(dist([sorted(seq)[(len(seq)-1)//2]] if seq else [])),
           risk(direct[-1:]),risk(bank["errors"][j]),risk((direct+[0])[-16:])]
    for group in [seq,bank["hour"][h],bank["weekday"][w]]:
        remember(group,x,16)
    return out


def choose(d,index,stamp,x,bit,score):
    t = datetime.fromisoformat(stamp)
    hour,_ = key(stamp,x,d["price"])
    old = next((v for u,v,_,_ in d["queue"] if u==hour-168),None)
    actions = step(d,index,stamp,x,bit,score)
    bank = d["local"]
    if old is not None:
        slot = (t.weekday()>=5)*24+t.hour
        remember(bank["errors"][slot],abs(x-old),16)
    return actions+proposals(bank,t,x,d["price"],bit)


if __name__=="__main__":
    a,b,c,p,e = sys.argv[1:]
    run(Path(a),Path(b),Path(c),p,Path(e),restore,choose)
