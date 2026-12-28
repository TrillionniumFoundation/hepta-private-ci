"""Physical Reader and retained HIA transport for the separate 275 transfer study."""
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
import time

from room_data import check,digest,encode
from site_data import HERE,read
from site_native import Native,Q,case,keep

ARMS = ("frozen","hia_local","reverse_mode","box_lsq","two_sided","last_row","shuffled_credit")
SEEDS = tuple(range(20261223101,20261223109))


def pin(x):
    return digest(encode(x))


def load(folder,name):
    path = Path(folder)/(name+".json")
    data = path.read_bytes()
    check(digest(data)==read(HERE/"bikes_views.json")["pins"][path.name],"view "+name)
    return json.loads(data)


def model(arm,seed,tag,theta):
    check(arm in ARMS and seed in SEEDS and len(theta)==25,"head domain")
    return dict(name=f"cell:bike-{ARMS.index(arm)}-{SEEDS.index(seed)}-{tag}",theta=theta)


def frame(r,m,q,k):
    d = case(r,m)
    d.update(query=q,key=k)
    return d


def checked_batch(exe,rows,models,q,k):
    check(all(abs(a)==Q//2 for a in q+k) and len(q)==len(k)==12,"scheduled Q/K")
    order = sorted(range(len(rows)),key=lambda i:rows[i]["row"])
    data = encode(dict(dataset={"Bikes275":[v//(Q//2) for v in q+k]},
                       samples=[rows[i] for i in order],models=models,trials=False,separate=False))
    raw = subprocess.check_output([exe],input=data,timeout=60)
    out = json.loads(raw)
    check(out["request"]==digest(data) and out["authority"]=="DENY_ALL" and
          out["forwards"]==len(rows) and out["macs"]==len(rows)*1152 and
          len(out["heads"])==len(models) and len(out["records"])==len(rows) and
          out["rejections"]==0,"actual Reader")
    result = [None]*len(rows)
    for j,i in enumerate(order):
        obs = out["records"][j]
        check(obs["row"]==rows[i]["row"] and len(obs["scores"])==len(models)
              and len(obs["receipts"])==1 and all(0<=v<=Q for v in obs["scores"]),"row return")
        result[i] = obs
    return data,raw,out,result


class Runner(Native):
    def __init__(self,path,exe,abi,expected,schedule):
        super().__init__(path,Path(exe),Path(abi),expected)
        initial = schedule["initial"]
        self.q,self.k = initial["query_q24"],initial["key_q24"]

    def physical(self,key,rows,models):
        self.check_files()
        folder = self.root/key
        folder.mkdir()
        keep(folder/"begin",encode(dict(inputs=pin(rows),models=pin(models),query=self.q,key=self.k)))
        t = time.monotonic_ns()
        data,raw,out,results = checked_batch(self.exe,rows,models,self.q,self.k)
        self.ns["reader"] += time.monotonic_ns()-t
        keep(folder/"request",data)
        keep(folder/"return",raw)
        for r,obs in zip(rows,results,strict=True):
            for m,v in zip(models,obs["scores"],strict=True):
                ref = self.intref.forward_and_eligibility(frame(r,m,self.q,self.k))
                check(ref["score"]==v,"physical integer reference")
        self.count.update(reader_scores=len(rows)*len(models),forwards=len(rows),
                          macs=len(rows)*1152,attention_pairs=len(rows)*len(models)*136,processes=1)
        self.batches.append(dict(key=key,request=digest(data),result=digest(raw),
                                 models=pin(models),heads=out["heads"],encoder=out["encoder"]))
        return out["heads"],results

    def features(self,rows,current,obs,context):
        w = self.wire
        nums = self.q+self.k+current["theta"]
        head = sha256(w.pack(nums)).digest()
        result = []
        for i,r in enumerate(rows):
            c = frame(r,current,self.q,self.k)
            x = sum(c["x"],[])
            source = sha256(encode([context,r["row"],None if obs is None else obs[i]])).digest()
            body = w.header(w.ELIG_INPUT_MAGIC,1,source,head,sha256(w.pack(x)).digest())
            raw = w.bind_frame(body+nums+x)
            reply = self.call("eligibility",raw)
            val = w.decode_eligibility(raw,reply)
            ref = self.intref.forward_and_eligibility(c)
            check(all(ref[k]==v for k,v in val.items()),"eligibility and weights")
            if obs is not None:
                check(obs[i]["scores"]==[ref["score"]],"score for credit")
            result.append(dict(**val,x=c["x"],source_id=source,eligibility_id=sha256(reply).digest()))
        return result

    def plasticity(self,key,current,parent,records):
        a,b = current["theta"],parent["theta"]
        raw = self.wire.encode_update(key,a,b,records,query=self.q,key=self.k)
        out = self.wire.decode_update(raw,self.call("update",raw))
        ref = self.intref.update(a,b,records)
        check(out==self.rat.update(a,b,records) and all(out[k]==ref[k] for k in out),"native update")
        return out["theta"]
