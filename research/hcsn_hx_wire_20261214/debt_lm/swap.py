"""Cross-swap loss operators after a deterministic update with frozen parameters."""
import json

from run import train, np, data, Decoder, channels, MODES, T
from fisher import initialize, observations, system, edit, RHO, STEPS


def solve(op, rows, valid):
    p=initialize(rows)
    A,g=system(p,observations(op,p,rows))
    delta=np.linalg.solve(A+RHO*np.eye(len(A)),-g.ravel()).reshape(g.shape)
    scores=[float(train.evaluate(op,"decode",edit(p,f*delta),valid)[0].mean()) for f in STEPS]
    best=STEPS[int(np.argmin(scores))]
    return edit(p,best*delta),best


def main(path):
    x,valid,test,sizes=train.read(path)
    rows=data.windows(x)
    ops={k:Decoder(channels(k)[0]) for k in MODES}
    fitted={k:solve(op,rows,valid) for k,op in ops.items()}
    dist={k:float(np.linalg.norm(fitted["put"][0][k]-fitted["two_hits"][0][k]))
          for k in ("e","w","h","b")}
    if dist["h"] or dist["b"]:
        raise ValueError("different readout")
    result={}
    for source,(p,step) in fitted.items():
        result[source]={}
        for dest,op in ops.items():
            loss,n=train.evaluate(op,"decode",p,test)
            result[source][dest]=dict(grade=float(loss.mean()),down=n,
                                      chunks=[float(a.mean()) for a in np.array_split(loss,15)])
    print(json.dumps(dict(hash=data.HASH,parts=sizes,train_tokens=len(rows)*T,
                          test_tokens=len(test)*T,selected={k:v[1] for k,v in fitted.items()},
                          norm_delta=dist,quality=result),indent=2,allow_nan=False))


if __name__=="__main__":
    from pathlib import Path
    import sys
    main(Path(sys.argv[1]))
