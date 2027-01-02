"""One bounded exact reference run; no model, trajectory or native execution."""
import hashlib
import importlib.util
import itertools
import json
import os
from pathlib import Path
import resource
import signal
import sys
import time
from fractions import Fraction as Q

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "posterior_control_attempt_r0"


def identity(path):
    b = path.read_bytes()
    return {"name": path.name, "bytes": len(b), "sha256": hashlib.sha256(b).hexdigest()}


def dump(path, value):
    with path.open("x") as f:
        json.dump(value, f, ensure_ascii=False, sort_keys=True, indent=2)
        f.write("\n")
        f.flush()
        os.fsync(f.fileno())


def qwire(x):
    if type(x) is Q:
        return [x.numerator, x.denominator]
    if isinstance(x, (tuple, list)):
        return [qwire(v) for v in x]
    if isinstance(x, dict):
        return {k: qwire(v) for k, v in x.items()}
    return x


def hamiltonian(u, g, s, lam):
    return g * u + lam * u * u / (2 * s * s)


def oracle(g, s, lam, cap, active):
    if not active:
        return Q(0)
    # Derivative at each endpoint selects the constrained quadratic minimum.
    slope = lam / (s * s)
    if g - slope * cap >= 0:
        return -cap
    if g + slope * cap <= 0:
        return cap
    return -g / slope


def gradients(kind, x, p):
    # Three declared local value fields, differentiated independently of Z.
    if kind == "belief_linear":  # V = (7/3) p
        return tuple(Q(0) for _ in x), Q(7, 3)
    if kind == "affine":  # V = sum a_i x_i + (7/3) p
        return tuple(Q((-1)**i * (i + 1), 5) for i in range(len(x))), Q(7, 3)
    if kind == "coupled_quadratic":
        # V = sum[(i+1)x_i^2/2 + b_i x_i p] + 7p^2/6.
        b = tuple(Q((-1)**i * (i + 2), 4) for i in range(len(x)))
        return tuple((i + 1) * t + b[i] * p for i, t in enumerate(x)), Q(7, 3) * p + sum(bi * t for bi, t in zip(b, x))
    raise ValueError(kind)


def main():
    OUT.mkdir(mode=0o700)  # Existing attempt refuses instead of overwriting.
    resource.setrlimit(resource.RLIMIT_CPU, (20, 25))
    resource.setrlimit(resource.RLIMIT_AS, (512 << 20, 512 << 20))
    resource.setrlimit(resource.RLIMIT_FSIZE, (16 << 20, 16 << 20))
    signal.alarm(30)
    start, cpu = time.monotonic(), time.process_time()
    sources = [ROOT / n for n in ("posterior_control_contract_r0.py", Path(__file__).name, "POSTERIOR_CONTROL_PROTOCOL_R0.json")]
    before = [identity(p) for p in sources]
    protocol = json.loads(sources[-1].read_text())
    assert protocol["vector_cases"] == 1080 and protocol["coordinate_cases"] == 2520
    dump(OUT / "START.json", {"sources": before, "python": sys.version,
         "limits": {"cpu": [20, 25], "as_bytes": 512 << 20,
                    "fsize_bytes": 16 << 20, "alarm_seconds": 30}})
    spec = importlib.util.spec_from_file_location("frozen_contract", sources[0])
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    records, coordinates, old_strictly_worse = [], 0, 0
    for m, p, lam, cap, family, activity in itertools.product(
        (1, 2, 4), (Q(0), Q(1, 5), Q(1, 2), Q(4, 5), Q(1)),
        (Q(1, 3), Q(1), Q(3)), (Q(0), Q(1, 8), Q(1), Q(4)),
        ("belief_linear", "affine", "coupled_quadratic"), ("all", "alternating"),
    ):
        s = tuple(Q(i + 1, 2) for i in range(m))
        x = tuple(Q(i + 1, 3) for i in range(m))
        gap = tuple(Q(v) for v in (-2, 0, 3, -1)[:m])
        active = tuple(activity == "all" or i % 2 == 1 for i in range(m))
        gx, gp = gradients(family, x, p)
        q = p * (1 - p)
        # The original separated diffusion, not the candidate action formula.
        z = tuple(si * gi - q * di * gp / si for si, gi, di in zip(s, gx, gap))
        scaled_z = tuple(si * zi for si, zi in zip(s, z))
        got = module.posterior_box_action(scaled_z=scaled_z, posterior_gradient=gp,
            posterior=p, drift_gap=gap, energy_scale=lam, caps=(cap,) * m, active=active)
        expected = tuple(oracle(gi, si, lam, cap, en) for gi, si, en in zip(gx, s, active))
        assert got == expected
        values, old = [], []
        for u, gi, si, zi, en in zip(got, gx, s, z, active):
            coordinates += 1
            value = hamiltonian(u, gi, si, lam) if en else Q(0)
            old_u = min(cap, max(-cap, -si * zi / lam)) if en else Q(0)
            old_value = hamiltonian(old_u, gi, si, lam) if en else Q(0)
            assert old_value >= value
            # Independent exact objective comparisons at a declared finite grid.
            for k in range(-8, 9):
                probe = cap * Q(k, 8) if en else Q(0)
                assert hamiltonian(probe, gi, si, lam) >= value
            if family == "belief_linear":
                assert u == 0
                old_strictly_worse += int(old_value > value)
            values.append(value)
            old.append({"action": old_u, "hamiltonian": old_value})
        records.append(qwire({"m": m, "p": p, "lambda": lam, "cap": cap,
            "family": family, "activity": activity, "active": active, "x": x,
            "sqrt_2D": s, "drift_gap": gap, "V_x": gx, "V_p": gp,
            "Z": z, "scaled_Z": scaled_z, "action": got, "oracle": expected,
            "hamiltonian": values, "old_Z_only": old}))
    assert len(records) == 1080 and coordinates == 2520 and old_strictly_worse > 0
    # Same innovation coefficient, different physical control: no universal Z-only head.
    p, q, gap, s, lam = Q(1, 2), Q(1, 4), Q(1), Q(1), Q(1)
    z_a = Q(0)
    z_b = s * Q(1, 4) - q * gap * Q(1) / s
    assert z_a == z_b == 0
    ua, ub = oracle(Q(0), s, lam, Q(1), True), oracle(Q(1, 4), s, lam, Q(1), True)
    assert ua == 0 and ub == Q(-1, 4)
    # Clipping the first term before adding correction violates the optimum.
    before_clip = min(Q(1, 2), Q(1)) - Q(1)
    whole_clip = min(Q(1, 2), max(Q(-1, 2), Q(1) - Q(1)))
    assert before_clip == Q(-1, 2) and whole_clip == 0
    defaults = dict(scaled_z=(Q(0),), posterior_gradient=Q(1), posterior=Q(1, 2),
        drift_gap=(Q(1),), energy_scale=Q(1), caps=(Q(1),), active=(True,))
    bad = [("posterior_negative", {"posterior": Q(-1)}),
           ("posterior_above_one", {"posterior": Q(2)}),
           ("posterior_float", {"posterior": .5}),
           ("missing_derivative", {"posterior_gradient": None}),
           ("zero_energy", {"energy_scale": Q(0)}),
           ("negative_energy", {"energy_scale": Q(-1)}),
           ("negative_cap", {"caps": (Q(-1),)}),
           ("extent_mismatch", {"caps": ()}),
           ("empty_extent", {"scaled_z": ()}),
           ("bool_activity_required", {"active": (1,)}),
           ("float_coordinate", {"scaled_z": (0.0,)}),
           ("shared_budget", {"constraint": "shared_energy_budget"})]
    rejections = []
    for name, change in bad:
        try:
            module.posterior_box_action(**(defaults | change))
        except ValueError as e:
            rejections.append({"name": name, "type": type(e).__name__, "message": str(e)})
        else:
            raise AssertionError("accepted " + name)
    after = [identity(p) for p in sources]
    assert before == after
    result = {"schema": "hepta.posterior-control.exact-contract.r0", "accepted": True,
        "vector_cases": len(records), "coordinate_cases": coordinates,
        "old_Z_only_strictly_worse_belief_coordinates": old_strictly_worse,
        "same_Z_different_actions": qwire({"Z_a": z_a, "Z_b": z_b, "u_a": ua, "u_b": ub}),
        "clip_after_sum": qwire({"correct": whole_clip, "wrong_order": before_clip}),
        "rejections": rejections, "records": records, "sources_before": before,
        "sources_after": after, "wall_seconds": time.monotonic() - start,
        "cpu_seconds": time.process_time() - cpu, "maxrss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        "model_calls": 0, "trajectories": 0, "native_calls": 0, "physical_actions": 0,
        "arithmetic": "exact rational local contract; no binary64 or HIA qualification"}
    dump(OUT / "RESULT.json", result)
    print(json.dumps({"accepted": True, "vectors": len(records), "coordinates": coordinates,
        "rejections": len(rejections), "old_wrong_belief_coordinates": old_strictly_worse,
        "wall_seconds": result["wall_seconds"], "result": identity(OUT / "RESULT.json")}, sort_keys=True))


if __name__ == "__main__":
    main()
