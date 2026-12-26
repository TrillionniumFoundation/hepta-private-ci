"""Original activations, original radius and a matched number of alternative proposals."""
from pathlib import Path
from time import process_time_ns

import numpy as np
from hia_online.rn64.learn.core import frames

from ..coalition.family import HERE as COALITION
from ..dominance.replay import models
from ..reproduce import require,read
from ..shared.fit import direct
from ..shared.train import material,save,parse
from ..writeback.compile import project

HERE = Path(__file__).parent
CONTROL = ("length","shuffle","label")
GROUPS = ("single",*CONTROL)


def construct(a,assets):
    ctx,actor,_,_,_,_,_,impl,_ = assets
    raw = a.checkpoint.read_bytes()
    previous = read(COALITION,"checkpoints.json")["edited"]
    t = process_time_ns()
    rows,radius = frames(a,assets)
    pooled = direct(rows,radius)
    ref = np.linalg.norm(pooled)
    require(ref>0 and len(rows)==8,"frozen proposals")
    rng = np.random.Generator(np.random.PCG64(5120701))
    trials = {k:[] for k in GROUPS}
    for row in rows:
        v = direct([row],radius)
        scale = np.linalg.norm(v)
        require(scale>0,"zero input")
        trials["single"].append(v)
        trials["length"].append(project(pooled*(scale/ref),radius))
        flat = rng.permutation(v.reshape(-1))*rng.choice([-1.,1.],size=v.size)
        trials["shuffle"].append(project(flat.reshape(v.shape),radius))
        trials["label"].append(direct([(row[0],np.roll(row[1],1,axis=1))],radius))
        require(max(abs(np.linalg.norm(group[-1])-scale) for group in trials.values())<1.e-10,"norm matching")
    fit = process_time_ns()-t
    t = process_time_ns()
    combined,key = material(impl,ctx,raw,pooled,radius)
    require(key["archive"]["sha256"]==previous[-1],"reference pooled")
    actors = [actor,combined]
    records = {"pooled":key}
    indexes = {}
    for k,items in trials.items():
        indexes[k] = list(range(len(actors),len(actors)+len(items)))
        records[k] = []
        for j,v in enumerate(items):
            model,info = material(impl,ctx,raw,v,radius)
            if k=="single":
                require(info["archive"]["sha256"]==previous[(1<<j)-1],"single identity")
            records[k].append(info)
            actors.append(model)
    require(len(actors)==34,"actor count")
    return actors,indexes,records,dict(proposals=fit,material=process_time_ns()-t)


if __name__=="__main__":
    a = parse()
    with models(a) as (assets,_):
        _,_,identity,time = construct(a,assets)
        save(a.out,"models.json",identity)
        save(a.out,"fit_time.json",time)
        print({k:len({m["archive"]["sha256"] for m in identity[k]}) for k in GROUPS})
