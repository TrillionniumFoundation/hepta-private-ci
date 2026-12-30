#!/usr/bin/env python3
"""Label-conditioned exposure statistics; no neural parameter optimization."""
import argparse
from collections import Counter, defaultdict
from fractions import Fraction
import hashlib
import itertools
import json
import math
from pathlib import Path
import time
import numpy as np

SEEDS = (2941, 2942, 2943, 2944)
INPUTS_SHA = "285e1d092a2aefcbfa0b41fad9695f0313ef8d1a683127a5e93a0dc62f18e9c5"
SOURCE_SHA = "01b38ea4c710a84bc18d0bd41271a5a1a92b94e97b2812f4dece97d4a694725e"


def digest(*arrays):
    h = hashlib.sha256()
    for a in arrays:
        a = np.ascontiguousarray(a)
        h.update(json.dumps([str(a.dtype), list(a.shape)], separators=(",", ":")).encode())
        h.update(a.tobytes())
    return h.hexdigest()


def minimum(groups):
    total = sum(sum(c.values()) for c in groups.values())
    error, entropy, conflicts = Fraction(0), 0.0, 0
    for c in groups.values():
        n = sum(c.values())
        error += n - Fraction(sum(v * v for v in c.values()), n)
        entropy += sum(v * math.log(n / v) for v in c.values())
        conflicts += int(len(c) > 1)
    return dict(exposures=total, distinct_prefixes=len(groups), conflicting_prefixes=conflicts,
                empirical_brier_infimum_exact=str(error / total), empirical_brier_infimum=float(error / total),
                empirical_nll_infimum_nats=entropy / total)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--original-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    started = time.perf_counter()
    input_bytes = Path(__file__).with_name("EXPOSURE_INPUTS.json").read_bytes()
    assert hashlib.sha256(input_bytes).hexdigest() == INPUTS_SHA
    pins = {e["path"]: e for e in json.loads(input_bytes)["files"]}
    reads, results, cumulative, sets, window_sets = [], [], [], {}, {}
    pooled_positions, pooled_windows, pooled_contexts = Counter(), Counter(), defaultdict(Counter)
    for seed in SEEDS:
        names = [f"inputs/run/windows_{seed}.npz", f"inputs/run/window_ledger_{seed}.json"]
        for name in names:
            raw = (args.original_root / name).read_bytes()
            pin = pins[name]
            assert len(raw) == pin["bytes"] and hashlib.sha256(raw).hexdigest() == pin["sha256"]
            reads.append(dict(path=name, bytes=len(raw), sha256=pin["sha256"]))
        ledger = json.loads((args.original_root / names[1]).read_text())
        with np.load(args.original_root / names[0], allow_pickle=False) as saved:
            assert set(saved.files) == {"x", "y"}
            x, y = saved["x"], saved["y"]
        assert x.shape == y.shape == (100, 8, 64)
        assert x.dtype == y.dtype == np.dtype("int64")
        assert bool(((0 <= x) & (x <= 255)).all()) and bool(((0 <= y) & (y <= 255)).all())
        assert np.array_equal(x[:, :, 1:], y[:, :, :-1])
        assert ledger["seed"] == seed and ledger["source_sha256"] == SOURCE_SHA
        assert ledger["exact_input_target_sha256"] == digest(x, y)
        assert ledger["target_updates"] == 51200 and len(ledger["rows"]) == 800
        seen, positions, windows, contexts = set(), Counter(), Counter(), defaultdict(Counter)
        for row in ledger["rows"]:
            step, batch = row["step"] - 1, row["batch_index"]
            assert 0 <= step < 100 and 0 <= batch < 8 and (step, batch) not in seen
            seen.add((step, batch))
            chapter, offset = row["chapter"], row["input_offset"]
            assert 1 <= chapter <= 8 and offset >= 0 and row["length"] == 64
            assert row["input_target_sha256"] == digest(x[step, batch], y[step, batch])
            xb, yb = bytes(x[step, batch].astype(np.uint8)), bytes(y[step, batch].astype(np.uint8))
            windows[xb + yb[-1:]] += 1
            for t in range(64):
                positions[(chapter, offset + t + 1)] += 1
                contexts[xb[:t + 1]][yb[t]] += 1
        assert len(positions) == ledger["unique_source_target_offsets"]
        sets[seed], window_sets[seed] = set(positions), set(windows)
        new = set(positions) - set(pooled_positions)
        pooled_positions.update(positions)
        pooled_windows.update(windows)
        for prefix, c in contexts.items():
            pooled_contexts[prefix].update(c)
        cumulative.append(dict(seeds=list(SEEDS[:len(results) + 1]), exposures=51200 * (len(results) + 1),
                               new_source_positions=len(new), union_source_positions=len(pooled_positions)))
        results.append(dict(seed=seed, exposures=51200, distinct_source_positions=len(positions),
                            repeated_position_occurrences=51200 - len(positions), maximum_position_multiplicity=max(positions.values()),
                            windows=800, distinct_windows=len(windows), context_minimum=minimum(contexts)))
    pairs = [dict(seeds=[a, b], position_intersection=len(sets[a] & sets[b]),
                  position_union=len(sets[a] | sets[b]), position_jaccard=len(sets[a] & sets[b]) / len(sets[a] | sets[b]),
                  identical_window_intersection=len(window_sets[a] & window_sets[b]))
             for a, b in itertools.combinations(SEEDS, 2)]
    combined = dict(exposures=sum(pooled_positions.values()), distinct_source_positions=len(pooled_positions),
                    source_count=1, distinct_windows=len(pooled_windows), window_occurrences=sum(pooled_windows.values()),
                    position_multiplicity_histogram=dict(sorted(Counter(pooled_positions.values()).items())),
                    context_minimum=minimum(pooled_contexts))
    result = dict(schema="hepta.original-training-exposure-diagnostic.v1",
                  script_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(), input_manifest_sha256=INPUTS_SHA,
                  input_files=reads, per_seed=results, pairwise_overlap=pairs, cumulative_coverage=cumulative, combined=combined,
                  scope=dict(descriptive_training_audit=True, model_forward_calls=0, neural_parameter_optimizations=0, checkpoint_loads=0,
                             label_conditioned_count_statistics=True, unrestricted_empirical_infimum_computed=True,
                             heldout_prediction_or_metric_calls=0, effective_iid_sample_size_estimated=False,
                             new_model_quality_result=False, same_target_can_have_different_reset_context=True,
                             empirical_context_infimum_is_not_heldout_quality=True,
                             source_positions_are_ledger_coordinates_not_new_source_authentication=True,
                             pooled_seed_features_are_not_a_shared_encoder_contract=True),
                  wall_seconds=time.perf_counter() - started)
    args.output.write_text(json.dumps(result, indent=2, ensure_ascii=False, allow_nan=False) + "\n")
    print(json.dumps({k: result[k] for k in ("per_seed", "pairwise_overlap", "cumulative_coverage", "combined", "wall_seconds")}, ensure_ascii=False))


if __name__ == "__main__":
    main()
