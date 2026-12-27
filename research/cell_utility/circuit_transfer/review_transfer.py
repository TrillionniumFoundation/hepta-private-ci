"""Reconcile public correctness histograms, including paired operator envelopes."""
from scan_steps import check


def wsp(f):
    first,ref = f["counts.json"],f["results.json"]
    other,paired = f["replica_counts.json"],f["replication.json"]
    check(first["revision"]==ref["revision"] and not ref["models_rerun"] and not paired["inference"])
    runs = first["runs"]
    check(runs==["unedited","p10c","p25c","p50c"])
    problems = judgments = shards = 0
    totals = {}
    for task,parts in first["tasks"].items():
        old = ref["tasks"][task]
        draws = old["samples"]//old["problems"]
        check(old["samples"]==draws*old["problems"])
        hist = []
        for part in parts:
            hist.extend(part["hist"])
            for j in range(4):
                check(sum(t[j]*t[4] for t in part["hist"])==part["stats"][j][0])
        for j,name in enumerate(runs):
            row = old["runs"][name]
            for i,metric in enumerate(("ok","cut","tokens")):
                check(sum(p["stats"][j][i] for p in parts)==row[metric])
        for j,name in enumerate(runs[1:],1):
            delta = sum((t[j]-t[0])*t[4] for t in hist)
            pair = old["pairs"][name+"-unedited"]
            check(delta==pair["delta"])
            sign = [sum(t[4] for t in hist if ((t[j]>t[0])-(t[j]<t[0]))==r) for r in (1,0,-1)]
            check(sign==pair["up_tie_down"])
        n = sum(q[4] for q in hist)
        check(n==old["problems"])
        problems += n
        judgments += 4*draws*n
        shards += len(parts)
        if task=="mmlupro1k":
            check(draws==1)
            changed = sum(q[4] for q in hist if len(set(q[:4]))>1)
            inside = max(0,changed-old["runs"]["unedited"]["cut"])
            check([inside,changed]==old["joint"]["p10c+p25c+p50c"]["changed_among_source_finished"])
            totals["mmlu"] = [changed,inside]
    check(judgments==ref["judgments"])
    totals["first"] = [len(first["tasks"]),shards,problems,judgments]
    cross = {}
    for name,row in other["tasks"].items():
        for patch,items in row["paired"].items():
            def count(fn):
                return sum(fn(a,b,c,d)*n for a,b,c,d,n in items)
            r = paired["tasks"][name][patch]
            tr = ref["tasks"][name]
            check(count(lambda *x:1)==tr["problems"])
            check([sum(i[j]*i[4] for i in items) for j in range(4)]==
                  [tr["runs"][m]["ok"] for m in ("unedited",patch)]+
                  [row["replica_stats"][m][0] for m in ("unedited",patch)])
            gains = [count(lambda a,b,c,d:b-a), count(lambda a,b,c,d:d-c)]
            check(gains==r["delta"])
            def low(a,b,c,d):
                return min(b,d)-max(a,c)
            env = [count(low),count(lambda a,b,c,d:max(b,d)-min(a,c))]
            check(env==r["operator_envelope"]["net_range"])
            check(count(lambda *x:low(*x)>0)==r["operator_envelope"]["uniform_wins"])
            check(count(lambda a,b,c,d:max(b,d)<min(a,c))==r["operator_envelope"]["uniform_losses"])
            none = count(lambda a,b,c,d:max(a,c)==0)
            keep = count(lambda a,b,c,d:low(a,b,c,d) if max(a,c) else 0)
            zero = count(lambda a,b,c,d:min(b,d) if max(a,c)==0 else 0)
            check(none==r["no_base_success_total_first_second_both"][0])
            check(keep+zero==env[0])
            cross[name+"_"+patch] = dict(delta=gains,envelope=env,zero_base_items=none,
                                          zero_base_gain=zero,remaining_gain=keep,answers=tr["samples"])
    totals["replica"] = cross
    return totals
