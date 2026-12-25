"""Authenticated-by-assumption local rehearsal on an already exposed simulation panel."""
import argparse
from collections import Counter
from contextlib import ExitStack, closing
from dataclasses import asdict
import json
from pathlib import Path
import tempfile

from prefix import root
from student.retail import check
from withdrawal.authority import Service

from .admission import make_plan, package
from .blocks import Assembly, NODES, SOURCES, count, digest, pack, solve_heads
from .consumer import consumer_worker
from .transport import Peer, PIN, registration, traffic
from .workers import feedback_worker, train_worker, verify_feedback


def numerical(manifest, name, block):
    model = solve_heads(block)
    check(manifest["models"][name] == dict(rows=count(block), heads=root(model), block=digest(pack(block))),
          "registered model mismatch")
    return model


def reject(reason, fn, *args):
    try:
        fn(*args)
    except ValueError as exc:
        check(str(exc) == reason, "unexpected rejection")
        return
    raise AssertionError("accepted invalid input")


def extract_all(manifest, repo, assembly):
    reports, pids, bus = [], set(), Counter()
    with ExitStack() as stack:
        clients = [stack.enter_context(closing(Peer(train_worker, repo))) for _ in range(NODES)]
        for node, client in enumerate(clients):
            client.send(dict(pin=PIN, slot=node))
        for node, client in enumerate(clients):
            checks = {}
            for name in SOURCES:
                msg, body = client.receive()
                pids.add(msg["pid"])
                meta = msg["meta"]
                check(int(msg["pid"]) == client.process.pid and meta["source"] == name, "origin")
                checks[name] = msg["counts"]
                check(assembly.ingest(node, msg["pin"], meta, body), "duplicate")
                check(not assembly.ingest(node, msg["pin"], meta, body), "recounted")
            reports.append(checks)
            bus.update(client.traffic)
    check(len(pids) == NODES, "missing processes")
    # Inject malformed envelopes into the local collector, not the wire.
    reject("slot identity", assembly.ingest, node, "old", meta, body)
    reject("slot identity", assembly.ingest, node, PIN, meta, body[:-1])
    return (node, PIN, meta, body), dict(processes=len(pids), coverage=reports), bus


def consume(consumer, packet, reason=None):
    consumer.send(*packet)
    meta, body = consumer.receive()
    check(not body, "unexpected payload")
    if reason is not None:
        check(meta == {"refused": reason}, "expected rejection")
        return {}
    return meta["accepted"]


def study(repo, binary, directory):
    manifest = registration()
    assembly = Assembly(manifest)
    replay, audit, training_bus = extract_all(manifest, repo, assembly)
    joint = assembly.aggregate()
    numerical(manifest, "combined", joint)
    path = directory / "admissions.db"
    scores = {}
    with closing(Service(path, make_plan(manifest), initialize=True)) as service, \
            closing(Peer(feedback_worker, repo, path)) as owner, \
            closing(Peer(consumer_worker, repo, path, binary)) as consumer:
        old = service.view()
        for peer in (owner, consumer):
            peer.send(dict(pin=PIN, issuer=old.issuer))
        check(owner.receive() == (dict(ready=1078), b""), "feedback inventory")
        check(consumer.receive() == (dict(ready=2156), b""), "development inventory")

        owner.send(dict(pin=PIN, view=asdict(old)), pack(joint))
        historical = owner.receive()
        additions = verify_feedback(manifest, joint, *historical)
        corrected = numerical(manifest, "corrected", joint + additions)
        # Pre-removal offline control. It deliberately bypasses lineage checks.
        gpt_base = sum(block for (src, _), block in assembly.parts.items() if src == "gpt")
        wrong = numerical(manifest, "retain_old", gpt_base + additions)
        original = package(dict(corrected=corrected, retain_old=wrong), old, 1)
        scores.update(consume(consumer, original))
        consume(consumer, original, "replay")

        current = service.update(old, "claude")
        assembly.withdraw("claude")
        reject("withdrawn slot", assembly.ingest, *replay)
        gpt = assembly.aggregate()
        check(pack(gpt) == pack(gpt_base), "source removal")
        base = numerical(manifest, "gpt", gpt)
        reject("wrong feedback lineage", verify_feedback, manifest, gpt, *historical)
        consume(consumer, original, "old view")
        consume(consumer, package(dict(corrected=corrected, retain_old=wrong), current, 2),
                "wrong dependency")
        consume(consumer, package(dict(gpt=wrong), current, 2), "wrong coefficients")
        snapshot = package(dict(gpt=base), current, 2)
        scores.update(consume(consumer, snapshot))

        owner.send(dict(pin=PIN, view=asdict(old)), pack(gpt))
        check(owner.receive() == (dict(refused="stale base"), b""), "feedback accepted old view")
        owner.send(dict(pin=PIN, view=asdict(current)), pack(gpt))
        new = verify_feedback(manifest, gpt, *owner.receive())
        rebuilt = numerical(manifest, "reconstructed", gpt + new)
        later = service.update(current, "advance")
        check(later.removed == 2, "removal inheritance")
        consume(consumer, snapshot, "old view")
        scores.update(consume(consumer, package(dict(reconstructed=rebuilt), later, 3)))
        owner.send(dict(stop=True))
        consumer.send(dict(stop=True))
        audit_log = service.db.execute("SELECT nonce,revision FROM admissions ORDER BY nonce").fetchall()
        check(audit_log == [(i, i // 2 - 1) for i in range(2, 8)], "unexpected admissions")
        ledger = dict(archive=traffic(training_bus), feedback=traffic(owner.traffic),
                      consumer=traffic(consumer.traffic))
    rust = sum((Counter(s["rust"]) for s in scores.values()), Counter())
    ipc = sum(t["bytes"] for t in ledger.values())
    return dict(pin=PIN, split="A", workers=audit, results=scores,
                rows=dict(combined=count(joint), gpt=count(gpt), old_corrections=count(additions),
                          new_corrections=count(new)), checks=dict(admissions=audit_log,
                          collector_refusals=["old manifest", "truncated", "withdrawn", "old feedback"],
                          feedback_refusals=["old view"],
                          consumer_refusals=["replay", "old view", "wrong dependency",
                                             "wrong coefficients", "old generation"]),
                costs=dict(links=ledger, socket_bytes=ipc, rust=dict(rust),
                           application_bytes=ipc + rust["request"] + rust["response"]))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tau_root", type=Path)
    parser.add_argument("binary", type=Path)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as directory:
        report = study(args.tau_root, args.binary, Path(directory))
    print(json.dumps(report, indent=2, sort_keys=True))
