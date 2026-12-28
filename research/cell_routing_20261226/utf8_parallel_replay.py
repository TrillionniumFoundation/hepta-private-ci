"""Replay recorded per-string likelihoods without a model or raw text."""
from hashlib import sha256
from math import fsum, isfinite, log2
from pathlib import Path
from struct import iter_unpack
import json
import sys

from massive_panel import LANG, body, digest, require
from utf8_parallel import ORDER, mixture, summarize

PIN="f477ab6ded28699577c8a1adb9d7d22a623efb3466d2065d89ed781892319e78"


def verify(name,path,p):
    raw=path.read_bytes()
    require(sha256(raw).hexdigest()==p["raw"],name+" rows")
    keep=[]
    rows=[]
    for i,(flag,n,*v) in enumerate(iter_unpack("<II18d",raw)):
        require(flag in (0,1) and 0<n and all(isfinite(x) and x>0 for x in v),"fields")
        keep.append(bool(flag))
        q=dict(zip(ORDER,v[:12],strict=True))
        parts=v[12:]
        base=q["base"]
        for m,k in zip((1,2,4,6),("new1","new2","new4","new"),strict=True):
            require(q[k]==mixture(base,parts[:m]),"prefix mix")
        require(q["omit"]==mixture(base,[x for j,x in enumerate(parts,4) if j!=i%10]),"omission")
        require(max(v)<=q["fallback"]+1+1.e-8,"protection")
        rows.append((n,v[:12],parts))
    require(len(rows)==p["count"]==10*len(set(p["ids"])) and digest(keep)==p["keep"],"panel")
    rates,failed=summarize(dict(keep=keep),rows)
    require(body([rates,failed])==body([p["rates"],p["failed"]]),"reproduction")
    return rows,keep


def read(root):
    report=Path(__file__).with_name("utf8_parallel.json").read_bytes()
    require(sha256(report).hexdigest()==PIN,"manifest")
    data=json.loads(report)
    cells=data["cells"]
    require(len(cells)==13 and cells[0]["count"]==712 and
            all(x["count"]==178 for x in cells[1:]),"train")
    for i in range(6):
        a,b=cells[i+1],cells[i+7]
        require(a["lang"]==LANG[i%4] and b["lang"]==LANG[i+4] and a["ids"]==b["ids"],"match")
    panels=data["panels"]
    require(not set(panels["dev"]["ids"]).intersection(panels["test"]["ids"]),"overlap")
    return {k:verify(k,Path(str(root)+k+".rows"),v) for k,v in panels.items()}


def main(root):
    for k,(rows,flags) in read(root).items():
        print(k,len(rows),sum(flags))
        for j in (range(4),range(4,10)):
            picked=[r for i,r in enumerate(rows) if i%10 in j]
            n=sum(x[0] for x in picked)
            print([round(fsum(x)/n,6) for x in zip(*(v for _,v,_ in picked),strict=True)])
            require(max(v[9]-v[1] for _,v,_ in picked)<=log2(2.5)+1.e-8,"regret")


if __name__=="__main__":
    main(sys.argv[1])
