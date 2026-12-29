"""Both machine images, scalar replay and independent differentiation."""
from hashlib import sha256
from pathlib import Path
import json
import math
import random
import sys
from time import perf_counter_ns as clock

from sequence_cell import (BOS,MODEL,EVENT,FRAME,ROW,EMBED,SCORE,JOINT,HEAD,GENERATE,
                           SOFT,SOURCE,PLAN,Cell,capacity,packet,initial,encode,need)
from sequence_reference import scalar,autograd,compare


def digest(raw):
    return sha256(raw).hexdigest()


def reject_cases(cell):
    x = initial(2801)
    items = list(encode([6,3],1))
    f = packet(x,JOINT,items,.01)
    out,tmp = capacity(len(items))
    n = 0
    def reject(frame,err=2,o=out,t=tmp):
        nonlocal n
        code,published = cell.invoke(frame,o,t)
        need(code==err and published is None,"invalid frame "+str(n))
        n += 1
    reject(f[:-1],1)
    reject(f+b"x",1)
    reject(f[:47],1)
    reject(f,1,out-1,tmp)
    reject(f,1,out,tmp-1)
    reject(packet(x,9,items))
    for lr in [0.,-.01,.251,1e-9,math.inf,math.nan]:
        reject(packet(x,JOINT,items,lr))
    for a in [65.,-65.,math.nan,math.inf]:
        reject(packet(MODEL.pack(*([a]+list(MODEL.unpack(x))[1:])),JOINT,items,.01))
    for i,limit in enumerate([4,30,30,30]):
        changed = list(items[-1])
        changed[i] = limit
        reject(packet(x,JOINT,items[:-1]+[changed],.01))
    for v in [1.,-1.,math.inf,math.nan]:
        reject(packet(x,GENERATE,[.5,.5,v]))
    g = packet(x,GENERATE,[.5,.5,.5])
    reject(g[:-8]+bytes([1])+bytes(7))
    reject(packet(x,GENERATE,[.1,.2,.3],context=(4,29,29)))
    reject(packet(x,SCORE,items,.01))
    # An update on the last token would move the target bias above 64.
    bad = [0.]*542
    bad[EMBED+8],bad[EMBED+17] = 64.,64.
    reject(packet(MODEL.pack(*bad),JOINT,[(0,0,0,0)],.25),3,*capacity(1))
    return n


def smoke(cell):
    rows = [(i%4,(i*i)%30,(i*i)%30,(i*7)%30) for i in range(17)]
    rows.extend(encode([2,3,4,5,5,6,7,3,1,28,25,0,26,27],3))
    rng = random.Random(991)
    tape = [0.,math.nextafter(1.,0.)]+[rng.random() for _ in range(30)]
    result = []
    for mode in [SCORE,JOINT,HEAD,GENERATE]:
        x = initial(2802)
        lr = .01 if mode in (JOINT,HEAD) else 0.
        use = rows if mode!=GENERATE else tape
        start = clock()
        observed = cell.process(x,mode,use,lr)
        elapsed = clock()-start
        new,events = observed
        tokenwise = cell.process(x,mode,use,lr,limit=1)
        need(tokenwise==observed and observed==cell.process(x,mode,use,lr,limit=7),"replay")
        need((new==x)==(not lr),"state")
        need((new[:8*EMBED]!=x[:8*EMBED])==(mode==JOINT),"embedding")
        if mode==GENERATE:
            need([e[0] for e in events[:2]]==[0,BOS],"endpoints")
            back = cell.batch(x,mode,tape[2:])
            need(back[1]==events[2:],"reset")
        expected = scalar(x,mode,use,lr)
        errors = dict(scalar=compare(observed,expected))
        if lr:
            errors["autograd"] = compare(observed,autograd(x,mode,rows,lr))
        need(all(max(item.values())<=1e-10 for item in errors.values()),"agreement")
        result.append(dict(mode=mode,state=digest(new),events=digest(b"".join(
            EVENT.pack(*v) for v in events)),length=len(events),
            exact_scalar_state=new==expected[0],errors=errors,execution_ns=elapsed))
    return dict(modes=result,rejected=reject_cases(cell))


def qualify(path,dest):
    import torch
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    torch.use_deterministic_algorithms(True)
    a = json.loads((path/"hw/build.json").read_bytes())
    b = json.loads((path/"output/build.json").read_bytes())
    need(a["objects"]["first"]==a["objects"]["second"] and a["source"]==SOURCE,"image")
    need(b["native"]["artifact_sha256"]==SOFT and not b["native"]["fallback_used"]
         and not b["native"]["python_emitter_used"],"self hosted")
    need(digest((path/"sequence.hepta").read_bytes())==SOURCE,"entry")
    need((path/"output/program.hepta").read_bytes().startswith((path/"sequence.hepta").read_bytes()),
         "linked")
    report = dict(plan=PLAN,source=digest(Path(__file__).read_bytes()),
                  torch=torch.__version__,hardware=a,native=b)
    for tag,pin,f in [("strict",a["objects"]["first"],"hw/a.so"),("self",SOFT,"output/kernel.so")]:
        print(tag,flush=True)
        r = smoke(Cell(path/f,pin))
        report[tag] = r
        print("passed",tag,r["rejected"],[v["execution_ns"] for v in r["modes"]],flush=True)
    report["cross_exact"] = [a["state"]==b["state"] and a["events"]==b["events"]
                             for a,b in zip(report["strict"]["modes"],report["self"]["modes"],strict=True)]
    print(report["cross_exact"],flush=True)
    with dest.open("x") as out:
        print(json.dumps(report,sort_keys=True,separators=(",",":"),allow_nan=False),file=out)


if __name__=="__main__":
    qualify(*(Path(p).resolve() for p in sys.argv[1:]))
