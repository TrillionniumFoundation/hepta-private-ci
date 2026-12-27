"""Rotate trained heads and separately time forward evaluation and lookup preparation."""
from pathlib import Path
import json
import sys
from time import perf_counter_ns as now
from statistics import median
from .desk_columns import prepare,train,predict,assign,choose,METHODS
from .desk_columns_lock import encode
from .wide_peer import need

HERE = Path(__file__).resolve().parent


def run(args):
    features,labels,_,g,_,_ = prepare(args)
    refs = json.loads((HERE/"desk_columns_lock.json").read_bytes())["choices"]
    methods = METHODS[:6]
    x,y = features["m"],labels[7]
    fit,test = x[:30],x[60:]
    times = {m:[] for m in methods}
    for j in range(-2,18):
        r = j%len(methods)
        for m in methods[r:]+methods[:r]:
            start = now()
            model = train(fit,y,m)
            a = now()
            result = predict(test,model)
            b = now()
            plain = choose(result)
            c = now()
            grouped = assign(result,g)
            d = now()
            need([encode(plain),encode(grouped)]==refs["m.7."+m][:2],"consumed fit")
            if j>=0:
                times[m].append([a-start,b-a,c-b,d-c,c-start,d-c+b-start])
    return {k:dict(ns=v,median_ns=[median(t) for t in zip(*v)]) for k,v in times.items()}


if __name__=="__main__":
    print(json.dumps(run(sys.argv[1:]),separators=(",",":"),sort_keys=True))
