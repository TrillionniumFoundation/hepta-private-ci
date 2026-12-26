"""Post-close validation against the earlier trajectory without opening scored outcomes."""
from ..direct_flight.simulator import check, digest
from ..direct_flight_stream.state import DAYS, schedule, transition


def verify(world, rows, old, mode):
    check(len(rows) == 8 and all(len(v["steps"]) == 576 for v in rows), "eight complete traces")
    # Stable sort by group preserves the two canonical directions of each group.
    merged = sorted([x for r in rows for x in r["initial"]], key=lambda t: t[0])
    initial = [record for _, record in merged]
    setup = old["setup"]
    table = rows[0]["initial_state"]
    check(digest(initial) == setup["digest"] and len(initial) == 252 and
          sum(a[3] for a in initial) == setup["scans"], "training observations")
    check(all(r["initial_state"] == table for r in rows) and
          digest(table.hex()) == setup["table"], "training state")
    scans = 0
    days = {}
    for j, day in enumerate(DAYS):
        tasks = schedule(world.held, day)
        seen, selected, states = {}, [], []
        for block in range(48):
            entries = [r["steps"][48*j+block] for r in rows]
            reports = [x[1] for x in entries]
            for i, (record, _, _) in enumerate(entries):
                selected.append([vars(tasks[8*block+i])]+record)
                scans += record[3]
            table, seen, add, remove = transition(table, seen, reports)
            check(all(e[2] == table for e in entries), "same state on all recipients")
            states.append([table.hex(), add, remove, reports])
        days[day] = [digest(selected), digest(states)]
        check(days[day] == [old["days"][day][k] for k in ("selected_trace", "states")],
              "trace and evidence replay")
    check(scans == old["counts"]["scans"], "internal work")
    ledgers, sent = [], 0
    for i, child in enumerate(rows[1:], 1):
        up, down = child["links"][0], rows[0]["links"][i]
        for a, b in ((up, down), (down, up)):
            check(a["sent"] == b["received"] == a["headers"]+a["bodies"]+a["receipts"],
                  "byte totals")
            check(a["proposed"] == a["confirmed"] == b["applied"], "confirmed messages")
            sent += a["sent"]
        check(up["confirmed"] == 577 and down["confirmed"] == 579, "open, warm, online, close")
        ledgers.append(dict(peer=up, root=down))
    check((mode == "original" and sent == 896204) or (mode == "short" and sent == 243020)
          or (mode == "delta" and 43400 <= sent <= 50268), "frame bounds")
    return dict(selected=4608, initialization=252, scans=scans+setup["scans"],
                reference=digest(days), wire=sent, ledger=ledgers,
                peak_evidence_bytes=[2*r["max_evidence"] for r in rows], decision_bytes=48)


def timing(records, summary):
    times = [r["times"] for r in records]
    root = times[0]
    total_cpu = summary["closed"][1]+sum(t["complete"][1] for t in times[1:])
    phases = {}
    for detail in times:
        for key in ("initial_phases", "phases"):
            for name, values in detail[key].items():
                group = phases.setdefault(key, {})
                group[name] = group.get(name, 0)+values[1]
    observed = sorted(root["rounds"])
    steady = root["served"][0]-root["initialized"][0]
    stage = ("startup", "ready", "initialized", "served", "complete")
    return dict(summary=summary, measured_cpu=total_cpu, phase_cpu=phases,
                workers=[{k: t[k] for k in stage} for t in times],
                steady_ns=steady, selected_per_s=4608*1e9/steady,
                cold_per_s=4608*1e9/summary["closed"][0],
                coordinator_round_ns=dict(p50=observed[287], p95=observed[547], peak=observed[-1]))
