"""Freeze eight complete checkpoint identities before a new draw."""
import argparse
from collections import Counter
from fractions import Fraction as F
from hashlib import sha256
import gzip
import json
from pathlib import Path
import tempfile
import numpy as np
from ..replay_v3 import REV,verify
from ..reproduce import read,require
from ..writeback.study import timed
from .fit import fit

HERE = Path(__file__).parent


def parse():
    parser = argparse.ArgumentParser()
    for k in ("v3","ls","v2","latest","checkpoint","out"):
        parser.add_argument(k,type=Path)
    args = parser.parse_args()
    args.out.mkdir(exist_ok=False)
    return args


def save(root,name,body):
    with (root/name).open("x") as stream:
        print(json.dumps(body,indent=2,sort_keys=True,allow_nan=False),file=stream)


def material(impl,ctx,raw,delta,radius):
    candidate,item = impl.edit.apply(raw,delta,radius)
    actor = impl.real_actor.make_actor(ctx,raw,candidate)
    require(impl.edit.restore(candidate,raw,item)==raw,"restore")
    return actor,dict(archive=item["edited"],changed=item["changed_saved_coordinates"],
                      squared=item["actual_norm_squared"],recipe=impl.pin(delta.astype("<f8").tobytes()))


def train(args,work):
    p,impl = verify(args.v3.resolve(),work/"source")
    raw = args.checkpoint.read_bytes()
    require(impl.pin(raw)==p["checkpoint"],"base")
    model = json.loads(gzip.decompress(raw))
    extra = model.pop("nominal_raw")
    learner = gzip.compress(impl.edit.canonical(model),mtime=0)
    require(impl.pin(learner)==p["model"],"learning identity")
    ctx,actor,own,enum = impl.context.load_model_context(model)
    train_set = []
    for sub in ("writeback","order"):
        seed = int((HERE.parent/sub/"seed.txt").read_text(),16)
        train_set.extend(impl.w.sample(seed,128,"writing"))
    clock = Counter()
    radius = F(p["radius"])
    models,meta = timed(clock,"construct_all",fit,ctx,actor,train_set,radius,clock)
    actors,identities = {},{}
    for k,v in models.items():
        _,small = timed(clock,"learner",material,impl,ctx,learner,v,radius)
        actor_k,entry = timed(clock,"archive",material,impl,ctx,raw,v,radius)
        require(small["squared"]==entry["squared"],"edit agreement")
        actors[k],identities[k] = actor_k,entry
    files = ("PLAN.md","train.py","fit.py","evaluate.py","../order/solve.py","../writeback/compile.py",
             "../active/minimum.py","../replay_v3.py","../causal/tree.py","../causal/study.py",
             "../writeback/study.py","../measure.py","../bias_overlap.py","../writeback/seed.txt","../order/seed.txt")
    deps = {k:sha256((HERE/k).read_bytes()).hexdigest() for k in files}
    lock = dict(models=identities,source=deps,statistics=meta,revision=REV,configs=len(train_set),new_draws=0)
    return lock,clock,(ctx,actor,own,enum,model,extra,actors,impl,train_set)


if __name__=="__main__":
    args = parse()
    with tempfile.TemporaryDirectory(dir=args.out) as tmp:
        lock,clock,_ = train(args,Path(tmp))
    save(args.out,"lock.json",lock)
    save(args.out,"fit_time.json",dict(cpu_ns=clock))
