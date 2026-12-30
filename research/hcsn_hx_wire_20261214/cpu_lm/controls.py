"""Apply the same analytic solve to HX, linear leakage dynamics and tanh."""
import json
from pathlib import Path
import sys

from decode import Decoder
from train import Kernel, data, read
from fisher import fit, initialize, verify


def main(path):
    x,valid,test,parts=read(path)
    rows=data.windows(x)
    common=Kernel()
    op=dict(decode=Decoder(),front_leak=common,tanh=common)
    pairs=(("hx","decode"),("leak","front_leak"),("tanh","tanh"))
    anchor=initialize(rows)
    checks={m:verify(op[m],anchor,rows,s,m) for s,m in pairs}
    result={}
    for i in range(3):
        for sender,model in pairs[i:]+pairs[:i]:
            obj=fit(op[model],rows,valid,test,parts,checks[model],sender,model)
            if model=="tanh":
                obj["crossings"]=None
            times=obj.pop("cpu_s"),obj.pop("wall_s")
            old=result.setdefault(model,dict(metrics=obj,times=[]))
            if old["metrics"]!=obj:
                raise ValueError(f"nonrepeating deterministic solution for {model}")
            old["times"].append(times)
    print(json.dumps(result,indent=2,allow_nan=False))


if __name__=="__main__":
    main(Path(sys.argv[1]))
