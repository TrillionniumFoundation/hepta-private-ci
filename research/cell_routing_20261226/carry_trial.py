"""Independent checks, late input interventions and small-domain exercises."""
import base64
from dataclasses import FrozenInstanceError
from itertools import product
import json
from pathlib import Path
import sys

from carry_host import (CORE, PLAN, MAP, MAX, WORK, Balance, Guard, Observer, arguments,
                        build, cases, compare, digest, early, inputs, late, replay, require, reveal, route)

HERE = Path(__file__).resolve().parent
SERVICE = "e907d3d6879bf9af68d74d472a070d2b589af5a2321a5e473d2f95d8b5bbdd1d"
RECEIPT = "7095012e5cfa80749873d6b1724f5e309c96bbc4558a93c7f516c98df026361c"


def retained(receipt, encoded, dest):
    from hepta.elf_shared_abi import inspect_owned_shared_elf
    require(digest(receipt) == RECEIPT, "build receipt")
    r = json.loads(receipt.read_bytes())
    require(r["core_sha256"] == r["candidate"]["sha256"] == CORE and
            r["native_artifact"]["sha256"] == SERVICE and not r["foreign_buffer_exports"], "build input")
    require(r["signatures"] == {"remaining":{"params":["u32"]*5,"returns":["u32"]}}, "signature")
    data = base64.b64decode(encoded.read_bytes(), validate=True)
    with dest.open("xb") as f:
        f.write(data)
    require(digest(dest) == SERVICE, "native receipt")
    inspect_owned_shared_elf(data, ("remaining",))
    return Guard(dest, SERVICE), dict(image=SERVICE, receipt=RECEIPT, object=r["object_sha256"])


def rejected(fn, *args):
    try:
        fn(*args)
    except ValueError:
        return
    raise ValueError("accepted negative control")


def exercise(fn):
    valid = invalid = 0
    for args in product(range(8), repeat=5):
        value = args[0]-sum(args[1:])
        if value >= 0:
            require(fn(*args) == value, "small")
            valid += 1
        else:
            rejected(fn, *args)
            invalid += 1
    edges = [(MAX, MAX, 0, 0, 0), (MAX, 0, 0, 0, MAX), (MAX, 2**31, 0, 2**31-1, 0),
             (MAX, 0, 0, 0, 0), (2**31, 0, 1, 1, 2), (0, 0, 0, 0, 0)]
    for args in edges:
        require(fn(*args) == args[0]-sum(args[1:]), "edge")
    bad = [(MAX, MAX, 1, 0, 0), (MAX, MAX, MAX, MAX, MAX), (1, 0, 0, 2, 0),
           (10, 2, 3), (10, 2, 3, 1, 0, 0)]
    for i in range(5):
        for x in (-1, MAX+1, .0, False, "0", None):
            args = [7, 0, 0, 0, 0]
            args[i] = x
            bad.append(tuple(args))
    for args in bad:
        rejected(fn, *args)
    return dict(small_valid=valid, small_rejected=invalid, other_valid=len(edges), other_rejected=len(bad))


def diagnostic(fn):
    choices = ((2,0,0,0), (0,3,0,0), (0,0,4,0), (0,0,0,5))
    runs = []
    for spent in (7, 12):
        observer = Observer(fn)
        first, rest = route(observer, 24, (spent,0,0,0), choices)
        require(all(r.units == 24-spent for r in rest), "carry")
        require(all(e[0] == observer.events[0][-1] for e in observer.events[1:]), "forwarding")
        try:
            first.returned = 24
        except FrozenInstanceError:
            pass
        else:
            raise ValueError("parent mutable")
        runs.append(observer.events)
    require([r[-1]-s[-1] for r,s in zip(*runs, strict=True)] == [5]*5, "causal response")
    # An inconsistent changed first result must be stopped before any second call.
    rogue = Observer(lambda *_: 16)
    rejected(route, rogue, 24, (7,0,0,0), choices)
    require(len(rogue.events) == 1, "bad state propagation")
    # Independently substitute two valid parent receipts at the reveal boundary.
    # These events are test doubles, never counted as a native order.
    synthetic = []
    for credit in (6, 13):
        first = early(lambda *_: credit, 24, (24-credit,0,0,0))
        catch = Observer(lambda b, *s: b-sum(s))
        reveal(catch, first, choices)
        require([e[0] for e in catch.events] == [credit]*4, "receipt forwarding")
        synthetic.append(catch.events)
    rejected(late, fn, first, (14,0,0,0))
    rejected(reveal, fn, first, choices[:-1])
    return dict(native=runs, rejected_stub_calls=len(rogue.events), stub_late=synthetic, frozen=True)


def run(repo, raw, workload, mapping, receipt, service, out):
    local, compiled = build(repo, raw, out.parent/"compiled")
    saved, artifact = retained(receipt, service, out.parent/"retained.so")
    rows = replay(local, workload, mapping)
    again = replay(saved, workload, mapping)
    require(rows == again, "retained vs local")
    checks = [exercise(fn) for fn in (local, saved)]
    changes = [diagnostic(fn) for fn in (local, saved)]
    require(checks[0] == checks[1] and changes[0] == changes[1], "controls")
    independent = 0
    for group, batch in cases(workload, mapping):
        original = inputs(batch)
        for case in batch[1:]:
            case["arguments"][0] = None
            del case["expected"]
        del batch[0]["expected"]
        require(inputs(batch) == original, "source late budget leak")
        independent += 1
    info = dict(plan=PLAN, compiled=compiled, retained=artifact, workload=WORK, mapping=MAP,
                identical=True, checks=checks[0], controls=changes[0], isolated=independent,
                real_orders=False, production=False, settlement=False, records=rows,
                scripts={n:digest(HERE/n) for n in ("carry_host.py", "carry_trial.py")})
    with out.open("x") as f:
        print(json.dumps(info, sort_keys=True, separators=(",", ":")), file=f)
    print("both", len(rows), sum(len(x["events"]) for x in rows), checks[0])


if __name__ == "__main__":
    run(*(Path(p).resolve() for p in sys.argv[1:]))
