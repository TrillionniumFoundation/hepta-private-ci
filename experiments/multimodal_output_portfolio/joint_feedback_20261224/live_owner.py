"""Current-state forecasts -> native Bellman and MP1 -> one actual Hepta successor."""
import argparse
from collections import Counter
import io
import json
import os
from pathlib import Path
import select
from statistics import fmean,median
import subprocess
import time
import zipfile

from lazy_check import load_model
from prepare import AFTER,bound,sha,write,dump
from saved import check,charge,position,fraction,PRICE
from analyze import EVAL,TRAIN,COST,SCHEDULES,schedule
from stage_select import layout
from test_owner import check_frames,joint
from worker import SOURCE
import numpy as np
import torch

QUARTERS = (4,0,1,2,8)
MP_ORDER = (4,0,2,1,3)


def ce(x,axis=None):
    return -np.log(np.exp(-np.asarray(x)).mean(axis=axis))


def pairwise(v,mul,depth):
    return np.r_[ce(np.asarray(v[1:]).reshape(4,2),1)-
                 mul*(np.array(PRICE)+8*(depth==0))/256,v[0]-mul/256]


def best(values):
    a = 4
    for m in MP_ORDER[1:]:
        if values[m]>values[a]+1e-12:
            a = m
    return a


def outcomes(g,score):
    ys = np.empty(73)
    check(len(score["leaves"])==73,"terminal scores")
    check(score["generation_sha256"]==sha(dump(g["t"])),"evaluation pairing")
    for leaf,item in zip(g["t"]["leaves"],score["leaves"],strict=True):
        pos = position(leaf["private_path"])
        check(fraction(item["fee"])==charge(pos) and item["all_payloads_valid"]
              and item["text_valid_nonempty"],"fees and flags")
        ys[pos] = float(fraction(item["joint_quality"]))
    return ys


class Forecaster:
    def __init__(self,training,features):
        self.embed = np.stack([features[i].double().numpy() for i in TRAIN])
        self.ys = np.stack([y for g,y in training])
        self.obs = np.empty((8,8,32))
        ids = []
        for j,(g,y) in enumerate(training):
            ids.append(sha(dump(g["t"])))
            for k in range(1,9):
                s = g["t"]["policy_nodes"][k]["state"]
                m = (k-1)//2
                p = g["t"]["payloads"][s["payload_cache"][m]]
                h = np.frombuffer(bytes.fromhex(s["readout_f32_le_hex"]),"<f4")
                fb = np.frombuffer(bytes.fromhex(p["feedback_f64_le_hex"]),"<f8")
                self.obs[j,k-1] = np.r_[h,fb]
        self.contract = sha(dump([AFTER,SOURCE,ids,sha(self.ys.tobytes()),"knn4-conditional-ce-v1"]))

    def root(self,dist,mul):
        y = self.ys[np.argsort(dist,kind="stable")[:4]]
        v = [ce(y[:,0])]
        for m in range(4):
            ix = [1+2*m,2+2*m]
            # One second action shared between signs. Both are priced on training.
            t = [ce(y[:,ix],axis=0)-mul/256]
            for a in range(4):
                inds = [[8*i+1+2*a,8*i+2+2*a] for i in ix]
                t.append(ce(y[:,inds],axis=(0,2))-PRICE[a]*mul/256)
            score = ce(t,axis=1)
            action = best(np.roll(score,-1))
            v.extend(t[(action+1)%5])
        return np.array(v)

    def child(self,dist,mode,observed):
        # Only the actually observed first action, current readout and decoded payload.
        sub = self.obs[:,2*mode:2*mode+2]
        d2 = dist[:,None]+np.square(sub-observed).mean(2)
        sel = np.argsort(d2.ravel(),kind="stable")[:4]
        data = []
        for idx in sel:
            case,sign = divmod(idx,2)
            i = 1+2*mode+sign
            data.append(self.ys[case,[i,*range(8*i+1,8*i+9)]])
        return ce(data,axis=0)


def line(proc,fields):
    proc.stdin.write((" ".join(map(str,fields))+"\n").encode())
    proc.stdin.flush()
    check(select.select([proc.stdout],[],[],10)[0],"owner timeout")
    value = proc.stdout.readline(2049)
    if not value or len(value)>2048 or not value.endswith(b"\n"):
        raise ValueError("owner missing or invalid reply")
    return value.decode().split()


@torch.no_grad()
def serve(binary,session,bundle,x,forecast,tape,q,plan="A"):
    import neural_media_codecs as codec
    check(q in QUARTERS and 0<=tape<4,"profile")
    mul = q/4
    model,body,projection = bundle
    state = model.begin(x,torch.ones(4),body)
    dist = np.square(forecast.embed-x.double().numpy()).sum((1,2))/4
    def emit(m,sign):
        raw = model.head(state,m,sign)
        blob = codec.emit(m,raw.argmax(-1).tolist() if m==0 else raw.tolist())
        decoded = codec.decode(m,blob)
        check(decoded[0] and (m or blob),"output invalid")
        return blob,codec.feedback(m,decoded)
    cache = [emit(m,0)[0] for m in range(4)]
    def hashes():
        return list(map(sha,cache))
    binding = sha(dump([forecast.contract,sha(x.numpy().tobytes()),session,q,plan]))
    path,history = [],[]
    max_error = 0.
    work = 0
    with subprocess.Popen([str(binary)],stdin=subprocess.PIPE,stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE,bufsize=0) as proc:
        try:
            reply = line(proc,["OPEN",session,q,binding,plan,*hashes()])
            for depth in range(3):
                values = None
                if plan=="A" and depth<2:
                    check(reply==["ASK",str(session),str(depth),joint(hashes())],"current state")
                    proposed = forecast.root(dist,mul) if not depth else forecast.child(dist,path[0],observed)
                    values = pairwise(proposed,mul,depth)
                    history.append([joint(hashes()),proposed.tolist()])
                    reply = line(proc,["FORECAST",reply[3],*map(repr,proposed.tolist())])
                    work += 24
                check(len(reply)==7 and reply[:4]==["DO",str(session),str(depth+1),joint(hashes())]
                      and int(reply[6])==work,"pending state and cost")
                action = int(reply[4])
                expected = best(values) if values is not None else (
                    4 if plan in ("A","E") or depth==len(plan) else int(plan[depth]))
                check(action==expected,"scalar decision")
                error = abs(float(reply[5])-(values[action] if values is not None else 0.))
                max_error = max(max_error,float(error))
                check(error<1e-12,"native conditional value")
                if action==4:
                    if depth<2:
                        state = model.stop(state)
                        path.append(4)
                    check(state.done,"terminal state")
                else:
                    sign = 1 if (tape>>depth)&1 else -1
                    cache[action],fb = emit(action,sign)
                    path.extend((action,sign))
                    result = model.observe(state,action,torch.tensor(fb,dtype=torch.float64),
                           body,projection,kind="serialized_feedback",payload=cache[action])
                    state = result.state
                    if depth==0:
                        observed = np.r_[model.readout32(state).numpy(),fb]
                reply = line(proc,["ACK",*reply[1:5],*hashes()])
                if action==4:
                    pos = position(path)
                    check(reply==["DONE",str(session),str(depth+1),str((2-depth)*8704),
                                  str(int(charge(pos)*256)),str(work)],"sealed budgets")
                    check(proc.wait(timeout=10)==0 and not proc.stdout.read(),"final receipt")
                    return dict(path=path,idx=pos,cache=tuple(cache),history=history,work=work,
                                physical=state.physical.numpy().tobytes().hex(),error=max_error)
            raise ValueError("terminal required")
        finally:
            if proc.poll() is None:
                proc.terminate()


def metric(ys,idx,p,mul):
    p = np.asarray(p,dtype=float)
    check(abs(p.sum()-1)<1e-12,"mass")
    r = ys[idx]
    c = np.array(COST)[idx]*mul
    return [-float(np.log(p@np.exp(c-r))),float(p@r),float(p@c)]


def merge(rows):
    a = np.asarray(rows)
    return dict(pooled=float(ce(a[:,0])),conditional=float(a[:,0].mean()),
                gross=float(a[:,1].mean()),fee=float(a[:,2].mean()))


def run(case,offline,binary,out,original=None):
    start = time.monotonic()
    os.umask(0o077)
    out.mkdir(mode=0o700)
    tests = check_frames(binary)
    model,features,guard = load_model(case,out,original)
    idx = json.loads((offline/"index.json").read_bytes())
    full = zipfile.ZipFile(io.BytesIO(bound((offline/"panel.zip").read_bytes(),idx["archive"]["sha256"])))
    check(json.loads(full.read("run.json"))["arms"]["11"]["checkpoint"]==AFTER,"checkpoint")
    def trainrow(i):
        g = layout(full.read(f"11_{i:02d}.zip"))
        return g,outcomes(g,json.loads(full.read(f"11_{i:02d}.json")))
    donors = [trainrow(i) for i in TRAIN]
    forecast = Forecaster(donors,features)
    fixed = {}
    for q in QUARTERS:
        def score(s):
            d = schedule(s)
            return merge([metric(y,list(d),list(d.values()),q/4) for _,y in donors])["pooled"]
        fixed[q] = max(SCHEDULES,key=score)
    write(out/"fit.json",dump(dict(rule=forecast.contract,static=fixed)))
    sid = 0
    histories,generated = {},{}
    measurements = {q:[] for q in QUARTERS}
    for q in QUARTERS:
        for i in EVAL:
            for tape in range(4):
                sid += 1
                tick = time.perf_counter()
                r = serve(binary,sid,model,features[i],forecast,tape,q)
                measurements[q].append((time.perf_counter()-tick)*1000)
                for j,(digest,proposed) in enumerate(r["history"]):
                    key = (q,i,j,None if j==0 else r["path"][0],digest)
                    effect = (proposed,r["path"][2*j])
                    check(histories.setdefault(key,effect)==effect,"public alias")
                generated[q,i,tape] = r
    check(len(generated)==160,"adaptive boundary")
    write(out/"paths.json",dump([[*k,v["path"],v["history"],list(map(sha,v["cache"]))]
                                for k,v in generated.items()]))
    print("adaptive generation complete",flush=True)
    graphs = {i:layout(full.read(f"11_{i:02d}.zip")) for i in range(16)}
    def verify(r,g,pos):
        leaf = g["leaves"][pos]
        check(r["idx"]==pos and r["path"]==leaf["private_path"] and
              r["physical"]==leaf["state"]["physical_f64_le_hex"] and
              r["cache"]==tuple(g["base"][n] for n in leaf["state"]["payload_cache"]),"held replay")
    for (q,i,tape),r in generated.items():
        verify(r,graphs[i],r["idx"])
    paths = Counter()
    for i,g in graphs.items():
        for pos in range(73):
            sid += 1
            route = g["leaves"][pos]["private_path"]
            depth = len(route)//2
            plan = "".join(str(route[2*j]) for j in range(depth)) or "E"
            tape = sum(int(route[2*j+1]>0)<<j for j in range(depth))
            r = serve(binary,sid,model,features[i],forecast,tape,4,plan)
            verify(r,g,pos)
            paths[depth]+=1
    guard()
    # Open evaluation outcomes only after predictions and all executions are complete.
    target = {i:outcomes(graphs[i],json.loads(full.read(f"11_{i:02d}.json"))) for i in EVAL}
    results = {}
    for q in QUARTERS:
        values = {k:[] for k in ("immediate","static","counted","adaptive")}
        depth,mode = Counter(),Counter()
        work = 0
        for i in EVAL:
            actions = [generated[q,i,t] for t in range(4)]
            for r in actions:
                depth[len(r["path"])//2]+=1
                mode[r["path"][0]]+=1
                work+=r["work"]
            d = schedule(fixed[q])
            choices = dict(immediate=([0],[1]),static=(list(d),list(d.values())),
                           counted=(list(range(73)),np.array(graphs[i]["mass"])/1024),
                           adaptive=([a["idx"] for a in actions],[.25]*4))
            for k,(ix,p) in choices.items():
                values[k].append(metric(target[i],ix,p,q/4))
        timing = measurements[q]
        results[q] = dict(multiplier=q/4,paths_by_depth=dict(depth),root_actions=dict(mode),
                          structural_units=work,static=fixed[q],
                          policy={k:merge(v) for k,v in values.items()},
                          process_inclusive_ms=dict(mean=fmean(timing),median=median(timing),
                                                    p95=float(np.quantile(timing,.95))))
    return dict(whole_requests=sid,adaptive=len(generated),committed=dict(paths),
                distinct_forecast_histories=len(histories),native_max_abs_value_error=max(
                    r["error"] for r in generated.values()),errors=0,tests=tests,
                executable=sha(binary.read_bytes()),timing_s=time.monotonic()-start,results=results)


if __name__=="__main__":
    p = argparse.ArgumentParser()
    for k in ("case","offline","binary","out","result"):
        p.add_argument(k,type=Path)
    p.add_argument("--original",type=Path)
    a = p.parse_args()
    result = run(a.case,a.offline,a.binary.resolve(),a.out,a.original)
    with a.result.open("x") as f:
        print(json.dumps(result,indent=2,sort_keys=True,allow_nan=False),file=f)
