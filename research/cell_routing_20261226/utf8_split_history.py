"""Development replay of separate language tables and matched data, no routing label."""
import json
import multiprocessing as mp
import sys
from hashlib import sha256
from math import fsum, log2
from pathlib import Path

from massive_panel import LANG,body,require
from utf8_guard import Head,score
from utf8_parallel import mixture,panel,train_one


def bits(items):
    low=min(items)
    return low+log2(len(items)/fsum(2**(low-x) for x in items))


def tables(cells):
    blocks=[cells[0][j:j+178] for j in range(0,712,178)]
    return blocks+[blocks[j]+sum(cells[j+1:7:4],[]) for j in range(4)]


def read_all(args):
    models,words=args
    h=list(map(Head,models))
    out=[]
    for w in words:
        x=[score(a,w)["loss"]["mix"] for a in h]
        b=x[0]
        ctrl=x[1:7]
        grow=x[7:13]
        sep=x[13:17]
        plus=x[17:]
        out.append((len(w.encode()),[b,mixture(b,ctrl),mixture(b,grow),
            bits(sep),bits(sep+grow),bits(plus),bits(plus+grow)]))
    return out


def run(lib,archive,prior,pool):
    cells,plan,tests=panel(archive)
    models,info=zip(*pool.map(train_one,[(lib,w) for w in cells+tables(cells)]),strict=True)
    for j,v in enumerate(plan):
        require(dict(**v,**info[j])==prior["cells"][j],"paired cells")
    out=dict(extra=info[13:],order=["old","matched","new","split","split_new","split_matched","split_both"])
    for part,r in tests.items():
        t=prior["panels"][part]
        require(r["text"]==t["text"],"replay")
        w=r["words"]
        rows=sum(pool.map(read_all,[(models,w[j:j+200]) for j in range(0,len(w),200)]),[])
        out[part]={}
        for prefix in ("","clean/"):
            for j,key in enumerate((*LANG,"old","added")):
                filtered=[row for i,row in enumerate(rows) if (not prefix or r["keep"][i]) and
                    (i%10==j or (j==10 and i%10<4) or (j==11 and i%10>=4))]
                n=sum(a for a,_ in filtered)
                cols=list(zip(*(v for a,v in filtered),strict=True))
                rates=[fsum(v)/n for v in cols]
                ref=t["rates"][prefix+key]
                require(len(filtered)==ref["n"] and n==ref["bytes"] and
                    rates[:3]==[ref["rate"][m] for m in ("base","same","new")],"previous")
                pairs={}
                for a,b in ((4,0),(4,1),(4,2),(4,3),(6,1),(6,4),(6,5)):
                    margins=[y-x for x,y in zip(cols[a],cols[b],strict=True)]
                    pairs[f"{a}-{b}"]=[sum(d>1e-8 for d in margins),sum(d< -1e-8 for d in margins)]
                out[part][prefix+key]=dict(r=rates,p=pairs)
    return out


if __name__=="__main__":
    p=Path(sys.argv[3])
    require(sha256(p.read_bytes()).hexdigest()=="f477ab6ded28699577c8a1adb9d7d22a623efb3466d2065d89ed781892319e78","prior")
    with mp.get_context("spawn").Pool(4) as pool:
        result=run(Path(sys.argv[1]),Path(sys.argv[2]),json.loads(p.read_bytes()),pool)
    sys.stdout.buffer.write(body(result)+b"\n")
