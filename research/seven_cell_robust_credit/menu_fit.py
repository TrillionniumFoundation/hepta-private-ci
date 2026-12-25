"""Reuse the frozen execution rules with a disjoint catalogue in each worker."""
from concurrent.futures import ProcessPoolExecutor
import json
from pathlib import Path
import sys

from offspring_core import INPUTS,Native,data,ident
from offspring_fit import fit,masks
from replay import HERE,digest,read,same

FRESH=read("menu_inputs.json")
WAVES=("H","I","J")


def register(key):
    if key in read("offspring_inputs.json"):
        raise ValueError("overlap")
    same(INPUTS.setdefault(key,FRESH[key]),FRESH[key],"source registration")


def save(path,item):
    with path.open("x") as f:
        json.dump(item,f,sort_keys=True,separators=(",",":"))
        f.write("\n")
    return digest(path)


def load(folder,name,stage):
    path=folder/(name+"_"+stage+".json")
    same(digest(path),read("menu_prefix.json")[name][stage],"registered prefix")
    return json.loads(path.read_bytes())


def one(args):
    image,extension,root,folder,key=args
    register(key)
    base=fit(Native(image,extension),root,key)
    actions=masks(Native(image,extension),root,key,base)
    tested=actions["candidates"]
    return key,dict(base=save(folder/(key+"_base.json"),base),masks=save(folder/(key+"_masks.json"),actions),
                    kernel=actions["counts"],fit=base["counts"],trajectories=ident([r["states"] for r in tested]))


if __name__=="__main__":
    paths=[Path(p).resolve() for p in sys.argv[1:]]
    paths[-1].mkdir()
    with ProcessPoolExecutor(max_workers=4) as pool:
        reports=dict(pool.map(one,[paths+[key] for key in FRESH]))
    print(json.dumps(reports,sort_keys=True,indent=2))
