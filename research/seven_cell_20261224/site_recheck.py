"""Offline independent readback of Reader, f0, update and validation records."""
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

from room_data import check,digest,encode
from site_data import HERE,read
from site_compact import Fold
from site_native import BASE,KEY,QUERY,PINS,Q,SIZES,bound,case


def inventory(root):
    rows = {p.relative_to(root).as_posix():digest(p.read_bytes())
            for p in sorted(root.rglob("*")) if p.is_file()}
    return dict(files=len(rows),digest=digest(encode(rows)))


def replay(root,report,fold):
    batches = {}
    scores = []
    for record in report["native"]["readers"]:
        k = record["key"]
        d = root/k
        for f in ("request","result"):
            check(digest((d/(f+".json")).read_bytes())==record[f],"batch "+f)
        req,out = (read(d/(f+".json")) for f in ("request","result"))
        check(out["request"]==record["request"] and out["authority"]=="DENY_ALL" and
              record["heads"]==out["heads"] and record["encoder"]==out["encoder"],"receipt")
        check(k not in batches,"key")
        batches[k] = req,out
        coeff = [fold.pack(m) for m in req["models"]]
        for src,row in zip(req["samples"],out["records"],strict=True):
            got = [fold.score(src["values"],v) for v in coeff]
            check(got==row["scores"] and src["row"]==row["row"],"compressed read")
            scores.extend(got)
    check(len(scores)==report["native"]["counts"]["reader_scores"],"count")
    return batches,scores


class Retained:
    def __init__(self,root,abi,report):
        for k,h in PINS.items():
            check(digest((abi/k).read_bytes())==h,"reference files")
        sys.path.insert(0,str(abi.resolve()))
        import wire
        import fraction_oracle
        self.w,self.r = wire,fraction_oracle
        self.root = root
        self.idx = 0
        self.calls = read(root/"calls.json")
        check(digest(encode(self.calls))==report["native"]["calls"],"calls")
        self.exceptions = 0

    def output(self,name,raw):
        folder = self.root/f"native-{self.idx:04d}-{name}"
        n,m = SIZES[name]
        check(len(raw)==n and raw==(folder/"begin").read_bytes(),"begin")
        returned = (folder/"result").read_bytes()
        def guard(data):
            return b"\xd3"*32+data+b"\x6b"*32
        out = returned[4+n+96:4+n+96+m]
        check(returned==m.to_bytes(4,"little")+guard(raw)+guard(out)+guard(b""),"guarded result")
        check(self.calls[self.idx]==[name,digest(raw),digest(out),m],"call binding")
        self.idx += 1
        return out

    def feature(self,req,out,j,h,y):
        w = self.w
        sample = req["samples"][j]
        obs = out["records"][j]
        c = case(sample,req["models"][h])
        exact = self.r.analyze(c)
        context = sha256(encode([out["request"],out["heads"][h],obs])).digest()
        parameters = c["query"]+c["key"]+c["theta"]
        input_data = sum(c["x"],[])
        raw = w.bind_frame(w.header(w.ELIG_INPUT_MAGIC,1,context,
            sha256(w.pack(parameters)).digest(),sha256(w.pack(input_data)).digest())+parameters+input_data)
        result = self.output("eligibility",raw)
        trace = w.decode_eligibility(raw,result)
        check(exact["score"]==obs["scores"][h] and all(trace[k]==exact[k] for k in trace),"joint score")
        phi = exact["exact_phi"]
        check(all(2*phi[k+i+6]==phi[k+i]-phi[k+(i+1)%6] for k in (0,12) for i in range(6)),
              "algebraic dependency")
        q = trace["phi"]
        self.exceptions += any(2*q[k+i+6]!=q[k+i]-q[k+(i+1)%6] for k in (0,12) for i in range(6))
        return dict(phi=q,score=obs["scores"][h],label=Q*y,
                    source_id=context,eligibility_id=sha256(result).digest())

    def update(self,name,theta,parent,rows):
        raw = self.w.encode_update(name,theta,parent,rows,query=QUERY,key=KEY)
        out = self.w.decode_update(raw,self.output("update",raw))
        check(out==self.r.update(theta,parent,rows),"candidate trajectory")
        return out["theta"]


def bound_loss(rows,theta):
    # Convex lower tangent over the box. Use only Python integers throughout.
    err = [sum(a*b for a,b in zip(r["phi"],theta,strict=True))-r["label"]*Q for r in rows]
    gradient = [2*sum(e*r["phi"][j] for e,r in zip(err,rows,strict=True)) for j in range(25)]
    endpoints = [(-Q,Q)]*24+[(Q//4,3*Q//4)]
    check(all(a<=u<=b for u,(a,b) in zip(theta,endpoints,strict=True)),"box")
    gap = sum(g*(u-(lo if g>=0 else hi)) for g,u,(lo,hi) in zip(gradient,theta,endpoints,strict=True))
    denominator = len(err)*Q**4
    eps = Fraction(67,4*Q)
    check(gap>=0,"linear gap")
    phi = np.array([r["phi"] for r in rows],dtype=np.float64)/Q
    sig = np.linalg.svd(phi,compute_uv=False)
    return dict(gap_numerator=gap,denominator=denominator,box_gap=gap/denominator,
                reader_gap=float(Fraction(gap,denominator)+4*eps),
                training_surrogate=sum(e*e for e in err)/denominator,
                rank=int(np.linalg.matrix_rank(phi)),singular_13=float(sig[12]),
                singular_14=float(sig[13]),singular_last=float(sig[-1]))


def audit(held,source,abi,libs):
    folders = [held/k for k in ("training","cold0","cold1")]
    baseline = list(map(inventory,folders))
    train = read(HERE/"site_training.json")
    check(train==read(folders[0]/"training.json"),"run identity")
    check(train["selection"]==digest((folders[0]/"selected.json").read_bytes()),"selection")
    fold = Fold(libs)
    batches,all_scores = replay(folders[0],train,fold)
    r = Retained(folders[0],abi,train)
    active = {"gradient":dict(name="cell:gradient-0",theta=BASE),"box":dict(name="cell:box-0",theta=BASE)}
    bounds = []
    for gen,event in enumerate(train["stages"],1):
        check(read(folders[0]/f"event-{gen}.json")==event,"event")
        features = bound(source/"prefix",f"a{gen}.json")
        labels = bound(source/"prefix",f"a{gen}_outcomes.json")
        validation = bound(source/"prefix",f"b{gen}.json")
        targets = bound(source/"prefix",f"b{gen}_outcomes.json")
        parent = active["gradient"]["theta"]
        current = parent
        box = []
        for step in range(8):
            k = f"a{gen}-{step}"
            req,out = batches[k]
            j = 16*step
            check(req["samples"]==features[j:j+16] and req["models"][0]["theta"]==current
                  and req["models"][1]==active["box"],"trajectory")
            grad = []
            for i in range(16):
                grad.append(r.feature(req,out,i,0,labels[j+i]))
                box.append(r.feature(req,out,i,1,labels[j+i]))
            current = r.update(k,current,parent,grad)
            n = f"cell:gradient-{gen}"+(f"-step{step+1}" if step<7 else "")
            check(event["steps"][step]==digest(encode(dict(name=n,theta=current))),"updated head")
        check(event["stages"]["gradient"]["candidate"]["theta"]==current,"gradient candidate")
        bounds.append(bound_loss(box,event["stages"]["box"]["candidate"]["theta"]))
        req,obs = batches[f"b{gen}-shared"]
        other,alt = batches[f"b{gen}-isolated"]
        check(req["samples"]==validation==other["samples"] and req["models"]==other["models"]
              and not req["separate"] and other["separate"],"counterfactual inputs")
        for actual,isolated in zip(obs["records"],alt["records"],strict=True):
            check(all(actual[k]==isolated[k] for k in ("row","scores","feature","source")),"sharing")
        errors = [sum((record["scores"][j]-Q*y)**2 for record,y in zip(obs["records"],targets,strict=True))
                  for j in range(4)]
        for i,k in enumerate(("gradient","box")):
            stage = event["stages"][k]
            pick = 2*i+int(errors[2*i+1]<errors[2*i])
            check([stage["parent_q48"],stage["candidate_q48"]]==errors[2*i:2*i+2] and
                  active[k]==stage["parent"]==req["models"][2*i] and
                  stage["candidate"]==req["models"][2*i+1] and
                  stage["selected"]==req["models"][pick] and
                  stage["selected_head"]==obs["heads"][pick],"selector")
            active[k] = stage["selected"]
    check(r.idx==len(r.calls)==528,"all f0 calls")
    cold = read(HERE/"site_cold.json")
    for folder,event in zip(folders[1:],cold,strict=True):
        result,scores = replay(folder,event,fold)
        req,obs = result["c"]
        check(req["samples"]==bound(source/"test_features","c.json") and
              req["models"]==train["selected"]["models"] and
              req["models"][:2]==list(active.values()),"actual use")
        p = [[u["row"],*u["scores"],train["selected"]["frequency_q24"]] for u in obs["records"]]
        check(digest(encode(p))==event["forecasts"] and p==read(folder/"predictions.json"),"C")
        all_scores += scores
    check(baseline==list(map(inventory,folders)),"changed history")
    return dict(history=baseline,confirmed=r.idx,rounded_rows_off_exact_subspace=r.exceptions,
                bounds=bounds,matched=len(all_scores),scores=digest(encode(all_scores)),
                compact_coefficients=fold.calls,compact_macs=fold.macs)


if __name__=="__main__":
    print(json.dumps(audit(*(Path(k) for k in sys.argv[1:])),sort_keys=True,indent=2))
