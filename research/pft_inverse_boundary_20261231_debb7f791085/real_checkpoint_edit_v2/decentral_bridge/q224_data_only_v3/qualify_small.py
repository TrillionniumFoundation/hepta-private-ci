"""Small exact qualification of the new data-only streaming host profile."""
import argparse
from copy import deepcopy
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import resource
import sys
import time
import traceback
import numpy as np

from protected_reduction import array_identity, digest_object
from stream_composition import (make_contract, compose_data, BatchBudget, DEFAULT_BATCH,
                                validate_assembled, accept_pair, rational_sources, transport_guard)
from cache_codec import encode_cache, decode_cache


def run():
    begin_w, begin_c = time.monotonic(), time.process_time()
    a = np.array([[(i + 1) * ((j % 7) - 3) / 8 + (j // 7) / 16
                   for j in range(33)] for i in range(4)], dtype=np.float64)
    r = np.array([.5, -.25, 1.25, -.75], dtype=np.float64)
    w = np.array([.125, .375, .25, .25], dtype=np.float64)
    identity = {k: array_identity(v) for k, v in
                (("observation", a), ("target", r), ("global_weights", w))}
    metadata = {"observation_ids": ["synthetic.obs.%d" % i for i in range(4)],
                "projection_array_ids": identity,
                "source_identity": {k: digest_object({"synthetic": k}) for k in
                    ("parent", "graph", "features", "protection", "basis", "reference_metric",
                     "reference_global_problem")},
                "scope": "Synthetic qualification only, no physical prior"}
    impl = {"profile": "qualification", "source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
    budget = BatchBudget()
    contract = make_contract(a, r, w, metadata, impl, DEFAULT_BATCH, row_shard_size=2)
    events = []
    result = compose_data(a, r, w, metadata, contract, digest_object(contract),
                          impl, budget, events.append)
    aa, rr, ww = rational_sources(a, r, w)
    expected_s = tuple(tuple(sum((ww[k] * aa[k][i] * aa[k][j] for k in range(4)), Fraction(0))
                               for j in range(33)) for i in range(33))
    expected_g = tuple(sum((ww[k] * aa[k][i] * rr[k] for k in range(4)), Fraction(0))
                       for i in range(33))
    expected_c = sum((ww[k] * rr[k] * rr[k] for k in range(4)), Fraction(0))
    checks = []
    def yes(name, value):
        if not value:
            raise AssertionError(name)
        checks.append({"name": name, "passed": True})
    def rejects(name, action):
        try:
            action()
        except (ValueError, RuntimeError):
            checks.append({"name": name, "passed": True})
        else:
            raise AssertionError("Unexpected acceptance: " + name)
    yes("all_12_source_records", result["records_verified"] == 12)
    yes("all_6_coordinate_pairs", len(result["blocks"]) == 6)
    for (i, j), block in result["blocks"].items():
        yes("exact_block_%d_%d" % (i, j),
            block == tuple(tuple(expected_s[u][v] for v in result["groups"][j])
                           for u in result["groups"][i]))
    yes("linear_counted_once", tuple(x for i in range(3) for x in result["linear"][i]) == expected_g)
    yes("constant_counted_once", result["constant"] == expected_c)
    yes("nonzero_cross_term", any(x != 0 for row in result["blocks"][(0, 1)] for x in row))
    yes("nonuniform_global_measure_retained", float(w[:2].sum()) == .5 and result["constant"] == expected_c)
    raw, cache = encode_cache(result, contract)
    decoded = decode_cache(raw, cache["sha256"], contract)
    yes("exact_cache_roundtrip", all(decoded[k] == result[k] for k in
        ("groups", "pair_order", "blocks", "linear", "constant", "contract_sha256")))
    yes("zero_prior_applications", result["summary"]["global_prior_applications"] == 0)
    yes("no_full_physical_solve", result["summary"]["full_physical_L2_solved"] is False)
    malformed = deepcopy(result); del malformed["blocks"][(0, 1)]
    rejects("missing_cross_pair", lambda: validate_assembled(malformed))
    rejects("duplicate_pair", lambda: accept_pair(result, (0, 0), result["blocks"][(0, 0)],
                                                 result["linear"][0], result["constant"]))
    changed = deepcopy(contract); changed["binding"]["parent"] = "0" * 64
    rejects("different_parent_binding", lambda: compose_data(a, r, w, metadata, changed,
        digest_object(contract), impl, BatchBudget(), lambda _: None))
    changed_a = a.copy(); changed_a[0, 0] += .5
    rejects("different_projected_source", lambda: compose_data(changed_a, r, w, metadata, contract,
        digest_object(contract), impl, BatchBudget(), lambda _: None))
    rejects("cache_trailing_bytes", lambda: decode_cache(raw + b"x",
        hashlib.sha256(raw + b"x").hexdigest(), contract))
    rejects("cache_wrong_digest", lambda: decode_cache(raw, "0" * 64, contract))
    rejects("cache_wrong_context", lambda: decode_cache(raw, cache["sha256"], changed))
    negative_w = w.copy(); negative_w[0] = -1
    rejects("negative_measure", lambda: make_contract(a, r, negative_w, metadata, impl, DEFAULT_BATCH))
    absent = deepcopy(contract); absent["pair_order"] = absent["pair_order"][:-1]
    rejects("contract_missing_pair", lambda: compose_data(a, r, w, metadata, absent,
        digest_object(absent), impl, BatchBudget(), lambda _: None))
    too_large = ((Fraction(1 << 600),),)
    rejects("additional_transport_numerator_gate", lambda: transport_guard(
        too_large, (Fraction(0),), (Fraction(1),), {}))
    yes("no_torch_import", "torch" not in sys.modules)
    return {"schema": "pft.q224-data-only-small-exact-qualification.v1",
            "status": "COMPLETED", "checks": checks, "check_count": len(checks),
            "synthetic": {"rows": 4, "coordinates": 33, "atoms": 3, "pairs": 6,
                          "row_shards": 2, "verified_records": 12},
            "physical_prior_status": "PENDING_INDEPENDENT_SOURCE_VERIFICATION",
            "cache": cache, "budget": budget.snapshot(),
            "actual_840_records_executed": False, "model_forwards": 0,
            "cost": {"wall_seconds": time.monotonic() - begin_w,
                     "cpu_seconds": time.process_time() - begin_c,
                     "process_cpu_seconds": time.process_time(),
                     "max_rss_bytes": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024}}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(); parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        report = run()
    except BaseException as error:
        report = {"status": "FAILED", "error_type": type(error).__name__,
                  "error": str(error), "traceback": traceback.format_exc()}
    raw = json.dumps(report, indent=2, sort_keys=True, allow_nan=False).encode()
    with args.output.open("xb") as stream:
        stream.write(raw)
    print(json.dumps({"status": report["status"], "bytes": len(raw),
                      "sha256": hashlib.sha256(raw).hexdigest()}))
    sys.exit(0 if report["status"] == "COMPLETED" else 1)

