"""Deterministic latent-path and mixture checks, with no T/D/E reads."""
import argparse
from dataclasses import replace
from fractions import Fraction as F
import hashlib
import json
import math
from pathlib import Path
import time
import traceback

import numpy as np
from scale_filter import HERE, ScaleMixtureObserver, scaled_hypotheses
from observer import MatchedObserver, UniformModel
import importlib.util

_spec = importlib.util.spec_from_file_location("matched_path_oracle", HERE.parent / "matched_training_v1/qualify.py")
_reference = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_reference)
hypotheses, path_oracle = _reference.hypotheses, _reference.path_oracle


def run():
    model = UniformModel(((F(0),), (F(1, 4),), (F(-1, 4),)), (1,),
                         F(1, 2), F(1, 2), (F(1, 3),) * 3, quantum=8)
    base, eta = hypotheses(model), F(1, 20)
    records, paths, peaks, rejected = [], 0, [], []
    for core in ("uniform", "gaussian"):
        mixture = ScaleMixtureObserver(base, 2, core, eta, word_bits=5)
        state = mixture.initial_state()
        for word, payload in ((0, 2048), (2, -1024)):
            state, result = mixture.step(state, np.asarray([word]), payload)
        references = []
        for scale in mixture.scales:
            reference = path_oracle(scaled_hypotheses(base, scale)[0].model, core, float(eta))
            references.append(reference)
            paths += reference[-1]
        evidence = np.asarray([x[0] for x in references])
        weight = evidence / evidence.sum()
        for measured, expected in ((result["scale_probability"], weight),
                                   (result["event_probability"], weight @ np.stack([x[2] for x in references])),
                                   (result["moments"], np.einsum("k,kij->ij", weight, np.stack([x[3] for x in references])))):
            peaks.append(float(np.max(np.abs(measured - expected))))
        # Separate eight-hypothesis implementation for the two-scale flattening identity.
        pair = ScaleMixtureObserver(base, 2, core, eta, scales=(F(1), F(2)), word_bits=5)
        flat = MatchedObserver(scaled_hypotheses(base, F(1)) + scaled_hypotheses(base, F(2)),
                               2, core, eta, word_bits=5)
        pair_state, flat_state = pair.initial_state(), flat.initial_state()
        cumulative, component_cumulative = 0., np.zeros(3)
        component_states = [o.initial_state() for o in mixture.observers]
        mixed_state = mixture.initial_state()
        for step, word in enumerate((0, 2, -1, 3, 0, 4, -3, 1, 0, 2, -2, 0)):
            words, payload = np.asarray([word]), (step % 3 - 1) * 1024
            pair_state, paired = pair.step(pair_state, words, payload)
            flat_state, flattened = flat.step(flat_state, words, payload)
            for key in ("event_probability", "moments", "log_evidence", "outlier_responsibility"):
                peaks.append(float(np.max(np.abs(np.asarray(paired[key]) - flattened[key]))))
            mixed_state, mixed = mixture.step(mixed_state, words, payload)
            cumulative += mixed["log_evidence"]
            for k, observer in enumerate(mixture.observers):
                component_states[k], output = observer.step(component_states[k], words, payload)
                component_cumulative[k] += output["log_evidence"]
            high = float(component_cumulative.max())
            independent_log = high + math.log(float(np.exp(component_cumulative - high).sum()) / 3)
            peaks.append(abs(cumulative - independent_log))
            if np.max(component_cumulative - cumulative) > math.log(3) + 3e-12:
                raise AssertionError("finite-mixture predictive log-loss bound")
        records.append({"core": core, "prefixes": 12, "log_loss_excess_over_best": float(component_cumulative.max() - cumulative),
                        "bound": math.log(3), "state_array_bytes_for_toy": mixture.state_array_bytes(mixed_state)})
        original = tuple((x.mass.tobytes(), x.log_weight.tobytes()) for x in state.components)
        for name, bad in (("overflow", lambda: mixture.step(state, np.asarray([16]), 0)),
                          ("wrong_core", lambda: ScaleMixtureObserver(base, 2, "gaussian" if core == "uniform" else "uniform", eta, word_bits=5).step(state, np.asarray([0]), 0)),
                          ("misaligned_step", lambda: mixture.step(replace(state, components=(replace(state.components[0], steps=1), *state.components[1:])), np.asarray([0]), 0)),
                          ("invalid_posterior", lambda: mixture.step(replace(state, log_weight=np.zeros(3)), np.asarray([0]), 0))):
            try:
                bad()
            except (ValueError, ArithmeticError):
                rejected.append(core + "/" + name)
            else:
                raise AssertionError("expected rejection " + name)
        if original != tuple((x.mass.tobytes(), x.log_weight.tobytes()) for x in state.components):
            raise AssertionError("rejection mutated prior state")
    for name, kwargs in (("duplicate", {"scales": (F(1), F(1))}),
                         ("nonpositive", {"scales": (F(0),)}),
                         ("not_simplex", {"prior": (F(1, 2),) * 3}),
                         ("zero_prior", {"prior": (F(0), F(1, 2), F(1, 2))})):
        try:
            ScaleMixtureObserver(base, 2, "uniform", eta, **kwargs)
        except ValueError:
            rejected.append(name)
        else:
            raise AssertionError("expected prior rejection")
    if max(peaks) > 3e-12:
        raise AssertionError("mixture/reference mismatch " + str(max(peaks)))
    return {"status": "PASS", "independent_latent_paths": paths, "comparison_count": len(peaks),
            "maximum_absolute_difference": max(peaks), "rejected_cases": rejected, "log_loss_checks": records,
            "scope": "Exact two-step analytic latent paths for the finite-bin surrogate, flattening equivalence, causal mixture algebra and state admission; not a 512-step true posterior guarantee."}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    if args.output.exists():
        raise ValueError("fresh qualification output required")
    start = time.perf_counter()
    report = {"status": "RUNNING", "training_reads": 0, "development_runs": 0, "scientific_E_runs": 0}
    try:
        report.update(run())
    except BaseException:
        report.update(status="FAIL", error=traceback.format_exc())
        raise
    finally:
        report["elapsed_seconds"] = time.perf_counter() - start
        report["sources"] = {p.name: {"bytes": p.stat().st_size, "sha256": hashlib.sha256(p.read_bytes()).hexdigest()}
                             for p in sorted(HERE.glob("*.py"))}
        args.output.write_text(json.dumps(report, indent=2) + "\n")


if __name__ == "__main__":
    main()
