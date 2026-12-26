"""Single-thread paired training CPU and wall times. No validation in the measured region."""
import json
from pathlib import Path
import sys
from time import process_time_ns,perf_counter_ns

import latent_score as s
from latent_score import check,l,lf,q,st,TOPICS,ALL

METHOD = ("joint16",)+ALL


def measured(train,name,first,extra,phase):
    x,y = train.x,train.y
    if name=="joint16":
        begin = process_time_ns(),perf_counter_ns()
        factors = l.exact(x,y)
        used = [process_time_ns()-begin[0],perf_counter_ns()-begin[1]]
        check(lf.stamp(factors)==first["models"][name],"direct changed")
        return dict(selected=used,search=used)
    init = name in ALL[:2]
    record = (first if init else extra)["paths"][name]
    seed,lr,stop = record["chosen"]
    values,chosen = [],None
    for j in range(4):
        trial = record["trials"][(phase+j)%4]
        elapsed = []
        outputs = []
        begin = process_time_ns(),perf_counter_ns()
        if init:
            iterator = l.fit(x,y,name=="relu",trial["seed"],trial["lr"])
        else:
            iterator = q.path(x,y,name,trial["seed"],trial["lr"])
        for step,uv in iterator:
            elapsed.append([process_time_ns()-begin[0],perf_counter_ns()-begin[1]])
            outputs.append((step,uv))
        check([k for k,_ in outputs]==[v[0] for v in trial["runs"]],"steps")
        ids = [c for c,u in outputs]
        if (trial["seed"],trial["lr"])==(seed,lr):
            j0 = ids.index(stop)
            chosen = elapsed[j0]
            check(lf.stamp(outputs[j0][1])==(first["models"][name] if init else record["hash"]),
                  "weight drift")
        threshold = trial["first"]
        values.append(dict(seed=trial["seed"],lr=trial["lr"],last=elapsed[-1],
                           first=threshold,at=elapsed[ids.index(threshold)] if threshold else None))
        del outputs
    return dict(selected=chosen,trials=values,search=list(map(sum,zip(*(v["last"] for v in values)))))


def run(path):
    tape = st.read(path)
    first,extra = s.locks()
    check(st.identify(tape)==json.loads((l.HERE/"symbol_receipt.json").read_bytes())["public"],
          "training inputs")
    train = {topic:l.training(tape,topic) for topic in TOPICS}
    demo = train[TOPICS[0]]
    for _ in range(3):
        l.exact(demo.x,demo.y)
    for name in ALL:
        if name in ALL[:2]:
            list(l.fit(demo.x,demo.y,name=="relu",870,.005,4))
        else:
            list(q.path(demo.x,demo.y,name,870,.005,4))
    output = []
    for phase,shift in enumerate((0,3,1,4)):
        order = (METHOD[shift:]+METHOD[:shift])
        row = []
        for topic in TOPICS:
            v = {m:measured(train[topic],m,first[topic],extra[topic],phase) for m in order}
            row.append(dict(topic=topic,methods=v))
        output.append(dict(order=list(order),results=row))
    return dict(rounds=output,production=False)


if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1])),separators=(",",":"),sort_keys=True))
