#!/usr/bin/env python3
"""Diagnose saved HCSN features; never import or execute a model or solver."""
from __future__ import annotations
import argparse
import csv
import hashlib
import io
import json
import math
import struct
import time
import zipfile
from pathlib import Path

ARCHIVE_SHA = "f603c43fc9ba102dba7add4e27a7cb80ec8ec4b3a2574c4235fee5ecaeaaff73"
ARCHIVE_BYTES = 1769490
PROTOCOL_SHA = "6820659e4287d36279ba112455485c35a132b5537e1c32e23b9f59a754c62ba9"

def need(condition, message):
    if not condition:
        raise ValueError(message)

def sha(data):
    return hashlib.sha256(data).hexdigest()

def dot(x, y):
    return math.fsum(a * b for a, b in zip(x, y, strict=True))

def add(x, y):
    return [a + b for a, b in zip(x, y, strict=True)]

def sub(x, y):
    return [a - b for a, b in zip(x, y, strict=True)]

def mv(matrix, vector):
    return [dot(row, vector) for row in matrix]

def norm(x):
    return math.sqrt(dot(x, x))

def ce_and_prob(logits, label):
    maximum = max(logits)
    values = [math.exp(v - maximum) for v in logits]
    total = math.fsum(values)
    return maximum + math.log(total) - logits[label], [v / total for v in values]

def tolerance(*terms):
    return 1e-11 * (1.0 + math.fsum(abs(v) for v in terms))

def main():
    start_wall, start_cpu = time.perf_counter(), time.process_time()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, required=True)
    parser.add_argument("--protocol", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    archive = args.archive.read_bytes()
    need(len(archive) == ARCHIVE_BYTES and sha(archive) == ARCHIVE_SHA, "archive identity")
    need(sha(args.protocol.read_bytes()) == PROTOCOL_SHA, "analysis protocol identity")
    need(not args.output.exists(), "output must be new")
    z = zipfile.ZipFile(io.BytesIO(archive))
    need(len(z.namelist()) == len(set(z.namelist())) == 133, "archive member identity")
    used = {}

    def read(name):
        data = z.read(name)
        used[name] = {"path": name, "bytes": len(data), "sha256": sha(data)}
        return data

    def jread(name):
        return json.loads(read(name))

    def feature_rows(name):
        reader = csv.DictReader(io.StringIO(read(name).decode()))
        need(reader.fieldnames == ["sample", "label"] + [f"f{i}" for i in range(8)] + [f"l{i}" for i in range(10)], "feature CSV schema")
        rows = {}
        for row in reader:
            sample, label = int(row["sample"]), int(row["label"])
            need(sample not in rows and 0 <= label < 10, "unique sample/valid label")
            f = [float(row[f"f{i}"]) for i in range(8)]
            logits = [float(row[f"l{i}"]) for i in range(10)]
            need(all(math.isfinite(x) for x in f + logits), "finite saved values")
            rows[sample] = {"sample": sample, "label": label, "feature": f, "logits": logits}
        need(len(rows) == 256, "all 256 saved rows required")
        return rows

    raw = read("codex-rs/hepta-neuron/fixtures/hcsn_qvi/trained_raw.hcsnq")
    need(len(raw) == 1526 and raw[:8] == b"HCSNQ001" and sha(raw) == "143327a76405958b17ccf3ea6f7c3db50b5f4f9efca4c7f339104562a7b39299", "raw model")
    values = struct.unpack("<166d", raw[-166 * 8:])
    head = [list(values[76 + 10 * i:76 + 10 * (i + 1)]) for i in range(8)]
    bias = list(values[156:166])
    matrix = [[dot(head[i], head[j]) for j in range(8)] for i in range(8)]
    spectral_upper = max(math.fsum(abs(v) for v in row) for row in matrix)
    need(spectral_upper > 0 and math.isfinite(spectral_upper), "head norm bound")

    def head_logits(feature):
        return [bias[k] + math.fsum(feature[j] * head[j][k] for j in range(8)) for k in range(10)]

    baseline = feature_rows("inverse_output/initial_fit_features.csv")
    registered_samples = [(37 * i + 17) % 1000 for i in range(256)]
    need(list(baseline) == registered_samples, "original registered panel/order")
    target = {}
    for row in csv.reader(io.StringIO(read("inverse_output/round_0/reachable_feature_displacements.csv").decode())):
        need(len(row) == 9, "headerless target CSV schema")
        sample = int(row[0])
        need(sample not in target, "unique target")
        target[sample] = [float(v) for v in row[1:]]
    need(list(target) == registered_samples, "all 256 headerless targets, including first row")
    record = jread("inverse_output/RESULTS.json")
    targets = jread("inverse_output/round_0/FEATURE_TARGETS.json")
    need(record["candidate_count"] == 4 and len(record["rounds"]) == 1, "fixed four candidates")
    candidates = record["rounds"][0]["candidates"]
    need([c["index"] for c in candidates] == [0, 1, 2, 3], "fixed candidate order")
    need([c["scale"] for c in candidates] == [c["trajectory_scale"] for c in targets["fixed_head_diagnostics"]], "scale identity")
    max_head_error = 0.0
    for sample, row in baseline.items():
        original_ce, prob = ce_and_prob(row["logits"], row["label"])
        error = prob[:]
        error[row["label"]] -= 1.0
        row["ce"] = original_ce
        row["g"] = [dot(h, error) for h in head]
        reconstructed = head_logits(row["feature"])
        max_head_error = max(max_head_error, max(abs(a - b) for a, b in zip(reconstructed, row["logits"], strict=True)))
    need(max_head_error <= tolerance(max_head_error), "initial head reconstruction")
    all_rows, summaries = [], []
    for candidate in candidates:
        index, scale = candidate["index"], candidate["scale"]
        need(0 < scale <= 1, "original positive bounded scale")
        directory = f"inverse_output/round_0/candidate_{index}"
        candidate_model = read(directory + "/candidate.hcsnq")
        need(len(candidate_model) == len(raw) and candidate_model[:198] == raw[:198] and candidate_model[-90 * 8:] == raw[-90 * 8:], "same model schema and exact fixed head")
        free = feature_rows(directory + "/fit_features.csv")
        need(list(free) == registered_samples, "same free panel/order")
        rows = []
        for position, sample in enumerate(registered_samples):
            base, actual = baseline[sample], free[sample]
            need(actual["label"] == base["label"], "same label")
            f0, ff, g = base["feature"], actual["feature"], base["g"]
            delta = [scale * v for v in target[sample]]
            step = sub(ff, f0)
            error = sub(step, delta)
            adelta, aerror, astep = mv(matrix, delta), mv(matrix, error), mv(matrix, step)
            margin = -dot(g, delta) - dot(delta, adelta) / 4.0
            r = add(g, [v / 2.0 for v in adelta])
            oriented_error = dot(r, error)
            quadratic_error = dot(error, aerror) / 4.0
            upper = -margin + oriented_error + quadratic_error
            direct_upper = dot(g, step) + dot(step, astep) / 4.0
            need(abs(upper - direct_upper) <= tolerance(upper, direct_upper), "decomposition identity")
            free_ce, _ = ce_and_prob(actual["logits"], actual["label"])
            target_ce, _ = ce_and_prob(add(base["logits"], [dot(delta, [head[j][k] for j in range(8)]) for k in range(10)]), base["label"])
            ce_change = free_ce - base["ce"]
            target_change = target_ce - base["ce"]
            saved_target_change = targets["fixed_head_diagnostics"][index]["per_example_ce_change"][position]
            need(abs(target_change - saved_target_change) <= tolerance(target_change, saved_target_change), "original target CE")
            reconstructed = head_logits(ff)
            head_error = max(abs(a - b) for a, b in zip(reconstructed, actual["logits"], strict=True))
            max_head_error = max(max_head_error, head_error)
            need(head_error <= tolerance(*actual["logits"]), "free head reconstruction")
            need(all(math.isfinite(v) for v in [margin, upper, direct_upper, target_change, ce_change]), "finite scalar diagnostics")
            roundoff = tolerance(ce_change, upper, margin, oriented_error, quadratic_error)
            need(ce_change <= upper + roundoff, "CE upper bound violation")
            need(target_change <= -margin + tolerance(target_change, margin), "target upper bound violation")
            radius = 2.0 * margin / (norm(r) + math.sqrt(dot(r, r) + spectral_upper * margin)) if margin > 0 else None
            actual_error_norm = norm(error)
            norm_condition = radius is not None and actual_error_norm <= radius
            oriented_condition = margin > 0 and oriented_error + quadratic_error <= margin
            if norm_condition or oriented_condition:
                need(ce_change <= roundoff, "sufficient condition contradicts saved CE")
            row = {"candidate": index, "scale": scale, "sample": sample, "label": base["label"], "target_margin": margin,
                   "target_ce_change": target_change, "realization_oriented_term": oriented_error,
                   "realization_quadratic_term": quadratic_error, "free_ce_change": ce_change, "free_ce_upper_bound": upper,
                   "bound_excess": ce_change - upper, "target_norm": norm(delta), "realization_error_norm": actual_error_norm,
                   "norm_sufficient_radius": radius, "norm_condition_pass": norm_condition,
                   "oriented_condition_pass": oriented_condition, "head_reconstruction_error": head_error}
            rows.append(row)
        mean = lambda key: math.fsum(row[key] for row in rows) / len(rows)
        need(abs(mean("free_ce_change") + record["initial_fit"]["mean_ce"] - candidate["fit"]["mean_ce"]) <= tolerance(candidate["fit"]["mean_ce"]), "original candidate mean CE")
        summary = {"candidate": index, "scale": scale, "rows": len(rows), "mean_target_margin": mean("target_margin"),
                   "mean_target_ce_change": mean("target_ce_change"), "mean_realization_oriented_term": mean("realization_oriented_term"),
                   "mean_realization_quadratic_term": mean("realization_quadratic_term"), "mean_free_ce_upper_bound": mean("free_ce_upper_bound"),
                   "mean_free_ce_change": mean("free_ce_change"), "positive_target_margin_rows": sum(row["target_margin"] > 0 for row in rows),
                   "norm_condition_pass_rows": sum(row["norm_condition_pass"] for row in rows),
                   "oriented_condition_pass_rows": sum(row["oriented_condition_pass"] for row in rows),
                   "actual_strict_decrease_rows": sum(row["free_ce_change"] < 0 for row in rows),
                   "actual_strict_increase_rows": sum(row["free_ce_change"] > 0 for row in rows),
                   "maximum_bound_excess": max(row["bound_excess"] for row in rows),
                   "mean_target_norm": mean("target_norm"), "mean_realization_error_norm": mean("realization_error_norm"),
                   "original_candidate_accepted": candidate["acceptable"]}
        summaries.append(summary)
        all_rows.extend(rows)
    need(len(all_rows) == 1024, "all sample/candidate pairs")
    args.output.mkdir()
    with (args.output / "PER_SAMPLE.csv").open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(all_rows[0]))
        writer.writeheader()
        writer.writerows(all_rows)
    (args.output / "USED_INPUTS.json").write_text(json.dumps({"archive_sha256": ARCHIVE_SHA, "members": list(used.values())}, indent=2) + "\n")
    report = {"schema": "hepta.hcsn.saved-shared-realization.result.v1", "scope": "post-outcome saved-arithmetic diagnosis, not new training/confirmation",
              "source_archive_sha256": ARCHIVE_SHA, "analysis_protocol_sha256": PROTOCOL_SHA, "rows": 1024,
              "candidates": summaries, "head_norm_upper_bound": spectral_upper, "head_norm_bound_method": "symmetric maximum absolute row sum",
              "maximum_head_reconstruction_error": max_head_error, "checked_bound_violations": 0,
              "arithmetic": "standard Python f64; not interval arithmetic; 1e-11 scaled check tolerance",
              "new_model_or_dynamics_forwards": 0, "new_regression_solves": 0, "new_training_steps": 0,
              "new_development_evaluations": 0, "official_test_accessed": False, "candidate_or_parameter_changes": 0,
              "affine_head_reconstructions": 1280, "target_affine_logit_calculations": 1024,
              "softmax_ce_calculations": 2304, "original_archive_unchanged": sha(args.archive.read_bytes()) == ARCHIVE_SHA,
              "diagnostic_body_wall_seconds": time.perf_counter() - start_wall,
              "diagnostic_body_cpu_seconds": time.process_time() - start_cpu,
              "timing_excludes": "Python startup/imports, prior download and schema inspection, final SUMMARY serialization"}
    (args.output / "SUMMARY.json").write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
    print(json.dumps(report, indent=2, allow_nan=False))

if __name__ == "__main__":
    main()
