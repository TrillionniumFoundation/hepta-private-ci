"""Approved archived turns arrive one at a time. No services, new questions or business writes."""
from collections import Counter, defaultdict
from contextlib import closing, contextmanager
from hashlib import sha256
import json
from pathlib import Path
import resource
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import perf_counter_ns as now, process_time_ns as cpu

from prefix import encoded
from stream_owner import require
from ..access import PRESENT, REVIEW, SUPPORT
from ..contract import ALTER
from ..model import total
from ..run import training
from ..source import inputs, target
from .permission import Waiting
from .policy import LABELS, TYPES
from .service import author, sandbox
from .stats import describe


@contextmanager
def client(path, ledger):
    with subprocess.Popen([sys.executable, "-B", "-m", __package__+".worker"],
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE) as child:
        def exchange(*args):
            raw = encoded(args)+b"\n"
            t = now()
            child.stdin.write(raw)
            child.stdin.flush()
            reply = child.stdout.readline()
            ledger[args[0]].update(sent=len(raw), received=len(reply), count=1, elapsed_ns=now()-t)
            return json.loads(reply)
        try:
            require(exchange("start", str(path)) is True, "receiver")
            yield exchange
            require(exchange("close") is True and child.wait(timeout=30) == 0, "close")
        finally:
            if child.poll() is None:
                child.stdin.close()
                child.wait(timeout=30)


def digest(value):
    return sha256(encoded(value)).hexdigest()


def revoke(gate, grants, api, ticket):
    """One extra synthetic pending service for a real local withdrawal, no scored episodes."""
    row = [1]+[0]*10
    require(api("open", ticket, "R", [[0, row]]) == [0], "initial")
    result = api("tick", ticket, 0, [[[0, row]], [[0, [row]]]])
    require(result["R1"][1] is True, "wait")
    gate.withdraw(grants[PRESENT])
    try:
        gate.check_wait(grants, PRESENT)
    except PermissionError:
        pass
    else:
        raise ValueError("revoked authorization")
    require(api("tick", ticket, 1, None) == "denied", "stale accept")


def evaluate(calls, db, records, proposals):
    truth = target(calls)
    valid = all(db["orders"][c["arguments"]["order_id"]]["status"] == ALTER[c["name"]]
                for c in calls if c["name"] in ALTER)
    data = {"N": [0, 0, int(bool(truth)), 0, 0, 0, 0, 0, int(valid), 0]}
    for name in LABELS:
        key = "R" if name[0] in "DF" else name[0]
        log, present = records[key]
        decision, waited, missed = proposals[name]
        a = int(bool(truth) and valid and decision == truth)
        b = int(bool(decision) and not a)
        cents = 100*(a-b)-log["orders"]-log["products"]-waited-2*missed
        data[name] = [a, b, int(bool(truth)), log["orders"], log["products"], waited, missed,
                      present, int(valid), cents]
    return data


def replay(root, path, gate, grants, audit):
    approve = lambda: gate.check_wait(grants, PRESENT)
    approve()
    begin = now()
    cls, db, source, cases, tasks, stamp = inputs(root, "GCO")
    loading = now()-begin
    log = {k: Counter() for k in "GC"}
    tick = now()
    table = {k: training(cls, db, cases, source[k], approve, log[k]) for k in "GC"}
    teaching = now()-tick
    support = list(dict.fromkeys(uid for _, uid in cases))
    meters, cost, trace, scores = defaultdict(Counter), defaultdict(Counter), [], defaultdict(dict)
    labels = {task["id"]: task["evaluation_criteria"]["actions"] or [] for task in tasks}
    start = now()
    with client(path, meters) as api:
        for held in support:
            approve()
            fit = {k: total(block for uid, block in per.items() if uid != held) for k, per in table.items()}
            ticket = api("fit", grants, fit)
            for key, who in cases:
                if who != held:
                    continue
                proof, records, positions = {}, {}, {}
                for method in TYPES:
                    tick, reads = now(), Counter()
                    env, turns = sandbox(cls, db, who, source["O"][key][0], approve, reads)
                    proof[method], sent, eligible = author(env, method, ticket, turns, api, digest)
                    require(not positions.keys() & sent.keys(), "branch overlap")
                    positions.update(sent)
                    records[method] = (reads, eligible)
                    cost[method].update(reads, elapsed_ns=now()-tick)
                    del env, turns
                approve()
                require(set(positions) == set(LABELS), "incomplete")
                outcomes = evaluate(labels[key], db, records, positions)
                trace.append([proof, outcomes])
                for tag, row in outcomes.items():
                    scores[tag][key] = row
        elapsed = now()-start
        require(sha256(encoded(db)).digest() == stamp, "database drift")
        gate.check_wait(audit, REVIEW)
        raw = encoded([str(root), str(path), audit, trace])
        tick = now()
        result = subprocess.run([sys.executable, "-B", "-m", __package__+".verify"],
                                input=raw, stdout=subprocess.PIPE, check=True)
        receipt = json.loads(result.stdout)
        gate.check_wait(audit, REVIEW)
        require(receipt["cases"] == len(cases), "scope")
        receipt.update(sent=len(raw), received=len(result.stdout), elapsed_ns=now()-tick)
        del trace, raw, table, source
        revoke(gate, grants, api, ticket)
    measurements = dict(inventory=cost, communication=meters, audit=receipt, training=log,
                        load_ns=loading, teach_ns=teaching, serve_ns=elapsed)
    return measurements, cases, scores


def run(root):
    start, work = now(), cpu()
    with TemporaryDirectory() as temp:
        path = Path(temp)/"local"
        with closing(Waiting(path, create=True)) as gate:
            grants = {k: gate.grant(SUPPORT, approved=True) for k in "GC"}
            review = grants.copy()
            for group, purpose in ((grants, PRESENT), (review, REVIEW)):
                group[purpose] = gate.grant(purpose, approved=True)
                gate.permit(group[purpose], approved=True)
            charges, cases, scores = replay(root, path, gate, grants, review)
            for pair in review.values():
                gate.withdraw(pair)
            for table in ("leases", "variant_approval", "wait_scope"):
                require(not gate.host._store.db.execute("SELECT 1 FROM "+table).fetchone(), "leaked grant")
    timing = now()-start
    metrics = describe(cases, scores)
    usage = resource.getrusage(resource.RUSAGE_CHILDREN)
    return dict(utility=metrics, usage=charges, approvals=dict(denied_after_wait=1, active_end=0),
                replay_ns=timing, total_ns=now()-start, host_cpu_ns=cpu()-work,
                children_cpu_ns=round(1e9*(usage.ru_utime+usage.ru_stime)))


if __name__ == "__main__":
    print(json.dumps(run(Path(sys.argv[1])), separators=(",", ":"), sort_keys=True))
