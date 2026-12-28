"""Compare activated subgraphs with refitting and verify the peer payload receipts."""
from itertools import product
import json
from math import sqrt
from pathlib import Path
from statistics import median
import sys
import numpy as np

from massive_data import ROOT,checked
from massive_panel import body,digest,require
from rival_circuit import build,stable
from rival_edit import fit
from rival_place import place
from rival_trial import freeze,get

INPUT="2583b6442189232efc04283ed542334d18245d62a4433da2722229e358d58060"
FROZEN="eb040e0815489c2517600408c6ef7eade199630da393f61106df47b22e118a7a"


def all_cases(task,params,g,inputs):
    keep=task.sources>0
    snapshots=[]
    total=0
    safe=0
    worst=0.
    numerical=0.
    max_steps=0
    for clients,sources in product(range(16),range(8)):
        live=((task.peers&clients)!=0)&((task.sources&sources)!=0)
        active=g.take(live[keep])
        reference=fit(task.x[live],task.y[live],task.p,params)
        head,n,residual=active.fit(task.p,params)
        expected=reference.act(inputs)[0]
        found=head.act(inputs)[0]
        error=float(np.linalg.norm(head.w-reference.w))
        cap=residual/(2*sqrt(params[1]))
        require(error<cap+1.e-10 and np.array_equal(head.counts,reference.counts)
                and np.array_equal(expected,found),"withdrawal")
        count,margin=stable(head,residual,params[1],inputs)
        total+=len(inputs)
        safe+=count
        worst=max(worst,error)
        numerical=max(numerical,residual)
        max_steps=max(max_steps,n)
        snapshots.append([clients,sources,int(live.sum()),digest(found.tolist())])
    require(worst<1.e-9 and numerical<2.e-11,"numerics")
    return dict(requests=total,safe=safe,states=len(snapshots),outputs=digest(snapshots),
                max_iterations=max_steps)


def trial():
    frozen,_,tasks=freeze()
    require(frozen==checked(ROOT/"rival_frozen.json",FROZEN),"parameters")
    data=checked(ROOT/"reserve_panels.json",INPUT)
    results={}
    for t in tasks:
        x,y,p=t.examples()
        params=frozen["selections"][t.name]["search"]["params"]
        g=build(x,y,p,t.peers[t.sources>0])
        placed,report=place(g)
        values=get(data["panels"][t.name.lower()],t.name.lower())[0]
        inputs=np.vstack([t.dev,values])
        report["withdrawal"]=all_cases(t,params,placed,inputs)
        report["mask_owner"]="original peers and retained successful sources"
        results[t.name]=report
    return results


def verify_clock(log,graphs):
    require(len(log)==4,"clock rows")
    expected=set(product(graphs,("original","scheduled")))
    for item in log:
        t,name=item["task"],item["placement"]
        require((t,name) in expected,"clock row")
        expected.remove((t,name))
        profile=graphs[t]["source" if name=="original" else "balanced"]["traffic"]
        r=item["result"]
        steps=r["steps"]
        require(r["solves"]==14 and r["residual"]<2.e-11 and
                len(r["solution"])==64 and 0<steps<1050,"CG")
        require(set(r["payloads"])=={"scalars","broadcast"},"modes")
        for k,v in r["payloads"].items():
            require(len(v["ns"])==7 and min(v["ns"])>0 and
                    v["median_ns"]==median(v["ns"]) and
                    v["direction_bytes"]==8*steps*profile[k] and
                    v["reduction_bytes"]==48*(1+steps*2) and
                    v["bytes"]==v["direction_bytes"]+v["reduction_bytes"],"payload accounting")
    require(not expected,"complete")


if __name__=="__main__":
    rows=trial()
    if len(sys.argv)>1:
        logs=[json.loads(line) for line in Path(sys.argv[1]).read_bytes().splitlines()]
        verify_clock(logs,rows)
    sys.stdout.buffer.write(body(rows)+b"\n")
