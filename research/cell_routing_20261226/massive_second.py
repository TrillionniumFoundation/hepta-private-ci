"""Second MASSIVE panel. Recompute and match the prior training subspace before extending it."""
from collections import defaultdict
from hashlib import sha256
import json
from pathlib import Path
import sys
from time import perf_counter_ns as now
import zlib
import numpy as np

from massive_panel import ARCHIVE,LANG,body,digest,order,read,require,tidy,views
from massive_encoder import VERSION,load
from massive_capture import PANEL,TEXT,N,DIM


def second(docs,catalog,previous):
    by_class = defaultdict(list)
    for k,(p,domain,label,_) in docs[LANG[0]].items():
        if p=="test":
            by_class[catalog["actions"].index(label)].append(k)
    chosen = []
    for j in range(60):
        for k in sorted(by_class[j],key=order)[4:8]:
            chosen.append((k,j))
    chosen.sort(key=lambda v:order(v[0]))
    ids = {str(n) for rows in catalog["ids"].values() for n,_ in rows}
    require(not {k for k,_ in chosen}&ids and len(set(k for k,_ in chosen))==len(chosen),"fresh ids")
    words = []
    for k,j in chosen:
        require(str(int(k))==k,"decimal")
        for lang in LANG:
            p,d,a,s = docs[lang][k]
            require(p=="test" and a==catalog["actions"][j] and d==catalog["domains"][catalog["owners"][j]],
                    "parallel")
            words.append(s)
    terms = [label.replace("_"," ") for label in catalog["actions"]]
    def flags(rows,clean):
        known = {clean(v) for v in rows}
        return "".join("1" if clean(s) in known else "0" for s in words)
    doc = dict(selection=[[int(k),j] for k,j in chosen],count=len(words),text=digest(words),terms=terms,
               exact=flags(previous[:N],str),all_prior=flags(previous,str),
               normalized=flags(previous[:N],tidy),overlap=flags(previous,tidy))
    return doc,words,terms


def encode(words,tok,network):
    import torch
    codes = [v.ids for v in tok.encode_batch(["query: "+s for s in words])]
    require(all(len(v)<=512 and v[0]==0 and v[-1]==2 and 1 not in v for v in codes),"mask")
    rows = []
    start = now()
    with torch.inference_mode():
        for i in range(0,len(codes),32):
            group = codes[i:i+32]
            width = max(map(len,group))
            ids = torch.tensor([v+[1]*(width-len(v)) for v in group])
            keep = ids.ne(1).long()
            h = network(input_ids=ids,attention_mask=keep).last_hidden_state
            pooled = (h*keep.unsqueeze(-1)).sum(dim=1)/keep.sum(dim=1,keepdim=True)
            vec = torch.nn.functional.normalize(pooled,p=2,dim=1)
            rows.append(vec.double().numpy())
    out = np.concatenate(rows)
    return out,[len(words),sum(map(len,codes)),digest(codes),now()-start]


def project(training,extra,check):
    x = np.vstack([training,*extra])
    x-=training.mean(axis=0)
    x*=4/np.linalg.norm(x,axis=1)[:,None]
    a = x[:N]
    eig,p = np.linalg.eigh(a@a.T)
    u = p[:,-DIM:][:,::-1].copy()
    for i,v in enumerate(u.T):
        if v[np.argmax(abs(v))]<0:
            u[:,i]*=-1
    axes = a.T@u/np.sqrt(eig[-DIM:][::-1])
    require(sha256(axes.astype("<f8").tobytes()).hexdigest()==check["features"]["axes"],"same axes")
    values = np.rint((x@axes)*31)
    require(np.isfinite(values).all() and np.max(abs(values))<=124,"quantization")
    return values.astype(np.int8)


def run(src,folder):
    docs = read(src/ARCHIVE)
    catalog,old = views(docs)
    require(sha256(body(catalog)+b"\n").hexdigest()==PANEL and
            sha256(body(old)+b"\n").hexdigest()==TEXT,"old")
    doc,words,terms = second(docs,catalog,old)
    del docs
    print("panel",doc["count"],len(doc["selection"]),[doc[k].count("1") for k in
          ("exact","all_prior","normalized","overlap")],digest(doc),flush=True)
    network,tok,versions = load(folder)
    profile = []
    blocks = []
    for batch in (old[:N],words,terms):
        x,obs = encode(batch,tok,network)
        profile.append(obs)
        blocks.append(x)
        print("encoded",len(batch),flush=True)
    first = json.loads((src/"massive_e.json").read_bytes())
    check = zlib.decompress((src/"massive_e_features.z").read_bytes())
    require(sha256(check).hexdigest()==first["streams"]["features"]["unpacked_sha256"],"first")
    x = project(blocks[0],blocks[1:],first)
    require(x[:N].tobytes()==check[:N*63],"train coordinates")
    raw = x[N:].tobytes()
    pkg = zlib.compress(raw,9)
    name = "massive_v_features.z"
    r = dict(file=name,shape=list(x[N:].shape),stored_bytes=len(pkg),
             stored_sha256=sha256(pkg).hexdigest(),unpacked_sha256=sha256(raw).hexdigest())
    record = dict(key="v",panel=PANEL,source=VERSION,versions=versions,
                  profile=profile,second=doc,streams=dict(features=r))
    data = body(record)+b"\n"
    with (src/name).open("xb") as f:
        f.write(pkg)
    with (src/"massive_v.json").open("xb") as f:
        f.write(data)
    print("massive_v.json",len(data),sha256(data).hexdigest(),flush=True)


if __name__=="__main__":
    run(*map(Path,sys.argv[1:]))
