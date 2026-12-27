"""Recover the synthetic panel and audit without executing any archived code."""
import base64
from hashlib import sha1,sha256
from itertools import permutations
import json
from pathlib import Path
import re
import subprocess as sp
import sys
import zlib
import numpy as np
from .wide_peer import ROW,FIELD,BITS,owner,need,decide,solve,predict,project

REVISION = "44071c23e5a0eb2f5e32b98c078529eed0bda068"
ROOT = "research/cell_routing_20261226/"
PINS = {
    "three_words.json":"b816ebc4545d16d8336856136dffadec7eb1d32a",
    "three_ledger.json":"9b34d773dbf1ce5e34b7e0e8e626fad4dbd70690",
    "three_summary.json":"e0a2e1ef3fba30d4af7bb94a34ed0e5664a01e3c",
    "three_outputs.json":"ec56564963054cff84a75d4e4f877560b7ed232b",
    "three_s.json":"0cd26fb311c32caffeac244c76da160ae092c129",
    "three_q.json":"acf5a3615d2896bd365a337b52246b4c0e0122ca",
    "three_m.json":"a836ef1dbc01ce18ac00de2a71e3dce041623810",
}


def read(trees,objects):
    archive = {}
    for name,key in PINS.items():
        item = sp.check_output(["git","--no-lazy-fetch","-C",trees,"rev-parse",REVISION+":"+ROOT+name])
        need(item.strip().decode()==key,"binding")
        raw = sp.check_output(["git","--no-lazy-fetch","-C",objects,"cat-file","blob",key])
        need(sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()==key,"identity")
        archive[name] = json.loads(raw)
    return archive


def body(x):
    return json.dumps(x,sort_keys=True,allow_nan=False,separators=(",",":")).encode()


def digest(x):
    return sha256(body(x)).hexdigest()


def samples(data):
    for mode,n in [("train",2),("held",4)]:
        for _,template,join,phrases in data[mode]:
            for m in range(1,n+1):
                for v in permutations(range(4),m):
                    request = template.format(join.join(phrases[j] for j in v))
                    text = " ".join(request.lower().split())
                    words = {"w/"+s for s in re.findall(r"[^\W_]+",text)}
                    yield words|{"t/"+text[j:j+3] for j in range(len(text)-2)},sum(1<<j for j in v)


def letters(m):
    return "".join("ABCD"[i] for i in range(4) if m&(1<<i))


def rebuild(archive):
    rows = list(samples(archive["three_words.json"]))
    need(len(rows)==640,"population")
    ref = archive["three_summary.json"]
    ledger = archive["three_ledger.json"]
    vocab = sorted(set().union(*(s for s,y in rows[:128])))
    need(ref["dictionary"]==[len(vocab),digest(vocab)] and len(vocab)==BITS,"terms")
    features = [sum((v in s)<<j for j,v in enumerate(vocab)) for s,y in rows]
    labels = [y for s,y in rows]
    eligible = [0]*128
    for t,key in enumerate("sqm"):
        doc = archive["three_"+key+".json"]
        log = ledger["methods"][key]
        need(digest(doc)==log["file"] and doc["profile"]["catalog"]==ledger["catalog"],"teacher")
        margins = doc["margins"]
        old = list(map(sum,zip(*margins[:64],strict=True)))
        need(log["calibration"]==old,"calibration")
        choices = [sum(int(64*a>b)<<j for j,(a,b) in enumerate(zip(r,old,strict=True)))
                   for r in margins[64:192]]
        train = log["arms"]["tool"]
        need(train["first"]==digest(list(map(letters,choices))) and train["sdk"]["train"]==
             [128,sum(a==b for a,b in zip(choices,labels[:128],strict=True)),
              sum(a.bit_count() for a in choices)],"teacher acceptance")
        for j,p in enumerate(choices):
            if p==labels[j]:
                eligible[j] |= 1<<t
    need([sum(bool(m&u) for m in eligible) for u in range(8)]==ledger["train"]["unions"],"support")
    admit = [(i,m*16+labels[i],features[i]) for i,m in enumerate(eligible) if m]
    return vocab,admit,features[128:],labels[128:]


def inputs(vocab,admit,queries):
    def compress(buf):
        return base64.b64encode(zlib.compress(buf,9)).decode()
    parts = []
    for r in range(4):
        own = b"".join(ROW.pack(i,t,x.to_bytes(FIELD,"little")) for i,t,x in admit if owner(i)==r)
        parts.append(compress(own))
    q = compress(b"".join(x.to_bytes(FIELD,"little") for x in queries))
    return dict(basis=digest(vocab),parts=parts,queries=q)


def matrix(values):
    a = np.array([[int(x>>i&1) for i in range(BITS)] for x in values],np.float64)
    length = np.linalg.norm(a,axis=1)
    return np.column_stack((4*a/np.maximum(length,1)[:,None],np.ones(len(a))))


def replay(archive,data):
    vocab,admit,queries,labels = data
    held = matrix(queries)
    baseline = archive["three_outputs.json"]
    ref = archive["three_summary.json"]
    items = {}
    for active in range(9):
        mask = active if active<8 else 7
        use = [(i,(t&15)|((mask<<4)&t),x) for i,t,x in admit if
               mask&(t>>4) and (active<8 or i<64)]
        need(use==project(admit,mask,64 if active==8 else 128),"removal")
        if use:
            x = matrix([v for i,t,v in use])
            y = np.array([[float(t>>k&1) for k in range(4)] for i,t,v in use])
            a = np.linalg.solve(x@x.T+4*np.eye(len(x)),y)
            scores = (held@x.T)@a
        else:
            scores = np.zeros((512,4))
        portable = np.array(list(predict(use,solve(use),queries)))
        error = float(abs(scores-portable).max())
        decision = np.rint(scores*2**24)>=2**23
        controls = np.sum(decision*(1<<np.arange(4)),axis=1).astype("u1").tobytes()
        hits = sum(a==b for a,b in zip(controls,labels,strict=True))
        need(error<1e-10 and controls==decide(portable),"actions")
        if active<8:
            observed = bytes(int(v,16) for v in baseline[str(active)]["ridge"])
            need(controls==observed and hits==ref["methods"][str(active)]["ridge"]["overall"][1],
                 "saved student")
        items[str(active)] = dict(count=len(use),digest=sha256(controls).hexdigest(),correct=hits,
                                max_abs_delta=error,margin=float(abs(scores-(.5-2**-25)).min()),
                                selected=sum(v.bit_count() for v in controls))
    return dict(revision=REVISION,terms=len(vocab),dictionary=digest(vocab),dictionary_bytes=len(body(vocab)),
                unique=len(admit),queries=len(queries),masks=items)


if __name__=="__main__":
    archive = read(*sys.argv[1:3])
    data = rebuild(archive)
    result = replay(archive,data)
    with Path(sys.argv[3]).open("xb") as f:
        f.write(body(inputs(*data[:3])))
    print(json.dumps(result,indent=2,sort_keys=True))
