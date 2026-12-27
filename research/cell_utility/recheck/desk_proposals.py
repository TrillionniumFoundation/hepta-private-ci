"""Bind three 30-anchor projections and make the online learner's pointwise proposals."""
import base64
from collections import Counter
from hashlib import sha1,sha256
import json
from pathlib import Path
import sys
import subprocess as sp
import zlib
import numpy as np
from .desk_fit import REV,ROOT,HERE,INDEX,collect,source_banks,accepted,freeze
from .desk_languages import load,paths
from .desk_cross import route,connect,step
from .wide_peer import need
from .wide_archive import digest

PINS = {
    "s_chat":"27b5b068cca8224ea6efce48baaa058c81ccab6b",
    "q_chat":"c61684d09f1ac7db467fdc37946be2dac8b551d5",
    "m_chat":"b6c23bf21501436990b6bdc0904dacb8aac7b2a1",
    "sem_rank":"ef993fe121ed68c75c9881d28089b23f07f5b2af",
}


def sources(trees,obj):
    parts = {}
    for s,k in PINS.items():
        p = ROOT+"desk_"+s+".json"
        pin = sp.check_output(["git","--no-lazy-fetch","-C",trees,"rev-parse",REV+":"+p])
        need(pin.strip().decode()==k,"source")
        b = sp.check_output(["git","--no-lazy-fetch","-C",obj,"cat-file","blob",k])
        need(sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()==k,"blob")
        parts[s] = json.loads(b)
    return parts


def solve(source,counts,answer,key,order):
    doc = source[key+"_chat"]
    need(doc["profile"]["key"]==key and doc["profile"]["mode"]=="chat","representation")
    z = doc["basis"]
    b = zlib.decompress(base64.b64decode(z["matrix"],validate=True))
    need(sha256(b).hexdigest()==z["hash"],"matrix")
    gram = np.frombuffer(b,dtype="<f8").reshape(120,30)
    need(np.array_equal(gram[:30].T,gram[:30]) and np.isfinite(gram).all(),"anchors")
    ids = np.flatnonzero(counts)
    x = 1+gram[:,ids]
    alpha = np.linalg.solve(x[ids]+np.diag(4/counts[ids]),answer[ids]/counts[ids,None])
    score = x@alpha
    actions = np.argmax(score-1e-10*np.arange(5),axis=1)
    direct,bp = source["sem_rank"]["7/chat_"+key]
    enc = "1"+"".join(map(str,actions))
    need(direct==enc and len(bp)==121 and bp[0]=="1" and set(bp[1:])<=set("01234"),"saved predictions")
    return tuple(tuple(map(int,row[61:])) for row in (direct,bp)),dict(
        width=z["width"],basis=z["hash"],terms=digest(order),direct=digest(enc),bp=digest(bp),
        tokens=doc["profile"]["tokens"],cost_ns=doc["profile"]["ns"],project_ns=doc["profile"]["kernel_ns"])


def prepare(archive,fixture,desk,lang,manifest,source):
    def words(group):
        return sorted(set(x for r in group for x in r[1:]))
    raw = desk["words"]
    train = words(raw[:6])
    extra = words(lang)
    order = train+words(raw[6:])+extra
    need(len(set(order))==120 and len(train)==30 and digest(order)==manifest["ordering"],"order")
    cards = [(c,raw[f][1+i],raw[f][1+j]) for f,c,i,j in INDEX]
    log = accepted(desk,cards)[7]
    wire,bank,info = route(log)
    need(wire==(0,1) and info["loss"].count(0)==1,"unambiguous training route")
    n = np.zeros(30,np.int64)
    y = np.zeros((30,5),np.int64)
    for row in log:
        for (c,l,r),a in row:
            ix = train.index((l,r)[wire[c]])
            n[ix] += 1
            y[ix,a] += 1
    need(n.sum()==223 and (n==y.max(1)).all(),"training")
    support = source_banks(archive,fixture)[7][0]
    memory = {}
    for tag,model in [("local",connect(bank,{})),("joined",connect(bank,support))]:
        memory[tag] = tuple(step((0,x,x),wire,model) for x in extra)
    metrics = {}
    for key in "sqm":
        (memory[key],memory["bp_"+key]),metrics[key] = solve(source,n,y,key,order)
    # The environment keeps the expected action on the far side. The policy
    # receives just a compact phrase index and the already successful tools.
    ids = [extra.index(lang[f][1+(j if wire[c] else i)]) for f,c,i,j in INDEX]
    mapped = [(f,[(ids[k],t) for k,t in p]) for f,p in paths()]
    truth = {}
    for _,p in mapped:
        for x,t in p:
            need(truth.setdefault(x,t)==t,"alias")
    need(len(truth)==60 and len(mapped)==4608,"panel")
    out = dict(pins=PINS,labels=223,distinct=int(np.count_nonzero(n)),proposals=digest(memory),
               paths=digest(mapped),readouts=metrics,wire=list(wire),terms=len(extra))
    return memory,mapped,out


def build(args):
    return prepare(*collect(*args),*load(*args[3:]),sources(*args[3:]))


if __name__=="__main__":
    print(json.dumps(build(sys.argv[1:])[2],sort_keys=True,indent=2))
