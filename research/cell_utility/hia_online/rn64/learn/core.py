"""Rebuild eight exact training summaries. Never write input packets or candidate weights."""
from collections import Counter
from fractions import Fraction as F
from hashlib import sha256
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import numpy as np
from budget159.dominance.replay import models
from budget159.reproduce import require,read
from budget159.shared.fit import source,pack,unpack,direct
from budget159.shared.train import parse,save,HERE as SHARED
from budget159.writeback.compile import project
from ..ldl.check import pins,build,reference
from .solve import solve,system,certify,packet,fixture

HERE = Path(__file__).parent
SIZES = (1,2,4,8)


def frames(a,assets):
    ctx,actor,_,_,_,_,_,impl,public = assets
    bound = F(read(a.v3,"PROTOCOL.json")["radius"])
    lock = read(SHARED,"lock.json")
    rows = []
    for i,h in enumerate(lock["statistics"]["frames"]):
        group,_ = source(ctx,actor,public[i*32:i*32+32],bound,Counter())
        raw = pack(*(np.mean(s,axis=0) for s in zip(*group)))
        require(sha256(raw).hexdigest()==h,"frame")
        rows.append(unpack(raw))
    require(len(rows)==8,"all frames")
    for n in SIZES:
        ref = direct(rows[:n],bound)
        require(impl.pin(ref.astype("<f8").tobytes())==
                lock["models"]["cells"+str(n)]["recipe"],"previous solve")
    return rows,bound


def compute(kernel,rows,radius):
    g,h = system(rows)
    raw = packet(g,h)
    case,end = fixture(raw)
    x,ts = solve(kernel,case,end)
    cert = certify(g,h,x)
    result = project(x,radius)
    v = direct(rows,radius)
    delta = float(abs(v-result).max())
    report = dict(certificate=cert,output_sha256=sha256(end[2]).hexdigest(),
                  scratch_sha256=sha256(end[1]).hexdigest(),input_sha256=sha256(raw).hexdigest(),
                  projected=bool(np.any(result!=x)),max_abs_projected_difference=delta,
                  compared_words=x.size,different_words=int((v.view("u8")!=result.view("u8")).sum()))
    return case,report,result,ts


def run(a,root):
    pins(root)
    with models(a) as (assets,_), TemporaryDirectory(dir=a.out) as tmp:
        kernel = build(root,Path(tmp))
        rows,radius = frames(a,assets)
        records,timing = {},{}
        for n in SIZES:
            case,record,_,ts = compute(kernel,rows[:n],radius)
            records[str(n)] = record
            timing[str(n)] = ts
            print(n,record["max_abs_projected_difference"],flush=True)
        save(a.out,"native.json",records)
        steps,elapsed = reference(kernel[0],case)
        pins(root)
        print("steps",steps,flush=True)
        save(a.out,"verified.json",dict(cells=8,expected=case["expected"],steps=steps,
                                         matches=True,max_steps=100000000))
        save(a.out,"initial_time.json",dict(native=timing,reference_wall_ns=elapsed))


if __name__=="__main__":
    run(parse(),Path(os.environ["HN"]))
