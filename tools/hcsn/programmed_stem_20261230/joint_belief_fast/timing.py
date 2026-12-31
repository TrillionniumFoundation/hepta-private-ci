"""Wall and thread-CPU measurements, common data and output equality on every timed call group."""
from pathlib import Path
import datetime
import json
import os
import resource
import statistics
import sys
import subprocess
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
from equivalent import physical, ROOT, OLD, ORIGINAL, same
from fastreader import Model, Host, Alternate, OPTIONS
from fastkernel import Kernel, Baseline, workspace, ref, np, check, sha, decide

WALL = time.perf_counter_ns
CPU = time.thread_time_ns
TOTALS = ("numpy_old", "hia_old", "numpy_common", "f64_compiled", "hia", "checked")
DETAIL = ("features_old", "features_new", "pack_old", "pack_new", "allocate", "empty_loop",
          "empty_batch", "old_loop", "old_batch", "loop1", "loop4", "loop16", "hia_loop",
          "hia_batch", "checked_batch", "numpy_bank", "f64_bank", "gate_old", "gate_new",
          "hia_old_host")


def snapshot():
    # Counts only. No arguments or identifiers of other jobs.
    tally = subprocess.check_output(["ps", "-C", "python3", "-o", "nlwp="]).split()
    return dict(utc=datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
                load=list(os.getloadavg()), python_4_threads=sum(int(n) == 4 for n in tally),
                python_more_threads=sum(int(n) > 4 for n in tally),
                self_threads=len(list(Path("/proc/self/task").iterdir())),
                peak_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)


def cpu_stats():
    rows = {}
    for line in Path("/proc/stat").read_text().splitlines():
        t = line.split()
        if t[0].startswith("cpu") and t[0][3:].isdigit():
            x = list(map(int, t[1:9]))
            rows[int(t[0][3:])] = (sum(x)-sum(x[3:5]), sum(x))
    return rows


def select(first):
    second = cpu_stats()
    allowed = sorted(os.sched_getaffinity(0))
    def busy(i):
        return (second[i][0]-first[i][0])/max(1, second[i][1]-first[i][1])
    i = min(allowed, key=busy)
    os.sched_setaffinity(0, {i})
    return dict(cpu=i, eligible=len(allowed), used_at_setup=round(busy(i), 5))


def build(context, packet, cells):
    table, setup = {}, {}
    def timed(name, fn):
        t = WALL()
        item = fn()
        setup[name] = dict(total=WALL()-t, stages=getattr(item, "setup_ns", {}))
        table[name] = item
    timed("host", lambda: Host(context, cells))
    timed("old", lambda: Baseline(str(context[0]), packet, (28,)))
    table["old"].data = packet
    for j in (0, 1, 4, 8, 16):
        timed("u"+str(j), lambda: Kernel(context, packet, j))
    timed("checked", lambda: Alternate(context, packet))
    check(table["old"].receipt == ORIGINAL["compiled"]["28"])
    verified = json.loads((ROOT/"EQUIV.json").read_bytes())["receipts"]
    for k, v in (("host", "host"), ("u8", "hia"), ("checked", "checked")):
        check(table[k].receipt == verified[v])
    return table, setup


def measure(i, x, cells, units, detailed, repeats):
    old, host, empty, std, alt = (units[k] for k in ("old", "host", "u0", "u8", "checked"))
    model = Model(host, std, old.data)
    lower = Model(host, alt, old.data)
    h = host.features(x)
    p = host.pack(x, h)
    raw = old.run(p)
    exact = ref.reference(h, x, model.w)[0]
    target = model.gate(raw, x, h)["score"]
    legacy_h = lambda: ref.features(cells, x)
    def old_path():
        feature = legacy_h()
        z = old.run(ref.package(x, feature))
        return decide(z[:, 48:50], 28, x.shape[1], x, feature, model.w)[1]
    def hia_old_host():
        feature = legacy_h()
        z = std.run(ref.package(x, feature))
        return model.gate(z, x, feature)["score"]
    def numpy_common():
        a = x.copy()
        return ref.reference(host.features(a), a, model.w)[0]
    def double():
        a = x.copy()
        return model.double_control(a, host.features(a))

    def allocate():
        return np.zeros((len(x), 52), "<u8")
    methods = {
        "numpy_old": (lambda: ref.reference(legacy_h(), x, model.w)[0], exact),
        "hia_old": (old_path, target),
        "numpy_common": (numpy_common, exact),
        "f64_compiled": (double, exact),
        "hia": (lambda: model(x)["score"], target),
        "checked": (lambda: lower(x)["score"], target),
        "features_old": (legacy_h, h),
        "features_new": (lambda: host.features(x), h),
        "pack_old": (lambda: ref.package(x, h), p),
        "pack_new": (lambda: host.pack(x, h), p),
        "allocate": (allocate, allocate()),
        "empty_loop": (lambda: empty.run(p), allocate()),
        "empty_batch": (lambda: host.dispatch(empty, p), allocate()),
        "old_loop": (lambda: old.run(p), raw),
        "old_batch": (lambda: host.dispatch(old, p), raw),
        "loop1": (lambda: host.dispatch(units["u1"], p), raw),
        "loop4": (lambda: host.dispatch(units["u4"], p), raw),
        "loop16": (lambda: host.dispatch(units["u16"], p), raw),
        "hia_loop": (lambda: std.run(p), raw),
        "hia_batch": (lambda: host.dispatch(std, p), raw),
        "checked_batch": (lambda: host.dispatch(alt, p), raw),
        "numpy_bank": (lambda: ref.reference(h, x, model.w)[0], exact),
        "f64_bank": (lambda: model.double_control(x, h), exact),
        "gate_old": (lambda: decide(raw[:, 48:50], 28, x.shape[1], x, h, model.w)[1], target),
        "gate_new": (lambda: model.gate(raw, x, h)["score"], target),
        "hia_old_host": (hia_old_host, target),
    }
    names = TOTALS + (DETAIL if detailed else ())
    counts, wall, thread = {}, {k: [] for k in names}, {k: [] for k in names}
    for cycle in range(repeats+1):
        # Rotate by five positions and reverse alternately. Warmup sets only inner counts.
        offset = 5*cycle % len(names)
        order = names[offset:]+names[:offset]
        for key in (order if cycle%2 else order[::-1]):
            fn, expected = methods[key]
            count = counts.get(key, 1)
            t0, c0 = WALL(), CPU()
            for _ in range(count):
                value = fn()
            dc, dt = CPU()-c0, WALL()-t0
            same(expected, value, key)
            if cycle:
                wall[key].append(dt)
                thread[key].append(dc)
            else:
                counts[key] = max(1, min(64, 2500000//max(1, dt)))
    def summary(records):
        return {k: round(statistics.median(v)/len(x)/counts[k]/1e3, 5) for k, v in records.items()}
    print(i, x.shape, summary(wall), flush=True)
    return dict(panel=i, n=len(x), steps=x.shape[1], symbols=sha(x.tobytes()), scores=sha(target.tobytes()),
                exact=sha(exact.tobytes()), inner=counts, wall_ns=wall, cpu_ns=thread,
                median_us=summary(wall), thread_us=summary(thread), after=snapshot())


def run(short=False):
    check(all(os.environ.get(k) == "1" for k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS")))
    initial = snapshot()
    first = cpu_stats()
    packet = physical()
    cells = ref.load()
    start = WALL()
    runs = []
    with workspace() as ctx:
        elapsed = WALL()-start
        units, setup = build(ctx, packet, cells)
        place = select(first)
        check(len(os.sched_getaffinity(0)) == 1)
        print(initial, place, flush=True)
        before = snapshot()
        check(before["self_threads"] == 1)
        regular = np.array([[j, j+1] for j in range(0, 16384, 32)]).ravel()
        for i, meta, rows in ref.panels():
            x = rows[regular]
            runs.append(measure(i, x, cells, units, True, 7))
        if not short:
            for i, meta, rows in ref.panels():
                if i not in (0, 3, 5):
                    continue
                for n in (1, 16, 128, 4096, 16384):
                    runs.append(measure(i, rows[:n], cells, units, False, 7 if n < 4096 else 3))
    for trial in runs:
        check(trial["after"]["self_threads"] == 1)
    stats = {k: round(sum(a["median_us"][k] for a in runs[:6])/6, 5) for k in TOTALS+DETAIL}
    print("means", stats, flush=True)
    version = subprocess.check_output(["gcc", "-dumpfullversion"]).decode().strip()
    return dict(initial=initial, before=before, after=snapshot(), pinned=place,
                compiler=version, flags=OPTIONS[1:], numpy=np.__version__, python=sys.version.split()[0],
                receipts={k: unit.receipt for k, unit in units.items()}, setup_ns=setup,
                prepare_ns=elapsed, records=runs, mean_six_us=stats)


if __name__ == "__main__":
    check(sys.argv[1:] in ([], ["--full"], ["--repeat"]))
    result = run(sys.argv[1:] == ["--repeat"])
    if sys.argv[1:]:
        dest = ROOT / ("TIMES.json" if sys.argv[1:] == ["--full"] else "REPEAT.json")
        blob = (json.dumps(result, sort_keys=True, separators=(",", ":"), allow_nan=False)+"\n").encode()
        with dest.open("xb") as fp:
            fp.write(blob)
        print(dest.name, len(blob), sha(blob), flush=True)
