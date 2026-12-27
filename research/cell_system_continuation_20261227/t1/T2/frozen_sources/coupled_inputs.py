"""Make one GPU script containing only re-scaled A and 83 frozen matrices."""
import json
from pathlib import Path
import sys

from eligibility_sources import read, REV
from replay import digest, HERE, same

NAMES = ("BJsales","JohnsonJohnson","ausbeer","bricksq","euretail",
         "hsales2","ibmclose","milk","usmelec","wineind")
BASE = ((384,128,96,736),(704,128,128,384))
MATRICES = BASE+tuple((a,b,c,d) for a in (96,384,672) for b in (32,112,208)
                      for c in (32,112,208) for d in (96,384,672))


def source(root,name):
    seq,meta = read(root,name+"_ts")
    if (HERE/"coupled_inputs.json").is_file():
        rec=json.loads((HERE/"coupled_inputs.json").read_bytes())
        same(meta["sha256"], rec["sources"][name]["sha256"],"input")
    return seq,meta


def generate(root,dest):
    data = [source(root,name) for name in NAMES]
    rows = [x[:m["a"]] for x,m in data]
    body = (HERE/"coupled_cuda.py").read_text()
    text = "TRAIN="+json.dumps(rows)+"\nMATRICES="+json.dumps(MATRICES)+"\n"+body
    with dest.open("xb") as out:
        out.write(text.encode())
    info = {name:dict(sha256=m["sha256"],a=m["a"],b=m["b"],n=m["n"])
            for name,(_,m) in zip(NAMES,data,strict=True)}
    print(json.dumps(dict(sources=info,order=NAMES,revision=REV,code=digest(dest),
              plan=digest(HERE/"COUPLED_PLAN.md"),rows=list(map(len,rows)),
              matrices=len(MATRICES)),indent=2,sort_keys=True))


if __name__=="__main__":
    generate(*map(Path,sys.argv[1:]))
