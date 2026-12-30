"""Test the pre-specified linear inverse and the force-free lag inverse on validation."""
from local import train, np, sys, Path, data, clock
from bench import HYPER, ROUNDS
from average import estimate
from receiver import Receiver
import json

if __name__=="__main__":
    x,valid,_,_=train.read(Path(sys.argv[1]))
    rows=data.windows(x)
    log=[]
    for linear in (True,False):
        op=Receiver(linear=linear)
        for seed in train.SEEDS:
            begin=clock()
            p,_=estimate(op,"equal","decode",rows,seed,ROUNDS,*HYPER,via_wire=True)
            v,_=train.evaluate(op,"decode",p,valid)
            rec=dict(linear=linear,seed=seed,val=float(v.mean()),cpu_s=clock()-begin)
            print(rec,flush=True)
            log.append(rec)
            Path(sys.argv[2]).write_text(json.dumps(log,indent=2,allow_nan=False)+"\n")
