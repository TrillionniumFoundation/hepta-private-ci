"""Time actual coalesced batches. Neither task labels nor future arrivals influence the fitted graph."""
from contextlib import contextmanager
import ctypes as ct
from pathlib import Path
import subprocess
import tempfile

import numpy as np

from ..native_edit import engine as en
from ..amplitude import signals as s, optimizer as opt

HERE = Path(__file__).parent
RATIO = 5407.748134030447/5607.508015309172
GATES = ("edit", "bp")
WIDTHS = dict(lag=65, join=257, expand=385)
METHODS = GATES+("frozen",)+tuple(WIDTHS)
CADENCES = (1, 2, 4, 8)
CLOCKS = ("wall_ms", "cpu_ms")


@contextmanager
def backend():
    library = en.library()
    with tempfile.TemporaryDirectory(prefix="arrivals-build-") as folder:
        path = Path(folder)/"arrivals.so"
        started = en.mark()
        subprocess.run(["g++", *en.FLAGS, str(HERE/"extend.cpp"), str(library),
                        "-Wl,-rpath,"+str(library.parent), "-o", str(path)], check=True, timeout=120.)
        dll = en.link(path)
        ptr, size = ct.c_void_p, ct.c_int
        arr = np.ctypeslib.ndpointer(dtype=np.float64, flags=("C_CONTIGUOUS","ALIGNED"))
        out = np.ctypeslib.ndpointer(dtype=np.float64, flags=("C_CONTIGUOUS","ALIGNED","WRITEABLE"))
        dll.new_readout.argtypes = [size]
        dll.new_readout.restype = ptr
        dll.free_readout.argtypes = [ptr]
        dll.free_readout.restype = None
        dll.update_readout.argtypes = [ptr, arr, size, arr, size, out, size]
        dll.restart_fit.argtypes = [ptr]
        yield dll, en.duration(started)


def partition(seq, y, keys):
    grouped, offset = {}, 0
    for ep in seq:
        size = len(ep["features"])
        ident = keys[offset]
        s.check(np.all(keys[offset:offset+size] == ident))
        grouped.setdefault(ident, []).append((ep, y[offset:offset+size]))
        offset += size
    s.check(offset == len(y) == len(keys) and len(grouped) == 103)
    order = sorted(grouped, key=lambda k:s.root(["cadence-v1", str(k)]))
    batches = []
    counts = [0, *range(15, 104, 11)]
    for begin, end in zip(counts[:-1], counts[1:], strict=True):
        parts = [record for k in order[begin:end] for record in grouped[k]]
        batches.append(([v[0] for v in parts], np.concatenate([v[1] for v in parts])))
    s.check(len(batches) == 9 and sum(len(v[1]) for v in batches) == len(y))
    return batches


def represent(binary, seq, edges):
    native, receipts, elapsed = s.decode(binary, seq, edges)
    pieces, rows, offset = [], [], 0
    for item in seq:
        n = len(item["features"])
        prefix = (n+1)//2
        pieces.append(dict(item, features=item["features"][:prefix]))
        rows.extend(range(offset, offset+prefix))
        offset += n
    earlier, _, _ = s.decode(binary, pieces, edges)
    s.check(np.array_equal(native[s.MAIN][rows], earlier[s.MAIN]))
    v = s.simple(seq)
    x = np.ascontiguousarray(np.stack([v["raw"], v["lag"], v["ema"], native[s.MAIN]], axis=1)/s.Q)
    return x, dict(short=len(rows), rows=len(x), elapsed_ms=elapsed, config=receipts[s.MAIN]["config"])


def fixtures(archive, binary):
    seq, y, ids, _ = s.source(archive)
    batches = partition(seq, y, ids)
    edges = s.earlier.edge_map(batches[0][0])
    x, labels, report = [], [], []
    for stories, target in batches:
        data, audit = represent(binary, stories, edges)
        s.check(len(data) == len(target))
        x.append(data)
        labels.append(target)
        report.append(audit)
    s.check(len(set(item["config"] for item in report)) == 1)
    return (np.concatenate(x), (2*np.concatenate(labels)-1).astype(float), np.cumsum([len(q) for q in x]),
            edges, set(ids), report)


class Readout:
    def __init__(self, dll, name):
        self.dll, self.width = dll, WIDTHS[name]
        self.handle = dll.new_readout(self.width)
        if not self.handle:
            raise MemoryError

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.dll.free_readout(self.handle)
        self.handle = None

    def add(self, x, y):
        en.valid(x, y)
        out = np.empty(self.width)
        en.ok(self.dll.update_readout(self.handle, x, x.size, y, len(y), out, len(out)))
        return out


def gate(app, name):
    w0, initial = app.start(name == "edit")
    threshold = initial*RATIO
    if name == "edit":
        for _ in range(5):
            params, loss = app.scan(threshold)
            if loss <= threshold:
                break
    else:
        params, loss, _ = en.bp(app, w0, threshold, True)
    actual, normal = app.verify(params)
    s.check(abs(actual-loss) < 1e-6 and normal < 1e-6)
    return params, dict(initial=float(initial), target=float(threshold), objective=float(actual),
                        reached=bool(actual <= threshold))


def process(dll, x, y, ends, name, period):
    models, profiles, metadata = {}, {}, {}
    theta = None
    start = en.mark()
    state = Readout(dll, name) if name in WIDTHS else en.Engine(dll)
    with state as model:
        left = 0
        for i in range(0, len(ends), period):
            if i:
                start = en.mark()
            stop = ends[i]
            report = {}
            if name in WIDTHS:
                parameters = model.add(x[left:stop], y[left:stop])
                cache = None
            else:
                if i and name in GATES:
                    en.ok(dll.restart_fit(model.ptr))
                model.add(x[left:stop], y[left:stop])
                cache = en.duration(start)
                if name == "frozen":
                    if theta is None:
                        first, report = gate(model, "bp")
                        theta = first[:320]
                        en.ok(dll.restart_fit(model.ptr))
                    parameters = np.r_[theta, model.frozen(theta)]
                else:
                    parameters, report = gate(model, name)
            elapsed = en.duration(start)
            models[i] = parameters
            profiles[i] = dict(elapsed=elapsed, cache=cache)
            # Diagnostics do not run inside the update clocks.
            metadata[i] = dict(report, bytes=(model.width*(model.width+1)*8
                               if name in WIDTHS else model.stats()["array_bytes"]))
            left = stop
    return models, profiles, metadata


def summary(rows):
    return {k:float(np.median([r[k] for r in rows])) for k in CLOCKS}


def collect(trials):
    steps = list(trials[0])
    total, peak = [], []
    for trial in trials:
        total.append({k:sum(v["elapsed"][k] for v in trial.values()) for k in CLOCKS})
        peak.append({k:max(v["elapsed"][k] for v in trial.values()) for k in CLOCKS})
    measured = {}
    for i in steps:
        entry = dict(summary([trial[i]["elapsed"] for trial in trials]))
        if trials[0][i]["cache"] is not None:
            entry["cache"] = summary([trial[i]["cache"] for trial in trials])
        measured[i] = entry
    return dict(total=summary(total), steps=measured, peak=summary(peak),
                worst_ms=max(r["wall_ms"] for r in peak))


def validate(dll, x, y, ends, results):
    # Fresh cold fits also use zero-gate initialization and the identical stopping ratio.
    cold = {}
    gap = dict.fromkeys(METHODS, 0.)
    for i, stop in enumerate(ends):
        for name in METHODS:
            if name in GATES:
                continue
            if name in WIDTHS:
                head, _ = en.linear(dll, x[:stop], y[:stop], name)
            else:
                with en.Engine(dll) as app:
                    app.add(x[:stop], y[:stop])
                    head = np.r_[results["frozen"][0][:320], app.frozen(results["frozen"][0][:320])]
            gap[name] = max(gap[name], float(np.max(np.abs(head-results[name][i]))))
        cold[i] = {}
        for rep in range(3):
            for name in (GATES if (i+rep)%2 else GATES[::-1]):
                heads, clocks, _ = process(dll, x[:stop], y[:stop], [stop], name, 1)
                gap[name] = max(gap[name], float(np.max(np.abs(heads[0]-results[name][i]))))
                cold[i].setdefault(name, []).append(clocks[0]["elapsed"])
        cold[i] = {k:summary(v) for k, v in cold[i].items()}
    s.check(max(gap.values()) < 1e-6)
    return cold, gap
