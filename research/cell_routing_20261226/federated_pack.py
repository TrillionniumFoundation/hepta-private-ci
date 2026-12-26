"""Distribute only numerical catalog incidence, past call id and a supervised target per row."""
import json
import lzma
from pathlib import Path
from struct import pack
import sys

import numpy as np

from dialogue_data import jobs,load as panel,read,TOPICS
from dialogue_fit import inputs
from method_data import Encoder,events,terms,sha,relation,join,Q
from method_stage import load
from prefix import require


def projection(e):
    buf = bytearray(b"CAT1")
    buf.extend(pack("<4I",len(e.catalog),Q,*(len(v.vocab) for v in e.views)))
    buf.extend((e.flags//Q).astype(np.uint8).tobytes())
    buf.extend((relation(e.catalog)//Q).astype(np.uint8).tobytes())
    for index in e.views:
        for i,w in enumerate(index.weight):
            y = index.projection[i]
            keys = np.flatnonzero(y)
            buf.extend(pack("<dH",w,len(keys)))
            for k in keys:
                buf.extend(pack("<Hd",k,y[k]))
    return bytes(buf)


def bits(words,view):
    m = 0
    for v in terms(words,view.char):
        if v in view.vocab:
            m |= 1<<view.vocab[v]
    return m.to_bytes((len(view.vocab)+7)//8,"little")


def encode(e,context,prev,y):
    flags = [True,*(not topic.isdisjoint(ws) for ws in context[:2] for topic in TOPICS)]
    f = sum(int(v)<<j for j,v in enumerate(flags))
    return pack("<BBQ",y,prev+1,f)+b"".join(bits(ws,v) for ws in context for v in e.views)


def split(root,staged,folder):
    tape = load(root,staged,"train")
    p = panel(folder,"train",inputs()["train"])
    call = p.y.astype(bool)
    require(np.array_equal(tape.group,p.group[call]) and p.source.min()>=0,"anchor")
    return tape,p.source[call]%4


def write(path,raw):
    compressed = lzma.compress(raw,preset=3)
    with path.open("xb") as f:
        f.write(compressed)
    return dict(raw=sha(np.frombuffer(raw,np.uint8)),size=len(raw),
                archive=sha(np.frombuffer(compressed,np.uint8)),xz=len(compressed))


def main(root,staged,folder,output):
    output.mkdir(exist_ok=False)
    d,assignment = split(root,staged,folder)
    e = Encoder(d.catalog)
    info = dict(table=write(output/"table.xz",projection(e)),part=[])
    ids = {a.pair:i for i,a in enumerate(d.catalog)}
    shards = [bytearray() for i in range(4)]
    i = 0
    for spec in jobs("train"):
        if spec[0].endswith("/schema.json"):
            continue
        for row in read(root,spec):
            for ctx,last,y in events(row,ids):
                if y==-1:
                    continue
                require(last==d.prev[i] and y==d.label[i],"alignment")
                shards[assignment[i]].extend(encode(e,ctx,last,y))
                i += 1
    require(i==len(d.label),"population")
    for k,s in enumerate(shards):
        take = assignment==k
        n = int(take.sum())
        raw = b"ROWS"+pack("<III",k,n,len(s)//n)+s
        obs = join(d.base[take],relation(d.catalog),d.prev[take])
        meta = dict(n=n,width=len(s)//n,features=sha(obs),targets=sha(d.label[take].astype(np.uint8)))
        info["part"].append(dict(**meta,**write(output/f"part{k}.xz",raw)))
        del obs
    print(json.dumps(info,indent=2,sort_keys=True))


if __name__=="__main__":
    main(*(Path(v) for v in sys.argv[1:]))
