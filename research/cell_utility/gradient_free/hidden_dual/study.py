"""Two independent durable nodes. No model enters the executor or leaves the measurement fixture."""
import argparse
from pathlib import Path
import sys
import tempfile
from time import perf_counter_ns as clock

import numpy as np
from threadpoolctl import threadpool_limits

from .. import clinc as c
from ..hidden_action import broker
from ..hidden_pressure.load import summarize
from ..hidden_reference import audit
from ..hidden_row import study as rows
from . import relay

HERE = Path(__file__).parent
FILES = ("PLAN.md", "study.py", "relay.py", "node.py", "../hidden_hot/wire.py",
         "../hidden_action/broker.py", "../hidden_action/results.json", "../hidden_row/study.py",
         "../hidden_reference/audit.py", "../hidden_pressure/load.py")


def prepare(repo):
    data, geo, projected, sizes, _ = rows.fixture(repo)
    snapshots = rows.simulate(geo, data, sizes, 11, projected, "int12")
    panels = audit.panels(data, repo)
    x = geo.mapping.transform(geo.project(panels["known"][0][:16]+panels["novel"][0][:16])).astype("<f8")
    plans, reference = [], []
    for head, _, _ in snapshots:
        raw = head.astype("<f8").tobytes()
        plans.append([broker.pick(row.tobytes(), raw) for row in x])
        reference.append([int(np.argmax(row @ head)) for row in x])
    relay.check(len(plans) == 9 and plans == reference)
    return plans, reference


def storage(folder):
    return {role: (folder/(role+".db")).stat().st_size for role in ("registry", "executor")}


def measure(folder, choices, reference, strict):
    start = clock()
    actions, commits, issuing, controls, acceptance, total = [], [], [], [], [], []
    with relay.linked(folder, choices, strict) as pair:
        pair.live(1)
        boot = relay.ms(start)
        initial = storage(folder)
        app_bytes = control_bytes = action_calls = controls_calls = 0
        for n in range(1, 9):
            for slot in range(32):
                ref = f"{n}-{slot}"
                sent, calls = pair.sent, pair.calls
                start = clock()
                work = relay.deliver(pair, ref, n, slot)
                issued = clock()
                answer = pair.exe(work)
                end = clock()
                issuing.append((issued-start)/1e6)
                commits.append((end-issued)/1e6)
                actions.append((end-start)/1e6)
                app_bytes += pair.sent-sent
                action_calls += pair.calls-calls
                relay.check(answer == dict(status="applied", epoch=n))
                relay.audit(pair, ref, [n, reference[n-1][slot]])
            sent, calls = pair.sent, pair.calls
            start = clock()
            stage = pair.reg(dict(op="begin", old=n))
            recorded = clock()
            stopped = None
            if strict:
                relay.check(stage["phase"] == "waiting")
                ack = pair.exe(stage["dispatch"])
                stopped = clock()
                stage = pair.reg(ack)
            relay.check(stage["phase"] == "accepted" and stage["epoch"] == n+1)
            accepted = clock()
            ack = pair.exe(stage["dispatch"])
            if not strict:
                stopped = clock()
            relay.check(pair.reg(ack)["phase"] == "live")
            end = clock()
            control_bytes += pair.sent-sent
            controls_calls += pair.calls-calls
            controls.append(dict(request_ms=(recorded-start)/1e6, stop_ms=(stopped-start)/1e6,
                                 acceptance_ms=(accepted-start)/1e6, restored_ms=(end-start)/1e6))
            acceptance.append((accepted-start)/1e6)
            total.append((end-start)/1e6)
            pair.live(n+1)
        check = pair.exe(dict(op="inspect"))
        relay.check(check["effects"] == check["tickets"] == 256)
        final = storage(folder)
        peaks = [pair.reg(dict(op="inspect"))["peak_kib"], check["peak_kib"]]
    return dict(boot_ms=boot, initial_bytes=initial, final_bytes=final, process_peaks_kib=peaks,
                action_bytes=app_bytes, action_calls=action_calls, control_bytes=control_bytes,
                control_calls=controls_calls, prepare_ms=summarize(issuing), commit_ms=summarize(commits),
                complete_ms=summarize(actions), acceptance_ms=summarize(acceptance),
                restore_ms=summarize(total), timing=controls, verified=256, wrong=0)


def execute(repo):
    start = clock()
    choices, reference = prepare(repo)
    report = dict(preparation_ms=relay.ms(start))
    with tempfile.TemporaryDirectory(prefix="paired-effects-") as temp:
        root = Path(temp)
        for name, strict in (("early", False), ("confirmed", True)):
            print("Connectivity and timing", name, file=sys.stderr)
            lost = relay.lost_link(root/(name+"-lost"), choices, strict)
            report[name] = dict(offline=lost, metrics=measure(root/name, choices, reference, strict))
        print("Testing five durable handoffs and three action exits", file=sys.stderr)
        report["handoff"] = [relay.points(root/str(i), choices, i) for i in range(5)]
        report["outcomes"] = relay.effects(root/"effects", choices)
        report["store_sum_bytes"] = sum(f.stat().st_size for f in root.rglob("*.db"))
    memory = relay.footprint()
    memory["upper_bytes"] = 1024*(memory["parent_kib"]+2*memory["max_child_kib"])
    relay.check(memory["upper_bytes"] < 700_000_000)
    return dict(report, memory=memory, total_ms=relay.ms(start),
                sources={name: c.digest((HERE/name).read_bytes()) for name in FILES})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repo")
    with threadpool_limits(limits=1):
        print(c.canonical(execute(parser.parse_args().repo)).decode())
