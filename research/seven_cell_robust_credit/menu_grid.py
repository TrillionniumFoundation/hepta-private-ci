"""Three-wave arithmetic replication, independent of the analytical ordering."""
import json
from pathlib import Path
import sys

from menu_fit import FRESH,load,register,data,ident
from menu_tensor import batch
from replay import HERE,digest,read,same


def prepare(root,cache,file):
    rows=[]
    expected=[]
    for k,spec in FRESH.items():
        register(k)
        x,y,info=data(root,k,"test")
        first=load(cache,k,"masks")["candidates"]
        path=cache/(k+"_all.json")
        same(digest(path),read("menu_"+spec["batch"]+"_score.json")["sources"][k]["ceiling"],"completed source")
        last=json.loads(path.read_bytes())["candidates"]
        p=load(cache,k,"base")["baseline"]["event"]
        _,r,t=p["option"]
        rows.append([x,r,t,p["weights"],info["b"]])
        expected.append(ident([[a["states"],v["actions"],v["prediction"]] for a,v in zip(first,last,strict=True)]))
    file.write_text("INPUTS="+json.dumps(rows,separators=(",",":"))+"\n"+(HERE/"menu_tensor.py").read_text())
    result=batch(rows,False)
    same(result["keys"],expected,"all HIA checks")
    print(json.dumps(dict(source=digest(file),result=result),sort_keys=True,indent=2))


if __name__=="__main__":
    prepare(*(Path(p).resolve() for p in sys.argv[1:]))
