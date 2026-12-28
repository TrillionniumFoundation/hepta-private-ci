"""Validate the ordered forecast record and assigned positions without scoring any question."""
from hashlib import sha256
import json,sys
from pathlib import Path
from lineage_source import check,wire,digest
from reg121_source import DOMAINS,split,fetch

FROZEN="f510bea510fda7c70a6fab6d885bd52be8fcec3eb77b69cbce342d545267f4b5"
FRAME="0dfbae3fca51bd7d685773396ec3b2ffc86ed4f185012e36481c5fa431c9638a"


def read(name):
    raw=Path("reg121_"+name+".json").read_bytes()
    val=json.loads(raw)
    check(wire(val)==raw)
    return val


def sets(results):
    by={}
    for i,tag in enumerate(DOMAINS):
        ids=list(range(432*i,432*(i+1)))
        dif=[j for j in ids if results[j][0]!=results[j][1]]
        same=[j for j in ids if results[j][0]==results[j][1]]
        n=min(len(dif)//9,8)
        by[tag]=dict(same=same,slots=[dict(a=dif[9*k:9*k+3],b=dif[9*k+3:9*k+8],
                     c=dif[9*k+8],extended=dif[9*n+k::n]) for k in range(n)],unassigned=dif if not n else [])
        order=same+by[tag]["unassigned"]+[j for p in by[tag]["slots"] for j in p["a"]+p["b"]+[p["c"]]+p["extended"]]
        check(sorted(order)==ids)
    return by


def confirm(frame):
    f,cost=read("frozen"),read("cost")
    check(digest(f)==cost["frozen"]==FROZEN and digest(frame)==f["frame"]==FRAME)
    ids=[u for d,u,text in frame["tasks"]]
    check(len(set(ids))==len(f["results"])==len(ids)==1296 and digest(ids)==f["orders"])
    check(cost["begin"]==0 and cost["end"]==1296)
    tape=sha256()
    for j,(x,y,count,k) in enumerate(f["results"]):
        check(x in (0,1) and y in (0,1) and k==1 and 0<count<16384)
        tape.update(wire([j,ids[j],x,y,count,k]))
    check(tape.hexdigest()==f["journal"])
    panels=sets(f["results"])
    x=cost["clock"]
    check(all(a[0]<b[0] and a[1]<=b[1] and a[2]<=b[2] for a,b in zip(x,x[1:])))
    return dict(frame=FRAME,frozen=FROZEN,assignment=digest(panels),
                counts={k:[len(p["same"]),len(p["slots"]),sum(len(v["extended"]) for v in p["slots"])]
                        for k,p in panels.items()},predictions=2*len(ids),
                cpu_us=x[-1][1]+x[-1][2]-x[0][1]-x[0][2],child_cpu_us=x[-1][2]-x[0][2],
                fixed_cpu_us=x[2][1]-x[1][1],wall_ns=x[-1][0]-x[0][0],
                tokens_evaluated=sum(r[2] for r in f["results"]),tokens_generated=sum(r[3] for r in f["results"]))


if __name__=="__main__":
    public=json.loads(Path(sys.argv[1]).read_bytes()) if len(sys.argv)>1 else split(fetch())[0]
    sys.stdout.buffer.write(wire(confirm(public)))
