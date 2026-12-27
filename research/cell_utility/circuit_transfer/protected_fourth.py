"""Frozen fourth-panel readout. Only the coordinates, pinned metadata and prior inputs are read."""
from pathlib import Path
from hashlib import sha1,sha256
import base64
import json
import os
import sys
import zlib
import numpy as np

import protected as p
import stream_control as sc
m,check = p.m,p.check
PIN = "614241f622f53c4eeff9890bdc4f31cfecc418b3"
N = 199
METHODS = ("parent","solve","bp","linear","unprotected","L16","B16")


def read_panel(first,other,folder):
    pin = json.loads((m.HOME/"fourth_inputs.json").read_bytes())
    data = {}
    for key,h in pin["files"]:
        check(Path(key).name==key and key not in data)
        raw = (folder/key).read_bytes()
        check(sha1(b"blob %d\0"%len(raw)+raw).hexdigest()==h)
        data[key] = raw
    check(sorted(data)==["massive_f.json"]+[f"massive_f_features_{i:02}.json" for i in range(3)])
    meta = json.loads(data.pop("massive_f.json"))
    v,t = [(other/("massive_"+k+".json")).read_bytes() for k in ("v","t")]
    check(meta["prior"]==sha256(v).hexdigest())
    v,t = json.loads(v),json.loads(t)
    check(meta["panel"]==v["panel"]==t["panel"]==sha256(m.encode(first)+b"\n").hexdigest())
    check(meta["source"]==v["source"]==t["source"]==PIN and meta["key"]=="f")
    seen = {int(k) for rows in first["ids"].values() for k,_ in rows}
    for batch in (v["second"],t["third"]):
        seen.update(int(k) for k,_ in batch["selection"])
    info = meta["fourth"]
    keys = [int(i) for i,_ in info["selection"]]
    check(len(keys)==len(set(keys))==N and not set(keys)&seen)
    check(info["count"]==10*N)
    for k in ("normalized","exact"):
        check(len(info[k])==10*N and set(info[k])<={"0","1"})
    check(all(a<=b for a,b in zip(info["exact"],info["normalized"])))
    payload = bytearray()
    for k in sorted(data):
        start,digest,b64 = json.loads(data[k])
        block = base64.b64decode(b64,validate=True)
        check(start==len(payload) and digest==sha256(block).hexdigest())
        payload.extend(block)
    src = meta["streams"]["features"]
    check(src["shape"]==[10*N,63] and src["stored_bytes"]==len(payload))
    check(src["stored_sha256"]==sha256(payload).hexdigest())
    dec = zlib.decompressobj()
    arr = dec.decompress(payload,10*N*63+1)
    check(dec.eof and not dec.unused_data and not dec.unconsumed_tail)
    check(sha256(arr).hexdigest()==src["unpacked_sha256"] and len(arr)==10*N*63)
    values = np.frombuffer(arr,dtype="i1").reshape(10*N,63).astype(float)
    check(np.max(abs(values))<=124)
    q = np.column_stack((values/31,np.ones(len(values))))
    return q,info


def predict(x,y,old,prior,q):
    before = old@(2*prior)
    acts = {"parent":m.top(q@(2*prior))}
    keep = {}
    out = {}
    for k in ("solve","bp","linear","unprotected"):
        w,z,v,_ = p.run(k,x,y,old,prior,q)
        after = old@w if k=="linear" else p.infer(old,2*prior,w)
        keep[k] = dict(max_old=float(abs(after-before).max()),
                       changes=int((m.top(after)!=m.top(before)).sum()))
        acts[k] = v
        out[k] = z
    for k in ("L16","B16"):
        acts[k] = m.top(p.external_bp(x,y,prior,q,k=="L16"))
    match = bool(np.array_equal(acts["solve"],acts["bp"]))
    error = float(abs(out["solve"]-out["bp"]).max())
    anchors = all(keep[k]["max_old"]<1e-8 and keep[k]["changes"]==0 for k in ("solve","bp"))
    return acts,dict(old=keep,match=match,max_error=error,kept=anchors)


def seal(acts,path):
    check(set(acts)==set(METHODS))
    doc = {k:acts[k].tolist() for k in METHODS}
    data = m.encode(doc)
    with path.open("xb") as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    check(path.read_bytes()==data)
    return sha256(data).hexdigest()


def assess(acts,info,ok,skip):
    labels = np.array([int(j) for _,j in info["selection"]])
    check(len(labels)==N and labels.min()>=0 and labels.max()<60)
    used = np.array([a=="0" or not skip for a in info["normalized"]]).reshape(N,10)
    right = {k:(v.reshape(N,10)==labels[:,None])&used for k,v in acts.items()}
    rows = {}
    for k,hits in right.items():
        counts = hits.sum(axis=0).tolist()
        a,b = hits[:,4:],right["parent"][:,4:]
        rows[k] = dict(lang=counts,fresh=sum(counts[4:]),seen=sum(counts[:4]),
                       rescued=int((a&~b).sum()),broken=int((b&~a).sum()))
    z,base = rows["solve"],rows["parent"]
    fresh = [a-b for a,b in zip(z["lang"][4:],base["lang"][4:])]
    main = ok and sum(fresh)>0 and min(fresh)>=0 and z["seen"]>=base["seen"]
    second = all(z[j]>=rows[k][j] for j in ("fresh","seen") for k in ("L16","B16"))
    pairs = {}
    for k in ("parent","L16","B16","unprotected"):
        g = (right["solve"][:,4:].astype(int)-right[k][:,4:]).sum(axis=1)
        pairs[k] = sc.resilience(g)
    return dict(rows=rows,count=used.sum(axis=0).tolist(),fresh_delta=fresh,primary=main,
                secondary=second,paired=pairs,source_ids_with_fresh=int(used[:,4:].any(axis=1).sum()))


def report(base,supp,other,folder,path):
    x,y,old,prior,_ = p.setup(base,supp,other)
    first = p.r.t.inputs(base,supp)["massive_panel"]
    q,info = read_panel(first,other,folder)
    acts,result = predict(x,y,old,prior,q)
    digest = seal(acts,path)
    ok = result["kept"] and result["match"] and result["max_error"]<1e-8
    return dict(sha256=digest,checks=result,all=assess(acts,info,ok,False),
                no_prior_match=assess(acts,info,ok,True),source_ids=N,
                same_normalized=info["normalized"].count("1"),same_exact=info["exact"].count("1"),
                pretraining_overlap_unknown=True,private_collection=False,production=False)


if __name__=="__main__":
    print(m.encode(report(*map(Path,sys.argv[1:]))).decode())
