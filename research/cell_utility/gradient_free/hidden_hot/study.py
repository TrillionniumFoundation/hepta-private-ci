"""Compare full cold verification, separated cold and hot service, and interruption recovery."""
import argparse
import sys
import base64
from contextlib import contextmanager
import json
from pathlib import Path
import resource
import shutil
import tempfile
from time import perf_counter_ns

import numpy as np
from threadpoolctl import threadpool_limits

from .. import clinc as c
from ..hidden_durable import fixture, durable as d
from ..hidden_kernel import calibrate as cal
from ..hidden_reference import audit
from ..hidden_row import study as rows
from . import wire, service

HERE = Path(__file__).parent
FILES = ("PLAN.md", "study.py", "wire.py", "participant.py", "service.py",
         "../hidden_durable/durable.py", "../hidden_durable/fixture.py", "../hidden_durable/model.py",
         "../hidden_reference/ledger.py", "../hidden_shares/shares.py", "../hidden_row/results.json")


def separate(root, branch):
    model, gate, homes = branch/"coordinator", branch/"witness", branch/"participants"
    model.mkdir(parents=True)
    gate.mkdir()
    shutil.copyfile(root/"model.db", model/"model.db")
    for item in ("gate.db", "writer.lock"):
        shutil.copyfile(root/item, gate/item)
    for actor in range(4):
        target = homes/str(actor)
        target.mkdir(parents=True)
        shutil.copyfile(root/f"local{actor}.db", target/f"local{actor}.db")
    return service.initialize(model, gate)


def start(branch):
    return wire.Peer("service", branch/"coordinator", branch/"witness", branch/"participants")


@contextmanager
def offline(branch, actors):
    home = branch/"participants"
    for actor in actors:
        (home/str(actor)).rename(home/f"offline-{actor}")
    try:
        yield
    finally:
        for actor in actors:
            (home/f"offline-{actor}").rename(home/str(actor))


def query(geo, version):
    return dict(operation="read", version=version, basis=geo.identity)


def request(peer, doc, expected):
    mark = perf_counter_ns()
    result, blob, amount = peer.request(doc)
    result.update(wall_ms=cal.duration(mark), external_bytes=amount)
    if result["status"] != expected:
        raise RuntimeError("unexpected service status", result["status"], expected, doc["operation"])
    return result, blob


def once(branch, doc, expected):
    mark = perf_counter_ns()
    peer = start(branch)
    try:
        result, blob = request(peer, doc, expected)
    finally:
        status = peer.close()
    if status:
        raise RuntimeError("unclean shutdown")
    result.update(wall_ms=cal.duration(mark))
    return result, blob


def verify(result, body, reference):
    head = np.frombuffer(body, "<f8").reshape(-1, 10)
    same = result.pop("digest") == reference[1].hex()
    gap = float(np.abs(head-reference[0]).max())
    if not same or gap >= 1e-7:
        raise ArithmeticError("unverified update")
    result.update(same=same, gap=gap)
    return head


def full(branch, geo, commands, references):
    records, heads = [], []
    for j, command in enumerate(commands, 1):
        action = fixture.call(branch, command, "published")
        result = fixture.call(branch, query(geo, j+1), "ready")
        heads.append(verify(result, base64.b64decode(result.pop("head")), references[j]))
        records.append(dict(submit=action, read=result))
    return dict(records=records), heads


def isolated(branch, geo, commands, references, hot):
    records, heads = [], []
    report = dict(records=records)
    mark = perf_counter_ns()
    peer = start(branch) if hot else None
    try:
        if hot:
            warm = dict(query(geo, 1), operation="warm")
            report["warm"], _ = request(peer, warm, "warmed")
            report["launch_ms"] = cal.duration(mark)
        def invoke(doc, expected):
            return request(peer, doc, expected) if hot else once(branch, doc, expected)
        for j, command in enumerate(commands, 1):
            others = set(range(4))-{command["actor"]}
            with offline(branch, others):
                action, _ = invoke(command, "published")
            with offline(branch, range(4)):
                result, payload = invoke(query(geo, j+1), "ready")
            heads.append(verify(result, payload, references[j]))
            records.append(dict(submit=action, read=result))
    finally:
        if peer:
            closing = perf_counter_ns()
            if peer.close():
                raise RuntimeError("unclean warm exit")
            report["close_ms"] = cal.duration(closing)
    report["e2e_ms"] = cal.duration(mark)
    return report, heads


def interrupted(branch, geo, commands, references):
    records, heads = [], []
    for j, cmd in enumerate(commands, 1):
        mark = perf_counter_ns()
        peer = start(branch)
        try:
            doc = dict(cmd, fault=j)
            if j in (3, 4):
                result, _ = request(peer, doc, "blocked")
                if result.get("owner_exit") != d.EXIT:
                    raise RuntimeError("owner did not crash")
            else:
                try:
                    peer.request(doc)
                except EOFError:
                    pass
                else:
                    raise RuntimeError("coordinator was not interrupted")
        finally:
            status = peer.close()
        if status != (0 if j in (3, 4) else d.EXIT):
            raise RuntimeError("unplanned interruption")
        stopped = cal.duration(mark)
        mark = perf_counter_ns()
        peer = start(branch)
        try:
            request(peer, query(geo, j), "ready" if j == 1 else "blocked")
            request(peer, query(geo, j+1), "ready" if j == 8 else "blocked")
            with offline(branch, range(4)):
                expected = "idle" if j in (1, 8) else ("blocked" if j < 6 else "published")
                detached, _ = request(peer, dict(operation="recover"), expected)
            if 2 <= j <= 5:
                with offline(branch, set(range(4))-{cmd["actor"]}):
                    recovered, _ = request(peer, dict(operation="recover"), "published")
            else:
                recovered = detached
            retried, _ = request(peer, cmd, "published" if j == 1 else "duplicate")
            request(peer, cmd, "duplicate")
            request(peer, query(geo, j), "blocked")
            elapsed = cal.duration(mark)
            result, body = request(peer, query(geo, j+1), "ready")
            heads.append(verify(result, body, references[j]))
            records.append(dict(fault=j, stopped_ms=stopped, restore_ms=elapsed, offline=detached,
                                recovered=recovered, submit=retried, read=result))
        finally:
            if peer.close():
                raise RuntimeError("recovery exit")
    return dict(records=records), heads


def controls(initial, latest, geo, commands, refs):
    folder = latest.parent/"isolated-tests"
    shutil.copytree(initial, folder)
    peer = start(folder)
    try:
        with offline(folder, range(4)):
            request(peer, commands[0], "blocked")
            request(peer, query(geo, 1), "ready")
        request(peer, commands[0], "published")
        stale = initial/"participants/0/local0.db"
        shutil.copyfile(stale, folder/"participants/0/local0.db")
        request(peer, commands[1], "blocked")
        request(peer, query(geo, 2), "ready")
    finally:
        peer.close()
    shutil.rmtree(folder)
    shutil.copytree(initial, folder)
    shutil.copyfile(latest/"witness/gate.db", folder/"witness/gate.db")
    old = query(geo, 1)
    fresh = query(geo, 9)
    peer = start(folder)
    try:
        request(peer, old, "blocked")
        request(peer, fresh, "blocked")
    finally:
        peer.close()
    # Entire witness and model cohort reverted. A fresh client asking for an old version can read it.
    peer = start(initial)
    try:
        request(peer, fresh, "blocked")
        meta, external = request(peer, old, "ready")
        verify(meta, external, refs[0])
    finally:
        peer.close()
    return dict(unavailable_unaccepted=True, old_owner_reentry_denied=True,
                isolated_witness_prevents_old_cohort=True, old_full_copy_still_ready=True,
                newer_client_denied_on_old_copy=True), external


def execute(repo):
    start_time = perf_counter_ns()
    data, geo, projected, sizes, _ = rows.fixture(repo)
    sessions, models = {}, {}
    with tempfile.TemporaryDirectory(prefix="isolated-row-") as tmp:
        root = Path(tmp)
        base = root/"initial"
        _, refs, commands = fixture.bootstrap(base, geo, projected, data, sizes, 11, 12)
        template = root/"separated"
        cache = separate(base, template)
        sizes_on_disk = fixture.size(base)
        for path in ("full", "cold", "hot", "interrupted"):
            print("Running", path, file=sys.stderr, flush=True)
            branch = root/path
            shutil.copytree(base if path == "full" else template, branch)
            if path == "full":
                sessions[path], models[path] = full(branch, geo, commands, refs)
            elif path == "interrupted":
                sessions[path], models[path] = interrupted(branch, geo, commands, refs)
            else:
                sessions[path], models[path] = isolated(branch, geo, commands, refs, path == "hot")
        checks, stale = controls(template, root/"interrupted", geo, commands, refs)
        final_bytes = sum(p.stat().st_size for p in (root/"hot").rglob("*.db"))
    panels = {name: geo.mapping.transform(geo.project(text))
              for name, (text, _, _) in audit.panels(data, repo).items()}
    old = np.frombuffer(stale, "<f8").reshape(-1, 10)
    external = {tag: int(((x @ old).argmax(axis=1) != (x @ refs[-1][0]).argmax(axis=1)).sum())
                for tag, x in panels.items()}
    for method, states in models.items():
        for j, b in enumerate(states, 1):
            sessions[method]["records"][j-1]["changes"] = {
                tag: int(((x @ b).argmax(axis=1) != (x @ refs[j][0]).argmax(axis=1)).sum())
                for tag, x in panels.items()}
    return dict(sessions=sessions, checks=checks, external_changes=external, cache=cache,
                sizes=sizes_on_disk, final_bytes=final_bytes, total_ms=cal.duration(start_time),
                parent_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                child_kib=resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss,
                sources={f: c.digest((HERE/f).read_bytes()) for f in FILES})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repo")
    with threadpool_limits(limits=1):
        print(c.canonical(execute(parser.parse_args().repo)).decode())
