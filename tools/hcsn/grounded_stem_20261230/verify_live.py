"""Check the raw browser observations against the frozen protocol and reward table."""
from pathlib import Path
from collections import Counter
from hashlib import sha256
from statistics import median
import json

HERE=Path(__file__).resolve().parent


def verify():
    if not __debug__:
        raise RuntimeError("assertions must be enabled")
    summary=json.loads((HERE/"live_summary.json").read_bytes())
    for row in (HERE/"LIVE_FROZEN.sha256").read_text().splitlines():
        digest,name=row.split()
        assert sha256((HERE/name).read_bytes()).hexdigest()==digest
    assert sha256((HERE/"live_physical.py").read_bytes()).hexdigest()==summary["harness_sha256"]
    assert summary["trunk"]==json.loads((HERE/"physical_ui_results.json").read_bytes())["scales"]["0.1B"]["template_sha256"]
    panels=[(HERE/f"live_group_{i}.jsonl").read_bytes() for i in range(3)]
    assert sha256(b"".join(panels)).hexdigest()==summary["sha256"]
    tasks=(HERE/"TASKS").read_text().split()
    assert len(set(tasks))==len(tasks)==23 and summary["seeds"]==list(range(72090,72096))
    keyset={(task,s) for task in tasks for s in summary["seeds"]}
    ref={}
    for i,(mode,panel) in enumerate(zip(("base_mouse","physical_mouse","physical_touch"),panels,strict=True)):
        rows=list(map(json.loads,panel.splitlines()))
        assert len(rows)==len(keyset)
        assert {(r["task"],r["seed"]) for _,r,_ in rows}==keyset
        counts=Counter()
        roles=Counter()
        durations=[]
        error=0.
        for m,r,log in rows:
            key=(r["task"],r["seed"])
            assert m==mode and r["touch"]==(i==2) and r["mode"]=="full"
            assert r["ok"]==(r["end"]=="terminal" and r["raw"]==1)
            assert r["vm"]==len(r["steps"])<=16
            counts["ok"]+=int(r["ok"])
            counts["tasks"]+=1
            counts["vm"]+=r["vm"]
            if not i:
                ref[key]=r["steps"]
                assert not log
                continue
            counts["matched_control_path"]+=int(ref[key]==r["steps"])
            for step,(role,n,ix,err,ns) in zip(r["steps"],log,strict=True):
                assert (role,n)==(step[0],step[-1]) and 0<=ix<n<=64
                assert 0<=err<.45*7.2645e-6 and ns>0
                error=max(err,error)
                roles[role]+=1
                counts["candidates"]+=n
                durations.append(ns)
        assert dict(counts=counts,roles=roles,max_decode_error=error,
                    median_compute_ms=median(durations)/1e6 if durations else None)==summary["summary"][mode]
    return summary["sha256"]


if __name__=="__main__":
    print(verify())
