"""Independent, post-run replay. This verifier alone can access all the synthetic features."""
from base64 import b64decode
from hashlib import sha256
from pathlib import Path
import sys
from struct import unpack

import numpy as np

from circuit_choice_check import metrics
from circuit_panel import prepare,questions
from four_audit import score,tally
from four_input import mask,public
from four_sum import Four
from mix_check import features,more_metrics
from mix_panel import make,novel
from native_life import packet
from open_admit import decisions,direct
from open_decoder import BASE,body,require
from ridge_gram import VIEWS,digest,send,recover
from ridge_peer import LENGTHS,check,payload,read
from ridge_solve import WINDOWS,bridge,nearest,solve

SECTIONS = {"original":(0,78),"earlier":(78,590),"fresh":(590,2638)}


def audit_cell(p,message,r,cases,mode,u):
    cell = r["groups"][mode]["cells"][u]
    data = payload(p,mode,u,message)
    v = p["view"]
    a = data["alpha"]
    x = data["words"]
    z = []
    for j in range(64):
        total = sum(t for t,w in zip(a,x,strict=True) if j and w>>j&1)
        z.append(nearest(total,1<<22))
    z.append(nearest(sum(a)-(1<<39),1<<22) if v==0 else 0)
    stamp = sha256(packet(data)).hexdigest()
    require(cell["tool"]==u and cell["weights"]==digest(z) and
            cell["logical_bytes"]==len(packet(data))<=4096,"trained artifact")
    info = cell["receipts"]
    used = int(any(z))
    require(len(info)==7 and len(set(m[1] for m in info))==1 and
            all(m[0]==1+used and m[2]==stamp and len(m[1])==len(m[3])==64
                and m[4]==n and m[5]>0 and m[6]==(used if i==0 else 0)
                for i,(m,n) in enumerate(zip(info,(1,*LENGTHS),strict=True))),"versions")
    raw = b64decode(cell["scores"],validate=True)
    scores = list(unpack("<2638i",raw))
    require(scores==[score(z,x) for window in cases for x in window],"all native values")
    return scores,dict(head=info[0][1],receipts=digest(info),applied=used,logical=len(packet(data)),
                       scores=sha256(raw).hexdigest(),l1=sum(map(abs,z)),files=sum(m[5] for m in info))


def endpoints(docs,groups,frames,original,fresh,message,mode):
    ready = []
    checks = []
    wall = []
    for i,(p,r,q,prior,f) in enumerate(zip(docs,groups,frames,original,fresh,strict=True)):
        modes,queries = check(p,message,prior,f)
        require(p["view"]==r["view"]==i and p["words"]==q and r["training"]==digest(p)
                and r["request"]==digest(message) and r["queries"]==digest(queries)
                and set(r["groups"])==set(modes),"binding")
        streams,proof = zip(*(audit_cell(p,message,r,queries,mode,u) for u in VIEWS),strict=True)
        ready.append(list(zip(*streams,strict=True)))
        checks.append(proof)
        wall.append(r["groups"][mode]["ns"])
    return list(zip(*ready,strict=True)),checks,wall


def certify(d,numer,cross,pred,values,width,central):
    n = len(numer)
    require(len(cross)==n and 1<=width<=246,"dimensions")
    e = width*((1<<22)+n)
    count = tied = changes = 0
    exact = 0
    rounded = 0
    worst = 0
    minimum = None
    for u,v in enumerate(values):
        # D/(2d) is the exact real score minus one half.
        D = 2*sum(c*r[u] for c,r in zip(cross,numer,strict=True))-d
        actual = abs((D<<17)-v*d)
        require((actual<<23)<=e*d,"Q40 and Q18 error")
        proved = (abs(D)<<40)>e*d
        count += int(proved)
        exact |= int(D>=0)<<u
        rounded |= int((D<<24)>=-d)<<u
        if proved:
            require((v>0)==(D>=0),"guaranteed sign")
        tied += int(D==0)
        changes += int((v>0)!=(D>=0))
        worst = max(worst,actual)
        minimum = abs(D) if minimum is None else min(minimum,abs(D))
    require(pred==sum(int(v>0)<<j for j,v in enumerate(values)),"HIA")
    return [count,tied,changes,(pred^central).bit_count(),(central^rounded).bit_count(),
            worst/(d<<18),minimum/(d*2),e/2**41],exact


def analyze(engine,docs,mode,kernel,x,z,rows,targets):
    train = docs[0]["train"]
    _,(ids,d,t) = solve(kernel,train,mode)
    codes = [a or b for a,b in train[mode]]
    labels = np.array([[(codes[i]>>u)&1 for u in VIEWS] for i in ids],np.int64).reshape(-1,4)
    train_x = x[ids]
    cross = (z@train_x.T).tolist()
    ncols = z.sum(axis=1).tolist()
    base = [mask(s) for s in decisions(direct(train_x.astype(float),labels.astype(float),z.astype(float)))]
    output = {}
    plans = {}
    old = read(BASE/"mix_score.json")["runs"].get(mode)
    for tag,(lo,hi) in SECTIONS.items():
        g = targets[lo:hi]
        truth = base[lo:hi]
        if old and tag!="original":
            require(digest(truth)==old[tag]["audit"]["predictions"]["ridge"],"previous baseline")
        ours = []
        exact = []
        evidence = []
        for i in range(lo,hi):
            pred,values = engine.score(rows[i],15)
            proof,ref = certify(d,t,cross[i],pred,values,ncols[i],base[i])
            ours.append(pred)
            exact.append(ref)
            evidence.append(proof)
        a = list(zip(*evidence,strict=True))
        counts = tally(g,ours)
        if tag=="earlier":
            m = metrics(g,ours,0)
        elif tag=="fresh":
            m = more_metrics(g,ours)
        else:
            m = dict(good=counts[1],weight=counts[0])
        output[tag] = dict(native=counts,exact=tally(g,exact),central=tally(g,truth),
                           good=m["good"],weight=m["weight"],certified=sum(a[0]),bits=4*len(g),
                           ties=sum(a[1]),exact_flips=sum(a[2]),central_flips=sum(a[3]),
                           float_flips=sum(a[4]),maximum_error=max(a[5]),minimum_margin=min(a[6]),
                           maximum_bound=max(a[7]),prediction=digest(ours),target=digest(g),
                           baseline=digest(truth),clear=ours==truth==exact)
        plans[tag] = ours
    return output,plans


def main(inputs,folder,network,prefix,lib):
    docs = [read(inputs/f"input_{j}.json") for j in VIEWS]
    records = [read(network/f"{prefix}_{j}.json") for j in VIEWS]
    sketch = [read(folder/f"gram_{j}.json") for j in VIEWS]
    items,split = public()
    frames = [split[j] for j in VIEWS]
    train = docs[0]["train"]
    modes = WINDOWS[int("free" in train)]
    require(all(p["train"]==train and send(p)==s for p,s in zip(docs,sketch,strict=True)),"remote grams")
    message,report = bridge(sketch,train,modes)
    proof = read(folder/"solution.json")
    require(read(folder/"return.json")==message and
            all(proof["solve"][k]["ns"]>0 for k in modes),"wire")
    for k in modes:
        report["solve"][k]["ns"] = proof["solve"][k]["ns"]
    require(proof==report,"solver")
    kernel = recover(sketch,train)
    x = features([p[:64] for p in frames])
    require((x@x.T).tolist()==kernel,"global gram")
    original = [prepare(inputs,j) for j in VIEWS]
    fresh = make(inputs)
    z = features([p[64:]+a["queries"]+b["queries"] for p,a,b in zip(frames,original,fresh,strict=True)])
    targets = [mask(g) for k,s,g in items[64:]+questions()+novel()]
    require(len(targets)==len(z)==2638 and len(set(r["executable"] for r in records))==1,"suite")
    engine = Four(lib)
    plans,groups = {},{}
    passed = True
    for mode in modes:
        rows,checks,ns = endpoints(docs,records,frames,original,fresh,message,mode)
        measures,plans[mode] = analyze(engine,docs,mode,kernel,x,z,rows,targets)
        passed = passed and all(v["clear"] for v in measures.values())
        groups[mode] = dict(measures=measures,cells=checks,ns=ns)
    meta = dict(executable=records[0]["executable"],plan=digest(plans),training=report,
                runs=groups,clear=passed,shape=[16,7,2639])
    (folder/"ridge_audit.json").write_bytes(body(meta)+b"\n")
    (folder/"ridge_plans.json").write_bytes(body(plans)+b"\n")
    print(body({k:v["measures"] for k,v in groups.items()}).decode())


if __name__=="__main__":
    main(Path(sys.argv[1]),Path(sys.argv[2]),Path(sys.argv[3]),sys.argv[4],Path(sys.argv[5]))
