"""Reopen the authority for each operation. Give each invocation a fresh Rust process."""
from collections import Counter
import json
from pathlib import Path
import sys
import tempfile
from time import perf_counter_ns

from .authority import Authority, digest, key, native, registry, require
from .stress import challenge, log, reopen


def replay(path, binary, packet, picks, errors, prior):
    model = {k: packet[k] for k in ("encoder", "weights")}
    tasks = packet["tasks"]
    reference, oracle_size = native(binary, packet, "oracle")
    plan = registry([("o4", model, []), ("gpt", model, [])])
    db = Authority.create(path, plan, binary)
    wire, ns, encodes = Counter(), Counter(), Counter()
    calls = {k: [0]*8 for k in ("serve", "replay_and_feedback")}
    cache = Counter()
    receipts = []
    snapshot_bytes = []
    stream = iter(plan)
    for i, (t, pick, err, want) in enumerate(zip(tasks, picks, errors, reference, strict=True)):
        if t["reset"]:
            name = next(stream)
        db = reopen(db)
        h, _ = db.state(name)
        op = f"event-{i}"
        start = perf_counter_ns()
        a = db.serve(h, model, op, t["bits"])
        ns["serve"] += perf_counter_ns()-start
        db = reopen(db)
        start = perf_counter_ns()
        b = db.feedback(h, model, op, t["bits"], t["labels"])
        ns["replay_and_feedback"] += perf_counter_ns()-start
        x, y = a["result"], b["result"]
        actual = dict(before=y["before"], after=y["image"]["p"], errors=y["errors"],
                      pick=y["pick"], served=x["served"])
        require(actual == want and x["served"] == y["served"] and y["pick"] == pick and
                y["errors"] == err, "mismatched service, probabilities or errors")
        h2, saved = db.state(name)
        require(saved == y["image"] and h2.sequence == h.sequence+1, "not persisted")
        receipts.append(key(actual))
        for kind, data in (("serve", a), ("replay_and_feedback", b)):
            wire[kind] += data["wire"]
            v = data["result"]
            encodes[kind] += v["encodes"]
            for j, n in enumerate(v["calls"]):
                calls[kind][j] += n
        cache.update({k: y[k] for k in ("hits", "misses", "collisions")})
        snapshot_bytes.append(b["image_bytes"])
    old = prior["work"]["Fresh/Memo"]
    require(calls["serve"] == prior["audit"]["active"] and
            calls["replay_and_feedback"] == old["evaluations"] and
            cache == dict(hits=old["hits"], misses=old["recomputed"], collisions=old["collisions"]),
            "persistent cache trajectory disagrees")
    events = log(db)
    require(len(events) == len(tasks)*2 and
            all(kind == ("feedback" if n % 2 == 0 else "service") for n, kind, _, _ in events),
            "log sequence")
    return dict(reference=key(receipts), steps=encodes["serve"], task_count=len(tasks),
                checked_probability_coordinates=12*len(tasks), events=len(events),
                sequences={name:db.state(name)[0].sequence for name in plan},
                native_invocations=2*len(tasks), cache=cache, calls=calls, encodes=encodes,
                wire_bytes=wire, excluded_oracle_wire=oracle_size, operation_ns=ns,
                snapshot_bytes=dict(peak=max(snapshot_bytes), cumulative=sum(snapshot_bytes)),
                database_bytes=path.stat().st_size)


def run(folder, source_file, binary):
    from ...run import package
    packet, meta, picks, errors = package(folder, json.loads(Path(source_file).read_bytes()))
    prior = json.loads(Path(__file__).parents[1].joinpath("results.json").read_bytes())
    packet_sha = digest(json.dumps(packet, separators=(",", ":"), allow_nan=False).encode())
    require(meta == prior["meta"] and packet_sha == prior["receipt"]["packet_sha256"] and
            key([picks, errors]) == prior["audit"]["feedback"], "prior mismatch")
    model = {k: packet[k] for k in ("encoder", "weights")}
    first = packet["tasks"][0]
    with tempfile.TemporaryDirectory() as folder:
        summary = replay(Path(folder)/"stream.sqlite", binary, packet, picks, errors, prior)
        controls = challenge(folder, binary, model, first["bits"], first["labels"])
    return dict(payload=packet_sha, model=key(model), executable=digest(Path(binary).read_bytes()),
                replay=summary, controls=controls)


if __name__ == "__main__":
    print(json.dumps(run(*sys.argv[1:]), sort_keys=True, indent=2, allow_nan=False))
