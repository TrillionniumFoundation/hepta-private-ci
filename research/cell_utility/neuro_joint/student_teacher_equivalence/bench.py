"""Compare exact cache conditions under the same twenty independent withdrawals."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys
from time import perf_counter

from ..student_teacher_withdraw import bench as old
from . import classes as q

m,check = q.m,old.check
HERE = Path(__file__).parent
FILES = ("PLAN.md","BOUND.md","bench.py","classes.py","test_classes.py",
         "../student_teacher_withdraw/cell.py","../student_teacher_withdraw/bench.py",
         "../student_teacher_withdraw/results.json","../student_batches/selector.py",
         "../student_teacher_calibrated/router.py","../student_teacher_stream/ledger.py")
MODES = ("all","rule","universal","private")


def advertisements(devices,cache,common):
    costs = Counter()
    tables = {}
    for slot,(device,ticket) in devices.items():
        raw = q.send(device,ticket,common,approved=True)
        states = [key for key,_ in cache[slot][0]]
        table = q.receive(raw,ticket,states,common)
        check(table==q.private(device,ticket,approved=True))
        costs["rows"] += sum(1 for _ in q.rows(device))
        costs["states"] += len(table)
        costs["bytes"] += len(raw)
        costs["changed"] += sum(v!=common[q.coarse(k)] for k,v in table.items())
        tables[slot] = table
    return tables,costs


def branch(devices,cache,target,common,tables,sizes):
    totals = {k:Counter() for k in MODES}
    for slot,(device,ticket) in devices.items():
        request,truth,_ = target[slot]
        old_answer = cache[slot]
        unchanged = q.observed_equal(device,old_answer[0],request)
        last = False
        for mode in MODES:
            stats = totals[mode]
            if mode=="all":
                new,same = target[slot],False
            else:
                table = tables[slot] if mode=="private" else None
                public = common if mode in ("universal","private") else None
                new,same = q.refresh(device,ticket,old_answer,request,public,table)
            check(new==target[slot] and (not last or same))
            if mode=="private":
                check(same==unchanged)
            if same:
                check(unchanged)
                stats["reused"] += 1
            else:
                stats["contacts"] += 1
                stats["rows_recomputed"] += sizes[slot]
                req,res = m.payload(slot,request,truth)
                stats["bytes"] += req+res
                stats["group_changed"] += int(old_answer[1]!=truth)
            if mode!="all":
                stats["state_comparisons"] += len(request)
            last = same
    return totals


def run(repo):
    stopwatch = perf_counter()
    common,proof = q.universal()
    longer = q.verify_longer(common)
    print(f"enumeration plus long check {perf_counter()-stopwatch:.3f}s",file=sys.stderr)
    devices,packets,_,cold,_ = old.collect(repo)
    sizes = {i:sum(1 for _ in q.rows(d)) for i,(d,_) in devices.items()}
    initial = old.new_bank(packets)
    cache,_ = m.assemble(initial,devices,{})
    cold.compare(initial,cache)
    tables,costs = advertisements(devices,cache,common)
    total = {k:Counter() for k in MODES}
    for i in sorted(devices):
        bank = old.new_bank(packets)
        bank.withdraw([k for k in packets if k[0]==i])
        survivors = {k:v for k,v in devices.items() if k!=i}
        answers,amount = m.assemble(bank,survivors,{})
        cold.compare(bank,answers)
        results = branch(survivors,cache,answers,common,tables,sizes)
        check(results["all"]["contacts"]==amount["contacts"]==19)
        for mode,v in results.items():
            v["branches_with_contact"] += int(v["contacts"]>0)
            total[mode].update(v)
        print(f"verified {total['all']['branches_with_contact']} branches",file=sys.stderr,flush=True)
    baseline = json.loads((old.HERE/"results.json").read_bytes())["withdrawal"]
    check(total["all"]["bytes"]==baseline["all_requests"]+baseline["all_replies"] and
          total["rule"]["bytes"]==baseline["requests"]+baseline["replies"] and
          total["rule"]["contacts"]==baseline["contacts"])
    for item in total.values():
        check(item["group_changed"]==baseline["changed"])
        check(item["contacts"]+item["reused"]==380)
    for d,ticket in devices.values():
        d.revoke(ticket)
    tables.clear()
    cache.clear()
    initial.withdraw(list(packets))
    check(not initial.active and not initial.allowed and not initial.values)
    saved = total["universal"]["bytes"]-total["private"]["bytes"]
    print(f"total with cold controls {perf_counter()-stopwatch:.3f}s",file=sys.stderr)
    return dict(proof=dict(proof),validation=dict(longer),classes=common,approvals=len(devices),
                optional_disclosure=costs,protocols=total,fold_sets=len(cold.memo),
                optional_net_saved_over_20=saved-costs["bytes"],
                optional_break_even_repeated_mean=None if not saved else (20*costs["bytes"]+saved-1)//saved,
                files={k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES})


if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1])),sort_keys=True,indent=2))
