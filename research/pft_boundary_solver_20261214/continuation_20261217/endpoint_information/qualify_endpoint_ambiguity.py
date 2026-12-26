"""Archive-backed exact identifiability diagnostic; no model forward is run."""

import argparse
import hashlib
import json
import platform
import subprocess
import sys
import time
from fractions import Fraction as F
from pathlib import Path

import numpy as np

from endpoint_ambiguity import ExactEndpointSet, dot


ARCHIVE_SHA256 = "7d4ea6b231b9a4e231609d6de5c98d31232913ea186f2c5d6d2860f729968b82"


def digest(path):
    raw = path.read_bytes()
    return {"path": path.name, "bytes": len(raw),
            "sha256": hashlib.sha256(raw).hexdigest(),
            "git_blob_sha1": hashlib.sha1(
                b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()}


def encode(value):
    if isinstance(value, F):
        return {"numerator": str(value.numerator), "denominator": str(value.denominator)}
    if isinstance(value, dict):
        return {key: encode(v) for key, v in value.items()}
    if isinstance(value, (tuple, list)):
        return [encode(v) for v in value]
    return value


def rows(array, count):
    # The archive has exact binary32 hidden values. Conversion via Fraction
    # and round defines ties-to-even Q24(hidden / 128) without BLAS or SVD.
    return [[F(round(F(float(word)) * (1 << 17)), 1 << 24) for word in row] + [F(1)]
            for row in array[:count]]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("archive", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError("use a fresh receipt path")
    if hashlib.sha256(args.archive.read_bytes()).hexdigest() != ARCHIVE_SHA256:
        raise ValueError("archive identity mismatch")
    here = Path(__file__).resolve().parent
    start = time.perf_counter()
    test = subprocess.run([sys.executable, "-m", "unittest", "-v", "test_endpoint_ambiguity"],
                          cwd=here, capture_output=True, text=True, check=False)
    if test.returncode:
        raise RuntimeError(test.stdout + test.stderr)
    test_elapsed = time.perf_counter() - start
    with np.load(args.archive, allow_pickle=False) as archive:
        hidden_shape = list(archive["hidden"].shape)
        features = rows(archive["hidden"], 18)
        negative = rows(archive["negative_hidden"], 1)[0]
        targets = [[F(round(F(float(word)) * (1 << 19)), 1 << 24)]
                   for word in archive["gaps"][:18]]
    prior = [[F(0) for _ in features[0]]]
    outcomes = []
    for count in (1, 4, 16):
        begin = time.perf_counter()
        initial = ExactEndpointSet(features[:count], targets[:count], prior, 10 ** 100)
        # This is an explicitly chosen norm-prior scenario, not an estimated
        # bound for the true checkpoint: one unit of squared norm remains.
        declared_budget = initial.minimum_norm_squared + 1
        model = ExactEndpointSet(features[:count], targets[:count], prior, declared_budget)
        observations = []
        for name, h in (("next_archived_training_row", features[count]),
                        ("archived_training_row_17", features[17]),
                        ("archived_negative_row_0", negative)):
            result = model.query(h)
            pair = model.rational_counterpair(h)
            if pair is None:
                raise AssertionError("selected archived query unexpectedly determined")
            for candidate in (pair["plus"], pair["minus"]):
                if [[dot(w, x) for w in candidate]
                    for x in features[:count]] != targets[:count]:
                    raise AssertionError("counterpair changed an observed endpoint")
                norm = sum((dot(w, w) for w in candidate), F())
                if norm > declared_budget:
                    raise AssertionError("counterpair exceeded declared norm")
            separation = dot(pair["plus"][0], h) - dot(pair["minus"][0], h)
            if separation != pair["separation_first_output"] or separation <= 0:
                raise AssertionError("counterpair failed to separate query outputs")
            observations.append({"query": name,
                                 "squared_distance_to_span": result["squared_distance_to_observed_span"],
                                 "radius_squared": result["radius_squared"],
                                 "radius_squared_float_for_readability": float(result["radius_squared"]),
                                 "counterpair_output_separation": separation,
                                 "counterpair_output_separation_float_for_readability": float(separation),
                                 "counterpair_extra_norm_squared": pair["extra_norm_squared"],
                                 "exact_observed_endpoints_preserved": True,
                                 "exact_declared_norm_budget_satisfied": True})
        # The extra endpoint here is an additional-information diagnostic,
        # never compared as if it had the same supervision as the old set.
        addition = features[count]
        z = model.null_projection(addition)
        innovation = targets[count][0] - dot(model.center[0], addition)
        needed = innovation * innovation / dot(z, z)
        extra = {"additional_observation_information": True,
                 "increment_minimum_norm_squared": needed,
                 "fits_same_declared_norm_budget": needed <= 1}
        if needed <= 1:
            updated = ExactEndpointSet(features[:count + 1], targets[:count + 1],
                                       prior, declared_budget)
            if updated.minimum_norm_squared - model.minimum_norm_squared != needed:
                raise AssertionError("incremental norm identity mismatch")
            probe = negative
            before = model.query(probe)
            after = updated.query(probe)
            expected_distance = before["squared_distance_to_observed_span"] - dot(probe, z) ** 2 / dot(z, z)
            if after["squared_distance_to_observed_span"] != expected_distance:
                raise AssertionError("incremental projection identity mismatch")
            if after["radius_squared"] > before["radius_squared"]:
                raise AssertionError("feasible-set information failed to shrink uncertainty")
            extra.update({"exact_incremental_identities_passed": True,
                          "negative_query_radius_squared_before": before["radius_squared"],
                          "negative_query_radius_squared_after": after["radius_squared"]})
        outcomes.append({"endpoint_count": count, "feature_width_with_bias": model.width,
                         "exact_feature_rank": model.rank,
                         "unobserved_linear_parameter_dimensions_per_output": model.width - model.rank,
                         "minimum_norm_squared": model.minimum_norm_squared,
                         "declared_norm_budget_squared": declared_budget,
                         "free_norm_budget_squared": model.free_budget_squared,
                         "queries": observations, "additional_endpoint": extra,
                         "diagnostic_elapsed_seconds": time.perf_counter() - begin})
    receipt = {"schema": "hepta.pft.endpoint-ambiguity.exact-archive-diagnostic.v1",
               "python": platform.python_version(), "numpy": np.__version__,
               "source_npz_sha256": ARCHIVE_SHA256, "archived_hidden_shape": hidden_shape,
               "feature_coordinates": "all 512 archived hidden coordinates plus bias",
               "feature_quantization": "ties-to-even Q24(hidden/128)",
               "target_quantization": "ties-to-even Q24(gaps/32)",
               "prior": "zero linear scalar readout, a declared diagnostic scenario",
               "norm_prior": "minimum feasible change norm squared plus exactly 1 per endpoint set",
               "new_model_forward": False, "model_quality_measured": False,
               "native_profile_claimed": False, "whole_backbone_identifiability_claimed": False,
               "tests": {"exit_code": test.returncode, "unittest_count": 8,
                         "generated_exact_cases": 120, "elapsed_seconds": test_elapsed,
                         "stdout": test.stdout, "stderr": test.stderr},
               "outcomes": outcomes,
               "sources": [digest(here / name) for name in (
                   "endpoint_ambiguity.py", "test_endpoint_ambiguity.py", "qualify_endpoint_ambiguity.py")]}
    args.output.write_text(json.dumps(encode(receipt), indent=2, sort_keys=True) + "\n")
    print(json.dumps({"output": str(args.output), "all_checks_passed": True,
                      "test_count": 8, "archive_cases": len(outcomes),
                      "counterpairs": sum(len(o["queries"]) for o in outcomes),
                      "ranks": [o["exact_feature_rank"] for o in outcomes],
                      "elapsed_seconds": [o["diagnostic_elapsed_seconds"] for o in outcomes]}))


if __name__ == "__main__":
    main()
