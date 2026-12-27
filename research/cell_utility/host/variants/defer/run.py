"""Local end-to-end scoring of separately executed policies; no persistent raw examples."""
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
from ..whole.approval import Waiting
from ..source import boundary, inputs
from ..whole.service import combine, context, references, teach
from .ledger import logbook as bill, old_cost
from .service import LABELS, PATHS, play, settle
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


def withdraw(gate, grants, request, version):
    require(request("screen", version, "W", "R21", 1) == ["R21", True], "waiting probe")
    gate.withdraw(grants[PRESENT])
    try:
        gate.check_wait(grants, PRESENT)
    except PermissionError:
        pass
    else:
        raise ValueError("read after revocation")
    require(request("skip", version) == "denied", "stale approval")


def replay(root, path, gate, grants, audit):
    approve = lambda: gate.check_wait(grants, PRESENT)
    approve()
    start = now()
    cls, db, sources, cases, tasks, stamp = inputs(root, "GCO")
    labels = {t["id"]: t["evaluation_criteria"]["actions"] or [] for t in tasks}
    load = now()-start
    tick = now()
    log = {k: Counter() for k in "GC"}
    teachers = {k: teach(cls, db, cases, sources[k], approve, log[k]) for k in "GC"}
    for k in "GC":
        old_cost(cases, db, sources[k], approve, log[k])
        require(log[k]["waits"] == log[k]["cases"], "archival training wait count")
    prep = now()-tick
    charging, traffic, traces = defaultdict(Counter), defaultdict(Counter), []
    history, scores, changed = Counter(), defaultdict(dict), Counter()
    tick = now()
    with client(path, traffic) as request:
        for uid in dict.fromkeys(owner for _, owner in cases):
            approve()
            fit = {k: combine(rows, uid) for k, rows in teachers.items()}
            version = request("fit", grants, fit)
            transcript = []
            traces.append([digest(fit), transcript])
            for task, owner in cases:
                if owner != uid:
                    continue
                sample = sources["O"][task][0]
                logbook, final = {}, {}
                cell = context(db, uid, sample, approve)
                cut = boundary(sample["messages"])[0]
                pre = bill(sample["messages"], cut, approve, False)[0]
                history.update(pre)
                for label in PATHS:
                    before = now()
                    proof, value = play(cls, db, uid, sample, approve, request, version, label, cell, cut)
                    charging[label].update(elapsed_ns=now()-before, runs=1)
                    final[label] = value
                    logbook[label] = [proof]
                for tag in LABELS:
                    changed["lost."+tag] += int(final["W."+tag] != final["L."+tag])
                    changed["revised."+tag] += int(final["W."+tag] != final["A."+tag])
                    changed["rerank."+tag] += int(logbook["W."+tag][0]["slots"] != logbook["A."+tag][0]["slots"])
                # The reference becomes available to the scorer only after every submission.
                approve()
                truth, valid = references(db, labels[task])
                for label, value in final.items():
                    row = settle(logbook[label][0], value, pre, truth, valid)
                    logbook[label].append(row)
                    scores[label][task] = logbook[label]
                transcript.append([cell, pre, logbook])
        elapsed = now()-tick
        require(sha256(encoded(db)).digest() == stamp, "inventory drift")
        gate.check_wait(audit, REVIEW)
        archival = {k: {name: v for name, v in group.items() if name.startswith("archive_")}
                    for k, group in log.items()}
        raw = encoded([str(root), str(path), audit, traces, archival])
        mark = now()
        receipt = subprocess.run([sys.executable, "-B", "-m", __package__+".verify"],
                                 input=raw, stdout=subprocess.PIPE, check=True)
        meter = json.loads(receipt.stdout)
        meter.update(sent=len(raw), received=len(receipt.stdout), elapsed_ns=now()-mark)
        gate.check_wait(audit, REVIEW)
        require(meter["tasks"] == len(cases), "audit")
        del raw, teachers, traces, sources
        withdraw(gate, grants, request, version)
    measurements = dict(batches=charging, communication=traffic, audit=meter, training=log, load_ns=load,
                        teach_ns=prep, serve_ns=elapsed)
    return measurements, cases, history, scores, changed


def run(root):
    start, work = now(), cpu()
    with TemporaryDirectory() as temp:
        path = Path(temp)/"local"
        with closing(Waiting(path, create=True)) as gate:
            grants = {k: gate.grant(SUPPORT, approved=True) for k in "GC"}
            for pair in grants.values():
                gate.permit(pair, approved=True)
            review = grants.copy()
            for group, purpose in ((grants, PRESENT), (review, REVIEW)):
                group[purpose] = gate.grant(purpose, approved=True)
                gate.permit(group[purpose], approved=True)
            charges, cases, history, scores, changed = replay(root, path, gate, grants, review)
            for pair in review.values():
                gate.withdraw(pair)
            for table in ("leases", "variant_approval", "wait_scope"):
                require(not gate.host._store.db.execute("SELECT 1 FROM "+table).fetchone(), "leaked grant")
    timing = now()-start
    metrics = describe(cases, history, scores, changed)
    usage = resource.getrusage(resource.RUSAGE_CHILDREN)
    return dict(utility=metrics, usage=charges, approvals=dict(denied_after_wait=1, active_end=0),
                replay_ns=timing, total_ns=now()-start, host_cpu_ns=cpu()-work,
                children_cpu_ns=round(1e9*(usage.ru_utime+usage.ru_stime)))


if __name__ == "__main__":
    print(json.dumps(run(Path(sys.argv[1])), separators=(",", ":"), sort_keys=True))
