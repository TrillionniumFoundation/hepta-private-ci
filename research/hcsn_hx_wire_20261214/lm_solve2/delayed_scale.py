"""Extended validation grid on the same 13-development seed."""
from delayed import solve, train, data, Path, sys, clock, Receiver, json

GRID=[
    (256,16,20.,2,.60),(288,16,24.,1,.65),(288,16,20.,2,.65),
    (288,16,24.,2,.55),(320,16,24.,1,.70),(320,16,22.,2,.55),
    (352,16,20.,1,.70),(288,16,32.,1,.60)
]


if __name__=="__main__":
    x,valid,_,_=train.read(Path(sys.argv[1]))
    rows=data.windows(x)
    op=Receiver()
    results=[]
    for cfg in GRID:
        start=clock()
        p=solve(op,rows,13,*cfg)
        valid_loss,_=train.evaluate(op,"decode",p,valid)
        rec=dict(settings=cfg,val=float(valid_loss.mean()),cpu_s=clock()-start)
        print(rec,flush=True)
        results.append(rec)
        Path(sys.argv[2]).write_text(json.dumps(results,allow_nan=False,indent=2)+"\n")
