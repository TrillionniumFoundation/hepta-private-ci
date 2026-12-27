"""End-to-end local review with measured consumption, separate replay and real grant withdrawal."""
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
from .access import Gate, PRESENT, REVIEW, SUPPORT
from .contract import ALTER, BUDGETS, METHODS
from .model import add, total, zero
from .source import Session, inputs, target
from .stats import summary


def training(cls, db, cases, source, approve, stats):
    by_account = defaultdict(zero)
    for key, account in cases:
        for ep in source[key]:
            if ep["reward_info"]["reward"] != 1:
                stats["unsuccessful"] += 1
                continue
            s = Session(cls, db, account, ep, approve, stats)
            later = ep["messages"][s.cut:]
            returned = {msg["id"] for msg in later if msg["role"] == "tool" and not msg["error"]}
            changes = target(c for msg in later if msg["role"] == "assistant"
                             for c in msg.get("tool_calls") or [] if c["id"] in returned)
            block = by_account[account]
            for i, alternatives in s.read(range(len(s.pids))):
                old = (s.items[i][0], s.items[i][1]["item_id"])
                hit = any(t[:2] == old for t in changes)
                add(block, 0, s.fields[i][1], hit)
                stats.update(old=1, positives=int(hit))
                if hit:
                    for pos, row in enumerate(alternatives):
                        good = s.options[i][pos] in changes
                        add(block, 1, row, good)
                        stats.update(variants=1, selected=int(good))
    return by_account


@contextmanager
def client(path, ledger):
    with subprocess.Popen([sys.executable, "-B", "-m", __package__+".consumer"],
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


def intervention(gate, grants, api, ticket, viewer, fields):
    # Repeat the final approved prefix as an uncredited probe. Do not call any tools for it.
    require(len(api("quote", ticket, "G", 1, fields)) == 2, "pending")
    grant = grants["C"] if not viewer else grants[PRESENT]
    gate.withdraw(grant)
    try:
        gate.check(grants)
    except PermissionError:
        pass
    else:
        raise ValueError("stale request")
    require(api("final", ticket, []) == "denied", "unconfirmed acceptance after withdrawal")


def batch(root, path, gate, permissions, keys, first):
    begin = now()
    grants = {k: permissions[k] for k in (*keys, PRESENT)}
    review = {k: permissions[k] for k in (*keys, REVIEW)}
    approve = lambda: gate.check(grants)
    approve()
    cls, db, source, cases, tasks, stamp = inputs(root, keys+"O")
    loading = now()-begin
    log = {k: Counter() for k in keys}
    t = now()
    table = {k: training(cls, db, cases, source[k], approve, log[k]) for k in keys}
    teaching = now()-t
    support = list(dict.fromkeys(account for _, account in cases))
    methods = METHODS if first else ("G",)
    meters, spend = defaultdict(Counter), defaultdict(Counter)
    trace, responses = [], defaultdict(dict)
    labels = {task["id"]: task["evaluation_criteria"]["actions"] or [] for task in tasks}
    t = now()
    with client(path, meters) as api:
        for holdout in support:
            approve()
            fit = {k: total(block for uid, block in table[k].items() if uid != holdout) for k in keys}
            ticket = api("fit", grants, fit)
            for key, owner in cases:
                if owner != holdout:
                    continue
                outputs = {}
                for method in methods:
                    for cap in BUDGETS:
                        name = method+str(cap)
                        record = Counter()
                        tick = now()
                        if method != "N":
                            env = Session(cls, db, owner, source["O"][key][0], approve, record)
                            fields = env.fields
                        else:
                            fields = []
                        approve()
                        row, indexes = api("quote", ticket, method, cap, fields)
                        require(len(indexes) <= (cap or len(fields)), "cap")
                        options = env.read(indexes) if method != "N" else []
                        ranks, chosen = api("final", ticket, options)
                        approve()
                        if method != "N":
                            decision = env.finish(chosen)
                        else:
                            require(not chosen and not indexes, "null policy")
                            decision = Counter()
                        spend[name].update(record, elapsed_ns=now()-tick)
                        # Only the trusted evaluator and only after final approval.
                        truth = target(labels[key])
                        lawful = all(db["orders"][c["arguments"]["order_id"]]["status"] == ALTER[c["name"]]
                                     for c in labels[key] if c["name"] in ALTER)
                        winner = int(bool(truth) and lawful and decision == truth)
                        false = int(bool(decision) and not winner)
                        measure = [winner, false, int(bool(truth)), record["orders"], record["products"],
                                   sum(decision.values()), sum((truth & decision).values()), int(lawful)]
                        outputs[name] = [row, indexes, ranks, chosen, measure, sha256(encoded([fields, options])).hexdigest()]
                        responses[name][key] = measure
                trace.append(outputs)
        inference = now()-t
        require(sha256(encoded(db)).digest() == stamp, "database drift")
        gate.check(review, REVIEW)
        raw = encoded([str(root), str(path), review, keys, trace])
        tick = now()
        check = subprocess.run([sys.executable, "-B", "-m", __package__+".review"],
                               input=raw, stdout=subprocess.PIPE, check=True)
        audit = json.loads(check.stdout)
        gate.check(review, REVIEW)
        audit.update(sent=len(raw), received=len(check.stdout), elapsed_ns=now()-tick)
        require(audit["cases"] == len(cases), "audit incomplete")
        retained = sha256(encoded([[r['G'+str(b)] for b in BUDGETS] for r in trace])).digest()
        del raw, trace, fit, source, table, env
        intervention(gate, grants, api, ticket, not first, fields)
    return (dict(training=log, overhead=spend, audit=audit, traffic=meters, folds=len(support),
                 load_ns=loading, teach_ns=teaching, service_ns=inference, total_ns=now()-begin),
            responses, cases, retained)


def run(root):
    start, work = now(), cpu()
    with TemporaryDirectory() as tmp:
        path = Path(tmp)/"local"
        with closing(Gate(path, create=True)) as gate:
            grants = {t: gate.grant(SUPPORT, approved=True) for t in "GC"}
            for purpose in (PRESENT, REVIEW):
                grants[purpose] = gate.grant(purpose, approved=True)
            initial, scores, cases, old = batch(root, path, gate, grants, "GC", True)
            del grants["C"]
            rebuilt, after, check, new = batch(root, path, gate, grants, "G", False)
            require(old == new and cases == check and initial["training"]["G"] == rebuilt["training"]["G"],
                    "clean rebuilding")
            require(all(values == scores[arm] for arm, values in after.items()), "retained outcomes")
            gate.withdraw(grants["G"])
            gate.withdraw(grants[REVIEW])
            require(not gate.host._store.db.execute("SELECT 1 FROM leases").fetchone(), "active grant")
    utility = summary(cases, scores)
    usage = resource.getrusage(resource.RUSAGE_CHILDREN)
    return dict(initial=initial, rebuilt=rebuilt, utility=utility, registration=dict(
                    dropped_source=1, denied_stale=2, restored_outcomes=sum(map(len, after.values())),
                    active_end=0), elapsed_ns=now()-start, host_cpu_ns=cpu()-work,
                children_cpu_ns=round(1e9*(usage.ru_utime+usage.ru_stime)))


if __name__ == "__main__":
    print(json.dumps(run(Path(sys.argv[1])), separators=(",", ":"), sort_keys=True))
