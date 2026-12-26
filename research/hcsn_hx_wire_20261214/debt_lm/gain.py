"""A slope-matched gain crossover. Transfer scales are fixed by the derivatives."""
from pathlib import Path
import sys
import json

from run import MODES, channels, train, data, np, Decoder, T
from swap import solve


def scaled(table, ratio):
    coeff,c0,p0=table
    result=coeff.copy()
    result[:,4:]*=ratio
    return result,c0,p0*ratio


def main(path):
    x,valid,test,sizes=train.read(path)
    rows=data.windows(x)
    source={m:channels(m) for m in MODES}
    slope={m:float(source[m][2](.32)[-1]) for m in MODES}
    output=[]
    for shape,reference in (("put","put"),("two_hits","put"),
                            ("put","two_hits"),("two_hits","two_hits"),("put","off")):
        ratio=slope[reference]/slope[shape] if reference!="off" else 0.
        op=Decoder(scaled(source[shape][0],ratio))
        p,step=solve(op,rows,valid)
        validation,_=train.evaluate(op,"decode",p,valid)
        losses,down=train.evaluate(op,"decode",p,test)
        output.append(dict(channel=shape,reference=reference,gain=.65*ratio,
                           rest_derivative=.65*ratio*slope[shape],chosen=step,
                           validation=float(validation.mean()),test=float(losses.mean()),
                           down=down,chunks=[float(a.mean()) for a in np.array_split(losses,15)]))
    print(json.dumps(dict(hash=data.HASH,parts=sizes,train_tokens=len(rows)*T,
                          test_tokens=len(test)*T,rows=output),indent=2,allow_nan=False))


if __name__=="__main__":
    main(Path(sys.argv[1]))
