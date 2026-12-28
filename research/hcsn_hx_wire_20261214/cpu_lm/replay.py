"""Serial Latin-square replay. Isolate initialization and optimization costs."""
from pathlib import Path
from time import perf_counter, process_time
import json
import sys

from decode import Decoder
import train as base
from train import data, read, np, B, T, EPOCHS, SEEDS
from fisher import fit, initialize, verify


def warm_bp(op, train, rows, valid, test, seed):
    cpu,wall=process_time(),perf_counter()
    p=initialize(rows)
    first,second=[{k:np.zeros_like(v) for k,v in p.items()} for _ in range(2)]
    n=(len(train)-1)//(B*T)
    rng=np.random.default_rng(seed*173)
    records,states=[],[]
    for ep in range(EPOCHS):
        starts=rng.integers(0,len(train)-T,(n,B,1))
        batches=train[starts+np.arange(T+1)]
        for j,batch in enumerate(batches):
            _,_,grad=base.loss(op,"decode",p,batch,True)
            base.update(p,grad,first,second,ep*n+j+1,n*EPOCHS)
        v,_=base.evaluate(op,"decode",p,valid)
        states.append({k:a.copy() for k,a in p.items()})
        records.append(dict(epoch=ep+1,valid=float(v.mean()),
                            cpu_s=process_time()-cpu,wall_s=perf_counter()-wall))
    best=min(range(EPOCHS),key=lambda i:records[i]["valid"])
    out=dict(chosen=best+1,trace=records,cpu_s=records[-1]["cpu_s"],wall_s=records[-1]["wall_s"])
    # Preselected epoch one and minimum validation epoch, both scored after timing.
    for label,index in (("first",0),("best",best)):
        z,_=base.evaluate(op,"decode",states[index],test)
        out[label]=dict(test=float(z.mean()),chunks=[float(a.mean()) for a in np.array_split(z,15)])
    return out


def main(path):
    train,valid,test,parts=read(path)
    rows=data.windows(train)
    op=Decoder()
    check=verify(op,initialize(rows),rows)
    base.train(op,"decode",3,train,valid,test,True)
    result=dict(hash=data.HASH,parts=parts,test_tokens=len(test)*T,rows=[])
    order=("direct","cold","warm")
    for i,seed in enumerate(SEEDS):
        row={"seed":seed,"order":order[i:]+order[:i]}
        for name in row["order"]:
            if name=="direct":
                r=fit(op,rows,valid,test,parts,check)
                row[name]={key:r[key] for key in ("cpu_s","wall_s","test","chosen","valid")}
            elif name=="cold":
                r=base.train(op,"decode",seed,train,valid,test)
                row[name]={k:r[k] for k in ("cpu_s","wall_s","bpc","chosen","trace",
                                            "selected_sha256","starts_sha256")}
            else:
                row[name]=warm_bp(op,train,rows,valid,test,seed)
            print(seed,name,row[name]["cpu_s"],file=sys.stderr,flush=True)
        result["rows"].append(row)
    print(json.dumps(result,allow_nan=False,indent=2))


if __name__=="__main__":
    main(Path(sys.argv[1]))
