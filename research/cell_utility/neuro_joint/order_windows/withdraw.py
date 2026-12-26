"""Fault/restart measurements. The trusted coordinator retains the simulated source archive."""
import os
import subprocess
import sys

import numpy as np

from ..amplitude.signals import check
from ..native_edit import engine as en
from ..cadence import stream
from . import order, worker


def cold(dll, packet, cut):
    start = en.mark()
    env = os.environ.copy()
    for name in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS"):
        env[name] = "1"
    proc = subprocess.run([sys.executable, "-B", "-m", "neuro_joint.order_windows.worker", dll._name, cut],
                          input=packet, stdout=subprocess.PIPE, env=env, timeout=90.)
    elapsed = en.duration(start)
    if cut != "recover":
        check(proc.returncode==worker.EXIT and not proc.stdout)
        return elapsed["wall_ms"], None, 0
    check(proc.returncode == 0)
    return elapsed["wall_ms"], proc.stdout, len(proc.stdout)


def retry(dll, x, y, lengths, version, early):
    start = en.mark()
    packet = worker.pack(x, y, lengths, version)
    encode = en.duration(start)["wall_ms"]
    cut = "before" if early else "after"
    stopped, _, _ = cold(dll,packet,cut)
    recovery, out, returned = cold(dll,packet,"recover")
    check(returned == worker.RECEIPT.size+385*8)
    magic, n, tasks, current, reached, target, loss = worker.RECEIPT.unpack_from(out)
    check(magic==b"RET1" and n==len(y) and tasks==len(lengths) and current==version)
    p = np.frombuffer(out, dtype="<f8", offset=worker.RECEIPT.size)
    return p, dict(cut=cut, encode_ms=encode, interrupted_ms=stopped, restored_ms=recovery, bytes=2*len(packet)+returned,
                   reached=reached, target=target, objective=loss)


def fresh(dll, x, y, method):
    start = en.mark()
    with en.Engine(dll) as app:
        app.add(x, y)
        params, report = stream.gate(app, method)
        return params, report, en.duration(start)["wall_ms"]


def drop_rosters(active):
    remaining = list(active[:81])
    anchors = list(remaining[:15])
    for _ in range(3):
        remaining = remaining[:-7]
        yield remaining[:], anchors[:], False
        remaining, anchors = remaining[1:], anchors[1:]
        yield remaining[:], anchors[:], True


def scenario(dll, binary, groups, roster, x0, y0, counts, old_edges, panels, old_features):
    lengths = np.cumsum([0]+counts)
    ranges = {key:(lo,hi) for key,lo,hi in zip(roster,lengths[:-1],lengths[1:],strict=True)}
    records = []
    previous = old_edges
    for version, (live, anchors, graph_drop) in enumerate(drop_rosters(roster),1):
        start = en.mark()
        x,y,sizes,graph,_ = order.inputs(binary,groups,live,anchors)
        convert_ms = en.duration(start)["wall_ms"]
        rows = np.concatenate([np.arange(*ranges[k]) for k in live])
        check(np.array_equal(y,y0[rows]) and len(y)==sum(sizes))
        method = worker.rule(len(live))
        chosen, state = retry(dll,x,y,sizes,version,not graph_drop)
        actual, report, solve_ms = fresh(dll,x,y,method)
        difference = float(np.max(np.abs(chosen-actual)))
        check(difference < 1e-7 and report["reached"]==state["reached"] and
              abs(report["objective"]-state["objective"])<1e-6 and abs(report["target"]-state["target"])<1e-6)
        naive, _, shortcut_ms = fresh(dll,x0[rows],y,method)
        if graph == old_edges:
            check(np.array_equal(x,x0[rows]) and np.array_equal(actual,naive))
        changes = {}
        for tag, panel in panels.items():
            view = old_features[tag] if graph == old_edges else panel.features(binary,graph)
            reference = order.predict(view,actual)
            reproduced = order.predict(view,chosen)
            shortcut = order.predict(old_features[tag],naive)
            check(np.array_equal(reference,reproduced))
            rates = panel.score(reference)-panel.score(shortcut)
            changes[tag] = dict(flips=int(np.sum(reference!=shortcut)), rates=rates[:,0].tolist(),
                                balanced_interval=np.quantile(rates[1,1:], [.025,.975]).tolist())
        records.append(dict(state, active=len(live), anchors=len(anchors), anchor_deleted=graph_drop,
                            rows=len(x), method=method, new_edges=int(sum(a!=b for a,b in zip(previous,graph))),
                            different_from_old=int(sum(a!=b for a,b in zip(old_edges,graph))),
                            stale_training_rows=int(np.any(x[:,3] != x0[rows,3],axis=1).sum()),
                            conversion_ms=convert_ms, reference_ms=solve_ms, shortcut_fit_ms=shortcut_ms,
                            parameter_gap=difference, verified=True, shortcut=changes))
        previous = graph
    return dict(records=records, total={k:sum(r[k] for r in records) for k in
                ("encode_ms","interrupted_ms","restored_ms","bytes","conversion_ms","reference_ms","shortcut_fit_ms")},
                flips={k:sum(r["shortcut"][k]["flips"] for r in records) for k in panels})
