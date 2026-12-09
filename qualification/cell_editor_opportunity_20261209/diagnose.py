"""Complete only missing solver table entries and integrate unchanged editor tapes."""
from collections import Counter
from pathlib import Path
import gzip
import hashlib
import json
import resource
import sys
import time
import traceback

import study as original

ROOT=Path(__file__).resolve().parent
PLAN=json.loads((ROOT/"DIAGNOSTIC_PLAN.json").read_bytes())
COVERAGE=json.loads((ROOT/"coverage.json").read_bytes())
RAW=(ROOT/"editor-confirmation.json.gz").read_bytes()


def complete(out):
    assert hashlib.sha256(RAW).hexdigest()==PLAN["parent_confirmation_sha256"]
    assert original.np.__version__=="2.1.3"
    archived=json.loads(gzip.decompress(RAW))["measurements"]
    counters=Counter()
    out.update(counters=counters,tables=[],cases=archived["cases"],model_identities=[])
    for i,case in enumerate(archived["cases"]):
        task=original.NumericalTask(*case,counters)
        scores=task.data(2,"protected_score",256)
        table={};identities={};codes=[]
        out["tables"].append(table)
        out["model_identities"].append({"by_coordinate":codes,"digests":[]})
        for code in range(25):
            out["cursor"]=[i,code]
            fit=original.fit_trial(task,original.decode(code),counters)
            mse,score_mac,digest=original.evaluate(fit.model,scores)
            counters["new_protected_evaluations"]+=1
            counters["new_protected_mac"]+=score_mac
            table[str(code)]=[fit.adapt_mac,fit.feedback_mac,fit.feedback,mse,score_mac,digest]
            key=(fit.model.digest,fit.prediction_digest)
            if key not in identities:
                identities[key]=len(identities)
                out["model_identities"][-1]["digests"].append(key)
            codes.append(identities[key])
        assert len(table)==25
    assert len(out["tables"])==48 and counters["prior_fits"]==48
    assert counters["adapt_fits"]==counters["new_protected_evaluations"]==1200
    out.pop("cursor")
    return out["tables"]


def enumerate_editors():
    summaries=[]
    for editor in original.GRID:
        states=[]
        for target in original.GRID:
            outcomes=Counter()
            for a in range(10):
                for b in range(10):
                    for s in range(2):
                        point=original.edit(editor,target,(a,b,s))
                        outcomes[original.grid_code(point)]+=1
            assert sum(outcomes.values())==200
            states.append(list(outcomes.items()))
        summaries.append(states)
    return summaries


def bellman(tables,out):
    proposals=enumerate_editors()
    out.update(cases=[],source_edit_calls=25*25*200,strict_comparisons=0)
    starts=list(map(original.grid_code,original.STARTS))
    for table in tables:
        vals=[table[str(i)] for i in range(25)]
        work=[v[0]+v[1] for v in vals]
        loss=[v[2]+original.PRICE*w for v,w in zip(vals,work)]
        ratios=[v[3].as_integer_ratio() for v in vals]
        denom=max(d for _,d in ratios)
        terminal=[n*(denom//d) for n,d in ratios]
        record={"mse_scale":denom,"by_editor":[]}
        out["cases"].append(record)
        for states in proposals:
            m=terminal
            cost=[0]*25
            tape_count=1
            for _ in range(3):
                m_next=[];cost_next=[]
                for current,options in enumerate(states):
                    m_sum=c_sum=0
                    for candidate,freq in options:
                        successor=candidate if loss[candidate]<loss[current] else current
                        m_sum+=freq*m[successor]
                        c_sum+=freq*(tape_count*work[candidate]+cost[successor])
                        out["strict_comparisons"]+=1
                    m_next.append(m_sum);cost_next.append(c_sum)
                m,cost=m_next,cost_next
                tape_count*=200
            record["by_editor"].append([[m[s],work[s]*tape_count+cost[s]] for s in starts])
    out.update(uniform_paths=200**3,editor_codes=list(range(25)),solver_start_codes=starts,
               comparison_field="count of strict acceptance comparisons executed inside the recurrence")
    assert len(out["cases"])==48


def save(folder,name,data):
    raw=gzip.compress(json.dumps(data,sort_keys=True,separators=(",",":"),allow_nan=False).encode(),mtime=0)
    assert len(raw)<=PLAN["bounds"]["max_bytes_per_output"]
    (folder/name).write_bytes(raw)
    return [name,len(raw),hashlib.sha256(raw).hexdigest()]


def main():
    grid={"ok":False,"source_numpy":original.np.__version__,"python":sys.version}
    expectation={"ok":False}
    w=time.perf_counter_ns();c=time.process_time_ns()
    try:
        tables=complete(grid)
        grid["ok"]=True
    except Exception:
        grid["error"]=traceback.format_exc()
    grid.update(wall_ns=time.perf_counter_ns()-w,cpu_ns=time.process_time_ns()-c)
    if grid["ok"]:
        w=time.perf_counter_ns();c=time.process_time_ns()
        try:
            bellman(tables,expectation)
            expectation["ok"]=True
        except Exception:
            expectation["error"]=traceback.format_exc()
        expectation.update(wall_ns=time.perf_counter_ns()-w,cpu_ns=time.process_time_ns()-c)
    expectation["peak_rss_kib"]=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    result=[save(Path(sys.argv[1]),name,data) for name,data in zip(PLAN["bounds"]["output_files"],(grid,expectation))]
    print(json.dumps({"outputs":result,"completion":grid["ok"],"bellman":expectation["ok"]}),flush=True)
    return int(not(grid["ok"] and expectation["ok"]))

if __name__=="__main__":
    sys.exit(main())
