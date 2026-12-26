"""Only sealed donor and support material is read in this stage. No evaluation rows."""
from hashlib import sha256
import json
from pathlib import Path
import sys
from time import perf_counter

import numpy as np

from .acquire import BUDGETS, MAIN, NEUTRAL, POLICIES, Support, replay
from .wire import BASE, GUIDE_SIZE, LOCAL, MODEL_SIZE, NODES, TASKS, WIDTH, Client, Link, Relay, limit, origin, transfer_plan
from ..growth.fit import program as previous_program
from ..growth.model import adapted, grouping, moments
from ..growth.panels import DISCOVER, HERE as GROWTH, ORDERS, SPLITS, batches
from ..growth.prepare import unpack
from ..samples import check
from ..support.fit import stamp

HERE = Path(__file__).resolve().parent
FAULTS = ("third", "root", "version")
TESTED = ("adjacent", "free")
INFO = ("bytes", "upload", "download", "requests", "models", "changes", "shallower",
        "back_root", "estimates", "compared", "support")
MODES = ("cold", "same", "rotate")


def program():
    old = json.loads((GROWTH/"training.json").read_text())
    check(old["program"] == previous_program(), "growth code")
    return {k: sha256((HERE/k).read_bytes()).hexdigest() for k in (
        "PLAN.md", "acquire.py", "wire.py", "fit.py", "scoring.py",
        "../growth/training.json", "../growth/results.json")}


def load(path):
    old = json.loads((GROWTH/"training.json").read_text())
    with np.load(path/"support.npz", allow_pickle=False) as f:
        data = {k: f[k] for k in f.files}
    check(stamp(data) == old["prepared"]["archive"], "support data")
    with np.load(path/"routes.npz", allow_pickle=False) as f:
        donor = {k: f[k] for k in ("groups", "learned", "keys", "labels")}
    check(all(old["archive"][k] == h for k, h in stamp(donor).items()), "bank")
    discovery = unpack(data, "train")
    points = np.stack([np.mean([y[:, :TASKS].mean(axis=0) for _, y in rows[:DISCOVER]], axis=0)
                       for rows in discovery])
    nodes = grouping(points)
    check(np.array_equal(np.concatenate(nodes[-8:]), donor["groups"][0]), "assignment")
    guide = np.stack([points[ids].mean(axis=0) for ids in nodes])
    service = origin(donor["learned"][:, :, :TASKS], guide)
    return data, service, stamp(dict(guide=guide, models=donor["learned"][:, :, :TASKS]))


def coverage(rows):
    # Strip the old call labels physically before serving any receiver.
    return [(x, y[:, :TASKS]) for x, y in rows]


def cases():
    for i, budget in enumerate(BUDGETS):
        for j, method in enumerate(POLICIES):
            yield i, j, budget, method


def pack_traffic(service, all_clients):
    """Every cohort uses a fresh upstream cache. Both repeat arms reuse only the cold snapshot."""
    n = len(all_clients)
    totals = np.zeros((len(MODES), 6), dtype=np.int64)
    relay = Relay(Link(service))
    retained = []
    for k, logged in enumerate(all_clients):
        link = Link(relay)
        replayed = transfer_plan(logged.requests, link)
        check(replayed.cache == logged.cache and link.size == logged.link.size, "identical frame bytes")
        retained.append(replayed.cache)
        totals[0] += [link.size, link.uploaded, link.downloaded, link.messages, replayed.hits, 0]
    totals[0, -1] = relay.upstream.size
    return totals, relay.cache, retained


def repeated(service, histories):
    n = len(histories)
    traffic = np.zeros((ORDERS, len(MODES), 6), dtype=np.int64)
    for r in range(ORDERS):
        base, snapshot, retained = pack_traffic(service, [row[r] for row in histories])
        traffic[r] = base
        for m, offset in ((1, 0), (2, 1)):
            relay = Relay(Link(service))
            relay.cache = dict(snapshot)
            for k in range(n):
                target = histories[k][(r+offset) % ORDERS]
                link = Link(relay)
                again = transfer_plan(target.requests, link, retained[k])
                check(all(again.cache.get(a) == b for a, b in target.cache.items()), "warm delivery")
                check(link.size <= target.link.size, "warm cap")
                if not offset:
                    check(link.size == BASE, "version check only")
                traffic[r, m] += [link.size, link.uploaded, link.downloaded, link.messages, again.hits, 0]
            traffic[r, m, -1] = relay.upstream.size
    check((traffic[:, :, -1] <= traffic[:, :, 0]).all(), "backhaul")
    return traffic


def metrics(c, run):
    return [c.link.size, c.link.uploaded, c.link.downloaded, c.link.messages,
            1+sum(i >= 0 for i in run.fetch), run.switched, run.pruned, run.ejected,
            run.estimates, run.comparisons, np.mean(run.observed)]


def summarize(stats, traffic, failures, selected, faults):
    n = stats.shape[0]
    results = {}
    for i, j, budget, name in cases():
        fields = stats[:, :, i, j]
        rows = dict(zip(INFO, fields.mean(axis=(0, 1)).tolist(), strict=True))
        rows.update(unused=limit(budget)-rows["bytes"],
                    min_bytes=int(fields[..., 0].min()), max_bytes=int(fields[..., 0].max()),
                    at_cap=int((fields[..., 0] == limit(budget)).sum()),
                    model_counts=np.bincount(fields[..., 4].astype(int).ravel(), minlength=7).tolist()[1:],
                    root_selected=int((selected[:, :, i, j] == 0).sum()))
        rows["traffic"] = {}
        for v, mode in enumerate(MODES):
            edge, up, down, req, hits, root = traffic[i, j, :, v].sum(axis=0).tolist()
            rows["traffic"][mode] = dict(edge=edge, uplink=up, downlink=down, requests=req,
                                           cache_hits=hits, root=root, total=edge+root)
        check(rows["traffic"]["cold"]["edge"] == int(fields[..., 0].sum()), "edge bytes")
        results.setdefault(str(budget), {})[name] = rows
    fault_report = {}
    for j, name in enumerate(TESTED):
        ref = selected[:, :, BUDGETS.index(MAIN), POLICIES.index(name)]
        fault_report[name] = {}
        for k, fault in enumerate(FAULTS):
            values = failures[:, :, j, k]
            fault_report[name][fault] = dict(changed=int((ref != faults[:, :, j, k]).sum()),
                                        bytes_total=int(values.sum()), bytes_mean=float(values.mean()))
    return dict(clients=n, orders=ORDERS, curves=results, faults=fault_report)


def panel(groups, service, si):
    n = len(groups)
    d = (n, ORDERS, len(BUDGETS), len(POLICIES))
    stats = np.empty((*d, len(INFO)))
    traces = np.empty((*d, 13), np.int16)
    selected = np.empty(d, np.int16)
    faults = np.empty((n, ORDERS, len(TESTED), len(FAULTS)), np.int16)
    failures = np.empty_like(faults, dtype=np.int64)
    heads = np.zeros((n, NODES+1, WIDTH, TASKS))
    valid = np.zeros((n, NODES+1), bool)
    logs = {(i, j): [] for i, j, *_ in cases()}
    for k, group in enumerate(groups):
        rows = coverage(group)
        g, b, _ = moments(rows)
        keep = {LOCAL: NEUTRAL}
        orders = batches(si, k)
        all_logs = {(i, j): [] for i, j, *_ in cases()}
        for r, order in enumerate(orders):
            feed = Support(rows, order)
            for i, j, budget, name in cases():
                c = Client(Link(service))
                run = replay(feed, c, name, budget)
                check(c.faults == 0, "clean")
                all_logs[i, j].append(c)
                traces[k, r, i, j] = run.history+run.fetch
                stats[k, r, i, j] = metrics(c, run)
                selected[k, r, i, j] = run.chosen
                keep[run.chosen] = run.parent
                if budget != MAIN or name not in TESTED:
                    continue
                a = TESTED.index(name)
                for l, failure in enumerate(FAULTS):
                    bad = Client(Link(service), c.cache if failure == "version" else None)
                    out = replay(feed, bad, name, budget, failure, run)
                    check(bad.faults == 1 and bad.link.size <= limit(budget), "fault handling")
                    if failure == "root":
                        check(out.chosen == LOCAL, "neutral fallback")
                    if failure == "version":
                        check(out is run, "retain selected release")
                    if failure == "third":
                        check(out.fetch == run.fetch and out.fetch[1] not in out.history, "reject damaged model")
                    faults[k, r, a, l] = out.chosen
                    failures[k, r, a, l] = bad.link.size
                    keep[out.chosen] = out.parent
        # Materialize only final models reached by valid delivery or the neutral fallback.
        for key, coef in keep.items():
            heads[k, key] = adapted(g, b, coef, 4.)
            valid[k, key] = True
        for pair, values in all_logs.items():
            logs[pair].append(values)
    traffic = np.stack([repeated(service, logs[i, j]) for i, j, *_ in cases()])
    traffic = traffic.reshape(len(BUDGETS), len(POLICIES), ORDERS, len(MODES), 6)
    check(np.all(selected[:, :, :, 0] == 0) and np.all(selected[:, :, 0] == 0), "global")
    metrics_summary = summarize(stats, traffic, failures, selected, faults)
    return dict(heads=heads, selected=selected, faults=faults, traces=traces, valid=valid,
                traffic=traffic, stats=stats, failures=failures), metrics_summary


def fit(previous, work):
    folder = Path(work)
    folder.mkdir(exist_ok=True, parents=True)
    start = perf_counter()
    data, service, source = load(Path(previous))
    archive = {k: data[k] for k in ("keys", "labels")}
    ready = perf_counter()
    panels = {}
    for si, split in enumerate(SPLITS):
        values, panels[split] = panel(unpack(data, split), service, si)
        archive.update({split+"_"+k: v for k, v in values.items()})
    done = perf_counter()
    np.savez(folder/"frozen.npz", **archive)
    (folder/"fit_time.json").write_text(json.dumps(dict(load_s=ready-start, fit_s=done-ready)))
    return dict(program=program(), origin=source, archive=stamp(archive), panels=panels,
                limits=[limit(k) for k in BUDGETS], frame=BASE, payload=MODEL_SIZE, guide=GUIDE_SIZE)


if __name__ == "__main__":
    print(json.dumps(fit(*sys.argv[1:]), sort_keys=True, indent=1, allow_nan=False))
