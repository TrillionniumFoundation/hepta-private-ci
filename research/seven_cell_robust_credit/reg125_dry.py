"""Synthetic data only. Test phase boundaries and recoverability without reading Cornell answers."""
from pathlib import Path
import os,random,sys
from lineage_source import check,wire,digest
from reg124_pair import FRAME,PRIOR,MODEL,PIN,COUNT,SHARD
from reg124_freeze import ids,data
from reg124_fixed import run
from reg125_train import validate_prefix
from reg125_batch import run as fit


def put(name,v):
    with Path(name+".json").open("xb") as f:
        f.write(wire(v))


def trial(first,second,limit):
    rng=random.Random(127)
    samples=[]
    for i in range(COUNT):
        p=rng.randrange(2)
        q=p^int(i%10==0)
        samples.append([p,rng.randrange(2_000_000),q,rng.randrange(8_000_000),0,48,1])
    pieces=[]
    for j in range(0,COUNT,SHARD):
        part=samples[j:j+SHARD]
        name=f"reg124_data{j//SHARD}"
        put(name,part)
        pieces.append([name+".json",len(part),digest(part)])
    index=dict(frame=FRAME,prior=PRIOR,model=MODEL,pin=PIN,fixed=data("reg121_frozen")["fixed"],
               parts=pieces,simulated=True)
    put("reg124_frozen",index)
    for key in ("rules","stats"):
        put("reg124_"+key,run(first,key,{}))
    n=0
    for g in range(1,limit+1):
        order=ids(g,"f")+ids(g,"l")
        labels="".join(str(rng.randrange(2)) for i in order)
        put(f"reg125_a{g}",dict(g=g,positions=digest(order),labels=labels,input=digest(samples)))
        if g==1:
            validate_prefix(1)
            for fname in ("reg125_a2","reg125_b","reg125_c","reg124_t","reg123_labels","reg121_labels"):
                put(fname,{"nonempty":1})
                try:
                    validate_prefix(1)
                except ValueError:
                    n+=1
                else:
                    raise ValueError("future label visible")
                finally:
                    Path(fname+".json").unlink()
    summary=fit(limit,[str(first),str(second)])
    return dict(rejected=n,summary=summary,simulated=True)


if __name__=="__main__":
    sys.stdout.buffer.write(wire(trial(Path(sys.argv[1]),Path(sys.argv[2]),int(sys.argv[3]))))
