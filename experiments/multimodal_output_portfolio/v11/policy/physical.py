"""Measure completed four-format menus, including the controller, before any offline scoring."""
from menu import *
from language import parse,fallback
from deliver import render
import time
from tempfile import TemporaryDirectory

def digest(x):
    return hashlib.sha256(x).hexdigest()

def encode(x):
    return json.dumps(x,sort_keys=True,separators=(",",":"),allow_nan=False).encode("ascii")

def build(folder):
    w=(HERE/"weights.json").read_bytes()
    model=json.loads(w)
    assert digest(WEIGHTS.read_bytes())==model["base"]
    enc=restore(WEIGHTS)[1][1]
    sources=[HERE/"physical.py",HERE/"menu.py",HERE/"observations.py"]
    sources+=[ROOT/(p+".py") for p in ("sensors","acoustic","language","deliver","request")]
    manifest={p.name:digest(p.read_bytes()) for p in sources}
    objective={"eta":3,"extra":.02,"acquire":.03,"criterion":"missed scene in final list"}
    metric={"utility":"1 - miss - .02*(k-1) - .03*acquired","risk":"miss",
            "work":"rendered menus plus optional channel read","clock":"monotonic ns, resident model and packet through encoded file hashes"}
    with np.load(folder/"2.npz") as cache:
        y=cache["y"]
        seeds=cache["seed"]
    data=[]
    # First test packet in each of five visibility settings. No best-case selection.
    for case,(n,mask) in enumerate([(0,15),(1,14),(2,12),(3,1),(4,0)]):
        raw=observation(y[n],int(seeds[n]))
        packet=digest(encode([digest(v.encode() if j==0 else v.tobytes()) for j,v in enumerate(raw)]))
        receipt=[]
        for permit in (False,True):
            with TemporaryDirectory() as tmp:
                t0=time.perf_counter_ns()
                choice,scenes,prob=infer(raw,mask,model,enc,permit)
                outputs=[]
                for j,code in enumerate(scenes):
                    phrase=fallback(code)
                    assert parse(phrase)==code
                    outputs.append(render((j,tuple(code),phrase),Path(tmp),320,8))
                elapsed=time.perf_counter_ns()-t0
                assert all(sorted(row[-1])==["motion.mp4","speech.wav","still.png","text.txt"] for row in outputs)
            receipt.append(dict(permit=permit,buy=choice,scenes=scenes,elapsed=elapsed,outputs=outputs))
        data.append(dict(case=case,mask=mask,seed=int(seeds[n]),target=y[n].tolist(),packet=packet,policies=receipt))
    return dict(objective=objective,metric=metric,sources=manifest,weights=digest(w),data=data)

if __name__=="__main__":
    print(json.dumps(build(Path(sys.argv[1])),separators=(",",":")))
