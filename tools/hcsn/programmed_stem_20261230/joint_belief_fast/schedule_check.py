"""Check all HIA machine plans against the complete original Q28 execution."""
from pathlib import Path
import json
import os
import sys
import resource
sys.path.insert(0, str(Path(__file__).resolve().parent))
from machines import Planned, NumpyHost, reader
from equivalent import physical, same
from fastreader import Model, Host
from fastkernel import Kernel, ref, ROOT, np, check, sha, workspace

VARIANTS = {"encoding": (False, False), "cmov": (False, True), "register": (True, False),
            "scheduled": (True, True), "bounded": (True, True, True)}


def check_panel(i, x, cells, packet, units, host, previous):
    h = host.features(x)
    p = host.pack(x, h)
    raw = units["default"].run(p)
    check(sha(x.tobytes()) == previous["symbols"])
    check(sha(raw.tobytes()) == previous["all_words"])
    for name in VARIANTS:
        y = host.dispatch(units[name], p)
        same(y, raw, name)
    target = Model(host, units["default"], packet).gate(raw, x, h)
    for host2, key in ((host, "scheduled"), (host, "bounded"), (NumpyHost(cells), "scheduled")):
        actual = Model(host2, units[key], packet)(x)
        for k in target:
            same(actual[k], target[k], k)
    check(sha(target["score"].tobytes()) == previous["protected"])
    print(i, len(x), "matched", flush=True)
    return dict(n=len(x), horizon=x.shape[1], all_words=previous["all_words"],
                scores=previous["protected"], disagreements=0)


def guard(packet):
    x = next(ref.panels())[2][:4]
    tests = 0
    for host in ("fast", "numpy"):
        for bounded in (True, False):
            with reader(packet, projection=host, bounded=bounded) as call:
                data = call(x)
                check(len(data["score"]) == len(x))
                try:
                    call(x*0)
                except ValueError:
                    tests += 1
            try:
                call(x)
            except ValueError:
                tests += 1
    check(tests == 8)
    return tests


def main():
    check(all(os.environ.get(k) == "1" for k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS")))
    packet = physical()
    cells = ref.load()
    frozen = (ROOT/"EQUIV.json").read_bytes()
    check(sha(frozen) == "f97e3dcfa31288c9bb27a6b6d99cc82294e1a1f4b9d4d1e6892337701cef8647")
    old = json.loads(frozen)
    with workspace() as ctx:
        host = Host(ctx, cells)
        units = {"default": Kernel(ctx, packet)}
        for name, args in VARIANTS.items():
            units[name] = Planned(ctx, packet, *args)
        check(units["default"].receipt == old["receipts"]["hia"])
        check(all(unit.receipt["ir"] == old["receipts"]["hia"]["ir"]
                  for name, unit in units.items() if name != "bounded"))
        rows = [check_panel(i, x, cells, packet, units, host, old["rows"][i])
                for i, _, x in ref.panels()]
        receipts = {k: unit.receipt for k, unit in units.items()}
    result = dict(physical=sha(packet), equivalence=sha(frozen), receipts=receipts,
                  rows=rows, scope_rejections=guard(packet))
    b = ref.encode(result)
    dest = ROOT/"PLANS.json"
    if sys.argv[1:] == ["--write"]:
        with dest.open("xb") as f:
            f.write(b)
    else:
        check(not sys.argv[1:] and b == dest.read_bytes())
    print(dest.name, len(b), sha(b), "peak KiB", resource.getrusage(resource.RUSAGE_SELF).ru_maxrss, flush=True)


if __name__ == "__main__":
    main()
