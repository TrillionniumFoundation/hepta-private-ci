"""Short exact-reference and rejection/invariant checks; never scientific E."""

import argparse
from dataclasses import replace
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
import platform
import sys
import time

import numpy as np

HERE = Path(__file__).resolve().parent
REFERENCE = HERE.parents[1] / "cell_system_audit_20261222" / "state_risk_v1"
sys.path.insert(0, str(REFERENCE))
from uniform_mixture_v1.mixture_filter import declared_hypotheses, initial_mixture, mixture_update
from bounded_filter import BoundedUniformObserver
from v2.data import world_data


def invariants(state):
    mass, live = state.mass, np.isfinite(state.log_weight)
    assert np.isfinite(mass).all()
    assert abs(float(np.exp(state.log_weight).sum()) - 1) < 3e-12
    assert np.max(np.abs(mass[live, :, 0].sum(axis=1) - 1)) < 3e-12
    f = mass[:, :, 0]
    violation = max(0., float(-f.min()))
    violation = max(violation, float(np.max(np.abs(mass[:, :, 1] - mass[:, :, 4]))))
    for offset in (1, 4):
        v, m, s = (mass[:, :, offset + k] for k in range(3))
        violation = max(violation, float(np.max(-v)), float(np.max(v - f)),
                        float(np.max(-s)), float(np.max(s - v)),
                        float(np.max(np.abs(m) - v)), float(np.max(m * m - v * s)))
    assert violation < 3e-12, violation
    assert not state.mass.flags.writeable and not state.log_weight.flags.writeable
    return violation


def compare_case(name, hypotheses, observations, payloads, exact_all_steps=False):
    oracle = initial_mixture(hypotheses, (F(1, len(hypotheses)),) * len(hypotheses))
    observers = [BoundedUniformObserver(hypotheses, bins) for bins in (2, 16, 64, 128)]
    states = [observer.initial_state() for observer in observers]
    rows, exact_log_evidence = [], 0.
    for t, (observation, payload_code) in enumerate(zip(observations, payloads)):
        oracle, truth = mixture_update(oracle, tuple(map(int, observation)), F(payload_code, 2048))
        exact_log_evidence += float(np.log(float(truth["evidence"])))
        for j, observer in enumerate(observers):
            before = states[j]
            states[j], measured = observer.step(before, observation, payload_code)
            errors = {key: float(np.max(np.abs(np.asarray(truth[key], dtype=float) - measured[key])))
                      for key in ("profile_probability", "event_probability", "moments")}
            errors["log_evidence"] = abs(float(np.log(float(truth["evidence"]))) - measured["log_evidence"])
            violation = invariants(states[j])
            if t == 0 or exact_all_steps:
                assert max(errors.values()) < 2e-9, (name, t, observer.bins, errors)
            rows.append({"step": t + 1, "bins": observer.bins, "absolute_error": errors,
                         "invariant_violation": violation})
            assert before.steps == t
    return {"case": name, "steps": len(observations), "rows": rows,
            "exact_cumulative_log_evidence": exact_log_evidence,
            "observations": [list(map(int, row)) for row in observations], "payload_codes": payloads}


def run():
    hypotheses = declared_hypotheses()
    small = tuple(replace(h, model=replace(h.model,
                  means=((F(-1, 4),), (F(1, 4),), (F(3, 4),)), direction=(1,), quantum=8))
                  for h in hypotheses)
    observations = [(0,), (3,), (2,), (4,), (1,), (0,), (-1,), (2,)]
    payloads = [2048, -2048, 0, 512, -1024, 2048, 0, -512]
    cases = [compare_case("eight_profiles_shared_information", small, observations, payloads)]
    cases.append(compare_case("iid_components_keep_exact_marginal", tuple(h for h in small if h.noise_mode == "iid"),
                              observations, payloads, exact_all_steps=True))
    model = hypotheses[-1].model
    boundary = tuple(int((mu + direction * F(7, 8)) * model.quantum)
                     for mu, direction in zip(model.means[0], model.direction))
    cases.append(compare_case("actual_Q24_boundary_eight_steps", hypotheses,
                              [boundary] * 8, payloads))
    # A separate fixed implementation-check seed exercises nonzero target state
    # under actual four-coordinate quantization. It is never a scientific E seed.
    measured = world_data(2026122399, "noise_shift_shared", 1, 8)
    cases.append(compare_case("actual_Q24_mixed_eight_steps", hypotheses,
                              measured["observation_q24"][0],
                              list(map(int, measured["payload_code"][0]))))
    observer = BoundedUniformObserver(hypotheses, 16, max_steps=1)
    state = observer.initial_state()
    original = (state.log_weight.tobytes(), state.mass.tobytes(), state.steps)
    rejected = []
    for name, words, payload in (
        ("zero_evidence", ((1 << 31) - 1,) * 4, 0),
        ("wrong_width", (0,), 0), ("float_words", (0.,) * 4, 0),
        ("payload_overflow", (0,) * 4, 2049), ("bool_payload", (0,) * 4, True),
    ):
        try:
            observer.step(state, words, payload)
        except ValueError:
            rejected.append(name)
        else:
            raise AssertionError(name)
        assert original == (state.log_weight.tobytes(), state.mass.tobytes(), state.steps)
    negative = state.mass.copy()
    negative[0, 0, 0] = -1.
    invalid_moment = state.mass.copy()
    invalid_moment[0, 0, 2] = .1
    mismatched_presence = state.mass.copy()
    mismatched_presence[0, 0, 1] = .01
    alternate = (replace(hypotheses[0], model=replace(hypotheses[0].model,
                 nuisance_half_width=F(2))), *hypotheses[1:])
    other_contract = BoundedUniformObserver(alternate, 16, max_steps=1).contract
    for name, invalid_state in (
        ("different_model_contract", replace(state, contract=other_contract)),
        ("negative_joint_mass", replace(state, mass=negative)),
        ("unnormalized_profile_weights", replace(state, log_weight=state.log_weight + 1)),
        ("invalid_moment_cone", replace(state, mass=invalid_moment)),
        ("different_slot_presence", replace(state, mass=mismatched_presence)),
        ("wrong_state_dtype", replace(state, mass=state.mass.astype(np.float32))),
    ):
        try:
            observer.step(invalid_state, boundary, 0)
        except ValueError:
            rejected.append(name)
        else:
            raise AssertionError(name)
        assert original == (state.log_weight.tobytes(), state.mass.tobytes(), state.steps)
    final, _ = observer.step(state, boundary, 0)
    try:
        observer.step(final, boundary, 0)
    except ValueError:
        rejected.append("step_budget")
    else:
        raise AssertionError("step budget accepted")
    assert any(row["absolute_error"]["moments"] > 1e-8 for row in cases[0]["rows"] if row["step"] > 1)
    return {"cases": cases, "rejections": rejected, "prefix_comparisons": sum(len(c["rows"]) for c in cases)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    if args.output.exists():
        raise FileExistsError("retain previous qualification output")
    wall, cpu = time.perf_counter(), time.process_time()
    report = {"schema": "hepta.bounded-uniform.qualification.v1", "status": "RUNNING",
              "python": platform.python_version(), "numpy": np.__version__,
              "candidate_sha256": hashlib.sha256((HERE / "bounded_filter.py").read_bytes()).hexdigest(),
              "scientific_E_runs": 0, "native_calls": 0, "learned_from_T": False,
              "production_runtime": False}
    try:
        report.update(run())
        report["status"] = "PASS"
    except Exception as error:
        report["status"], report["error"] = "FAIL", repr(error)
        raise
    finally:
        report.update(wall_seconds=time.perf_counter() - wall, cpu_seconds=time.process_time() - cpu)
        args.output.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
        print(json.dumps({k: v for k, v in report.items() if k != "cases"}, sort_keys=True))
