"""Feature logs saved separately from the private numerical arrays."""
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

from lexical_fit import clock
from method_data import Batch,build,directory
from prefix import HERE,require

CODE = ("method_stage.py","method_data.py","dialogue_data.py","METHOD_PLAN.md","dialogue_sources.json")


def sources(paths):
    return {k:sha256((HERE/k).read_bytes()).hexdigest() for k in paths}


def stage(root,folder,reverse):
    folder.mkdir(exist_ok=False)
    names = ("train","dev")
    report = dict(code=sources(CODE),ns={})
    for split in names[::-1] if reverse else names:
        t = clock()
        b = build(root,split,True)
        now = clock()
        report[split] = b.identity()
        require((b.label>=0).all(),"missing training or dev target")
        for key in report[split]["digests"]:
            np.save(folder/(split+"_"+key),getattr(b,key),allow_pickle=False)
        del b
        report["ns"][split] = dict(features=(now-t).tolist(),store=(clock()-now).tolist())
    (folder/"features.json").write_text(json.dumps(report,sort_keys=True,indent=2)+"\n")


def load(root,folder,split):
    info = json.loads((folder/"features.json").read_text())
    require(info["code"]==sources(CODE) and split in ("train","dev"),"fitting domain")
    arrays = {key:np.load(folder/(split+"_"+key+".npy"),mmap_mode="r",allow_pickle=False)
              for key in ("label","prev","base","group","depth")}
    b = Batch(directory(root,split),**arrays)
    require(b.identity()==info[split],"feature log")
    return b


if __name__=="__main__":
    stage(Path(sys.argv[1]),Path(sys.argv[2]),bool(int(sys.argv[3])))
