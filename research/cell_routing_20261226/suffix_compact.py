"""Source and coordinator formats for directed rounding of joint next-symbol probabilities."""
from pathlib import Path
import json
import sys

from suffix_inputs import LANG, check, sha, body
from suffix_tail import TAG
from suffix_train import put

QUANT = "suffix-joint-q8-v1"


def integer(it):
    value = 0
    for k in range(512):
        b = next(it,None)
        check(b is not None,"end")
        value |= (b & 127)<<(7*k)
        if b<128:
            check(b>0,"canonical positive")
            return value
    raise ValueError("width")


def decode(data):
    line,stream = data.split(b"\n",1)
    head = json.loads(line)
    check(body(head)==line+b"\n" and head["format"]==TAG,"schema")
    it = iter(stream)
    items = []
    for _ in range(head["count"]):
        a,b = integer(it),integer(it)
        scores = tuple(integer(it) for _ in range(30))
        check(a*sum(scores)<=b,"joint sum")
        items.append((a,b,scores))
    check(next(it,None) is None,"trailing data")
    return head,items


def rounded(item):
    a,b,row = item
    peak = a*max(row)
    check(0<peak<b,"peak")
    e = ((b-1)//peak).bit_length()-1
    check(0<=e<=4095,"exponent")
    values = bytes(((a*u)<<(8+e))//b for u in row)
    check(max(values)>=128,"normalization")
    return e.to_bytes(2,"little")+values


def encode(exact):
    label,rows = decode(exact)
    return body(dict(label,format=QUANT))+b"".join(map(rounded,rows))


def refine(query,indices):
    check(indices==sorted(set(indices)) and indices and 0<=indices[0]<=indices[-1]<len(query["rows"]),
          "subset indices")
    return dict(query,rows=[query["rows"][i] for i in indices])


def subset(exact,query,indices):
    label,items = decode(exact)
    check(label["query"]==sha(body(query)) and label["count"]==len(query["rows"]),"original")
    q = refine(query,indices)
    raw = bytearray()
    for i in indices:
        a,b,row = items[i]
        for n in (a,b,*row):
            put(raw,n)
    return body(dict(label,count=len(indices),query=sha(body(q))))+raw


def verify(head,index,request,versions,kind):
    expected = dict(count=len(request["rows"]),source=LANG[index],state=versions[index],
                    step=request["step"],batch=request["batch"],challenge=request["challenge"],
                    query=sha(body(request)),format=kind)
    check(head==expected,"endpoint or query mismatch")


def weave(packets,query,versions):
    n = len(query["rows"])
    check(0<n<=256 and len(packets)==3 and len(versions)==3,"shape")
    pieces = []
    for i,p in enumerate(packets):
        data,raw = p.split(b"\n",1)
        verify(json.loads(data),i,query,versions,QUANT)
        check(len(raw)==n*32,"payload")
        pieces.append(raw)
    return [b"".join(p[i:i+32] for p in pieces) for i in range(0,n*32,32)]


def resolve(packets,query,versions):
    check(len(packets)==3,"sources")
    items = []
    for i,p in enumerate(packets):
        label,data = decode(p)
        verify(label,i,query,versions,TAG)
        items.append(data)
    choices = []
    for r in zip(*items):
        weights = [a*r[(i+1)%3][1]*r[(i+2)%3][1] for i,(a,b,u) in enumerate(r)]
        score = [sum(factor*q[2][y] for factor,q in zip(weights,r)) for y in range(30)]
        choices.append(score.index(max(score)))
    return choices


def independent(row):
    check(len(row)==96,"row")
    parts = [row[i:i+32] for i in (0,32,64)]
    exps = [int.from_bytes(v[:2],"little") for v in parts]
    check(max(exps)<=4095 and all(max(v[2:])>=128 for v in parts),"range")
    scale = [min(32,e-min(exps)) for e in exps]
    low = [sum((v[j]<<24)>>s for v,s in zip(parts,scale)) for j in range(2,32)]
    high,second = sorted(low,reverse=True)[:2]
    gap = high-second
    budget = 3+sum((1<<24)>>s for s in scale)
    return (*low,low.index(high) if gap>=budget else 30,gap,budget)


if __name__=="__main__":
    with Path(sys.argv[2]).open("xb") as out:
        out.write(encode(Path(sys.argv[1]).read_bytes()))
