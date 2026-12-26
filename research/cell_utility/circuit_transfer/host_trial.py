"""Opt-in simulated event replay, one trusted controller per method and source."""
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from contextlib import ExitStack, closing
from hashlib import sha256
import json
import multiprocessing
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from time import perf_counter_ns

import numpy as np

from teachers import HERE, NAMES, load, moments, prefix, prepare, require
from host import Controller, LEARN, SHADOW
from host_hia import BOUND, Readout, packet
from native_host import NativeController, NativeSession
from stream_owner import simulation_events

TAGS = ("original", "matched", "native")


class MatchedSession(NativeSession):
    def _readout(self, total, kind):
        x = np.array((*self._prefix.before(kind), 1), dtype=np.int64)
        g = total[x[0]]
        if g[64, 64] == 0:
            return None
        solution = moments.solve(g[:, :65], g[:, 65:])
        weights = np.array(moments.quantize(solution), dtype=np.int64)
        scores = weights@x
        top = np.flatnonzero(scores == scores.max())
        return int(top[0]) if len(top) == 1 else None


class MatchedController(Controller):
    def start(self, source, group, trial, *, learn=None, shadow=None, expected=None):
        return MatchedSession(self, source, group, trial, learn, shadow, expected)


def qualify(hia, compiler):
    proofs = []
    with TemporaryDirectory() as tmp:
        for c in (15, 16):
            engine = Readout(hia, compiler, Path(tmp), c)
            rng = np.random.default_rng(394)
            x = np.ones(65, np.int64)
            w = np.full((c, 65), -BOUND, np.int64)
            require(engine.decide(x, w) is None, "minimum tie")
            w[-1] = BOUND
            require(engine.decide(x, w) == c-1, "last winner")
            w[-2] = w[-1]
            require(engine.decide(x, w) is None, "maximum tie")
            w[:] = 0
            w[-1, 64] = 1
            require(engine.decide(x, w) == c-1, "tie then larger")
            normal = packet(x, w, c)
            failures = [(normal[:-1], 1, 100), (normal+b"x", 1, 100), (normal, 2, 100),
                        (normal, 0, 100), (b"a"+normal[1:], 1, 101),
                        (normal[:68]+b"\0"+normal[69:], 1, 101),
                        (normal[:4]+b"\2"+normal[5:], 1, 102),
                        (normal[:-4]+(2*BOUND+1).to_bytes(4, "little"), 1, 102)]
            for payload, cap, expected in failures:
                status, body = engine.kernel.call(payload, cap)
                require(status == expected and body == b"\xa5"*cap, "bad input")
            for j in range(1024):
                x = rng.integers(2, size=65)
                x[-1] = 1
                w = rng.integers(-BOUND, BOUND+1, size=(c, 65))
                if j % 7 == 0:
                    w[:] = w[0]
                a = w@x
                top = np.flatnonzero(a == a.max())
                expect = int(top[0]) if len(top) == 1 else None
                require(engine.decide(x, w) == expect, "integer comparison")
            proofs.append(dict(build=engine.info, comparisons=engine.calls, ties=engine.ambiguous,
                               refusals=len(failures)))
    return proofs


def timed(clock, tag, func, *args, **kwargs):
    t = perf_counter_ns()
    answer = func(*args, **kwargs)
    clock[tag] += perf_counter_ns()-t
    return answer


def run_episode(group, ep, leases, count, clock, index, *, repeat=False):
    sessions, versions = {}, {}
    for tag, (app, source, train, shadow) in leases.items():
        versions[tag] = app.version(source, shadow)
        sessions[tag] = timed(clock, tag, app.start, source, group, ep["trial"],
                              learn=train, shadow=shadow, expected=versions[tag])
    last = previous = None
    for event in simulation_events(ep):
        k = (index+event["seq"]) % len(TAGS)
        order = TAGS[k:]+TAGS[:k]
        kind = event["kind"]
        if kind == "end":
            states = [timed(clock, tag, sessions[tag].finish, success=event["success"]) for tag in order]
            require(len(set(states)) == 1 and (states[0] == "duplicate") == repeat, "commit agreement")
            count[states[0]] += 1
            return
        if kind == "assistant" and previous in ("user", "tool") and not repeat:
            count["possible"] += 1
            if last:
                count["suggestions"] += 1
                count["hits"] += int(event["action"] == last)
        proposals = []
        for tag in order:
            result = timed(clock, tag, sessions[tag].push, event)
            if event["seq"] == 0:
                require(result == sessions[tag].push(event), "callback retry")
            if result:
                require(result.version == versions[tag] and result.after_seq == event["seq"]
                        and not repeat, "fresh version")
            proposals.append(result.label if result else None)
        require(len(set(proposals)) == 1, "live decision mismatch")
        if not repeat:
            count["events"] += 1
        previous, last = kind, proposals[0]
    raise ValueError("no terminal")


def open_app(tag, location, domain, reader, create):
    args = dict(create=create, clock=lambda: 1000)
    if tag == "native":
        return NativeController(location, domain, readout=reader, **args)
    return (Controller if tag == "original" else MatchedController)(location, domain, **args)


def worker(folder, hia, compiler, domain, name, selected):
    _, rows = load(folder, domain, name)
    episodes = [ep for ep in rows if prefix.task_root(domain, ep["task_id"]) in selected]
    source = prefix.root(["simulation", domain, name])
    count, timing = Counter(), Counter()
    with TemporaryDirectory() as location:
        home = Path(location)
        reader = Readout(hia, compiler, home, len(prefix.ACTIONS[domain]))
        with ExitStack() as cleanup:
            leases, final = {}, {}
            for tag in TAGS:
                app = cleanup.enter_context(closing(open_app(tag, home/tag, domain, reader, True)))
                # Simulation-only grants, no callback endpoint or external agent.
                leases[tag] = (app, source, app.grant(source, LEARN, until=1200, approved=True),
                               app.grant(source, SHADOW, until=1200, approved=True))
            for i, ep in enumerate(episodes):
                group = prefix.root([source, prefix.task_root(domain, ep["task_id"])])
                run_episode(group, ep, leases, count, timing, i)
                if i == 0:
                    prior = reader.calls
                    run_episode(group, ep, leases, count, Counter(), i, repeat=True)
                    require(prior == reader.calls, "repeat materialized")
            for tag, (app, _, _, shadow) in leases.items():
                _, rev, stats, version = app._store._read()
                require(rev == count["learned"], "revision count")
                final[tag] = stats, version, shadow
            for matrix, _, _ in final.values():
                require(np.array_equal(matrix, final["original"][0]), "training disagreement")
            count["written_positions"] = int(final["original"][0][:, 64, 64].sum())
        for tag, (stats, version, shadow) in final.items():
            with closing(open_app(tag, home/tag, domain, reader, False)) as app:
                require(app.version(source, shadow) == version and app.withdraw(source) == 2, "restart")
                require(not app._store._read()[2].any(), "local withdrawal")
                try:
                    app.version(source, shadow)
                except PermissionError:
                    pass
                else:
                    raise ValueError("active after withdrawal")
        require(count["duplicate"] == 1, "retry")
        count["duplicates_rejected"] = count.pop("duplicate")
        count["revocations_verified"] = 1
        expected = json.loads((HERE/"teacher_lock.json").read_bytes())["domains"][domain]["online"][name]
        require(dict(count) == expected, "prior coverage mismatch")
        count.update(native_calls=reader.calls, native_ambiguous=reader.ambiguous,
                     native_bytes=reader.calls*(70+260*reader.classes))
        timing["native_inner"] = reader.time_ns
    return dict(count), dict(timing), reader.info


def run(folder, hia, compiler, path, times):
    checks = qualify(hia, compiler)
    results, clock = {}, {}
    with ProcessPoolExecutor(max_workers=4, mp_context=multiprocessing.get_context("spawn")) as pool:
        for domain in ("airline", "retail"):
            tasks = prepare(folder, domain).blocks[0]
            jobs = {name: pool.submit(worker, folder, hia, compiler, domain, name, tasks) for name in NAMES}
            for name, future in jobs.items():
                key = domain+"/"+name
                results[key], clock[key], build = future.result()
                require(build in [v["build"] for v in checks], "independent build changed")
    totals = dict(sum((Counter(v) for v in results.values()), Counter()))
    files = ("HOST_PLAN.md", "host_hia.py", "native_host.py", "host_trial.py", "../host/controller.py",
             "teacher_lock.json", "sources.json", "../stream_owner.py", "native_head.py", "../prefix.py")
    out = dict(protocol="approved-simulation-only", trials=results, total=totals, builds=checks,
               files={p: sha256((HERE/p).read_bytes()).hexdigest() for p in files})
    for target, values in ((path, out), (times, clock)):
        with target.open("x") as f:
            json.dump(values, f, indent=2, sort_keys=True)
            f.write("\n")


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
