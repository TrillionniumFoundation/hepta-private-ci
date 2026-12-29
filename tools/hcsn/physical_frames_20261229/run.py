"""Generate a real 2+2 step cross-generation replay from each physical HCSN."""
from hashlib import sha256
from pathlib import Path
import json
import sys
import time
import numpy as np
from ..forward_panel_20261229.commit import encode, quant, Q, project, require
from ..forward_panel_20261229.judge import read, BOUND
from ..stem_host_20261228.model import Stem
from ..standalone_20261228.hcsn import HEADS

ROOT = Path(__file__).resolve().parents[3]
BRIDGE = ROOT/"research/hcsn_int01_20261229/BRIDGE.json"
PIN = "0f125857a6a59050609fd560470d750df3fa08eaa2ca2081f0f6daa26fd3bdcf"


def sha(b):
    return sha256(b).hexdigest()


def canonical(a):
    return json.dumps(a,sort_keys=True,separators=(",",":"),allow_nan=False).encode()


def runtime():
    files=["physical_frames_20261229/run.py","stem_host_20261228/model.py","standalone_20261228/hcsn.py",
           "forward_panel_20261229/commit.py","forward_panel_20261229/judge.py"]
    return {f:sha((ROOT/"tools/hcsn"/f).read_bytes()) for f in files}


def rss(k):
    return next(int(row.split()[1])*1024 for row in Path("/proc/self/status").read_text().splitlines()
                if row.startswith(k+":"))


class Track(Stem):
    def tensor(self,key):
        x=super().tensor(key)
        if key.startswith("heads."):
            self.physical[key]=x
        return x


def readouts(model,v):
    heads=bytearray()
    scores=[]
    for name in HEADS:
        w,b=[model.physical["heads."+name+"."+k] for k in ("weight","bias")]
        heads.extend(w.tobytes())
        heads.extend(b.tobytes())
        scores.extend(project(np.r_[u,s],v) for u,s in zip(w,b))
    return scores,sha(heads)


def raw_history():
    panel=read()["panel"]
    a=next(x for x in panel if "history" in x and sum(t[-1] for t in x["history"][:4])==3)
    require(a["repo"]=="vuejs/core" and a["workflow"]==8857134,"fixed workflow")
    return a["history"][:6]


def state_id(state,forecast):
    h=sha256(b"hcsn.frame.f32.q24.v1")
    if state is not None:
        h.update(np.ascontiguousarray(state,dtype="<f4").data)
    h.update(np.asarray(forecast,dtype="<i8").data)
    return h.hexdigest()


def make(root,size):
    require(sha(BRIDGE.read_bytes())==PIN,"bridge pin")
    bridge=json.loads(BRIDGE.read_bytes())
    require(list(HEADS)==bridge["physical"],"role order")
    pins=next(x for x in bridge["results"] if x["size"]==size)
    history=raw_history()
    y=tuple(x[-1] for x in history)
    # The first six rows of this encoder depend only on their own observation and row.
    x=encode(y+(0,)*10)
    require(np.array_equal(x[:6],encode(y+(1,)*10)[:6]),"future padding")
    code=runtime()
    common=sha(canonical(code))
    result=dict(size=size,model_id="hcsn-renewal-"+size,runtime_sha256=common,
                encoder_sha256=code["forward_panel_20261229/commit.py"],source=code,
                panel=BOUND,workflow=8857134,prefix=history,physical=list(HEADS),generations=[])
    state=None
    last=[0]*8
    for gen in (1,2):
        count=None if gen==1 else sum(y[:4])
        m=Track(root,size,successes=count)
        child=pins["candidates"][count] if gen==2 else None
        weights=child["weights_sha256"] if child else pins["base_sha256"]
        heads=(child or pins)["seven_heads_sha256"]
        manifest=dict(generation=gen,successes=count,weights_sha256=weights,seven_heads_sha256=heads,
                patch_sha256=child["patch_sha256"] if child else None,state_policy="carry" if child else "reset",
                model_id=result["model_id"],runtime_sha256=common,base=m.identity,
                start_state=state_id(state,last))
        rec=dict(**manifest,manifest_sha256=sha(canonical(manifest)),steps=[])
        for i in (1,2):
            k=2*gen+i-1
            vector=quant(x[k])
            before=state_id(state,last)
            m.physical={}
            start=time.perf_counter_ns()
            hidden,heads_f32,new=m.forward((vector.astype("<f4")/np.float32(Q)).reshape(1,1,32),state)
            scores,actual_heads=readouts(m,quant(hidden[0,0]))
            us=(time.perf_counter_ns()-start+999)//1000
            require(actual_heads==heads and m.last_digest==weights,"actual weights")
            require(max(map(abs,scores+last))<=8*Q and len(scores)==28,"runtime domain")
            forecast=[2*j-Q for j in scores[8:12]]+scores[4:8]
            require(max(map(abs,forecast))<=8*Q,"forecast range")
            peak=rss("VmHWM")
            observed=rss("VmRSS")
            rec["steps"].append(dict(index=i,input_q24=vector.tolist(),scores_q24=scores,
                prediction_q24=last,drive_q24=scores[:8],forecast_q24=forecast,latency_micros=us,
                observed_memory_bytes=observed,process_peak_bytes=peak,source_index=k,
                before=before,after=state_id(new,forecast),hidden_sha256=sha(hidden.tobytes()),
                state_sha256=sha(new.tobytes())))
            last,state=forecast,new
            print(size,gen,i,us,weights[:10],flush=True)
        result["generations"].append(rec)
    return result


if __name__=="__main__":
    d=Path(sys.argv[2])
    d.mkdir(exist_ok=True,parents=True)
    size=sys.argv[3]
    (d/(size+".json")).write_bytes(canonical(make(Path(sys.argv[1]),size))+b"\n")
