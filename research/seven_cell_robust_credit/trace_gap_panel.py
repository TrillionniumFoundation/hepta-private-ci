"""Identical distractor prefixes at four readout times. Keep the query last."""
from pathlib import Path
import json
import numpy as np
from fork_panel import A,B,C,BLOCKS,RIDGE,SCALES,check,generate,label,sha

SEED=159423685
GAPS=(4,32,64,128)
ARMS=("actual32","zero32","subtract32","subtract64","homogeneous64",
      "plain31","scaled31","hold")
Q=2**31
H=Q//2
LIMIT=122*Q//125


def design():
    x=generate(SEED,max(GAPS))
    check(x.shape==(84,2,4,131,32))
    marks=[]
    for t in GAPS:
        probe=np.concatenate((x[:,:,:,:t+2],x[:,:,:,-1:]),axis=3)
        check(np.array_equal(label(probe),label(x)))
        marks.append(sha(probe.tobytes()))
    return x,marks


def panel():
    x,marks=design()
    return dict(seed=SEED,shape=list(x.shape),inputs=sha(x.tobytes()),
                labels=sha(label(x).tobytes()),prefixes=marks,arms=list(ARMS),
                splits=[A,B,C],ridge=list(RIDGE),gaps=list(GAPS),scales=list(SCALES),
                indices=[0,195,289,671],coordinates=8)


def scores(raw):
    y=label(design()[0])[A:]
    z=np.frombuffer(raw,dtype="<f4").reshape(3,4,8,3,B+C,2,4)
    check(np.isfinite(z).all())
    answer={}
    for i,model in enumerate(SCALES):
        results=[]
        for j,t in enumerate(GAPS):
            right=((z[i,j]>0)==(y>0))
            valid=right[:,:,:B].sum((2,3,4))
            pick=2-valid[:,::-1].argmax(1)
            used=right[np.arange(8),pick,B:]
            perblock=used.sum((2,3))
            check(np.all(perblock[1]==4))
            count=perblock.sum(1)
            ref=used[4]
            disagree=(used!=ref[None]).sum((1,2,3))
            paired=perblock[6].astype(float)-perblock[5]
            m=paired.mean()/8
            se=paired.std(ddof=1)/np.sqrt(C)/8
            results.append(dict(gap=t,correct=count.tolist(),per_key=used.sum((1,3)).tolist(),
                                validation=valid.tolist(),lambda_index=pick.tolist(),
                                different_from_homogeneous=disagree.tolist(),
                                gain_plain=[float(m),float(se)],
                                reproduces=bool(disagree[6]<=4),
                                useful=bool(count[6]>=308),
                                improves=bool(m>.10 and m>3.5*se)))
        answer[model]=results
    return answer


if __name__=="__main__":
    import sys
    x=panel() if len(sys.argv)==1 else scores(Path(sys.argv[1]).read_bytes())
    print(json.dumps(x,sort_keys=True,separators=(",",":"),allow_nan=False))
