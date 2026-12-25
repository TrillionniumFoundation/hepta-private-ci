"""Pinned forecast inputs. Only decode through the requested segment."""
import csv
from fractions import Fraction as F
from pathlib import Path
from hashlib import sha256
import json
import sys

HERE=Path(__file__).resolve().parent
Q=1<<24
H=8*Q


def fixed(num,den):
    if den<=0:
        raise ValueError("denominator")
    return (1 if num>=0 else -1)*((2*abs(num)+den)//(2*den))


def inputs():
    return json.loads((HERE/"event_inputs.json").read_bytes())


def sample(root,name,phase):
    row=inputs()[name]
    path=root/row["package"]/(name+".csv")
    data=path.read_bytes()
    if sha256(data).hexdigest()!=row["raw"]:
        raise ValueError("unexpected source")
    lines=data.splitlines()
    if len(lines)!=row["rows"]+1:
        raise ValueError("line count")
    n=min(len(lines)-1,640)
    a,b=2*n//5,7*n//10
    stop={"a":a,"fit":b,"test":n}[phase]
    raw=[F(r[row["field"]]) for r in csv.DictReader(s.decode() for s in lines[:stop+1])]
    lo,hi=min(raw[:a]),max(raw[:a])
    if hi<=lo or len(raw)!=stop:
        raise ValueError("scale")
    truth=[(y-lo)/(hi-lo)-F(1,2) for y in raw]
    values=[fixed(y.numerator*Q,y.denominator) for y in truth]
    x=[min(H,max(-H,v)) for v in values]
    return x,truth,dict(n=n,a=a,b=b,period=row["period"],
                        clipped=sum(v!=y for y,v in zip(values,x,strict=True)))


if __name__=="__main__":
    rows=[sample(Path(sys.argv[1]),k,"a")[0] for k in inputs()]
    script="INPUTS="+json.dumps(rows,separators=(",",":"))+"\n"+(HERE/"event_grid.py").read_text()
    with Path(sys.argv[2]).open("x") as f:
        f.write(script)
    print(sha256(script.encode()).hexdigest(),len(script))
