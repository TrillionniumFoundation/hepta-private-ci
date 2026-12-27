"""Fourth block for the support guard. Rebind all original training vectors and prior labels."""
from collections import defaultdict
from hashlib import sha256
import json
from pathlib import Path
import sys
import zlib

from massive_capture import N,PANEL,TEXT
from massive_encoder import VERSION,load
from massive_second import second,encode,project
from massive_third import selection as third
from massive_panel import ARCHIVE,LANG,body,digest,order,read,require,tidy,views

PRIOR = "3acffd12676f8a90230e1f0f5fbc288903d57c47156819fe789133000f870265"


def fourth(docs,catalog,prev,used):
    groups = defaultdict(list)
    for k,(split,service,action,_) in docs[LANG[0]].items():
        if split=="test":
            groups[catalog["actions"].index(action)].append(k)
    keys = [(k,j) for j,g in groups.items() for k in sorted(g,key=order)[12:16]]
    keys.sort(key=lambda pair:order(pair[0]))
    require(not any(int(k) in used for k,j in keys) and len(set(k for k,j in keys))==len(keys),"ids")
    text = []
    for k,j in keys:
        for lang in LANG:
            p,d,y,w = docs[lang][k]
            require(y==catalog["actions"][j] and p=="test" and
                    d==catalog["domains"][catalog["owners"][j]],"locale")
            text.append(w)
    same = set(prev)
    folded = set(map(tidy,prev))
    doc = dict(selection=[[int(k),j] for k,j in keys],count=len(text),text=digest(text),
               exact="".join(str(int(s in same)) for s in text),
               normalized="".join(str(int(tidy(s) in folded)) for s in text))
    return doc,text


def run(src,folder):
    docs = read(src/ARCHIVE)
    cat,old = views(docs)
    require(sha256(body(cat)+b"\n").hexdigest()==PANEL and
            sha256(body(old)+b"\n").hexdigest()==TEXT,"first")
    earlier = (src/"massive_v.json").read_bytes()
    require(sha256(earlier).hexdigest()==PRIOR,"version")
    prior = json.loads(earlier)
    prev,phrases,names = second(docs,cat,old)
    require(prev==prior["second"],"previous names")
    used = {n for p in cat["ids"].values() for n,a in p}|{n for n,a in prev["selection"]}
    prior3,words = third(docs,cat,old+phrases,used)
    require(digest(prior3)=="4da89ee2f653a385625faefdb8a4b3b09c531b67552fa422c4bababbe21cc928",
            "previous block")
    used.update(n for n,j in prior3["selection"])
    doc,text = fourth(docs,cat,old+phrases+words,used)
    del docs
    print("sample",doc["count"],doc["exact"].count("1"),doc["normalized"].count("1"),digest(doc),
          flush=True)
    net,tok,versions = load(folder)
    rows = [encode(v,tok,net) for v in (old[:N],names,text)]
    first = json.loads((src/"massive_e.json").read_bytes())
    check = zlib.decompress((src/"massive_e_features.z").read_bytes())
    term = zlib.decompress((src/"massive_v_features.z").read_bytes())
    require(sha256(check).hexdigest()==first["streams"]["features"]["unpacked_sha256"] and
            sha256(term).hexdigest()==prior["streams"]["features"]["unpacked_sha256"],"inputs")
    x = project(rows[0][0],[r[0] for r in rows[1:]],first)
    require(x[:N].tobytes()==check[:N*63] and x[N:N+60].tobytes()==term[-60*63:],"frozen features")
    raw = x[N+60:].tobytes()
    pkg = zlib.compress(raw,9)
    name = "massive_f_features.z"
    r = dict(file=name,shape=list(x[N+60:].shape),stored_bytes=len(pkg),
             stored_sha256=sha256(pkg).hexdigest(),unpacked_sha256=sha256(raw).hexdigest())
    record = dict(key="f",panel=PANEL,prior=PRIOR,source=VERSION,versions=versions,
                  profile=[r[1] for r in rows],fourth=doc,streams=dict(features=r))
    data = body(record)+b"\n"
    with (src/name).open("xb") as f:
        f.write(pkg)
    with (src/"massive_f.json").open("xb") as f:
        f.write(data)
    print("massive_f.json",len(data),sha256(data).hexdigest(),flush=True)


if __name__=="__main__":
    run(*map(Path,sys.argv[1:]))
