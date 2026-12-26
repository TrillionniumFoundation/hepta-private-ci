"""Compare the release instant, endpoint histories and bytes under R9 and no barriers."""
from contextlib import contextmanager
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from time import perf_counter_ns as wall

import numpy as np

from .......data import require
from ..... import fit
from .....context.explore import pack
from .....factors.training import summarize
from ....learn import initial, coverage
from ....service import Ordinary, order
from ....train import N, CACHE, stats
from ....sync.codec import send, receive
from ....sync.prices import summary
from ....sync.stop.client import COUNTERS, AUDIT
from ....sync.stop.relay import exchange, postrun
from ...reserve.train import Capture, Independent, SCHEDULES, target
from ...train import check_tables

HERE = Path(__file__).resolve().parent
RULES = [r for r in SCHEDULES if r.label in ("P3", "R9")]


def local(client):
    """The endpoint never asks for a reply. All remaining work stays independent."""
    client.goal = 256
    client.advance(41, 41)
    ready = coverage(client.live) == 256
    client.stats["sent"] = send(client.writer, "F", initial(), client.live, ready)
    if len(client.records) < len(client.indices):
        client.advance(41, 41)
    client.checksum.update(pack(client.live))
    client.audit()


def endpoint(repo, side):
    service = Ordinary(repo)
    for r in range(N):
        ids = order(r).reshape(2, 41)[side]
        for rule in RULES:
            client = Independent(service, ids, sys.stdin.buffer, sys.stdout.buffer)
            client.goal = target(rule.label)
            client.run(rule)
            client.audit()
            sys.stdout.buffer.write(bytes([client.lengths[0]]))
            sys.stdout.buffer.flush()
        require(rule.label == "R9", "paired baseline")
        node = Independent(service, ids, None, sys.stdout.buffer)
        local(node)
        require(node.records == client.records, "all endpoint handovers, actions and results")
    sys.stdout.buffer.write(CACHE.pack(*service.cache()))
    sys.stdout.buffer.flush()


@contextmanager
def workers(repo):
    pair = []
    try:
        for side in range(2):
            p = subprocess.Popen([sys.executable, "-B", "-m",
                                  "generation.lexical.repair.handoff.cell.sdk.resume.train",
                                  "endpoint", str(repo), str(side)],
                                 stdin=subprocess.PIPE, stdout=subprocess.PIPE)
            pair.append(p)
            p.stdout = Capture(p.stdout)
        yield pair
    finally:
        for p in pair:
            p.stdin.close()
        codes = [p.wait() for p in pair]
        for p in pair:
            p.stdout.pipe.close()
        require(codes == [0, 0], "local reconstruction")


def independent_run(pair, baseline, templates):
    times, first = [], []
    state = dict.fromkeys(COUNTERS, 0)
    for i, p in enumerate(pair):
        p.stdout.reset()
        live, ready, size = receive(p.stdout, "F", initial())
        require(ready and coverage(live) == 256, "release only on independent certification")
        raw = AUDIT.unpack(p.stdout.read(AUDIT.size))
        own = dict(zip(COUNTERS, raw))
        lengths = raw[len(COUNTERS):-1]
        times.append(sum(lengths))
        first.append(lengths[0])
        require(size == own["sent"] == 22 and not own["received"] and not own["waits"],
                "one upload and no reply")
        require(first[i] == baseline[f"prefix_{i}"] and np.array_equal(live, templates[i])
                and sha256(pack(live)).digest() == raw[-1], "same prefix, model and tail")
        for key in COUNTERS:
            state[key] += own[key]
    require(times == [41, 41] and np.array_equal(templates[0] & templates[1], templates[2]),
            "both local histories complete and ready to merge")
    for key in COUNTERS[:-3]:
        require(state[key] == baseline[key], "same teaching and complete success")
    return dict(teacher=state["teacher"], passed=state["passed"], drift=state["drift"],
                requests=6*sum(times)+state["teacher_writes"]+state["student_writes"],
                release=max(first), wait_steps_saved=baseline["steps"]-max(times),
                bytes_saved=baseline["bytes"]-state["sent"], steps=max(times),
                sent=state["sent"], received=state["received"], waits=state["waits"])


def prepare(repo, binary):
    start = wall()
    models, costs, solo = {}, {}, []
    proof = sha256()
    with workers(repo) as pair:
        for _ in range(N):
            for rule in RULES:
                for p in pair:
                    p.stdout.reset()
                row, _, final, checks = exchange(pair, rule.stop)
                postrun(pair, row, checks)
                masks = (pair[0].stdout.first, pair[1].stdout.first, final)
                for i, p in enumerate(pair):
                    row[f"prefix_{i}"] = p.stdout.read(1)[0]
                    row[f"coverage_{i}"] = coverage(masks[i])
                row["misses"] = sum(row[f"coverage_{i}"] < target(rule.label) for i in range(2))
                costs.setdefault(rule.label, []).append(row)
                models.setdefault(rule.label, []).append(masks)
                for mask in masks:
                    proof.update(pack(mask))
            solo.append(independent_run(pair, row, masks))
        cache = [stats(CACHE.unpack(p.stdout.read(CACHE.size))) for p in pair]
    mid = wall()
    prior = json.loads((HERE.parent.parent/"reserve"/"lock.json").read_text())
    require(cache == prior["cache"], "same ordinary services")
    for key, group in costs.items():
        require(summary(group) == prior["runs"][key] and
                check_tables(binary, models[key]) == prior["truth"][key], "same inputs and native tables")
    report = dict(paired=N, digest=proof.hexdigest(), cache=cache,
                  L9={k: summarize([r[k] for r in solo]) for k in solo[0]},
                  audit_bytes=2*N*(3*AUDIT.size+2)+2*CACHE.size,
                  model_bytes=sum(r["bytes"] for rows in costs.values() for r in rows)
                  +sum(row["sent"] for row in solo))
    times = dict(service_ns=mid-start, tables_ns=wall()-mid)
    return report, times, {k: v[0] for k, v in models.items()}


if __name__ == "__main__":
    if sys.argv[1] == "endpoint":
        endpoint(Path(sys.argv[2]), int(sys.argv[3]))
    else:
        report, timing, _ = prepare(Path(sys.argv[1]), Path(sys.argv[2]))
        print(json.dumps(timing, indent=2, sort_keys=True), file=sys.stderr)
        fit.emit(report)
