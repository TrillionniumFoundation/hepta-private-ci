"""Generate frozen synthetic targets; return no truth vectors to the solver."""
from decimal import Decimal, localcontext
import hashlib
import importlib.util
import json
from pathlib import Path
import time

import mpmath as mp


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
REFERENCE = HERE.parent / "feature_identifiability_20261230_r2/model.py"
DESIGN = HERE.parent / "feature_window_inverse_20261230_r2/DESIGN.json"
PINS = {
    REFERENCE: "8b3a1bd89ae014e77ad52497ac584839070f227a4e7e7bdcc452656d7f5c90f0",
    DESIGN: "1c80b68c78dfb54f61999145d2a0f0b5628d274101d30935ad8e0c5f316e8ff7",
}
DIRECTIONS = (
    ("1", "-1", ".5", "-.5", ".25", "-.25", ".75"),
    ("-.25", ".5", "-1", ".75", "-.5", ".25", "-.75"),
    (".4", ".3", "-.2", "-1", ".6", ".5", "-.1"),
)
NOISE = ("1", "-1", ".5", "0", "-.25", ".75", "-.5")
CASES = (("clean_d1", 0, 16, "0"), ("clean_d2", 1, 8, "0"),
         ("clean_d3", 2, 4, "0"), ("noise_small_d2", 1, 8, "1e-13"),
         ("noise_large_d3", 2, 4, "1e-11"))


def write(directory):
    started = time.perf_counter()
    for path, expected in PINS.items():
        if hashlib.sha256(path.read_bytes()).hexdigest() != expected:
            raise ValueError("Frozen fixture source differs")
    design = json.loads(DESIGN.read_text())
    spec = importlib.util.spec_from_file_location("target_fixture_exact_reference", REFERENCE)
    reference = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(reference)
    targets, truths = [], {}
    calls, builds = 0, 0

    def observations(z):
        nonlocal calls, builds
        builds += 1
        eta = [mp.mpf(c) + mp.mpf(s) * mp.mpf(v)
               for c, s, v in zip(design["center"], design["coordinate_scales"], z)]
        h = reference.ClosedHX(reference.physical_theta(eta))
        cache, result = {}, []
        for item in design["observations"]:
            if item["asset"] not in cache:
                cache[item["asset"]] = h.observe(mp.mpf(item["asset"]))
                calls += 1
            result.append(cache[item["asset"]][("Call", "F", "G").index(item["channel"])])
        return result

    with mp.workdps(100):
        for name, direction_index, divisor, noise in CASES:
            with localcontext() as context:
                context.prec = 100
                z = [str(Decimal("1e-5") * Decimal(v) / divisor) for v in DIRECTIONS[direction_index]]
            values = observations(z)
            target = [mp.nstr(v + mp.mpf(noise) * mp.mpf(n), 45) for v, n in zip(values, NOISE)]
            targets.append({"name": name, "target": target})
            truths[name] = {"coordinates": z, "direction_index": direction_index,
                            "amplitude": str(Decimal("1e-5") / divisor),
                            "added_observation_noise_scale": noise,
                            "expected_solver_status": "converged"}
        center = observations(["0"] * 7)
        for name, change, expected in (
                ("selfmap_unverified", "3e-10", "self_map_not_verified"),
                ("outside_image", "1e-8", "proved_no_root_in_box")):
            values = list(center)
            values[1] += mp.mpf(change)
            targets.append({"name": name, "target": [mp.nstr(v, 45) for v in values]})
            truths[name] = {"coordinates": None, "expected_solver_status": expected,
                            "center_observation_component": 1, "increment": change}
    directory.mkdir(parents=True, exist_ok=True)
    files = {"TARGETS.json": {"schema": "hepta.hcsn.target-inverse.targets.v1", "targets": targets},
             "TRUTHS.json": {"schema": "hepta.hcsn.target-inverse.truths.v1", "truths": truths}}
    hashes = {}
    for name, value in files.items():
        path = directory / name
        if path.exists():
            raise ValueError("Refuse to overwrite fixture: " + str(path))
        content = json.dumps(value, indent=2) + "\n"
        path.write_text(content)
        hashes[name] = hashlib.sha256(content.encode()).hexdigest()
    return {"target_count": len(targets), "scalar_model_builds": builds,
            "physical_asset_observer_calls": calls, "mp_dps": 100,
            "target_significant_decimal_digits": 45,
            "source_sha256": {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest() for p in PINS},
            "artifact_sha256": hashes, "seconds": time.perf_counter() - started}
