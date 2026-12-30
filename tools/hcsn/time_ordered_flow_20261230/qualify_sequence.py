"""Frozen independent references, vertex checks and cold-process law recovery."""
import argparse
from dataclasses import replace
from fractions import Fraction as F
import hashlib
from itertools import product
import json
from pathlib import Path
import platform
import subprocess
import sys
import tempfile
import time

import mpmath as mp
import numpy as np
import scipy
from scipy.integrate import solve_ivp

from .flow import plan
from .sequence import Law, advance, dumps, extreme, loads

HERE = Path(__file__).resolve().parent
PROTOCOL = json.loads((HERE/"SEQUENCE_PROTOCOL.json").read_text())
OPTIONS = {"bits": PROTOCOL["integer_bits"], "max_terms": PROTOCOL["max_terms"]}


def schedules(size):
    rng = np.random.default_rng(PROTOCOL["seed"]+size)
    result = []
    for k in range(PROTOCOL["segments"][str(size)]):
        matrices = []
        for _ in range(2):
            q = rng.integers(0, 9, (size, size))/8
            q *= rng.random((size, size)) < 0.3
            np.fill_diagonal(q, 0)
            for i in range(size):
                q[i, (i+1) % size] += 0.25
            matrices.append(q)
        if size == 2:
            matrices = [np.array([[0., .125+k/8], [.375, 0.]]),
                        np.array([[0., .75], [.25+k/8, 0.]])]
        result.append(plan(*matrices, PROTOCOL["durations"][k], PROTOCOL["tolerance"]))
    return tuple(result)


def initial(size):
    center = (F(1, 10), F(9, 10)) if size == 2 else (F(1, size),)*size
    radius = F(*PROTOCOL["uncertainty_radius"])
    return Law(tuple(x-radius for x in center), tuple(x+radius for x in center))


def vertices(law):
    n, found = len(law.lower), set()
    for free in range(n):
        fixed = [i for i in range(n) if i != free]
        for choices in product((0, 1), repeat=n-1):
            point = [F()]*n
            for i, choice in zip(fixed, choices):
                point[i] = (law.lower, law.upper)[choice][i]
            point[free] = 1-sum(point, F())
            if law.lower[free] <= point[free] <= law.upper[free]:
                found.add(tuple(point))
    return sorted(found)


def ode_transition(plans):
    size = len(plans[0].left)
    current = np.eye(size)
    for schedule in plans:
        left, right = np.array(schedule.left, float), np.array(schedule.right, float)
        duration = float(schedule.duration)
        out = solve_ivp(lambda t, p: (p.reshape(size, size) @
                        (left+(right-left)*(t/duration))).ravel(),
                        (0., duration), current.ravel(), method="DOP853",
                        rtol=PROTOCOL["ode_rtol"], atol=PROTOCOL["ode_atol"])
        if not out.success:
            raise ArithmeticError(out.message)
        current = out.y[:, -1].reshape(size, size)
    return current


def high(value):
    return mp.mpf(value.numerator)/value.denominator


def two_state_reference(plans, prior):
    p = high(prior[1])
    for schedule in plans:
        a0, a1 = high(schedule.left[0][1]), high(schedule.right[0][1])
        k0, k1 = a0+high(schedule.left[1][0]), a1+high(schedule.right[1][0])
        t = high(schedule.duration)
        integrated = (k0+k1)*t/2
        p = p*mp.exp(-integrated)+mp.quad(lambda s: (a0+(a1-a0)*s/t)*mp.exp(
            -(k0*(t-s)+(k1-k0)*(t*t-s*s)/(2*t))), [0, t])
    return [1-p, p]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--resume", type=Path)
    parser.add_argument("--dimension", type=int)
    args = parser.parse_args()
    if args.resume:
        if args.dimension not in PROTOCOL["dimensions"]:
            parser.error("unsupported resume dimension")
        state = loads(args.resume.read_text())
        print(dumps(advance(state, schedules(args.dimension)[PROTOCOL["cold_prefix_segments"]:], **OPTIONS)))
        return 0
    if args.output is None or args.output.exists():
        parser.error("--output must name a new result file")
    started = time.perf_counter()
    sources = {name: (HERE/name).read_bytes() for name in
               ("flow.py", "sequence.py", "qualify_sequence.py", "SEQUENCE_PROTOCOL.json")}
    checks, failures, cases, vertex_cases, rejections = [], [], [], [], []

    def check(name, condition, detail=None):
        row = {"name": name, "passed": bool(condition), "detail": detail}
        checks.append(row)
        if not condition:
            failures.append(row)

    try:
        check("frozen_flow_identity", hashlib.sha256(sources["flow.py"]).hexdigest() == PROTOCOL["flow_sha256"])
        rng = np.random.default_rng(PROTOCOL["seed"])
        for index in range(PROTOCOL["greedy_vertex_cases"]):
            size = PROTOCOL["greedy_vertex_dimensions"][index % 3]
            mass = rng.integers(1, 9, size)
            center = tuple(F(int(x), int(sum(mass))) for x in mass)
            radius = F(int(rng.integers(1, 4)), 16)
            law = Law(tuple(max(F(), x-radius) for x in center), tuple(min(F(1), x+radius) for x in center))
            if index % 4 == 0:
                law = Law((F(),)*size, (F(1),)*size)
            elif index % 4 == 1:
                law = Law(center, center)
            costs = tuple(F(int(x), 8) for x in rng.integers(-7, 9, size))
            points = vertices(law)
            objectives = [sum((x*c for x, c in zip(p, costs)), F()) for p in points]
            check("greedy_vs_vertices", extreme(law, costs) == min(objectives)
                  and extreme(law, costs, maximize=True) == max(objectives), index)
            check("tightening_preserves_vertices", vertices(law.tighten()) == points, index)
            vertex_cases.append({"case": index, "dimension": size, "vertices": len(points),
                "law": json.loads(dumps(law)), "costs": list(map(str, costs)),
                "minimum": str(min(objectives)), "maximum": str(max(objectives))})
        for size in PROTOCOL["dimensions"]:
            law, plans = initial(size), schedules(size)
            begin = time.perf_counter()
            whole = advance(law, plans, **OPTIONS)
            elapsed = time.perf_counter()-begin
            points = vertices(law)
            reference = np.array(points, float) @ ode_transition(plans)
            lo, hi = np.array(whole.lower, float), np.array(whole.upper, float)
            margin = float(min(np.min(reference-lo), np.min(hi-reference)))
            check("all_initial_vertices_ODE_enclosed", margin >= 0, {"dimension": size, "margin": margin})
            check("canonical_round_trip", loads(dumps(whole)) == whole, size)
            check("empty_sequence_identity", advance(law, ()) == law, size)
            prefix = advance(law, plans[:PROTOCOL["cold_prefix_segments"]], **OPTIONS)
            with tempfile.TemporaryDirectory(prefix="hcsn-sequence-") as directory:
                checkpoint = Path(directory)/"prefix.json"
                checkpoint.write_text(dumps(prefix))
                child = subprocess.run([sys.executable, "-m", "tools.hcsn.time_ordered_flow_20261230.qualify_sequence",
                    "--resume", str(checkpoint), "--dimension", str(size)], cwd=HERE.parents[2],
                    text=True, capture_output=True, timeout=120)
            restored = loads(child.stdout.strip()) if child.returncode == 0 else None
            check("cold_process_exact_endpoints", restored == whole, {"dimension": size, "returncode": child.returncode})
            cases.append({"dimension": size, "plans": [p.summary() for p in plans],
                "basis_calls": size*len(plans), "basis_steps": size*sum(p.steps for p in plans),
                "initial": json.loads(dumps(law)), "final": json.loads(dumps(whole)),
                "initial_vertices_checked": len(points), "ODE_margin": margin, "advance_seconds": elapsed,
                "cold_process": {"returncode": child.returncode, "prefix": json.loads(dumps(prefix)),
                    "restored": json.loads(child.stdout) if restored else None, "stderr": child.stderr,
                    "identical": restored == whole, "stdout_sha256": hashlib.sha256(child.stdout.encode()).hexdigest()}})
            if size == 2:
                with mp.workdps(PROTOCOL["two_state_digits"]):
                    for prior in points+[(F(1, 10), F(9, 10))]:
                        truth = two_state_reference(plans, prior)
                        check("two_state_integrating_factor", all(high(a) <= b <= high(c)
                              for a, b, c in zip(whole.lower, truth, whole.upper)), list(map(str, prior)))
                check("explicit_box_contains_decimal_and_F64_coordinates", all(
                    a <= F(x) <= b for a, x, b in zip(law.lower, [.1, .9], law.upper)))
        law, plans = initial(2), schedules(2)
        doc = json.loads(dumps(law))
        tiny = [[0., float.fromhex("0x0.0000000000001p-1022")], [.5, 0.]]
        huge = [[0., 2.**512], [.5, 0.]]
        bad = [lambda: Law((F(-1), F()), (F(1), F(1))),
            lambda: Law((F(3, 4),)*2, (F(1),)*2), lambda: Law((F(),)*2, (F(1, 4),)*2),
            lambda: Law((.1, .9), (F(1),)*2), lambda: Law((F(),)*17, (F(1),)*17),
            lambda: Law((F(1, 1 << 4097), F()), (F(1),)*2),
            lambda: loads(json.dumps({**doc, "schema": "wrong"})),
            lambda: loads(json.dumps({**doc, "dimension": True})),
            lambda: loads(json.dumps({**doc, "lower": [["1", "0"], ["0", "1"]]})),
            lambda: loads(json.dumps({**doc, "lower": [["2", "4"], ["0", "1"]]})),
            lambda: loads('{"schema":"duplicate",'+dumps(law)[1:]), lambda: loads(" "*131073),
            lambda: advance(law, plans, bits=15), lambda: advance(law, plans, max_terms=31),
            lambda: advance(law, plans, max_basis_calls=1), lambda: advance(law, plans, max_basis_steps=1),
            lambda: advance(law, (plans[0],)*17), lambda: advance(law, schedules(3)),
            lambda: advance(law, (replace(plans[0], bound=plans[0].bound+1),)),
            lambda: advance(law, (plan(tiny, tiny, .125, .01),)),
            lambda: advance(law, (plan(huge, huge, .125, .01),)),
            lambda: advance(law, (plan([[0., .5], [.5, 0.]], [[0., .5], [.5, 0.]], 2.**-1074, .01),)),
            lambda: extreme(law, (.1, .9)), lambda: advance(law, iter(plans))]
        for i, callback in enumerate(bad):
            try:
                callback()
            except ValueError as exc:
                rejections.append({"case": i, "reason": str(exc)})
                check("reject_invalid", True, i)
            else:
                check("reject_invalid", False, i)
    except Exception as exc:
        check("unhandled_qualification_exception", False, {"type": type(exc).__name__, "message": str(exc)})
    check("sources_unchanged", all((HERE/k).read_bytes() == v for k, v in sources.items()))
    result = {"schema": "hepta.hcsn.sequence-result.v1", "protocol": PROTOCOL,
        "checks": len(checks), "check_records": checks, "failures": failures, "all_passed": not failures,
        "cases": cases, "vertex_cases": vertex_cases, "rejections": rejections,
        "source_sha256": {k: hashlib.sha256(v).hexdigest() for k, v in sources.items()},
        "environment": {"python": platform.python_version(), "numpy": np.__version__,
            "scipy": scipy.__version__, "mpmath": mp.__version__, "platform": platform.platform()},
        "elapsed_seconds": time.perf_counter()-started, "scope": PROTOCOL["scope"]}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x") as handle:
        json.dump(result, handle, indent=2, allow_nan=False)
        handle.write("\n")
    print(json.dumps({"checks": len(checks), "failures": failures, "elapsed_seconds": result["elapsed_seconds"]}))
    return int(bool(failures))


if __name__ == "__main__":
    raise SystemExit(main())
