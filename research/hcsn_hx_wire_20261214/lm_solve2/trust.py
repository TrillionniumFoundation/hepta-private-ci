"""Post-hoc stability control after observing one diverging leak trial."""
from bench import HYPER, ROUNDS
from local import train, mixer, data, Path, sys, clock
from average import estimate
import json

if __name__=="__main__":
    x,valid,test,_=train.read(Path(sys.argv[1]))
    rows=data.windows(x)
    radius=.25
    log=[]
    for mode in ("leak","put"):
        op,tag,reader=mixer(mode)
        for seed in train.SEEDS:
            history=[]
            cpu=clock()
            p,_=estimate(op,tag,reader,rows,seed,ROUNDS,*HYPER,via_wire=True,trust=(radius,history))
            losses,_=train.evaluate(op,reader,p,valid)
            elapsed=clock()-cpu
            target,_=train.evaluate(op,reader,p,test)
            rec=dict(mode=mode,seed=seed,radius=radius,clipped=sum(v>radius for v in history),
                     max_proposed=max(history),cpu_s=elapsed,
                     valid=float(losses.mean()),test=float(target.mean()))
            print(rec,flush=True)
            log.append(rec)
            Path(sys.argv[2]).write_text(json.dumps(log,allow_nan=False,indent=2)+"\n")
