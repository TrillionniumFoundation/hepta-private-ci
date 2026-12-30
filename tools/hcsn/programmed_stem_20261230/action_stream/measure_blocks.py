"""State and prediction equivalence checks for the bounded 16-token batching optimization."""
import argparse
import json
from pathlib import Path
import sys
import numpy as np
from time import perf_counter_ns as tic
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from action_stream.blocked import BlockStream,predict_blocked
from action_stream.benchmark import peak
from action_stream.audit import check,digest,load,source,s


def comparisons():
    rng=np.random.default_rng(412)
    words=sorted(s.VOCAB)
    for n in (0,1,15,16,17,31,32,33,64,128,256,511,512):
        seq=[words[int(i)] for i in rng.integers(len(words),size=n)]
        a=s.Stream().feed(seq)
        b=BlockStream().feed(seq)
        c=BlockStream.restore(BlockStream().feed(seq[:n//2]).checkpoint()).feed(seq[n//2:])
        for q in (b,c):
            check(q.decision()==a.decision(),"prediction divergence")
            check(q.work>=a.work,"common prefix accounting")
            q.work=a.work
            check(q.checkpoint()==a.checkpoint(),"internal lane divergence")
    a=BlockStream().feed(["when","alarm"])
    before=a.checkpoint()
    try:
        a.feed(["a","Invalid","b"])
    except ValueError:
        check(a.checkpoint()==before,"invalid chunk committed")
    else:
        raise AssertionError("malformed batch")
    return 13


def check_known(rows,reference):
    times=[]
    after=[]
    calls=eligible=0
    results=[]
    for _,t,_ in rows:
        begin=tic()
        b=BlockStream().feed(s.token_source(t))
        done=tic()
        decision=b.decision()
        stop=tic()
        times.append((stop-begin)/1e6)
        after.append((stop-done)/1e6)
        calls+=b.work*378
        results.append(decision)
        x=s.f.encode(t)
        base=s.f.infer(x,"clock")
        check(decision==s.f.choose(x,base,s.WEIGHTS),"prediction drift")
        selected=b.scores_if_unvetoed()
        if selected is not None:
            check(selected[1].tobytes()==base.tobytes(),"readout drift")
            eligible+=1
    key=digest(np.asarray(results,dtype="i1").tobytes())
    check(key==reference["predictions"],"reference mismatch")
    return dict(n=len(rows),predictions=key,native_calls=calls,score_checks=eligible,
                p50_ms=float(np.median(times)),p95_ms=float(np.percentile(times,95)),
                eos_p50_ms=float(np.median(after)))


def check_lengths():
    results={}
    for n in (1,8,32,128,512):
        text="alarm" if n==1 else " ".join(["when","alarm"]+["z"]*(n-3)+["cancel"])
        ref=s.predict_twice(text)
        times=[]
        for _ in range(5):
            t=tic()
            b=BlockStream().feed(s.token_source(text))
            h=b.decision()
            times.append((tic()-t)/1e6)
            check(h==ref,"length mismatch")
        results[n]=dict(p50_ms=float(np.median(times)),work=b.work,peak_bytes=peak(lambda:predict_blocked(text)))
    return results


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("view",type=Path)
    parser.add_argument("--save",action="store_true")
    args=parser.parse_args()
    approval=json.loads((HERE/"RESULTS.json").read_bytes())
    data=load(args.view)
    check(set(data)=={"en-US","zh-CN"} and approval["source"]==source(),"view or source")
    output=dict(source={**source(),**{name:digest((HERE/name).read_bytes()) for name in
                   ("blocked.py","measure_blocks.py","benchmark.py")}},synthetic=comparisons(),
                known={k:check_known(data[k],approval["known"][k]) for k in ("en-US","zh-CN")},
                lengths=check_lengths(),executed=False,authority="DENY_ALL")
    raw=(json.dumps(output,sort_keys=True,indent=1,allow_nan=False)+"\n").encode()
    if args.save:
        with (HERE/"BLOCKS.json").open("xb") as out:
            out.write(raw)
    print(raw.decode())
    print("timing digest",digest(raw))
