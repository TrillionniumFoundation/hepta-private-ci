"""Align training content bytes and source identities without splitting characters."""
from hashlib import sha256
from pathlib import Path
import json
import sys

from massive_panel import body,digest,require
from utf8_parallel import panel,train_one
from utf8_split_history import tables


def prefixes(word):
    n=0
    for c in word:
        n+=len(c.encode())
        yield n


def feasible(phrases):
    choices=[]
    masks=[1]
    for w in phrases:
        cuts=tuple(prefixes(w))
        require(len(cuts)>0,"nonempty")
        reach=0
        for k in cuts:
            reach|=masks[-1]<<k
        masks.append(reach)
        choices.append(cuts)
    return choices,masks


def select(phrases,target,choices,masks):
    total=sum(cuts[-1] for cuts in choices)
    left=target
    out=[]
    for word,cuts,m in reversed(list(zip(phrases,choices,masks[:-1],strict=True))):
        require(total>=left>0,"remaining")
        ok=[k for k in cuts if left>=k and (m>>(left-k))&1]
        k=min(ok,key=lambda k:(abs(k*total-left*cuts[-1]),-k))
        out.append(word.encode()[:k].decode("utf8","strict"))
        total-=cuts[-1]
        left-=k
    require(total==left==0,"reachable")
    out.reverse()
    return out


def paired(a,b):
    require(len(a)==len(b)>0,"source count")
    c,d=feasible(a),feasible(b)
    target=(c[1][-1]&d[1][-1]).bit_length()-1
    require(target>0,"no common positive total")
    return [select(w,target,*info) for w,info in ((a,c),(b,d))]


def equalize(cells):
    same=[]
    growth=[]
    for a,b in zip(cells[1:7],cells[7:],strict=True):
        x,y=paired(a,b)
        same.append(x)
        growth.append(y)
    return [*tables(cells)[:4],*same,*growth]


def prepare(lib,archive,prev):
    cells,plan,_=panel(archive)
    require(sha256(prev.read_bytes()).hexdigest()=="f477ab6ded28699577c8a1adb9d7d22a623efb3466d2065d89ed781892319e78","plan")
    prior=json.loads(prev.read_bytes())["cells"]
    require(all(z.items()<=x.items() for z,x in zip(plan,prior,strict=True)),"prior cells")
    output=equalize(cells)
    data=[]
    old=tables(cells)[:4]+cells[1:]
    for j,(seq,base) in enumerate(zip(output,old,strict=True)):
        require(all(w and s.startswith(w) for s,w in zip(base,seq,strict=True)),"prefix")
        _,a=train_one((lib,seq))
        data.append(dict(text=digest(seq),octets=a["events"]-len(seq),table=a["sha256"],
                         original=sum(len(w.encode())for w in base),
                         trimmed=sum(x!=y for x,y in zip(base,seq,strict=True)),
                         shortest=min(len(w) for w in seq)))
    require(len(data)==16 and all(data[i]["octets"]==data[i+6]["octets"] for i in range(4,10)),"balanced")
    return output,data


if __name__=="__main__":
    _,report=prepare(*map(Path,sys.argv[1:]))
    sys.stdout.buffer.write(body(report)+b"\n")
