"""Run the state transition and the sufficient-statistics stage as separate native HIA kernels."""
import ctypes as ct
from dataclasses import replace
import json
from pathlib import Path
import random
import sys
from tempfile import TemporaryDirectory

import numpy as np

from compact import Q, batch, q24, solve
from count_gate import kernel
from evaluate_compact import locked
from native_residual import PINS
from peer_run import count
from prefix import DOMAINS,HERE, load,require
from state_eval import PIN
from time_state import digest, masks, state, UPSTREAM


def oracle(raw):
    # Binary halves are exactly representable for these bounded integers.
    v = [0]*16
    out = bytearray()
    for x in raw:
        v = [round(w/2)+(j==x)*Q for j,w in enumerate(v)]
        order = sorted(range(16),key=v.__getitem__,reverse=True)[:3]
        bits = sum(2**j for j in order if v[j])
        out.extend(bits.to_bytes(2,"little"))
    return bytes(out),np.asarray(v,dtype="<u4").tobytes()


def check_one(fn,raw,capacity=None,space=64,bad=False):
    guard = b"\xa2\x72\xbf\x43\x53\x8c\x22\x51"
    capacity = len(raw)*2 if capacity is None else capacity
    fields = (raw,b"\x07"*capacity,b"\x55"*space)
    buffers = [ct.create_string_buffer(guard+b+guard) for b in fields]
    args = [(ct.addressof(buf)+len(guard),len(r)) for buf,r in zip(buffers,fields,strict=True)]
    result = fn(*(x for pair in args for x in pair))
    require(result==int(bad),"return value")
    expected,last = (b"",b"") if bad else oracle(raw)
    for buf,b,want in zip(buffers,fields,(b"",expected,last),strict=True):
        require(buf.raw==guard+want+b[len(want):]+guard+b"\0","wrong state/output or guard")
    return ct.string_at(args[1][0],len(expected))


def controls(fn):
    seed = random.Random(52628)
    good = [bytes([k])*256 for k in range(17)]
    good.extend([bytes(range(17)),bytes([16,0,1,2,3,1]),bytes([0,1,2,3,16]*51)])
    good.extend(bytes(seed.randrange(17) for _ in range(i)) for i in range(1,257))
    for raw in good:
        check_one(fn,raw,len(raw)*2+7,69)
    bad = [(b"",0,64),(bytes(257),514,64),(bytes([1,17]),4,64),(bytes([255]),2,64),
           (bytes([16,1,2,3]),7,64),(bytes([0]),2,63)]
    for raw,cap,tmp in bad:
        check_one(fn,raw,cap,tmp,True)
    return dict(valid=len(good),invalid=len(bad))


def panel(root,d,meta,temporal,counter):
    p = load(root,d,("train","dev","score"))
    order = np.lexsort((np.arange(len(p.y)),p.trial,p.group,p.source))
    data = batch(p,locked()[d]["columns"])
    keep = (data.teacher<3) & (p.phase[order]=="train") & p.success[order]
    letters = data.x[:,:17].argmax(axis=1).astype(np.uint8)
    blocks = list(data.blocks())
    wire = b"".join(check_one(temporal,letters[sl].tobytes()) for sl in blocks)
    native = np.frombuffer(wire,dtype="<u2")
    require(np.array_equal(native,masks(data)),"mask")
    heads = {}
    for arm in ("memory","both"):
        projected = data if arm=="memory" else state(data,"clock")
        x = projected.x.copy()
        x[:,17:33] = (native[:,None] >> np.arange(16)) & 1
        require(np.array_equal(x,state(data,arm).x),"profile")
        trained = replace(data,x=x).subset(keep)
        coef = solve(count(counter,trained))
        key = f"{arm}_direct_0"
        require(digest(coef.tobytes())==meta[d]["digest"][key],"frozen head")
        heads[key] = {"float":digest(coef.tobytes()),"q24":digest(q24(coef).tobytes()),
                      "coefficients":coef.size}
    return dict(trials=len(blocks),positions=len(data.y),trained=int(keep.sum()),
                state_coordinates=16*len(blocks),complete_masks=digest(wire),heads=heads)


def main(root,chain,upstream,boot,checkout,rust):
    probe = checkout/"hia_residual_probe.py"
    require(digest(probe.read_bytes())==PINS[probe.name] and
            digest(rust.read_bytes())==UPSTREAM,"source identity")
    lock = (HERE/"state_lock.json").read_bytes()
    require(digest(lock)==PIN,"head registry")
    meta = json.loads(lock)
    for name,h in meta["code"].items():
        require(digest((HERE/name).read_bytes())==h,"changed study")
    sys.path.insert(0,str(checkout))
    import hia_residual_probe as loader
    _,exe,_ = loader.pinned_source(chain,upstream,boot/"native-compiler")
    report = {"rust_read_only":UPSTREAM,"pin":PIN,"code":digest((HERE/"temporal_gate.py").read_bytes())}
    with TemporaryDirectory() as one, TemporaryDirectory() as two:
        functions = []
        for f,directory in (("temporal.hepta",one),("sparse_counts.hepta",two)):
            src = (HERE/f).read_bytes()
            path,build = loader.build_kernel(src,exe,Path(directory))
            report[f] = dict(source=digest(src),build=build)
            functions.append(kernel(path,"f0"))
        report["controls"] = controls(functions[0])
        for d in DOMAINS:
            report[d] = panel(root,d,meta,*functions)
    print(json.dumps(report,sort_keys=True,indent=2))


if __name__=="__main__":
    main(*(Path(a).resolve() for a in sys.argv[1:]))
