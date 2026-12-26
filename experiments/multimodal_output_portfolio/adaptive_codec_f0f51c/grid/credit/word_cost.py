"""Compare a genuine batch-of-one readout with HIA, with and without packing."""

import argparse
import json
from pathlib import Path
import platform
import sys
import time

import numpy as np

import credit_lock as lock
import exposures
import holdout as h
import interval_words as iw
import marginal
import native_word
import receiver


def bench(home,old,assets,out,binary,token):
    release=lock.selected(home,old,out,token)
    gate=native_word.Gate(binary)
    rng=np.random.default_rng(751159)
    rows=[]
    features=[]
    prompts=[]
    answers=[]
    blobs=[]
    for tag in exposures.SLOTS:
        data,_=exposures.load(home,old,out,tag,"dev")
        ref=release["models"][tag]["W"]
        path=lock.verify_model(home,assets,out,tag,ref["alias"],ref["model"])
        model=receiver.load(path,ref["model"])
        native=iw.Words(gate,model)
        cue=data["request"]%2
        hiddens=data["features"]
        features.append((hiddens,model,cue))
        answers.extend(marginal.answer(data,model).tolist())
        for x,c in zip(hiddens,cue.tolist(),strict=True):
            rows.append((x,c,model))
            prompts.append((x,c,native))
            blobs.append(iw.pack(x)+native.matrix[c])

    def numpy_one():
        return [int((x[None]@m["text.weight"].T+m["text.bias"]).reshape(2,4)[q].argmax())
                for x,q,m in rows]

    def numpy_batch():
        return np.concatenate([
            (x@m["text.weight"].T+m["text.bias"]).reshape(-1,2,4)[np.arange(len(q)),q].argmax(1)
            for x,m,q in features
        ]).tolist()

    def native_one():
        return [head.choose(x,q) for x,q,head in prompts]

    def native_ready():
        return [gate.admit(blob) for blob in blobs]

    methods=[numpy_one,native_one,native_ready,numpy_batch]
    times={fn.__name__:dict(cpu=[],wall=[]) for fn in methods}
    for trial in range(17):
        for i in rng.permutation(len(methods)):
            fn=methods[i]
            t=time.perf_counter_ns()
            c=time.process_time_ns()
            actual=fn()
            c=time.process_time_ns()-c
            t=time.perf_counter_ns()-t
            if actual!=answers:
                raise ArithmeticError((fn.__name__,"requires fallback or changed words"))
            if trial>=2:
                times[fn.__name__]["cpu"].append(c)
                times[fn.__name__]["wall"].append(t)
    metrics={k:{name:(np.quantile(t,[.1,.5,.9])/len(answers)).tolist()
                for name,t in a.items()} for k,a in times.items()}
    return dict(
        candidates=release["models"],selection=token,development=len(answers),
        arrays=h.stamp({"outputs":np.asarray(answers)}),
        seed=751159,warmups=2,runs=15,per_pass_ns=times,per_word_ns=metrics,
        library=h.rg.sha(native_word.LOCK),source=h.rg.sha(Path(__file__)),
        implementation=h.rg.sha(Path(iw.__file__)),python=sys.version.split()[0],
        numpy=np.__version__,architecture=platform.machine(),
    )


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    for key in ("home","old","assets","out","binary"):
        parser.add_argument(key,type=Path)
    parser.add_argument("token")
    print(json.dumps(bench(**vars(parser.parse_args())),sort_keys=True))
