"""Paired evaluation on held-out edges, with identical prefix, schedule and score rules."""
from dataclasses import replace
from hashlib import sha256
import json
from pathlib import Path
from statistics import median
import sys
from time import perf_counter_ns as clock

from context_checks import Full,Readout,need
from context_reference import Context
from context_tree import compile_tree,continuation,generate

STEPS=16
SEEDS=24
MODES=("initial","bp1","bp64","bp256","structured","head1","head64","head256","bp_all","structured_all")
HERE=Path(__file__).resolve().parent


def train(v,w,examples,all_rows,mode,full,head):
    start=clock()
    if mode.startswith("structured"):
        try:
            trained=compile_tree(v,all_rows if mode.endswith("_all") else examples)
        except ValueError as e:
            if str(e)!="inconsistent cycle" or mode!="structured_all":
                raise
            return None,clock()-start
    elif mode=="initial":
        trained=Context(v,v,w)
    else:
        readout=mode.startswith("head")
        model=compile_tree(v,examples,False) if readout else Context(v,v,w)
        machine=head if readout else full
        if mode=="bp_all":
            samples=all_rows*256
        else:
            samples=examples*int(mode[4:] if readout else mode[2:])
        batch=replace(model,lessons=samples)
        code,raw=machine(batch)
        if code:
            need(code==3,"frame refused")
            return None,clock()-start
        weights,tokens=batch.parse(raw)
        need(not tokens,"training tokens")
        trained=Context(v,v,weights)
    return trained,clock()-start


def trial(v,index,full,head,stream):
    pairs,tree,w,maps=generate(v,index)
    held=[x for x in pairs if x not in tree]
    need(len(held)==(v-1)**2,"mask")
    output={}
    for name,law in maps.items():
        rows=tuple((*x,law[x]) for x in tree)
        all_rows=tuple((*x,law[x]) for x in pairs)
        gold=[continuation(law,x,STEPS) for x in held]
        results={}
        first=(index+v)%len(MODES)
        for mode in MODES[first:]+MODES[:first]:
            model,train_ns=train(v,w,rows,all_rows,mode,full,head)
            stream.update(f"{v}/{index}/{name}/{mode}\n".encode())
            if model is None:
                stream.update(b"rejected\n")
                results[mode]=[-1,-1,-1,train_ns,0]
                continue
            # Reconstruct every continuation from weights. No sample or gold is given to the kernel.
            stream.update(model.input())
            count=[0,0,0]
            elapsed=0
            for prefix,expected in zip(held,gold,strict=True):
                frame=replace(model,steps=STEPS,prompt=prefix)
                start=clock()
                code,raw=full(frame)
                elapsed+=clock()-start
                need(code==0,"decode")
                final,prediction=frame.parse(raw)
                need(final==model.weights,"read only")
                stream.update(bytes(prediction))
                count[0]+=prediction[0]==expected[0]
                count[1]+=sum(x==y for x,y in zip(prediction,expected,strict=True))
                count[2]+=prediction==expected
            results[mode]=count+[train_ns,elapsed]
        output[name]=[results[mode] for mode in MODES]
    return output


def summary(records):
    n=len(records)
    need(n==SEEDS,"seeds")
    table={}
    for domain in ("group","permuted","rowwise"):
        by_mode={}
        for j,mode in enumerate(MODES):
            rows=[r[domain][j] for r in records]
            valid=[r for r in rows if r[0]>=0]
            times=[r[3] for r in rows]
            by_mode[mode]=dict(first=sum(r[0] for r in valid),tokens=sum(r[1] for r in valid),
                    whole=sum(r[2] for r in valid),rejected=n-len(valid),
                    median_train_ns=median(times),median_decode_ns=median([r[4] for r in valid]) if valid else None)
        table[domain]=by_mode
    return table


def run(full,head,folder):
    folder.mkdir()
    hashes={}
    for v in (4,8):
        signature=sha256()
        records=[]
        for i in range(SEEDS):
            records.append(trial(v,i,full,head,signature))
            print(v,i+1,signature.hexdigest()[:12],flush=True)
        data=dict(v=v,length=STEPS,modes=MODES,
                  columns=("first","tokens","whole","train_ns","decode_ns"),
                  per_seed=records,states_and_tokens_sha256=signature.hexdigest(),
                  total=SEEDS*(v-1)**2,aggregate=summary(records),native=[full.image,head.image])
        raw=(json.dumps(data,sort_keys=True,separators=(",",":"))+"\n").encode()
        name=f"context_v{v}.json"
        with (folder/name).open("xb") as f:
            f.write(raw)
        hashes[name]=sha256(raw).hexdigest()
    print(json.dumps(hashes,sort_keys=True))


if __name__=="__main__":
    a,b,c=sys.argv[1:]
    run(Full(a),Readout(b),Path(c))
