"""Confirm stability across all seeds on validation only. Preserve every trial."""
from average import GRID, estimate
from local import train, np, data, mixer, Path, clock, sys
import json

if __name__=="__main__":
    x,valid,_,_=train.read(Path(sys.argv[1]))
    rows=data.windows(x)
    op,tag,reader=mixer("put")
    out=[]
    for rounds in (48,64,80):
        for seed in train.SEEDS:
            begin=clock()
            p,_=estimate(op,tag,reader,rows,seed,rounds,*GRID[8][1:],via_wire=True)
            v,_=train.evaluate(op,reader,p,valid)
            rec=dict(rounds=rounds,seed=seed,val=float(v.mean()),cpu_s=clock()-begin)
            print(rec,flush=True)
            out.append(rec)
            Path(sys.argv[2]).write_text(json.dumps(out,indent=2)+"\n")
