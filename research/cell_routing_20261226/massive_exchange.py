"""Recompute public inputs, offers, per-rank receipts and all last-sponsor removals."""
from hashlib import sha256
from pathlib import Path
import json
import sys

from massive_cell import demonstrations
from massive_data import N,PANEL,dataset
from massive_graph import e5
from massive_peer import (LENGTH,PACK,assignment,body,check,local,need,public_rows,stamp,stats)


def setup(key):
    task,bank = dataset()
    demo = demonstrations(task,bank)["center"]
    x = e5() if key=="e" else bank[key].features
    parts = []
    for p in range(4):
        rows = [[j,int(demo.supporters[j]),x[j].tolist(),int(demo.actions[j])] for j in range(N)
                if task.peer[j]==p and demo.supporters[j]]
        public_rows(rows)
        parts.append(rows)
    scope = dict(panel=PANEL,key=key,members=[stamp(v) for v in parts])
    return [dict(rank=j,scope=scope,rows=rows) for j,rows in enumerate(parts)]


def hash_stats(rows):
    values = stats(rows)
    check(values,len(rows))
    return [len(rows),sha256(PACK.pack(*values)).hexdigest()]


def generate(directory,key):
    nodes = setup(key)
    directory.mkdir()
    for j,part in enumerate(nodes):
        (directory/f"p{j}.json").write_bytes(body({key:part})+b"\n")
        expected = local(part,key)
        (directory/f"offer{j}.json").write_bytes(body({key:expected})+b"\n")
        print(j,expected["sizes"],stamp({key:expected}))


def review(key,offers,receipts):
    nodes = setup(key)
    sent = [local(v,key) for v in nodes]
    need(len(receipts)==len(offers)==4 and [r[key] for r in offers]==sent,"delivered")
    members = [part["rows"] for part in nodes]
    all_ids = [r[0] for rows in members for r in rows]
    need(len(set(all_ids))==len(all_ids),"disjoint")
    single = []
    dynamic = 0
    for j,rows in enumerate(members):
        counts = [0]*60
        for r in rows:
            counts[r[3]]+=1
        single.append(sum(n==1 for n in counts))
        before = [0]*5920
        for i,mask,x,y in rows:
            diff = stats([[i,mask,x,y]])
            after = [a+b for a,b in zip(before,diff,strict=True)]
            delta = [a-b for a,b in zip(after,before,strict=True)]
            active = [k for k in range(60) if delta[2080+64*k+63]]
            need(active==[y] and delta[2080+64*y:2080+64*(y+1)]==x+[31],"single event")
            before = after
            dynamic+=1
        need(single[-1]==sent[j]["sizes"][2] and before==stats(rows),"count")
    families = {}
    for mask in range(1,16):
        group = [r for j,rows in enumerate(members) if mask&(1<<j) for r in rows]
        families[str(mask)] = hash_stats(group)
    restored = {}
    timings = []
    for j,bundle in enumerate(receipts):
        event = bundle[key]
        p,scope,rows = assignment(nodes[j],key)
        need(event["key"]==key and event["rank"]==p==j and event["scope"]==scope and
             event["frames"]==[r["frame"] for r in sent],"endpoint")
        need(event["calls"]==280 and len(event["time_ns"])==2 and
             all(type(t) is int and t>0 for t in event["time_ns"]),"kernel")
        active = {str(mask):families[str(mask)] for mask in range(1,16) if mask&(1<<p)}
        need(event["merged"]==active,"joined statistics")
        expected = [[f,*hash_stats([r for r in rows if r[1]&f])] for f in range(8)]
        need(expected==event["withdrawals"],"remove")
        restored[str(j)] = expected
        timings.append(event["time_ns"])
    size = [v["sizes"] for v in sent]
    record = dict(key=key,scope=stamp(nodes[0]["scope"]),ranks=size,singleton=single,one_step=dynamic,
                  frames=[r["frame"] for r in sent],directions=12,frame_bytes=LENGTH,
                  uncompressed=12*LENGTH,compressed=3*sum(s[-1] for s in size),
                  rows=3*sum(s[3] for s in size),rows_min=3*64*dynamic,
                  rows_compressed=3*sum(s[4] for s in size),stats=families,source_masks=restored,
                  elapsed=timings,native_calls=1120)
    return record


if __name__=="__main__":
    mode,key,output = sys.argv[1:4]
    root = Path(output)
    if mode=="generate":
        generate(root,key)
    else:
        need(mode=="check","phase")
        before = [json.loads((root/f"offer{j}.json").read_bytes()) for j in range(4)]
        after = [json.loads((root/f"check{j}.json").read_bytes()) for j in range(4)]
        sys.stdout.buffer.write(body(review(key,before,after))+b"\n")
