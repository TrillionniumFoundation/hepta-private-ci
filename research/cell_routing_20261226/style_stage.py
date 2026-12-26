"""Rebuild schema-relative features for each pinned catalog. No training or scoring."""
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

from choice_compare import test_tape
from dialogue_data import jobs,read
from method_data import actions,events,Encoder,Batch,sha,NONE
from prefix import HERE,require

LOCK = "f148fd8561d741aacd22db6d7556f78e956a234e62af5be0c1bdb4b706155554"


def specs():
    b = (HERE/"style_sources.json").read_bytes()
    require(sha256(b).hexdigest()==LOCK,"directory source")
    return json.loads(b)["objects"]


def originals(root,split):
    spec, = [s for s in jobs(split) if s[0].endswith("/schema.json")]
    return read(root,spec)


def maps(x,y):
    action = {}
    slots = {}
    for a,b in zip(x,y,strict=True):
        target = b["service_name"]
        src = a["service_name"]
        mapping = {u["name"]:v["name"] for u,v in zip(a["slots"],b["slots"],strict=True)}
        require(len(set(mapping.values()))==len(mapping)==len(a["slots"]),"slot bijection")
        slots[src] = target,mapping
        for i,j in zip(a["intents"],b["intents"],strict=True):
            action[src,i["name"]] = target,j["name"]
            require(i["is_transactional"]==j["is_transactional"],"transaction")
            for k in ("required_slots","optional_slots","result_slots"):
                require({mapping[t] for t in i[k]}==set(j[k]),"slot role")
    require(len(set(action.values()))==len(action) and len({o[0] for o in slots.values()})==len(x),
            "action bijection")
    return action,slots


def alignment(root,sx,num):
    require(num in range(1,6),"version")
    a,s = {},{}
    for split in ("train","dev","test"):
        x = originals(root,split)
        spec, = [row for row in specs() if row[0]==f"sgd_x/data/v{num}/{split}/schema.json"]
        y = read(sx,spec)
        one,two = maps(x,y)
        for left,right in ((a,one),(s,two)):
            for k,v in right.items():
                require(left.setdefault(k,v)==v,"cross-split mapping")
    require(len(s)==45 and len(set(a.values()))==len(a),"cross-split bijection")
    src,dst = actions(x),actions(y)
    lookup = {z.pair:k for k,z in enumerate(dst)}
    forward = np.array([lookup[a[z.pair]] for z in src],dtype=np.int32)
    require(np.array_equal(np.sort(forward),np.arange(len(src))),"permutation")
    return dst,forward


def translate(order,ids):
    require(ids.min()>=NONE and ids.max()<len(order),"identifiers")
    return np.where(ids==NONE,NONE,order[ids]).astype(np.int32)


def scan(root,catalog):
    ids = {v.pair:i for i,v in enumerate(catalog)}
    for spec in jobs("test"):
        if spec[0].endswith("/schema.json"):
            continue
        for d in read(root,spec):
            yield from events(d,ids)


def encode(root,base,dst):
    enc = Encoder(dst)
    data = np.empty_like(base.base)
    stop = 0
    batch = []
    for i,(ctx,prev,y) in enumerate(scan(root,base.catalog)):
        require(base.label[i]==y and base.prev[i]==prev,"context order")
        batch.append(ctx)
        if len(batch)==512:
            data[stop:i+1] = enc.encode(batch)
            stop = i+1
            batch = []
    if batch:
        data[stop:i+1] = enc.encode(batch)
    require(i+1==len(data),"count")
    return data


def remap(base,dst,forward,raw):
    return Batch(dst,raw,translate(forward,base.prev),translate(forward,base.label),base.group,base.depth)


def stage(root,sx,tape,folder,num):
    base,_ = test_tape(root,tape)
    dst,forward = alignment(root,sx,num)
    raw = encode(root,base,dst)
    changed = remap(base,dst,forward,raw)
    check = dict(panel=changed.identity(),order=sha(forward),version=num,source=LOCK)
    np.savez_compressed(folder/f"style{num}.npz",base=raw)
    (folder/f"style{num}.json").write_text(json.dumps(check,indent=2,sort_keys=True)+"\n")
    return check


def recover(root,sx,base,folder,num):
    if num==0:
        return base,np.arange(len(base.catalog),dtype=np.int32)
    dst,forward = alignment(root,sx,num)
    check = json.loads((folder/f"style{num}.json").read_text())
    with np.load(folder/f"style{num}.npz",allow_pickle=False) as f:
        changed = remap(base,dst,forward,f["base"])
    require(check==dict(panel=changed.identity(),order=sha(forward),version=num,source=LOCK),"style features")
    return changed,np.argsort(forward).astype(np.int32)


if __name__=="__main__":
    for idx in sys.argv[5:]:
        record = stage(*(Path(p) for p in sys.argv[1:5]),int(idx))
        print(idx,record["panel"]["digests"]["base"],flush=True)
