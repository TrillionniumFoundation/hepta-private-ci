"""Development sweep over local step sizes. Only train and validation are used."""
from local import train, Path, sys, data, mixer, run
import json

GRID=[
    (48,.25,.10,.001,.0001),
    (64,.20,.12,.001,.0001),
    (80,.15,.12,.001,.0001),
    (64,.3,.15,.002,.0002),
    (64,.25,.2,.003,.0004),
    (80,.2,.06,.001,.00005),
    (64,.2,.08,.0005,.00005),
    (64,.2,.15,.0005,.0001),
]


if __name__=="__main__":
    x,valid,_,_=train.read(Path(sys.argv[1]))
    rows=data.windows(x)
    op,tag,reader=mixer("put")
    log=[]
    for rounds,eta,out,reg,outreg in GRID:
        p,result=run(op,tag,reader,rows,valid,13,rounds=rounds,eta=eta,out=out,
                     reg=reg,outreg=outreg,record=(8,24,40))
        print(rounds,eta,out,reg,outreg,result,flush=True)
        log.append(dict(steps=rounds,eta=eta,out=out,reg=reg,outreg=outreg,**result))
        Path(sys.argv[2]).write_text(json.dumps(log,indent=2)+"\n")
