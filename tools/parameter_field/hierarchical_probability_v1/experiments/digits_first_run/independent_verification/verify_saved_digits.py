#!/usr/bin/env python3
"""Independent numerical readback of the frozen digits experiment.

Only standard-library, numpy (NPZ reading), and mpmath are imported.  No
production model, codec, count, solver, or gap routines are imported or run.
All saved probabilities and class comparisons are decoded exactly as dyadic
rationals.  NLL, responsibilities, gradients, and the enumerated linear-oracle
gap use 120 decimal digits.  These calculations are numerical checks, not an
outward-rounded enclosure proof.  This program does not train any model.
"""
import argparse
from datetime import datetime, timezone
from fractions import Fraction
import hashlib
import itertools
import json
import math
from pathlib import Path
import struct
import sys
import time

import mpmath as mp
import numpy as np


PROFILE = "hierarchical-fixed-rational-gates-v1"
DPS = 120
DISPLAY_DIGITS = 110


def check(condition, message):
    if not condition:
        raise AssertionError(message)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def text(value):
    return mp.nstr(value, DISPLAY_DIGITS)


def number(value):
    if isinstance(value, Fraction):
        return mp.mpf(value.numerator) / value.denominator
    return mp.mpf(value)


def identity(parts):
    """Reimplement the documented length-delimited identity serialization."""
    digest = hashlib.sha256()
    for part in parts:
        raw = str(part).encode("ascii")
        digest.update(str(len(raw)).encode("ascii") + b":" + raw)
    return digest.hexdigest()


def read_saved(directory, stem):
    manifest_path = directory / (stem + ".json")
    payload_path = directory / (stem + ".f64")
    manifest = json.loads(manifest_path.read_text())
    payload = payload_path.read_bytes()
    check(manifest["schema"] == "hepta.hierarchical-probability.binary64.v1", "codec schema")
    check(len(payload) == manifest["payload_bytes"], "payload length")
    check(hashlib.sha256(payload).hexdigest() == manifest["payload_sha256"], "payload hash")
    check(manifest["precision"] == 53, "saved precision")
    children = [tuple(row) for row in manifest["children"]]
    tokens = manifest["tokens"]
    floors = [Fraction(v) if v is not None else None for v in manifest["deltas"]]
    check(len(children) == len(tokens) == len(floors), "tree vector lengths")
    internal = [node for node, row in enumerate(children) if row]
    parents = [None for _ in children]
    depths = [0 for _ in children]
    leaves = {}
    for node, row in enumerate(children):
        check(node == 0 or parents[node] is not None, "tree reachability")
        if row:
            check(len(row) == 2 and tokens[node] is None, "binary internal shape")
            check(floors[node] == Fraction(1, 16), "frozen node floor")
            for edge, child in enumerate(row):
                check(type(child) is int and node < child < len(children), "child order")
                check(parents[child] is None, "unique parent")
                parents[child] = (node, edge)
                depths[child] = depths[node] + 1
        else:
            check(floors[node] is None, "leaf floor")
            check(type(tokens[node]) is int and tokens[node] not in leaves, "unique token")
            leaves[tokens[node]] = node
    check(set(leaves) == set(range(10)), "10 contiguous tokens")
    check(len(internal) == 9 and max(depths) == 4, "frozen binary tree shape")
    parts = [PROFILE, "tree", len(children)]
    for row, floor, token in zip(children, floors, tokens):
        parts.extend((len(row), *row, floor, token))
    tree_identity = identity(parts)
    components = manifest["components"]
    check(components == 8, "8 frozen components")
    check(len(payload) == components * len(internal) * 2 * 8, "binary parameter count")
    values = []
    for (value,) in struct.iter_unpack("<d", payload):
        check(math.isfinite(value), "finite binary64")
        rational = Fraction.from_float(value)
        check(rational.denominator <= 2 ** 53, "53-bit dyadic denominator")
        check(rational.denominator & (rational.denominator - 1) == 0, "dyadic parameter")
        values.append(rational)
    cursor = 0
    rows = []
    for _ in range(components):
        component = {}
        for node in internal:
            row = tuple(values[cursor:cursor + 2])
            cursor += 2
            check(sum(row) == 1, "exact node row sum")
            check(min(row) >= floors[node], "node floor")
            component[node] = row
        rows.append(component)
    model_identity = identity([PROFILE, "model", tree_identity, components, *values])
    check(model_identity == manifest["model_identity"], "recomputed model identity")
    leaf = []
    for component in rows:
        masses = [Fraction(0) for _ in children]
        masses[0] = Fraction(1)
        for node in internal:
            for edge, child in enumerate(children[node]):
                masses[child] = masses[node] * component[node][edge]
        leaf.append(tuple(masses[leaves[token]] for token in range(10)))
    check(all(sum(component) == 1 and min(component) > 0 for component in leaf), "leaf distribution")
    exponent = max(value.denominator.bit_length() - 1 for component in leaf for value in component)
    denominator = 1 << exponent
    leaf_integers = tuple(tuple(value.numerator * (denominator // value.denominator)
                               for value in component) for component in leaf)
    return {"stem": stem, "manifest": manifest, "children": children, "tokens": tokens,
            "floors": floors, "internal": internal, "leaves": leaves, "rows": rows,
            "identity": model_identity, "tree_identity": tree_identity, "leaf": leaf,
            "leaf_denominator": denominator, "leaf_integers": leaf_integers,
            "manifest_sha256": sha(manifest_path), "payload_sha256": sha(payload_path)}


def metrics(model, gates, labels, gate_bits, expected):
    """Exact integer mixture scores; high-precision logs; exact class argmax."""
    components = len(model["leaf"])
    vocabulary = len(model["leaf"][0])
    denominator = model["leaf_denominator"] * (1 << gate_bits)
    leaf = model["leaf_integers"]
    log_likelihoods, correct, ties = [], 0, 0
    for gate_row, label in zip(gates, labels):
        scores = [sum(int(gate_row[j]) * leaf[j][token] for j in range(components))
                  for token in range(vocabulary)]
        check(sum(scores) == denominator and min(scores) > 0, "exact mixture simplex")
        top = max(scores)
        prediction = scores.index(top)
        ties += scores.count(top) > 1
        correct += prediction == int(label)
        log_likelihoods.append(-mp.log(mp.mpf(scores[int(label)]) / denominator))
    nll = mp.fsum(log_likelihoods) / len(labels)
    accuracy = Fraction(correct, len(labels))
    nll_delta = abs(nll - mp.mpf(expected["mean_nll_float64"]))
    accuracy_delta = abs(number(accuracy) - mp.mpf(expected["accuracy"]))
    check(expected["rows"] == len(labels), "reported metric row count")
    check(nll_delta < mp.mpf("1e-13"), "NLL disagrees with float64 report")
    check(accuracy_delta < mp.mpf("1e-15"), "accuracy disagrees with report")
    return {"rows": len(labels), "mean_nll_120dps": text(nll),
            "accuracy_exact": str(accuracy), "correct": correct,
            "accuracy_decimal": text(number(accuracy)), "argmax_tie_rows": ties,
            "reported_float64_nll": expected["mean_nll_float64"],
            "absolute_nll_difference": text(nll_delta),
            "reported_accuracy": expected["accuracy"],
            "absolute_accuracy_difference": text(accuracy_delta)}


def vertices(model):
    """Enumerate all 2^9 node choices and expand each into ten leaf masses."""
    result = []
    for choice in itertools.product((0, 1), repeat=len(model["internal"])):
        mass = [Fraction(0) for _ in model["children"]]
        mass[0] = Fraction(1)
        for node, high in zip(model["internal"], choice):
            floor = model["floors"][node]
            for edge, child in enumerate(model["children"][node]):
                mass[child] = mass[node] * (1 - floor if edge == high else floor)
        distribution = tuple(mass[model["leaves"][token]] for token in range(10))
        check(sum(distribution) == 1 and min(distribution) > 0, "vertex simplex")
        result.append((choice, distribution))
    check(len(result) == len({item[1] for item in result}) == 512, "512 distinct vertices")
    return result


def gradient_and_gap(model, gates, labels, vertex_list, reported_gap):
    """Direct loss derivatives and separate responsibilities, with enumeration."""
    k, v = len(model["leaf"]), len(model["leaf"][0])
    counts = [[mp.mpf(0) for _ in range(v)] for _ in range(k)]
    gradient = [[mp.mpf(0) for _ in range(v)] for _ in range(k)]
    denominator = model["leaf_denominator"]
    integers = model["leaf_integers"]
    max_responsibility_mass_error = mp.mpf(0)
    for gate_row, label in zip(gates, labels):
        label = int(label)
        score = sum(int(gate_row[j]) * integers[j][label] for j in range(k))
        responsibilities = []
        for j in range(k):
            gate = int(gate_row[j])
            responsibility = mp.mpf(gate * integers[j][label]) / score
            counts[j][label] += responsibility
            responsibilities.append(responsibility)
            # g_jv = -sum_{i:y_i=v} gate_ij / mixture_i,v.
            gradient[j][label] -= mp.mpf(gate * denominator) / score
        max_responsibility_mass_error = max(max_responsibility_mass_error,
                                            abs(mp.fsum(responsibilities) - 1))
    expanded = [[number(value) for value in component] for component in model["leaf"]]
    relation_error = max(abs(gradient[j][token] + counts[j][token] / expanded[j][token])
                         for j in range(k) for token in range(v))
    dot_current = mp.fsum(gradient[j][token] * expanded[j][token]
                         for j in range(k) for token in range(v))
    identity_error = abs(dot_current + len(labels))
    cost_records, minima = [], []
    vertex_mp = [tuple(number(value) for value in distribution)
                 for _, distribution in vertex_list]
    for j in range(k):
        costs = [mp.fsum(gradient[j][token] * distribution[token] for token in range(v))
                 for distribution in vertex_mp]
        index = min(range(len(costs)), key=costs.__getitem__)
        minima.append(costs[index])
        cost_records.append({"component": j, "vertices_evaluated": len(costs),
                             "argmin_enumeration_index": index,
                             "argmin_high_edges_in_internal_order": list(vertex_list[index][0]),
                             "minimum_linear_cost": text(costs[index]),
                             "current_linear_cost": text(mp.fsum(
                                 gradient[j][token] * expanded[j][token] for token in range(v)))})
    raw_gap = dot_current - mp.fsum(minima)
    mean_gap = raw_gap / len(labels)
    exact_lower = Fraction(reported_gap["raw_lower"])
    exact_upper = Fraction(reported_gap["raw_upper"])
    check(Fraction(reported_gap["mean_lower"]) == exact_lower / len(labels), "lower normalization")
    check(Fraction(reported_gap["mean_upper"]) == exact_upper / len(labels), "upper normalization")
    lower, upper = number(exact_lower), number(exact_upper)
    check(lower <= raw_gap <= upper, "enumerated high-precision gap outside saved rational bounds")
    check(max_responsibility_mass_error < mp.mpf("1e-110"), "responsibility row mass residual")
    check(relation_error < mp.mpf("1e-110"), "gradient and responsibility residual")
    check(identity_error < mp.mpf("1e-110"), "gradient current dot identity residual")
    return {"model_identity": model["identity"], "sample_weight": len(labels),
            "raw_gap_120dps": text(raw_gap), "mean_gap_120dps": text(mean_gap),
            "saved_raw_lower": str(exact_lower), "saved_raw_upper": str(exact_upper),
            "saved_raw_interval_width": str(exact_upper - exact_lower),
            "distance_above_saved_raw_lower_120dps": text(raw_gap - lower),
            "distance_below_saved_raw_upper_120dps": text(upper - raw_gap),
            "numerically_inside_saved_interval": True,
            "current_gradient_dot": text(dot_current),
            "current_gradient_dot_plus_weight_residual": text(identity_error),
            "max_responsibility_row_mass_residual": text(max_responsibility_mass_error),
            "max_direct_gradient_plus_count_over_probability_residual": text(relation_error),
            "count_mass_minus_weight_residual": text(abs(mp.fsum(x for row in counts for x in row) - len(labels))),
            "component_linear_oracles": cost_records,
            "responsibility_counts_120dps": [[text(x) for x in row] for row in counts],
            "direct_gradient_120dps": [[text(x) for x in row] for row in gradient]}


def run(directory, protocol_path, output_path):
    wall_start, cpu_start = time.perf_counter(), time.process_time()
    started = datetime.now(timezone.utc).isoformat()
    mp.mp.dps = DPS
    result = json.loads((directory / "result.json").read_text())
    input_hashes = {str(path.relative_to(directory)): sha(path)
                    for path in directory.rglob("*") if path.is_file()
                    and "independent_verification" not in path.relative_to(directory).parts}
    source = []
    for filename, expected in result["source_sha256"].items():
        path = directory / "execution_source" / filename
        check(path.is_file() and sha(path) == expected, "execution source identity: " + filename)
        source.append({"filename": filename, "sha256": sha(path), "matches": True})
    check(sha(protocol_path) == result["protocol_sha256"], "protocol byte identity")
    check(json.loads(protocol_path.read_text()) == result["protocol"], "embedded protocol content")
    check(sha(directory / "frozen_data.npz") == result["frozen_data_sha256"], "frozen dataset identity")
    with np.load(directory / "frozen_data.npz", allow_pickle=False) as data:
        arrays = {key: data[key].copy() for key in data.files}
    check(set(arrays) == {"train_ids", "test_ids", "train_gates", "test_gates", "centers",
                         "train_labels", "test_labels"}, "frozen array names")
    gate_bits = result["protocol"]["gate_grid_bits"]
    check(gate_bits == 24 and result["protocol"]["sample_weights"] == "integer 1", "gate and weight profile")
    for split, n in (("train", 1347), ("test", 450)):
        gates, labels, ids = (arrays[split + suffix] for suffix in ("_gates", "_labels", "_ids"))
        check(gates.shape == (n, 8) and labels.shape == ids.shape == (n,), "dataset shape")
        check(gates.dtype == labels.dtype == ids.dtype == np.dtype("int64"), "frozen integer arrays")
        check(np.all(gates >= 0) and np.all(gates.sum(axis=1) == 1 << gate_bits), "exact gate simplex")
        check(np.all((0 <= labels) & (labels < 10)), "label range")
        check(len(set(map(int, ids))) == n, "unique split identifiers")
    check(not (set(map(int, arrays["train_ids"])) & set(map(int, arrays["test_ids"]))), "train/test disjoint")
    check(set(map(int, np.concatenate([arrays["train_ids"], arrays["test_ids"]]))) == set(range(1797)), "complete frozen split")
    check(arrays["centers"].shape == (8, 64) and np.all(np.isfinite(arrays["centers"])), "center shape")
    stems = ["initial", "direct_counts_baseline"] + ["candidate_%03d" % i for i in range(5)] + ["final"]
    models = {stem: read_saved(directory, stem) for stem in stems}
    check(len({model["tree_identity"] for model in models.values()}) == 1, "one fixed tree")
    for stem in ("initial", "direct_counts_baseline", "final"):
        check(models[stem]["identity"] == result[stem]["identity"], "report model identity")
    check(result["accepted_updates"] == 5 and result["status"] == "epsilon_optimal", "reported stopping")
    check(len(result["trace"]) == 6, "five updates and one stopping evaluation")
    check(result["final"]["saved_stem"] == "candidate_004", "final saved parent")
    for suffix in ("json", "f64"):
        check((directory / ("final." + suffix)).read_bytes() ==
              (directory / ("candidate_004." + suffix)).read_bytes(), "final exact copy")
    parent = models["initial"]
    retention_minimum = Fraction(1)
    for i, event in enumerate(result["trace"][:-1]):
        candidate = models["candidate_%03d" % i]
        check(event["iteration"] == i and event["parent"] == parent["identity"], "trace current parent")
        decision = event["decision"]
        check(decision["status"] == "accepted_update" and decision["candidate_adopted"] is True, "accepted event")
        check(decision["parent"] == parent["identity"] and decision["candidate"] == candidate["identity"], "decision identity")
        check(event["saved"]["payload_sha256"] == candidate["payload_sha256"], "trace saved payload identity")
        for j, rows in enumerate(parent["rows"]):
            for node in parent["internal"]:
                for old, new in zip(rows[node], candidate["rows"][j][node]):
                    check(new >= old / 2, "exact saved-candidate retention")
                    retention_minimum = min(retention_minimum, new / old)
        parent = candidate
    last = result["trace"][-1]
    check(last["parent"] == parent["identity"] == models["final"]["identity"], "stopping parent identity")
    check(last["decision"]["status"] == "epsilon_optimal" and last["decision"]["candidate_adopted"] is False, "stop without adoption")
    metric_results = {}
    for stem in stems:
        metric_results[stem] = {}
        expected = result[stem] if stem in result else {"train": result["trace"][int(stem[-3:])]["train"]}
        for split in expected.keys() & {"train", "test"}:
            metric_results[stem][split] = metrics(models[stem], arrays[split + "_gates"],
                                                  arrays[split + "_labels"], gate_bits, expected[split])
    vertex_list = vertices(models["final"])
    gaps = []
    for i, event in enumerate(result["trace"]):
        stem = "initial" if i == 0 else "candidate_%03d" % (i - 1)
        checked_gap = gradient_and_gap(models[stem], arrays["train_gates"], arrays["train_labels"],
                                       vertex_list, event["gap"])
        checked_gap["iteration"] = i
        checked_gap["stem"] = stem
        gaps.append(checked_gap)
    check(mp.mpf(gaps[-1]["mean_gap_120dps"]) < number(Fraction(result["protocol"]["mean_gap_tolerance"])), "final numerical epsilon check")
    training_nlls = [mp.mpf(metric_results["initial"]["train"]["mean_nll_120dps"])] + [
        mp.mpf(metric_results["candidate_%03d" % i]["train"]["mean_nll_120dps"]) for i in range(5)]
    check(all(after < before for before, after in zip(training_nlls, training_nlls[1:])), "strict observed training NLL decrease")
    final_accuracy = Fraction(metric_results["final"]["test"]["accuracy_exact"])
    baseline_accuracy = Fraction(metric_results["direct_counts_baseline"]["test"]["accuracy_exact"])
    check(final_accuracy < baseline_accuracy, "retain observed accuracy limitation")
    report = {"schema": "hepta.digits.independent-numerical-readback.v1", "status": "all_checks_passed",
              "evaluation_kind": "120-digit numerical verification; not an outward-rounded interval proof",
              "training_or_parameter_search_performed": False, "production_modules_imported": [],
              "precision_decimal_digits": DPS, "output_significant_digits": DISPLAY_DIGITS,
              "started_utc": started, "finished_utc": datetime.now(timezone.utc).isoformat(),
              "runtime": {"python": sys.version, "numpy": np.__version__, "mpmath": mp.__version__,
                          "wall_seconds_after_imports": time.perf_counter() - wall_start,
                          "cpu_seconds_after_imports": time.process_time() - cpu_start},
              "verifier_sha256": sha(Path(__file__)), "input_sha256": input_hashes,
              "protocol_path_used": str(protocol_path.resolve()), "protocol_sha256": sha(protocol_path),
              "execution_source_identity": source,
              "source_identity_limit": "Hashes identify supplied frozen bytes; they do not independently prove historical execution time or that a process executed those bytes.",
              "dataset_identity_limit": "Checks target saved arrays; the upstream sklearn dataset and Gaussian preprocessing are not re-run.",
              "readback": {stem: {key: model[key] for key in ("identity", "tree_identity", "manifest_sha256", "payload_sha256")}
                           for stem, model in models.items()},
              "exact_checks": {"saved_simplex_and_floors": True, "gate_rows_sum_one": True,
                               "train_test_ids_disjoint": True, "five_update_identity_chain": True,
                               "final_equals_last_candidate_bytes": True, "retention": True,
                               "minimum_saved_node_retention_ratio": str(retention_minimum),
                               "binary_vertices_per_component": len(vertex_list),
                               "components": 8, "gap_evaluations": 6,
                               "total_component_vertex_costs": len(vertex_list) * 8 * 6},
              "metrics": metric_results, "gap_checks": gaps,
              "observations": {"training_nll_strictly_decreased_at_all_five_saved_updates": True,
                               "final_test_nll_better_than_initial_and_baseline": True,
                               "final_test_accuracy_lower_than_baseline": True,
                               "test_accuracy_delta_final_minus_baseline_exact": str(final_accuracy - baseline_accuracy)},
              "scope": "Frozen 24-bit rational gates, exact binary64 saved node probabilities, public small classification data; no LLM-weight identification, ideal-Gaussian, decentralized-speedup, native-HIA or generalization proof."}
    check(all(sha(directory / name) == digest for name, digest in input_hashes.items()), "original artifacts unchanged during verification")
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    receipt = {"report_sha256": sha(output_path), "verifier_sha256": report["verifier_sha256"],
               "report_file": output_path.name, "completed_utc": datetime.now(timezone.utc).isoformat()}
    output_path.with_suffix(".sha256.json").write_text(json.dumps(receipt, indent=2) + "\n")
    print(json.dumps({"status": report["status"], "precision": DPS,
                      "source_files_verified": len(source), "gap_evaluations": len(gaps),
                      "final_mean_gap": gaps[-1]["mean_gap_120dps"],
                      "final_gap_lower_margin": gaps[-1]["distance_above_saved_raw_lower_120dps"],
                      "final_gap_upper_margin": gaps[-1]["distance_below_saved_raw_upper_120dps"],
                      "final_test": metric_results["final"]["test"],
                      "wall_seconds": report["runtime"]["wall_seconds_after_imports"],
                      "report_sha256": receipt["report_sha256"]}, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--experiment", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--protocol", type=Path, required=True)
    parser.add_argument("--output", type=Path, default=Path(__file__).with_name("independent_verification.json"))
    args = parser.parse_args()
    run(args.experiment, args.protocol, args.output)
