"""Account for the full-switch gap by group and the tails by request. Aggregate only."""
from hashlib import sha256
import json
from pathlib import Path
import sys
import numpy as np

from massive_panel import body,require
from utf8_equal import prepare
from utf8_route_switch import base,profile,rescue,vote
from utf8_switch_control import dataset,summarize
from utf8_switch_live import MAIN,ALT,router

CONTROL="3a88b0763218faf1911154dfab515c04a9f416c04cf6974c601599e5ca8aba75"


def breakdown(data,loss,visits):
    rows={}
    for name,(i,d) in data["g"].items():
        u=loss[i]
        rows[name]=[len(i),int(d),float(visits[i].sum()/d/10),float(u.sum()/d),
                    int((u < -1e-8).sum()),int((u>1e-8).sum()),float(u.max())]
    return rows


def tails(z):
    a=np.sort(z)
    return dict(quantiles=np.quantile(a,[0,.01,.1,.5,.9,.99,1]).tolist(),
        extra=float(a[a>0].sum()),saved=float(-a[a<0].sum()),
        mean_top_1pct=float(a[-((len(a)+99)//100):].mean()),
        above_8=int((z>8).sum()),below_minus_8=int((z< -8).sum()))


def main(path,summary,*args):
    control=summary.read_bytes()
    require(sha256(control).hexdigest()==CONTROL,"archived controls")
    ref=json.loads(control)
    data=dataset(path)
    seq,_=prepare(*args)
    edges,table=router(seq)
    dense=base(data,edges,(34,4,16,8,32))
    results={}
    for label,cfg in (("main",MAIN),("alt",ALT)):
        gate=vote(data,table,cfg.width,cfg.minimum)
        def dynamic(info):
            return profile(data,info,rescue(data,info,gate,1/16,"all"),.5)[2:]
        full,_=dynamic(dense)
        actual,visits=dynamic(base(data,edges,cfg.plan))
        groups={}
        for target,c in (("original",data["full"]),("full_switch",full)):
            require(summarize(data,actual,c,visits)==ref[label]["metrics"]["frozen_vs_"+target],
                    "comparator")
            delta=actual-c
            r=breakdown(data,delta,visits)
            groups[target]=dict(tails=tails(delta),groups=r,
                outside=sorted(k for k,v in r.items() if v[2]>.5 or v[3]>.02))
        results[label]=groups
    return results


if __name__=="__main__":
    sys.stdout.buffer.write(body(main(*map(Path,sys.argv[1:])))+b"\n")
