"""One relay. Requires only current messages, the version list and the HIA image."""
import json
import sys
from pathlib import Path
from time import perf_counter_ns

from suffix_inputs import body,sha,check
from suffix_tail import read
from suffix_compact import weave,resolve,refine
from suffix_gap import NativeGap
from suffix_quant_trial import split_actions


def accept(image,states,raw,replies):
    q = json.loads(raw)
    check(body(q)==raw,"canonical")
    rows = weave(replies,q,states)
    machine = NativeGap(image)
    started = perf_counter_ns()
    records = machine.decide(rows,q["step"])
    elapsed = perf_counter_ns()-started
    choices = [r[30] for r in records]
    pending = [i for i,y in enumerate(choices) if y==30]
    saved = dict(states=states,request=sha(raw),choices=choices,pending=pending)
    follow = refine(q,pending) if pending else None
    return saved,follow,elapsed


def advance(states,raw,saved,extra):
    q = json.loads(raw)
    check(saved["request"]==sha(raw) and saved["states"]==states,"generation")
    actions = list(saved["choices"])
    subset = [i for i,y in enumerate(actions) if y==30]
    check(subset==saved["pending"] and bool(subset)==bool(extra),"pending")
    if subset:
        for i,v in zip(subset,resolve(extra,refine(q,subset),states)):
            actions[i] = v
    return split_actions(q,actions)


def run(mode,image,versions,src,state,*paths):
    raw = Path(src).read_bytes()
    packets = read(paths)
    states = json.loads(versions)
    if mode=="quant":
        saved,follow,elapsed = accept(image,states,raw,packets)
        with Path(state).open("xb") as f:
            f.write(body(saved))
        if follow:
            return dict(refine=follow,native_ns=elapsed)
        packets = []
    else:
        check(mode=="exact","mode")
        elapsed = 0
        saved = json.loads(Path(state).read_bytes())
    q,done = advance(states,raw,saved,packets)
    return dict(next=q,done=done,native_ns=elapsed)


if __name__=="__main__":
    sys.stdout.buffer.write(body(run(*sys.argv[1:])))
