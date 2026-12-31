"""Interleaved time tests for machine-plan v5, fusion and the two matched F64 controls."""
from pathlib import Path
import os
import json
import statistics
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
from schedule_check import VARIANTS
from equivalent import physical, same
from timing import select, snapshot, cpu_stats, WALL, CPU
from machines import Planned, NumpyHost
from fastreader import Model, Host, Alternate
from fastkernel import ROOT, ref, np, check, sha, workspace, Kernel
from fused import Pipeline, Fused

END = ("numpy", "numpy_common", "f64_c", "default", "scheduled", "bounded", "translated",
       "scheduled_one_call", "bounded_one_call", "translated_one_call")
KERNELS = ("default", *VARIANTS, "translated")


def prepare(ctx, packet):
    units, cold = {}, {}
    def stage(label, fn):
        t = WALL()
        unit = fn()
        cold[label] = WALL()-t
        return unit
    cells = stage("cells", ref.load)
    host = stage("features", lambda: Host(ctx, cells))
    pipe = stage("pipeline", lambda: Pipeline(ctx))
    units["default"] = stage("default", lambda: Kernel(ctx, packet))
    for tag, options in VARIANTS.items():
        units[tag] = stage(tag, lambda: Planned(ctx, packet, *options))
    units["translated"] = stage("translated", lambda: Alternate(ctx, packet))
    eq = json.loads((ROOT/"EQUIV.json").read_bytes())
    pin = json.loads((ROOT/"PLANS.json").read_bytes())["receipts"]
    check(pipe.receipt == json.loads((ROOT/"FUSED.json").read_bytes())["pipeline"])
    check(host.receipt == eq["receipts"]["host"])
    for name, unit in units.items():
        check(unit.receipt == (eq["receipts"]["checked"] if name == "translated" else pin[name]))
    data = {k: Model(host, unit, packet) for k, unit in units.items()}
    data["numpy_host"] = Model(NumpyHost(cells), units["scheduled"], packet)
    return data, cells, host, pipe, cold


def trial(i, x, models, cells, host, pipe, detail=False):
    w = models["default"].w
    h = host.features(x)
    packed = host.pack(x, h)
    raw = models["default"].kernel.run(packed)
    target = models["default"].gate(raw, x, h)["score"]
    exact = ref.reference(h, x, w)[0]
    fused = {k: Fused(models[k], pipe) for k in ("scheduled", "bounded", "translated")}

    def common():
        a = x.copy()
        return ref.reference(host.features(a), a, w)[0]

    def compiled():
        a = x.copy()
        return models["default"].double_control(a, host.features(a))

    methods = {"numpy": (lambda: ref.reference(ref.features(cells, x), x, w)[0], exact),
               "numpy_common": (common, exact), "f64_c": (compiled, exact)}
    for name in ("default", "scheduled", "bounded", "translated", "numpy_host"):
        methods[name] = (lambda k=name: models[k](x)["score"], target)
    for name in fused:
        methods[name+"_one_call"] = (lambda k=name: fused[k](x)["score"], target)
    for name in KERNELS:
        methods[name+"_bank"] = (lambda k=name: host.dispatch(models[k].kernel, packed), raw)
    names = END + (("numpy_host",) + tuple(k+"_bank" for k in KERNELS) if detail else ())
    loops = {}
    wall, cpu = [{k: [] for k in names} for _ in range(2)]
    n = len(x)
    repeats = 7 if n <= 1024 else 3
    for cycle in range(repeats+1):
        j = (7*cycle+i) % len(names)
        order = names[j:]+names[:j]
        for k in (order if cycle%2 else order[::-1]):
            fn, expected = methods[k]
            count = loops.get(k, 1)
            w0, c0 = WALL(), CPU()
            for _ in range(count):
                actual = fn()
            dc, dw = CPU()-c0, WALL()-w0
            same(actual, expected, k)
            if cycle:
                wall[k].append(dw)
                cpu[k].append(dc)
            else:
                loops[k] = max(1, min(128, 2500000//max(1, dw)))
    def med(rec):
        return {k: round(statistics.median(v)/n/loops[k]/1e3, 5) for k, v in rec.items()}
    print(i, n, med(wall), flush=True)
    return dict(panel=i, n=n, steps=x.shape[1], symbols=sha(x.tobytes()), scores=sha(target.tobytes()),
                exact=sha(exact.tobytes()), inner=loops, wall_ns=wall, cpu_ns=cpu,
                median_us=med(wall), thread_us=med(cpu), after=snapshot())


def main():
    check(sys.argv[1:] in ([], ["--full"], ["--repeat"]))
    check(all(os.environ.get(k) == "1" for k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS")))
    initial, first = snapshot(), cpu_stats()
    t = WALL()
    pkt = physical()
    material = WALL()-t
    t = WALL()
    with workspace() as ctx:
        setup = WALL()-t
        models, cells, host, pipe, cold = prepare(ctx, pkt)
        pinned, before = select(first), snapshot()
        print(before, pinned, flush=True)
        idx = np.array([[j, j+1] for j in range(0, 16384, 32)]).ravel()
        records = [trial(i, x[idx], models, cells, host, pipe, True) for i, _, x in ref.panels()]
        if sys.argv[1:] != ["--repeat"]:
            for i, _, x in ref.panels():
                if i in (0, 3, 5):
                    records.extend(trial(i, x[:n], models, cells, host, pipe) for n in (1,16,128,4096,16384))
    check(before["self_threads"] == 1 and all(r["after"]["self_threads"] == 1 for r in records))
    means = {k: round(sum(r["median_us"][k] for r in records[:6])/6, 5) for k in records[0]["median_us"]}
    print("mean", means, flush=True)
    result = dict(initial=initial, before=before, after=snapshot(), pinned=pinned, records=records,
                  material_ns=material, prepare_ns=setup, cold_ns=cold, mean_six_us=means)
    if sys.argv[1:]:
        file = ROOT/("PLAN_TIMES.json" if sys.argv[1:] == ["--full"] else "PLAN_REPEAT.json")
        raw = (json.dumps(result, sort_keys=True, separators=(",", ":"), allow_nan=False)+"\n").encode()
        with file.open("xb") as fp:
            fp.write(raw)
        print(file.name, len(raw), sha(raw), flush=True)


if __name__ == "__main__":
    main()
