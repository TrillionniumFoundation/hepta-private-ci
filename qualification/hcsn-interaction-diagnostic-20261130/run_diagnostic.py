"""One predeclared NumPy diagnostic on pinned historical HCSN train/dev caches."""
import argparse
from contextlib import contextmanager
from datetime import datetime, timezone
import hashlib
import io
import json
import os
from pathlib import Path
import resource
import sys
import time

ENTRY_WALL = time.perf_counter()
ENTRY_CPU = time.process_time()
import numpy as np

RULES = ("AND", "OR", "XOR")
CHANNELS = ("value", "risk", "signed_event_rate", "event_rate", "margin")


def sha(data):
    return hashlib.sha256(data).hexdigest()


def write_json(path, value):
    with path.open("x") as stream:
        json.dump(value, stream, sort_keys=True, indent=2, allow_nan=False)
        stream.write("\n")


@contextmanager
def phase(report, name):
    wall, cpu = time.perf_counter(), time.process_time()
    result = {"name": name, "status": "failed"}
    try:
        yield
        result["status"] = "completed"
    finally:
        result.update(wall_seconds=time.perf_counter()-wall, cpu_seconds=time.process_time()-cpu)
        report["phases"].append(result)


def metrics(scores, labels, sources):
    predicted = scores > 0
    probability = np.exp(-np.logaddexp(0.0, -scores))
    target = 2.0*labels-1.0
    return {
        name: {
            "correct": int(np.count_nonzero(predicted[:, index] == labels[:, index])),
            "rows": len(labels),
            "accuracy": float(np.mean(predicted[:, index] == labels[:, index])),
            "signed_target_mse": float(np.mean((scores[:, index]-target[:, index])**2)),
            "brier": float(2.0*np.mean((probability[:, index]-labels[:, index])**2)),
            "cross_entropy": float(np.mean(np.logaddexp(0.0, scores[:, index])-labels[:, index]*scores[:, index])),
            "source_accuracy": {str(source): float(np.mean(predicted[sources == source, index] == labels[sources == source, index]))
                                for source in sorted(set(sources.tolist()))},
        } for index, name in enumerate(RULES)
    }


def spectrum(x, ridge):
    singular = np.linalg.svd(x, full_matrices=False, compute_uv=False)
    energy = singular**2
    return {
        "shape": list(x.shape), "singular_values": singular.tolist(),
        "condition_2": float(singular[0]/singular[-1]) if singular[-1] else None,
        "rank_relative_1e_12": int(np.count_nonzero(singular > singular[0]*1e-12)),
        "rank_relative_1e_6": int(np.count_nonzero(singular > singular[0]*1e-6)),
        "energy_participation_rank": float(energy.sum()**2/(energy@energy)),
        "components_for_99_percent_energy": int(np.searchsorted(np.cumsum(energy)/energy.sum(), .99)+1),
        "regularized_condition_2": float((energy[0]+ridge)/(energy[-1]+ridge)),
    }


def design(a, b, center, arm):
    a, b = a-center, b-center
    if arm == "centered_concat":
        return np.column_stack((a, b, np.ones(len(a))))
    if arm == "centered_sum_product":
        return np.column_stack((a+b, a*b, np.ones(len(a))))
    raise ValueError("undeclared arm")


def component_labels(protocol, split):
    labels = []
    for lane in (0, 1):
        rows = []
        for source in protocol["sources"][split]:
            # Original make_pair_data starts each independent source/lane RNG
            # with exactly this draw. No features, parent forward or test input
            # are regenerated here.
            rng = np.random.default_rng(np.random.SeedSequence([20261125, source, lane]))
            first, second = rng.uniform(-1, 1, (2, protocol["per_source"]))
            rows.extend((first+second > 0).tolist())
        labels.append(np.asarray(rows, dtype=bool))
    return labels


def main(args):
    protocol_path = Path(__file__).with_name("PROTOCOL.json")
    raw_protocol = protocol_path.read_bytes()
    protocol = json.loads(raw_protocol)
    if protocol["arms"] != ["centered_concat", "centered_sum_product"] or protocol["ridge"] != .2:
        raise ValueError("diagnostic protocol differs")
    args.output.mkdir(parents=True, exist_ok=False)
    report = dict(schema=protocol["schema"], status="started", phases=[], opened_inputs=[],
                  started_utc=datetime.now(timezone.utc).isoformat(), protocol_sha256=sha(raw_protocol),
                  runner_sha256=sha(Path(__file__).read_bytes()), pid=os.getpid(),
                  runtime=dict(python=sys.version, numpy=np.__version__, executable=sys.executable,
                               platform=sys.platform, requested_blas_threads=1),
                  final_test_opened=False, parent_forward_executed=False, parent_training_executed=False,
                  archived_pt_heads_loaded=False, live_user_trajectory=False,
                  source_scope="original historical synthetic-source HCSN train/dev feature caches",
                  current_run_scope="fresh NumPy readout diagnostics using archived features",
                  historical_forward_cost_included=False, bp_speed_comparison=False,
                  independent_efficacy_claim=False, authorizes_adoption_or_payment=False)
    write_json(args.output / "STARTED.json", report)
    arrays = {}
    try:
        with phase(report, "pinned_input_read"):
            inputs = {}
            for relative, expected in protocol["inputs"].items():
                # This explicit allowlist includes no final-test artifact and
                # no arbitrary model deserialization or original-source import.
                data = (args.input_root / relative).read_bytes()
                if sha(data) != expected:
                    raise ValueError("input hash mismatch: "+relative)
                inputs[relative] = data
                report["opened_inputs"].append(dict(path=relative, sha256=expected, bytes=len(data)))
            original_protocol = json.loads(inputs["originals/programs-v1/PROTOCOL.json"])
            seal = json.loads(inputs["originals/programs-v1/n8-s17011/SEAL.json"])
            binding = json.loads(inputs["input/FEATURE_BINDING.json"])
            historical = json.loads(inputs["input/HISTORICAL_CANDIDATE.json"])
            caches = {}
            for split, filename, count in (("train", "TRAIN_FEATURES.npz", 192), ("dev", "DEV_FEATURES.npz", 64)):
                relative = "originals/programs-v1/n8-s17011/"+filename
                if seal["files"][filename] != protocol["inputs"][relative]:
                    raise ValueError("original seal mismatch")
                with np.load(io.BytesIO(inputs[relative]), allow_pickle=False) as loaded:
                    if set(loaded.files) != {"a", "b", "logits_a", "logits_b", "labels", "source"}:
                        raise ValueError("cache schema")
                    cache = {key: loaded[key].copy() for key in loaded.files}
                for key, expected_shape in (("a", (count, 20)), ("b", (count, 20)), ("logits_a", (12, count, 2)),
                                             ("logits_b", (12, count, 2)), ("labels", (count, 3)), ("source", (count,))):
                    if cache[key].shape != expected_shape or not np.isfinite(cache[key]).all():
                        raise ValueError("cache shape/range: "+key)
                expected_sources = np.repeat(original_protocol["sources"][split], original_protocol["per_source"])
                if not np.array_equal(cache["source"], expected_sources):
                    raise ValueError("source order differs")
                ya, yb = component_labels(original_protocol, split)
                if not np.array_equal(cache["labels"], np.column_stack((ya & yb, ya | yb, ya ^ yb))):
                    raise ValueError("original component truth reconstruction differs")
                cache["a"], cache["b"] = cache["a"].astype(np.float64), cache["b"].astype(np.float64)
                cache["component_a"], cache["component_b"] = ya, yb
                caches[split] = cache
        train = caches["train"]
        center = np.concatenate((train["a"], train["b"])).mean(0)
        arrays["shared_train_center"] = center
        target = 2*train["labels"].astype(np.float64)-1
        report["primary"] = {}
        score_sets = {}
        for arm in protocol["arms"]:
            result = report["primary"][arm] = {}
            with phase(report, arm+"_training_transform"):
                x = design(train["a"], train["b"], center, arm)
                scale = np.maximum(np.sqrt(np.mean(x*x, axis=0)), 1e-6)
                x = x/scale
            with phase(report, arm+"_single_solve"):
                gram, rhs = x.T@x, x.T@target
                hessian = gram+protocol["ridge"]*np.eye(41)
                weights = np.linalg.solve(hessian, rhs)
            with phase(report, arm+"_train_dev_evaluation"):
                score_sets[arm] = {}
                for split, cache in caches.items():
                    scores = design(cache["a"], cache["b"], center, arm)/scale@weights
                    if not np.isfinite(scores).all():
                        raise ValueError("nonfinite scores")
                    score_sets[arm][split] = scores
                    result[split] = metrics(scores, cache["labels"], cache["source"])
                    arrays[arm+"_"+split+"_scores"] = scores
            with phase(report, arm+"_matrix_diagnostics"):
                result["training_matrix"] = spectrum(x, protocol["ridge"])
                result["normal_equation_max_abs_residual"] = float(np.max(np.abs(hessian@weights-rhs)))
                result["training_objective"] = float(.5*np.sum((x@weights-target)**2)+.1*np.sum(weights**2))
                result["maximum_abs_weight"] = float(np.max(np.abs(weights)))
                result["weights_sha256_f64le"] = sha(np.asarray(weights, dtype="<f8").tobytes())
                result["parameter_count"] = int(weights.size)
                result["normalization_floats"] = int(center.size+scale.size)
                result["fits"] = 1
                result["solver_dimensions"] = [41, 41, 3]
                result["logical_gram_rhs_product_terms"] = 192*41*(41+3)
                result["extra_feature_additions_per_row_vs_concat"] = 20 if arm == "centered_sum_product" else 0
                result["extra_feature_multiplications_per_row_vs_concat"] = 20 if arm == "centered_sum_product" else 0
                arrays[arm+"_weights"] = weights
                arrays[arm+"_scale"] = scale
        with phase(report, "fixed_reference_evaluation_and_error_attribution"):
            report["references"] = {}
            for split, cache in caches.items():
                old_x = np.column_stack((cache["a"], cache["b"], np.ones(len(cache["a"]))))
                old_scores = old_x/np.asarray(binding["scale"])@np.asarray(historical["weight"])
                margins = [cache[key][-1].astype(np.float64)[:, 1]-cache[key][-1].astype(np.float64)[:, 0]
                           for key in ("logits_a", "logits_b")]
                a, b = margins
                dictionary = np.column_stack((a, b, np.abs(a-b), np.abs(a+b)))
                strict = dictionary@np.asarray([[.5, .5, -.5, 0], [.5, .5, .5, 0], [0, 0, 1, -1]]).T
                pa, pb = a > 0, b > 0
                boolean = np.column_stack((pa & pb, pa | pb, pa ^ pb))
                nonzero = (a != 0) & (b != 0)
                error_a, error_b = pa != cache["component_a"], pb != cache["component_b"]
                strict_xor_wrong = (strict[:, 2] > 0) != cache["labels"][:, 2]
                report["references"][split] = dict(
                    historical_pft=metrics(old_scores, cache["labels"], cache["source"]),
                    strict_cached_parent_composition=metrics(strict, cache["labels"], cache["source"]),
                    parent_lane_a_correct=int(np.count_nonzero(~error_a)),
                    parent_lane_b_correct=int(np.count_nonzero(~error_b)),
                    rows=len(cache["labels"]), zero_component_margin_rows=int(np.count_nonzero(~nonzero)),
                    strict_boolean_agreement_nonzero=int(np.count_nonzero(np.all((strict > 0)[nonzero] == boolean[nonzero], axis=1))),
                    strict_boolean_comparable_rows=int(np.count_nonzero(nonzero)),
                    component_error_table={"neither": int(np.count_nonzero(~error_a & ~error_b)),
                                           "only_a": int(np.count_nonzero(error_a & ~error_b)),
                                           "only_b": int(np.count_nonzero(~error_a & error_b)),
                                           "both": int(np.count_nonzero(error_a & error_b))},
                    xor_wrong_iff_exactly_one_component_wrong_nonzero=bool(np.array_equal(strict_xor_wrong[nonzero], (error_a ^ error_b)[nonzero])))
                arrays["historical_pft_"+split+"_scores"] = old_scores
                arrays["strict_"+split+"_scores"] = strict
        with phase(report, "semantic_channel_and_paired_diagnostics"):
            report["paired_primary_changes"] = {}
            for split, cache in caches.items():
                before = (score_sets["centered_concat"][split] > 0) == cache["labels"]
                after = (score_sets["centered_sum_product"][split] > 0) == cache["labels"]
                report["paired_primary_changes"][split] = {name: {
                    "fixed": int(np.count_nonzero(~before[:, i] & after[:, i])),
                    "broken": int(np.count_nonzero(before[:, i] & ~after[:, i])),
                    "net_correct_change": int(after[:, i].sum()-before[:, i].sum())}
                    for i, name in enumerate(RULES)}
            combined = np.concatenate((train["a"], train["b"]))
            report["raw_feature_structure"] = dict(feature_order=["receiver_"+str(i)+"_"+name for i in range(4) for name in CHANNELS], channels={})
            for index, name in enumerate(CHANNELS):
                group = combined[:, index::5]
                deviation = group.std(0)
                correlation = np.corrcoef(group, rowvar=False) if (deviation > 0).all() else None
                offdiag = correlation[np.triu_indices(4, 1)] if correlation is not None else None
                report["raw_feature_structure"]["channels"][name] = dict(
                    mean=group.mean(0).tolist(), std=deviation.tolist(), min=group.min(0).tolist(), max=group.max(0).tolist(),
                    receiver_pair_correlations=offdiag.tolist() if offdiag is not None else None)
            report["raw_feature_structure"]["centered_lane_spectrum"] = spectrum(combined-center, protocol["ridge"])
        with phase(report, "output_freeze"):
            with (args.output/"NUMERICAL_OUTPUTS.npz").open("xb") as stream:
                np.savez_compressed(stream, **arrays)
            report["numerical_outputs_sha256"] = sha((args.output/"NUMERICAL_OUTPUTS.npz").read_bytes())
        report["status"] = "completed"
    except Exception as error:
        report.update(status="failed", error_type=type(error).__name__, error=str(error))
        raise
    finally:
        report.update(finished_utc=datetime.now(timezone.utc).isoformat(),
                      wall_seconds_from_entry=time.perf_counter()-ENTRY_WALL,
                      cpu_seconds_from_entry=time.process_time()-ENTRY_CPU,
                      process_peak_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024,
                      rss_scope="process lifetime peak; Linux resource units converted from KiB")
        write_json(args.output/"RESULT.json", report)
    print(json.dumps({"status": report["status"], "primary_dev": {a: {k: v["correct"] for k, v in report["primary"][a]["dev"].items()} for a in protocol["arms"]},
                      "reference_dev": {a: {k: v["correct"] for k, v in report["references"]["dev"][a].items()} for a in ("historical_pft", "strict_cached_parent_composition")},
                      "wall_seconds_from_entry": report["wall_seconds_from_entry"]}, sort_keys=True))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    main(parser.parse_args())
