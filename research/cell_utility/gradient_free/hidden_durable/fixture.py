"""Harness only. Restrict the persistent installation to four owners, a model and a gate."""
from contextlib import ExitStack
import json
import subprocess
import sys
from time import perf_counter_ns

from ..hidden_clustering import run_workers as run
from ..hidden_reference import basis
from ..hidden_row import owner
from . import durable as d


def install(root, geo, bits, session, snapshot):
    root.mkdir(mode=0o700)
    (root/"writer.lock").touch(mode=0o600)
    genesis = dict(version=1, claim="", previous="")
    with ExitStack() as stack:
        nodes = {name: stack.enter_context(d.connect(root, name, True)) for name in d.NODES}
        for index in range(4):
            local = nodes["local"+str(index)]
            with d.transaction(local):
                d.setup(local)
                d.put(local, genesis)
                local.execute("CREATE TABLE projection(task INTEGER,ordinal INTEGER,body BLOB NOT NULL,"
                              "PRIMARY KEY(task,ordinal))")
                values = ((task, i, body) for task, records in session.stores[index].items()
                          for i, body in records.items())
                local.executemany("INSERT INTO projection VALUES(?,?,?)", values)
        db = nodes["model"]
        with d.transaction(db):
            d.setup(db)
            d.put(db, genesis)
            db.execute("CREATE TABLE basis(m INTEGER,sigma2 REAL,ridge REAL,centers BLOB)")
            db.execute("INSERT INTO basis VALUES(?,?,?,?)", (geo.mapping.cfg.m, geo.mapping.cfg.sigma2,
                       geo.ridge, geo.mapping.centers.astype("<f8").tobytes()))
            db.execute("CREATE TABLE packet(task INTEGER,actor INTEGER,n INTEGER,body BLOB,"
                       "PRIMARY KEY(task,actor))")
            db.executemany("INSERT INTO packet VALUES(?,?,?,?)",
                         ((task, actor, n, packet) for (task, actor), (packet, n) in session.state.packets.items()))
            db.execute("CREATE TABLE head(digest TEXT,model BLOB)")
            db.execute("INSERT INTO head VALUES(?,?)", (snapshot[1].hex(), snapshot[0].astype("<f8").tobytes()))
        guard = stack.enter_context(d.connect(root, "gate", True))
        digests = {name: d.fingerprint(node, name, dict(scanned=0)) for name, node in nodes.items()}
        with d.transaction(guard):
            d.setup(guard)
            guard.execute("CREATE TABLE receipt(event TEXT PRIMARY KEY,digest TEXT,version INTEGER)")
            d.put(guard, dict(version=1, basis=geo.identity, bits=bits, pending=None, digests=digests))


def bootstrap(root, geo, projected, data, sizes, seed, bits):
    initial = basis.split(sizes, seed)
    active = owner.Session(geo, bits, data.domains)
    snapshots = [active.bootstrap(initial, projected)]
    mark = perf_counter_ns()
    install(root, geo, bits, active, snapshots[0])
    elapsed = (perf_counter_ns()-mark)/1e6
    commands = []
    for j, (key, idx) in enumerate(owner.events(sizes, initial), 1):
        event = dict(id=f"event-{j}", owner=key[1], task=key[0], ordinal=idx, version=j,
                     basis=geo.identity, bits=bits)
        commands.append(dict(operation="submit", actor=key[1], request=event))
        snapshots.append(active.remove(key[1], owner.Request(j, geo.identity, bits, key, idx)))
    return elapsed, snapshots, commands


def size(root):
    return {k: sum(p.stat().st_size for p in root.glob(k+"*.db")) for k in ("gate", "model", "local")}


def spawn(root, request):
    started = perf_counter_ns()
    cmd = [sys.executable, "-B", "-m", "gradient_free.hidden_durable.durable", str(root)]
    child = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                             env=run.environment())
    child.stdin.write(d.canonical(request).encode())
    child.stdin.close()
    child.stdin = None
    return child, started


def finish(pair, crash=False):
    child, started = pair
    try:
        output, errors = child.communicate(timeout=180.)
    except subprocess.TimeoutExpired:
        child.kill()
        child.wait()
        raise
    elapsed = (perf_counter_ns()-started)/1e6
    if crash:
        if child.returncode != d.EXIT or output:
            raise RuntimeError("unexpected crash status", child.returncode, errors[-512:])
        return dict(exit=child.returncode, wall_ms=elapsed)
    if child.returncode:
        raise RuntimeError("unexpected subprocess error", child.returncode, errors[-512:])
    return dict(json.loads(output), wall_ms=elapsed)


def call(root, command, status, crash=False):
    response = finish(spawn(root, command), crash)
    if not crash and response["status"] != status:
        raise RuntimeError("incorrect service response", response["status"], status)
    return response
