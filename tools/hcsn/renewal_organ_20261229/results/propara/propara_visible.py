"""Crosscheck a retained projection against visible TSV fields only."""
from pathlib import Path
from collections import defaultdict
from propara_grid import sha,check,keep,source,jsonb,salt
from propara_recheck import TSV

def visible_only(root,split,private):
    b=(root/f"grids.v1.{split}.tsv").read_bytes()
    check(sha(b)==TSV[split],"TSV identity")
    data=defaultdict(list)
    for line in b.splitlines():
        if line.strip():
            k,v=line.split(b"\t",1)
            if v.startswith(b"state"):
                continue
            data[k].append(v)
    prefix=salt(split,(private/"order.key").read_bytes())
    buf=[]
    for i,group in enumerate(data.values()):
        v={"sentence_texts":[x.decode().split("\t")[1] for x in group if x.startswith(b"event")],
           "participants":group[0].decode().split("\t")[2:]}
        if keep(v):
            buf.append((sha(prefix+i.to_bytes(4,"big")),jsonb(v)))
    raw=b"".join(v for key,v in sorted(buf))
    check(raw==(private/"input.jsonl").read_bytes(),"blind input mismatch")
    return {"split":split,"n":len(buf),"tsv_visible_projection":sha(raw)}
