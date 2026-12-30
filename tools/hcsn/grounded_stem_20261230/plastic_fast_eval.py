"""Two real Python processes. Fast replay, then cold full-SHA audit of the same ledger."""
import argparse
from hashlib import sha256
import json
import math
import os
from pathlib import Path
import resource
import subprocess
import sys
from time import monotonic_ns as now
import tracemalloc
import numpy as np
if __package__:
    from . import plastic_fast as f, plastic_port as old, verify_plastic
else:
    import plastic_fast as f
    from tools.hcsn.grounded_stem_20261230 import plastic_port as old, verify_plastic


HERE = Path(__file__).resolve().parent
SOURCE = old.HERE
ARCHIVE = "b83f86d20031b143e916106364eb7241396ad926557aa748dc906d14f8c97512"
KEYS = ("proposal", "decision", "materialize", "forward", "block", "flat")


def digest(x):
    return sha256(f.wire(x)).hexdigest()


def pins(vm):
    manifest = SOURCE/"PLASTIC_RESULTS.sha256"
    f.require(sha256(manifest.read_bytes()).hexdigest()==ARCHIVE, "wrong archive")
    for row in manifest.read_text().splitlines():
        expected,name = row.split()
        f.require(sha256((SOURCE/name).read_bytes()).hexdigest()==expected,"changed "+name)
    _,count = old.port.verify_inputs(vm.resolve())
    return dict(archive=ARCHIVE,order=old.order_eval.lock(),hia_sources=count,
                code=[sha256((HERE/name).read_bytes()).hexdigest()
                      for name in ("plastic_fast.py","plastic_fast_eval.py")])


def summarize(samples):
    summary = {}
    for k in samples[0]:
        xs = sorted(x[k] for x in samples)
        summary[k] = {name:xs[math.ceil(len(xs)*frac)-1] for name,frac in
                       (("p50",.50),("p95",.95),("p99",.99))}
    return summary


def trial(m, state, t, seal, row, flat, use_flat):
    """No held-out scores enter the proposal. Only the completed task is visible."""
    phase = dict.fromkeys(KEYS,0)
    flat_values = []

    def verify(s,table):
        start = now()
        block = m.check(s,table)
        phase["block"] += now()-start
        if use_flat:
            start = now()
            flat_values.append(m.flat(s))
            phase["flat"] += now()-start
        return block

    raw = f.wire(dict(case=row,table=t.tolist()))
    tracemalloc.reset_peak()
    current = tracemalloc.get_traced_memory()[0]
    start = now()
    data = json.loads(raw)
    original = np.array(data["table"],dtype="<i8")
    q = old.proposed(original,data["case"])
    phase["proposal"] = now()-start
    before = verify(state, original)
    f.require(before==seal,"stale state")
    child,read,error = m.commit(q,phase)
    a = now()
    slot = old.o.decision(read[row["context"]].tolist())
    phase["decision"] += now()-a
    after = verify(child,q)
    restored,back,back_error = m.commit(original,phase)
    undo = verify(restored,original)
    f.require(before==undo!=after and np.array_equal(back,t),"failed reversion")
    middle = now()
    main = phase.copy()
    replayed,rep,again_error = m.commit(q,phase)
    repeat = verify(replayed,q)
    f.require(after==repeat and np.array_equal(rep,read) and error==again_error,"failed replay")
    stop = now()
    extra = tracemalloc.get_traced_memory()[1]-current
    if use_flat:
        f.require(flat_values==[flat["before"],flat["after"],flat["before"],flat["after"]],
                  "historical flat digest mismatch")
    table_hash = sha256(child.table.copy()).hexdigest()
    record = dict(before=before,after=after,restored=undo,replayed=repeat,
                  table=read.tolist(),table_sha256=table_hash,slot=slot,
                  max_error=max(error,back_error,again_error),
                  changed=int(np.count_nonzero(q!=t)))
    times = {k+"_us":v//1000 for k,v in main.items()}
    times.update(model_us=(middle-start)//1000,replay_us=(stop-middle)//1000,
                 all_us=(stop-start)//1000,all_flat_us=phase["flat"]//1000,
                 all_block_us=phase["block"]//1000,all_forward_us=phase["forward"]//1000,
                 all_materialize_us=phase["materialize"]//1000,transient_bytes=extra)
    return replayed,rep,record,flat_values,times


def worker(args, audit):
    started = now()
    origin = pins(args.vm)
    history = old.historical()
    plastic = json.loads((SOURCE/"plastic_results.json").read_bytes())
    order = json.loads((SOURCE/"order_results.json").read_bytes())
    previous = verify_plastic.verify(plastic)
    started_init = now()
    controller,_ = old.order_eval.init(args.weights,args.patch)
    f.require(controller.digest==plastic["base"],"parent pin")
    built = now()
    m = f.Mother(controller)
    del controller
    sealed = now()
    table,_ = old.warm(history)
    state,table,_ = m.commit(table)
    seal = m.check(state,table)
    f.require(m.flat(state)==plastic["warm14"],"warm parent")
    prior = table.copy()
    negative = f.rejection_cases(m,state,table,seal)
    f.require(len(negative)==17,"negative control count")
    ledger = dict(schema=f.FORMAT, static=m.static, tensor_count=len(m.w),
                  positions=m.positions, nbytes=m.nbytes, base=m.empty,
                  warm=seal,warm_table=prior.tolist(),rows=[])
    flat_log, samples = [], []
    run_start = now()
    tracemalloc.start()
    for i in range(14,46):
        last = table
        target = plastic["rows"][i-14]
        state,table,entry,hashes,elapsed = trial(m,state,last,seal,history[i],target,audit)
        seal = entry["after"]
        actual = order["rows"][i]["physical"]
        f.require(entry["table_sha256"]==actual["table_sha256"] and
                  entry["changed"]==actual["changed"] and entry["slot"]==target["choice"],
                  "order table, count or current-task slot")
        entry.update(case=i)
        ledger["rows"].append(entry)
        if audit:
            flat_log.append(hashes)
        samples.append(elapsed)
        if (i-13)%8==0:
            print("cold full" if audit else "fast",i-13,"/32",file=sys.stderr,flush=True)
    tracemalloc.stop()
    run_stop = now()
    # The future-dependent evaluator only runs after all 32 proposals and replays.
    total = 0
    gains = []
    changed = 0
    for i,entry in enumerate(ledger["rows"],14):
        q = np.array(entry["table"],dtype="<i8")
        v,more = old.values(prior,q,history[:i+1],history[i+1])
        expected = plastic["rows"][i-14]
        f.require(v==expected["metric"] and all(expected[k]==x for k,x in more.items()),
                  "old metrics")
        total += len(v)
        gains.append(more["next_gain"])
        changed += more["bytes"]
        prior = q
    f.require(m.flat(state)==plastic["rows"][-1]["after"],"last full digest")
    blank = np.zeros_like(table)
    reset,root,back,_ = m.transact(state,table,seal,blank)
    f.require(root==m.empty and np.array_equal(blank,back) and m.flat(reset)==plastic["base"],
              "zero recovery")
    f.require(pins(args.vm)==origin,"input drift")
    finished = now()
    s = summarize(samples)
    report = dict(source=origin, ledger=ledger, ledger_sha256=digest(ledger),
                  mode="cold_full" if audit else "fast", flat_checks=flat_log,
                  negatives=negative, archive=previous,
                  effects=dict(gains=sum(gains),logical_bytes=changed,metrics=total),
                  per_round=samples,nearest_rank=s,
                  python_only_comparison=dict(p95_le_1000000=s["model_us"]["p95"]<=1000000,
                                              p99_le_5000000=s["model_us"]["p99"]<=5000000),
                  stages_us=dict(verify_inputs=(started_init-started)//1000,
                                 build_physical=(built-started_init)//1000,
                                 seal_readonly=(sealed-built)//1000,
                                 warm_controls=(run_start-sealed)//1000,
                                 loop=(run_stop-run_start)//1000,
                                 final_checks=(finished-run_stop)//1000),
                  max_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024)
    return report


def launch(args, kind, ledger=None):
    start = now()
    cmd = [sys.executable,"-B","-W","error",str(Path(__file__).resolve()),str(args.weights),
           str(args.patch),str(args.vm),"--worker",kind]
    result = subprocess.run(cmd,input=f.wire(ledger),stdout=subprocess.PIPE,check=True)
    data = json.loads(result.stdout)
    data["process_wall_us"] = (now()-start)//1000
    return data


def run(args):
    f.require(os.environ.get("OPENBLAS_NUM_THREADS")=="1" and
              os.environ.get("OMP_NUM_THREADS")=="1","set single-threaded BLAS")
    if args.worker:
        audit = args.worker=="cold_full"
        expected = json.loads(sys.stdin.buffer.read())
        result = worker(args,audit)
        if audit:
            f.require(f.wire(result["ledger"])==f.wire(expected),"restart disagreement")
            del result["ledger"]
        return result
    if args.replay:
        prior = json.loads(args.replay.read_bytes())
        return launch(args,"cold_full",prior["fast"]["ledger"])
    quick = launch(args,"fast")
    full = launch(args,"cold_full",quick["ledger"])
    f.require(quick["ledger_sha256"]==full["ledger_sha256"] and quick["source"]==full["source"],
              "changed process evidence")
    return dict(fast=quick,cold_full=full,restart_matched=True,
                native_rerun=False,admission=False,device_actions=0,independent_observer=False)


if __name__=="__main__":
    p = argparse.ArgumentParser()
    for name in ("weights","patch","vm"):
        p.add_argument(name,type=Path)
    p.add_argument("--worker",choices=("fast","cold_full"))
    p.add_argument("--replay",type=Path)
    print(f.wire(run(p.parse_args())).decode())
