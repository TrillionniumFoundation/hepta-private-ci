"""Freeze model-only range derivations without reusing any test inputs."""
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

from ...fit import SEEDS,stamp
from ...model import check
from ..fit import extract,original,signatures
from .codecs import bounds


HERE = Path(__file__).parent


def inputs(relay,folder):
    previous = json.loads((HERE.parent/"frozen.json").read_text())
    old,saved = original(relay)
    check(signatures()==previous["program"] and previous["previous"]==old["archive"],"prior")
    with np.load(Path(folder)/"fits.npz",allow_pickle=False) as f:
        archive = {k:f[k] for k in f.files}
    check(stamp(archive)==previous["stamp"],"wrong scales")
    names = ("PLAN.md","codecs.py","lock.py","scoring.py","../results.json")
    files = {name:sha256((HERE/name).read_bytes()).hexdigest() for name in names}
    seeds = {}
    for s in SEEDS:
        p = extract(saved,s,"mlp")
        hi = archive[f"{s}_limits"]
        top,block = bounds(p["w"].astype(float))
        seeds[str(s)] = dict(weights=stamp(p),limit_stamp=stamp(dict(hi=hi,top=top,block=block)))
    return dict(files=files,previous=previous["stamp"],seeds=seeds),saved,archive


if __name__=="__main__":
    print(json.dumps(inputs(*sys.argv[1:])[0],sort_keys=True,indent=1))
