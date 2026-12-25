"""Build derived, public suffix-distance input and compare any collected GPU output."""
from hashlib import sha256
import json
from pathlib import Path
import sys
import numpy as np

from seven_roles import names,check,pin,put
from rank_grid import cpu
from stream_votes import HERE,load


def extract(folder):
    files=load(HERE/"seven_live_predictions.json")
    visible,provided=[folder/(k+".json") for k in ("visible","provided")]
    check(pin(visible.read_bytes())==files["visible"] and pin(provided.read_bytes())==files["provided"],"source")
    public,features=load(visible),load(provided)
    rows=[]
    for name in names:
        src=public[name]
        for i in sorted(map(int,features[name])):
            q=src["c"][i]+features[name][str(i)][:-2]
            rows.append([[sum(abs(a-b) for a,b in zip(q,x)),x[-2],x[-1],y] for x,y in src["bank"]])
    return rows


def program(folder,out):
    src="GRID_INPUT="+json.dumps(extract(folder),separators=(",",":"))+"\n"+(HERE/"rank_grid.py").read_text()
    with out.open("x") as f:
        f.write(src)
    print(sha256(src.encode()).hexdigest())


def compare(folder,out,*device):
    rows=extract(folder)
    values=cpu(rows)
    check(values.shape==(36,65536),"grid")
    report=dict(shape=list(values.shape),values=int(values.size),sha256=pin(values.tobytes()),
                counts=[np.bincount(v,minlength=3).tolist() for v in values],
                sources={k:pin((HERE/k).read_bytes()) for k in ("rank_grid.py","rank_grid_make.py")})
    if device:
        actual=np.load(device[0],allow_pickle=False)
        check(actual.dtype==values.dtype and np.array_equal(actual,values),"GPU replay")
        report["device_file"]=pin(device[0].read_bytes())
    put(out,report)


if __name__=="__main__":
    {"program":program,"compare":compare}[sys.argv[1]](*map(Path,sys.argv[2:]))
