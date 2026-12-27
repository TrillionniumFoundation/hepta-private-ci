"""Dispatch four versions of the same SQM head and verify the actual replies."""
from base64 import b64encode,b64decode
from hashlib import sha256
import json
from pathlib import Path
import sys
from time import perf_counter_ns as clock
import numpy as np
from .mass_bound_worker import K,MODEL,HEADER,QUERY,REPLY,digest,need
from .mass_radius import (archive,batch,state,quant,scores,tighter,TRI,mask,pairs,rows,code,HERE)

CONFIG = ((8,False),(8,True),(12,False),(12,True))


def encode(b):
    return b64encode(b).decode("ascii")


def build(root):
    x,u,sets,q = archive(root)
    z = batch(q[1:])
    p,w = state(x,u,sets,q,7)
    ref = scores(z,p,w)
    g = (z*z).sum(1,keepdims=True)*31
    tables = []
    for bits in (8,12):
        low = quant(w,bits)
        e = w-low
        _,single,_ = tighter(e)
        i,j = np.triu_indices(60,1)
        _,pair,_ = tighter(e[i]-e[j])
        r = np.zeros((60,60),dtype="i8")
        r[i,j] = r[j,i] = pair
        tables.extend([(low,single,None),(low,single,r)])
    return p,w,z,g,ref,tables


def choose(a,t):
    p,w,z,g,_,tables = a
    low,single,r = tables[t]
    s = scores(z,p,low)
    f = mask(s,g,single)
    if r is not None:
        f = pairs(s,g,f,r,False)
    return f,rows(f)


def layout(a):
    p,w,z,g,ref,_ = a
    params = np.column_stack((p.T,w[:,TRI[0],TRI[1]])).astype("<i4")
    key = sha256(b"mass-bound-wire-1:"+params.tobytes()).digest()
    output = [choose(a,t) for t in range(4)]
    h = json.loads((HERE/"mass_radius.json").read_bytes())
    for (bits,pair),(f,r) in zip(CONFIG,output,strict=True):
        v = h["7-"+str(bits)]["summary"]["first" if pair else "single"]["eval"]
        need(r.sum(0).tolist()==v["loads"] and f.sum()==v["columns"],"plan")
        need(f[np.arange(K),ref.argmax(1)].all(),"consistency")
    requests = []
    for j in range(4):
        model = HEADER.pack(key,j)+params[j*15:j*15+15].tobytes()
        need(len(model)==MODEL,"model")
        q = b"".join(QUERY.pack(key,t*K+int(i),j,*z[i]) for t,(_,r) in enumerate(output)
                     for i in np.flatnonzero(r[:,j]))
        buf = model+q
        requests.append(dict(cell=j,tag=digest(buf),model=digest(model),payload=encode(buf)))
    return key,output,requests


def assemble(a,layout,replies):
    key,output,requests = layout
    ref = a[4]
    target = ref.argmax(1)
    need(len(replies)==4,"cardinality")
    acc = [[[] for _ in range(K)] for _ in CONFIG]
    checks = []
    for j,(req,ans) in enumerate(zip(requests,replies,strict=True)):
        need(req["cell"]==ans["cell"]==j and ans["model"]==req["model"] and
             ans["tag"]==req["tag"] and ans["stale_rejected"] is True,"response")
        raw = b64decode(ans["payload"],validate=True)
        expect = [t*K+int(i) for t,(_,r) in enumerate(output) for i in np.flatnonzero(r[:,j])]
        need(len(raw)==len(expect)*REPLY.size and digest(raw)==ans["result"],"length")
        for seq,(key1,seq1,j1,k,score) in zip(expect,REPLY.iter_unpack(raw),strict=True):
            t,i = divmod(seq,K)
            need((key1,seq1,j1)==(key,seq,j),"envelope")
            first = j*15
            winner = first+int(ref[i,first:first+15].argmax())
            need(k==winner and int(ref[i,k])==score,"recompute")
            acc[t][i].append((score,-k))
        checks.append(dict(cell=j,queries=len(expect),request_bytes=len(expect)*QUERY.size,
                           installed=MODEL,reply_bytes=len(raw),stdin=len(code(req))+1,
                           stdout=len(code(ans))+1,cpu_ns=ans["cpu_ns"],wall_ns=ans["wall_ns"]))
    results = []
    for t,((f,r),received) in enumerate(zip(output,acc,strict=True)):
        pred = []
        for i,v in enumerate(received):
            need(len(v)==r[i].sum() and (bool(v)==(f[i].sum()>1)),"coverage")
            pred.append(-max(v)[1] if v else int(f[i].argmax()))
        need(np.array_equal(target,pred),"final actions")
        results.append(dict(config=CONFIG[t],items=K,queries=int(r.sum()),winners=digest(bytes(pred))))
    return dict(key=key.hex(),devices=checks,outcomes=results)


def clocks(a):
    def run(k):
        if k==4:
            return (scores(a[2],a[0],a[1]).argmax(1),)
        f,links = choose(a,k)
        return f.argmax(1),links
    pins = [run(k) for k in range(5)]
    out = []
    for i in range(15):
        sample = [0]*5
        for j in range(5):
            k = (j+i)%5
            t = clock()
            values = run(k)
            sample[k] = clock()-t
            need(all(np.array_equal(x,y) for x,y in zip(pins[k],values,strict=True)),"repeat")
        out.append(sample)
    return dict(order=[*CONFIG,"full"],wall_ns=out,median_ns=np.median(out,axis=0).astype(int).tolist())


def write(f,doc):
    with f.open("xb") as dest:
        dest.write((code(doc)+"\n").encode())


if __name__=="__main__":
    mode,root,folder = sys.argv[1:]
    folder = Path(folder)
    a = build(root)
    if mode=="prepare":
        folder.mkdir()
        for j,request in enumerate(layout(a)[2]):
            write(folder/("wire"+str(j)+".json"),request)
    elif mode=="measure":
        print(code(clocks(a)))
    else:
        need(mode=="verify","mode")
        responses = json.loads((folder/"mass_bound_replies.json").read_bytes())
        print(code(assemble(a,layout(a),responses)))
