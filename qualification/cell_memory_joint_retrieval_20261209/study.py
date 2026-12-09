"""Exact finite decision problem and one bounded real owner run. See PLAN.json."""
import gzip
import hashlib
import json
import os
import platform
import resource
import shutil
import sqlite3
import subprocess
import sys
import time
import traceback
from fractions import Fraction as F
from pathlib import Path

import parent_bench

HERE = Path(__file__).resolve().parent
PLAN = json.loads((HERE / "PLAN.json").read_bytes())
OLD = json.loads((HERE / "parent_reference.json").read_bytes())
U = 65535


def analyze(masks, p, c):
    groups = [[x for x in range(16) if mask >> x & 1] for mask in masks]
    assert all(groups) and sorted(x for group in groups for x in group) == list(range(16))
    encoding = [next(i for i, group in enumerate(groups) if x in group) for x in range(16)]
    error = attempts = without = F(0)
    ask, fallback = [], []
    for group in groups:
        ask_row, fallback_row = [], []
        for position in range(4):
            ones = sum((x >> position) & 1 for x in group)
            guess = int(2 * ones > len(group))
            wrong = F(min(ones, len(group) - ones), len(group))
            read = (1 - p) * wrong + c < wrong
            ask_row.append(read)
            fallback_row.append(guess)
            for x in group:
                truth = (x >> position) & 1
                for found, weight in [(True, p), (False, 1 - p)]:
                    answer = truth if read and found else guess
                    error += weight * (answer != truth) / 64
                    attempts += weight * read / 64
                    without += weight * (guess != truth) / 64
        ask.append(ask_row)
        fallback.append(fallback_row)
    return dict(encoding=encoding, masks=masks, ask=ask, fallback=fallback,
                loss=str(error+c*attempts), attempts=str(attempts), error=str(error),
                no_read=str(without))


def masks_for(encoding):
    return [sum(1 << i for i, code in enumerate(encoding) if code == m)
            for m in sorted(set(encoding))]


def score(result):
    return F(result["loss"]), F(result["attempts"])


def command(args, audit, timeout, data=None):
    started = time.perf_counter_ns()
    cpu = resource.getrusage(resource.RUSAGE_CHILDREN)
    row = {"argv": list(map(str, args)), "timeout_s": timeout}
    audit.append(row)
    try:
        result = subprocess.run(args, input=data, capture_output=True, timeout=timeout)
        row.update(rc=result.returncode, stdout=result.stdout.decode(errors="replace"),
                   stderr=result.stderr.decode(errors="replace"))
        result.check_returncode()
        return row["stdout"]
    except subprocess.TimeoutExpired as e:
        row.update(timed_out=True, stdout=(e.stdout or b"").decode(errors="replace"),
                   stderr=(e.stderr or b"").decode(errors="replace"))
        raise
    finally:
        after = resource.getrusage(resource.RUSAGE_CHILDREN)
        row.update(wall_ns=time.perf_counter_ns()-started,
                   children_user_cpu_s=after.ru_utime-cpu.ru_utime,
                   children_sys_cpu_s=after.ru_stime-cpu.ru_stime)


def optimization(out):
    compiler = shutil.which("g++") or shutil.which("c++")
    if compiler is None:
        raise RuntimeError("C++17 compiler unavailable")
    audit = out["commands"] = []
    command([compiler, "--version"], audit, timeout=10)
    for name in ("primary", "independent"):
        command([compiler, "-O2", "-std=c++17", str(HERE / (name + ".cpp")), "-o", name],
                audit, timeout=PLAN["cost_bounds"]["compiler_timeout_s_per_binary"])
    grid = PLAN["grid_p16_c16"]
    data = "".join(f"{p} {c}\n" for p,c in grid).encode()
    text = command(["./primary"], audit, PLAN["cost_bounds"]["primary_timeout_s"], data)
    results = out["results"] = []
    by_key = {}
    for line in text.splitlines():
        p16, c16, b, cost, count, states, transitions, *masks = map(int, line.split())
        key = (p16, c16, b)
        p, c = F(p16, 16), F(c16, 16)
        assert len(masks) == 2**b and key not in by_key
        policy = analyze(masks, p, c)
        assert score(policy) == (F(cost,1024),F(count,64))
        systematic = analyze(masks_for([word % 2**b for word in range(16)]), p, c)
        assert score(policy) <= score(systematic)
        record = dict(p16=p16,c16=c16,bits=b,states_cumulative=states,
                      transitions_cumulative=transitions,policy=policy,
                      systematic={k:systematic[k] for k in ("loss","error","attempts","no_read")})
        results.append(record)
        by_key[key] = policy
    assert set(by_key) == {(p,c,b) for p,c in grid for b in range(5)}
    for (p,c,b), policy in by_key.items():
        if b < 4:
            assert score(by_key[p,c,b+1]) <= score(policy)
        if p == 0:
            assert F(policy["loss"]) == F(OLD["books"][b]["exact_distortion"])
            assert F(policy["attempts"]) == 0
        if p == 16 and c == 0:
            assert F(policy["loss"]) == 0
        for (p2,c2,b2), other in by_key.items():
            if b == b2 and p2 >= p and c2 <= c:
                assert F(other["loss"]) <= F(policy["loss"])
    main_key=tuple(PLAN["main_p16_c16_bits"])
    main=by_key[main_key]
    independent=command(["./independent"],audit,PLAN["cost_bounds"]["independent_timeout_s"])
    cost,mass,pairs,joins,*four=map(int,independent.split())
    second=analyze(four,F(3,4),F(1,16))
    assert len(four)==4 and score(second)==score(main)==(F(cost,1024),F(mass,64))
    old=analyze(masks_for(OLD["books"][2]["encoding"]),F(3,4),F(1,16))
    old_fields={"loss":"weighted_loss_plus_fee","error":"weighted_error",
                "attempts":"weighted_read_rate","no_read":"summary_only_error"}
    for key,parent_key in old_fields.items():
        assert F(old[key]) == F(OLD["fixed_B2_result"][parent_key])
    assert score(main)<=score(old)
    out.update(independent=dict(policy=second,first_pair_comparisons=pairs,last_joins=joins),
               parent_fixed_policy=old,main=main)
    return main


def real_owner(main, out):
    # The source is the unmodified #8252 benchmark definition. Only its real_calls
    # entry point runs. Its old timing loop and codebook search are never called.
    actual=parent_bench.real_calls({"encoding":main["encoding"],"exact_distortion":main["no_read"]})
    out["actual"]=actual
    with sqlite3.connect("file:study.sqlite?mode=ro",uri=True) as db:
        receipts=[json.loads(row[0]) for row in db.execute(
            "select receipt from intents where status='committed' order by partition,request")]
    out["committed_receipts"]=receipts
    read=[row for row in receipts if row["request_id"].startswith("read-")]
    verify=[row for row in receipts if row["request_id"].startswith("verify-")]
    charged=int(64*F(main["attempts"]))
    assert len(actual["rows"])==128 and len(read)==actual["actual_read_steps"]==2*charged
    assert len(verify)==actual["actual_verifier_steps"]==charged
    assert len(receipts)==actual["committed"]==len(read)+len(verify)
    assert all(row["status"]=="committed" and row["state_applied"] for row in receipts)
    assert actual["cold_same_request_identical"] and actual["sqlite_quick_check"]=="ok"
    assert F(actual["weighted_error"])==F(main["error"])
    assert F(actual["weighted_read_rate"])==F(main["attempts"])
    assert F(actual["weighted_loss_plus_fee"])==F(main["loss"])
    out["costs"]={"read_units":sum(r["work_units"] for r in read),
                  "verify_units":sum(r["work_units"] for r in verify),
                  "read_elapsed_ns":sum(r["elapsed_ns"] for r in read),
                  "verify_elapsed_ns":sum(r["elapsed_ns"] for r in verify),
                  "replayed_prior_receipts":1,"sqlite_reopens":1,"branch_rows":128,
                  "neural_forwards":0,"optimizer_steps":0,"old_benchmark_calls":0}


def write(path, result):
    raw=json.dumps(result,sort_keys=True,separators=(",",":"),allow_nan=False).encode()
    compressed=gzip.compress(raw,mtime=0)
    if len(compressed)>PLAN["cost_bounds"]["maximum_final_bytes_each"]:
        raise ValueError("predeclared evidence size exceeded")
    with path.open("xb") as handle:
        handle.write(compressed)
    return dict(name=path.name, bytes=len(compressed), sha256=hashlib.sha256(compressed).hexdigest())


def main():
    output=Path(sys.argv[1])
    opt={"ok":False,"plan_sha":hashlib.sha256((HERE/"PLAN.json").read_bytes()).hexdigest(),
         "environment":{"python":sys.version,"platform":platform.platform(),"sqlite":sqlite3.sqlite_version}}
    own={"ok":False,"status":"not_started"}
    wall=time.perf_counter_ns()
    cpu=time.process_time_ns()
    try:
        chosen=optimization(opt)
        opt["ok"]=True
    except Exception:
        opt["error"]=traceback.format_exc()
    opt.update(wall_ns=time.perf_counter_ns()-wall,parent_cpu_ns=time.process_time_ns()-cpu,
               self_peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
               children_peak_rss_kib=resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss)
    if opt["ok"]:
        wall=time.perf_counter_ns()
        cpu=time.process_time_ns()
        own["status"]="attempted"
        try:
            real_owner(chosen,own)
            own.update(ok=True,status="completed")
        except Exception:
            own["error"]=traceback.format_exc()
        own.update(wall_ns=time.perf_counter_ns()-wall,cpu_ns=time.process_time_ns()-cpu)
    results=[write(output/n,v) for n,v in zip(PLAN["evidence_files"],[opt,own])]
    print(json.dumps({"outputs":results,"optimization":opt["ok"],"owner":own["ok"]}),flush=True)
    return int(not(opt["ok"] and own["ok"]))


if __name__=="__main__":
    sys.exit(main())
