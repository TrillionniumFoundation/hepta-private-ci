"""Eight task-partitioned archive readers and a separate sequential correction owner."""
from contextlib import closing
from dataclasses import asdict
import os

import numpy as np

from prefix import read, root, split, task_root
from student import features
from student.fit import winner
from student.retail import Episode, check, source_tools
from withdrawal.authority import Service

from .admission import make_plan
from .blocks import (NODES, SOURCES, bucket, count, digest, pack, shard, solve_heads, stats, unpack)
from .register import panel
from .transport import PIN


def extract(archive, source, node):
    seen = {}

    def filtered(path, domain, teacher):
        check(path == archive and domain == "retail" and teacher == source, "archive binding")
        keys, episodes = read(path, domain, teacher)
        train = set(split(keys)[0])
        own = {k for k in train if bucket(k) == node}
        part = [e for e in episodes if task_root(domain, e["task_id"]) in own]
        seen.update(parsed=len(episodes), assigned=len(part), assigned_tasks=len(own))
        check(0 < len(part) == len(own) * 4 < len(episodes), "coverage")
        # Leave the full task list intact for the original split() in demonstrations().
        return keys, part

    # This process has exactly one extractor. Only replace its archive reader.
    previous = features.read
    try:
        features.read = filtered
        records = features.demonstrations(archive, source)
    finally:
        features.read = previous
    return shard(source, node, records), seen


def train_worker(wire, manifest, repo):
    request, body = wire.receive()
    node = request["slot"]
    check(not body and request["pin"] == PIN and type(node) is int and 0 <= node < NODES, "slot")
    archive = repo / "data/tau2/results/final"
    for source in SOURCES:
        (meta, data), counts = extract(archive, source, node)
        wire.send(dict(pin=PIN, meta=meta, counts=counts, pid=f"{os.getpid():010d}"), data)


def corrections(tools, db, pilot, base):
    totals = base.copy()
    weights = solve_heads(totals)
    additions = []
    for task in pilot:
        episode = Episode(tools, db, task)
        while not episode.ended:
            obs = episode.observe()
            v = features.encode(obs)
            y = winner(np.asarray(weights[obs.stage]) @ np.asarray((*v, 1), dtype=np.int64))
            if episode.step(y).startswith("wrong"):
                row = (root(["feedback", task.uid]), obs.stage, v, episode.correct)
                additions.append(row)
                totals += stats([row])
                weights = solve_heads(totals)
    block = pack(totals - base)
    return dict(rows=len(additions), records=root(additions), block=digest(block)), block


def feedback_worker(wire, manifest, repo, db_path):
    hello, empty = wire.receive()
    check(not empty and hello["pin"] == PIN, "handshake")
    issuer = hello["issuer"]
    tools, db = source_tools(repo)
    pilot = list(features.tasks(db, panel(db, repo, "feedback"), "feedback"))
    with closing(Service(db_path, make_plan(manifest), expected=issuer)) as service:
        wire.send(dict(ready=len(pilot)))
        while True:
            request, body = wire.receive()
            if request == {"stop": True} and not body:
                return
            view = service.view()
            name = {(0, 0): "combined", (0, 2): "gpt"}.get((view.generation, view.removed))
            base = digest(body)
            if not name or request != dict(pin=PIN, view=asdict(view)) or base != manifest["models"][name]["block"]:
                wire.send(dict(refused="stale base"))
                continue
            meta, delta = corrections(tools, db, pilot, unpack(body))
            check(service.view() == view, "changed during feedback")
            wire.send(dict(parent=base, meta=meta), delta)


def verify_feedback(manifest, base, response, body):
    identity = digest(pack(base))
    check(response["parent"] == identity and response["meta"] == manifest["feedback"][identity]
          and digest(body) == response["meta"]["block"], "wrong feedback lineage")
    delta = unpack(body)
    check(count(delta) == response["meta"]["rows"], "wrong feedback count")
    return delta
