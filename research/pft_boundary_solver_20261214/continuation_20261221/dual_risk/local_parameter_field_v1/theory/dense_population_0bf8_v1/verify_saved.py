"""Independent complete saved-hidden readback; no model, fit, or sampling.

Recompute all 5391 rows / 177903 support pairs without importing the runner or
field. The stronger rational margin bound uses the declared G18 arithmetic
contract. External authoritative process evidence is separately required.
"""
import argparse
from fractions import Fraction
import hashlib
import json
import math
import os
from pathlib import Path
import re
import resource
import sys
import time

import numpy as np

N, CELLS, WIDTH, VOCAB = 5391, 33, 128, 50304
PINS = {
    "run.py": "fe1d16b5d138ceb880c48fba2482303246ad100b7429328db09a47b1d12da935",
    "PROTOCOL.json": "5c8326719c88cbab3bb0853bd579cf77bc3d2e2a8aca7e3990223adc4130a47a",
    "DESIGN_ZH.md": "fb53ff44277e5ed7408d77136c795132f8989f0c1b2cf0ec04e2f5570ad3f2f5",
}
FIELD_SHA = "14938318a30aa5a770c27f25858fd2d60b8bb93ebe419d67b4603750185f516c"
COEFFICIENT_SHA = "c1eb003c71960bb5da58512f1a02819f5f01017935ba2505a4f0e4ae451e37c9"
TOKENS_SHA = "7670e3e82ee3ce7a846a08865e7b1c9776a94f38d764c4bd94448b00def4ffae"
BASE_ARTIFACTS = {"RUNNING.json", "SAMPLES.json", "POSITIONS_LABELS.npz", "ROWS.jsonl",
                  "ROUTES_BEFORE.json", "ROUTES_AFTER.json"}
ARRAY_SPECS = {"HIDDEN": ((N, WIDTH), "float32"), "ACTIVE": ((N, CELLS), "uint8"),
               "DISTANCES2": ((N, CELLS), "float64"), "GAIN": ((N, CELLS), "float64"),
               "GATES": ((N, CELLS), "float64")}
BASE_ARTIFACTS.update(name + ".npy" for name in ARRAY_SPECS)


def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1048576), b""):
            h.update(block)
    return h.hexdigest()


def raw_hash(a):
    return hashlib.sha256(np.ascontiguousarray(a).tobytes()).hexdigest()


def record(a):
    return {"shape": list(a.shape), "dtype": str(a.dtype), "sha256": raw_hash(a)}


def words_equal(a, b):
    return (a.shape == b.shape and a.dtype == b.dtype and np.array_equal(
        np.ascontiguousarray(a).view(np.uint8), np.ascontiguousarray(b).view(np.uint8)))


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def resource_snapshot():
    """Read the current cgroup configured limits without exposing paths."""
    found = {"observer": "current_process_proc_and_cgroup_v2", "complete": False,
             "ancestor_limits_evaluated": False}
    try:
        found["nice"] = os.getpriority(os.PRIO_PROCESS, 0)
        memberships = [line.split(":", 2)[2] for line in Path("/proc/self/cgroup").read_text().splitlines()
                       if line.startswith("0::")]
        if len(memberships) != 1:
            raise ValueError("one unified cgroup membership required")
        control = Path("/sys/fs/cgroup") / memberships[0].lstrip("/")
        quota, period = (control / "cpu.max").read_text().split()
        found["cpu_quota_us"] = None if quota == "max" else int(quota)
        found["cpu_period_us"] = int(period)
        memory = (control / "memory.max").read_text().strip()
        found["memory_max_bytes"] = None if memory == "max" else int(memory)
        found["complete"] = True
    except Exception as exc:
        found["failure_type"] = type(exc).__name__
    return found


class VerificationFailure(Exception):
    pass


class Review:
    def __init__(self):
        self.counts, self.failures, self.files = {}, [], {}
        self.failure_count = 0

    def check(self, value, label):
        group = label.split(":", 1)[0]
        self.counts[group] = self.counts.get(group, 0) + 1
        if not bool(value):
            self.failure_count += 1
            if len(self.failures) < 32:
                self.failures.append(label)
        return bool(value)

    def require(self, value, label):
        if not self.check(value, label):
            raise VerificationFailure(label)

    def file(self, path, expected, label):
        self.require(path.is_file(), "file_exists:" + label)
        found = {"bytes": path.stat().st_size, "sha256": digest(path)}
        wanted = {"sha256": expected} if isinstance(expected, str) else expected
        self.require(all(found[k] == v for k, v in wanted.items()), "file_identity:" + label)
        self.files[path] = (label, found)
        return found

    def safe_relative(self, name):
        p = Path(name)
        self.require(not p.is_absolute() and ".." not in p.parts, "relative_path:bound_source")
        return p


def margin_bound(ratios):
    """Sufficient lower bound for all compliant native distance/radius2 values."""
    minimum = float(np.min(ratios))
    u = Fraction(1, 2**53)
    gamma = 130 * u / (1 - 130 * u)
    multiplier = (1 - gamma) / ((1 + gamma) * (1 + u))
    normal = math.isfinite(minimum) and minimum >= np.finfo(np.float64).tiny
    lower = Fraction(minimum) * multiplier if normal else None
    passed = normal and lower > 1
    threshold = 1 / multiplier
    rounded_threshold = float(threshold)
    if Fraction(rounded_threshold) < threshold:
        rounded_threshold = float(np.nextafter(rounded_threshold, np.inf))
    ambiguous, examples = 0, []
    if not passed:
        for row, cell in np.argwhere(ratios <= rounded_threshold):
            value = float(ratios[row, cell])
            strictly_outside = value >= np.finfo(np.float64).tiny and Fraction(value) * multiplier > 1
            if not strictly_outside:
                ambiguous += 1
                if len(examples) < 16:
                    examples.append({"draw": int(row), "cell": int(cell), "computed_ratio": value})
    return {"minimum_recomputed_ratio": minimum, "normal_positive_ratio_condition": bool(normal),
            "exact_global_lower_ratio": None if lower is None else {
                "numerator": str(lower.numerator), "denominator": str(lower.denominator)},
            "strict_global_lower_greater_than_one": bool(passed),
            "pairs_without_this_strict_margin_bound": ambiguous,
            "unresolved_pair_examples": examples,
            "formula": "m*(1-260*2**-53)/(1+2**-53)",
            "scope": "Saved finite F32 hidden only, conditional on ordinary RN F64 gamma130 distance and normal division contracts; no universal backend or unsampled-population proof.",
            "failure_of_extra_margin_changes_original_registered_test": False}


def verify(args, review, out):
    root = args.run_dir.resolve()
    here, family, study = root.parent, root.parents[2], root.parents[3]
    review.require(root.name == "run_v1" and here.name == "dense_population_0bf8_v1", "location:registered_run")
    for name, expected in PINS.items():
        review.file(here / name, expected, name)
    review.file(here / "MANIFEST.json", args.manifest_sha256, "MANIFEST.json")
    result_identity = review.file(root / "RESULTS.json", args.results_sha256, "RESULTS.json")
    r, completion = read_json(root / "RESULTS.json"), read_json(root / "COMPLETION.json")
    review.file(root / "COMPLETION.json", {}, "COMPLETION.json")
    out["original_status"] = {k: r.get(k) for k in (
        "completed", "completed_draws", "support_hits", "registered_zero_hit_risk_gate_passed")}
    review.require(r["manifest_sha256"] == args.manifest_sha256, "identity:result_manifest")
    review.require(r["schema"] == "pft.dense-field.finite-corpus-iid.0bf8.v1", "identity:result_schema")
    review.require(r["completed"] is True and r["completed_draws"] == N
                   and r["planned_draws"] == N and r["failure"] is None
                   and not r["finalization_errors"], "completion:complete_valid_original_observations")
    for key, value in (("schema", r["schema"]), ("completed", True), ("completed_draws", N),
                       ("support_hits", r["support_hits"]), ("manifest_sha256", args.manifest_sha256),
                       ("results_sha256", args.results_sha256), ("finalization_errors", []),
                       ("gate_passed", r["registered_zero_hit_risk_gate_passed"])):
        review.require(completion[key] == value, "completion:" + key)
    protocol, manifest = read_json(here / "PROTOCOL.json"), read_json(here / "MANIFEST.json")
    before, after = r["frozen_files_before"], r["frozen_files_after"]
    review.require(before == after and set(before) == set(r["frozen_files_unchanged"])
                   and all(r["frozen_files_unchanged"].values()), "record:frozen_file_history")
    for group, base in (("source", study), ("input", study),
                        ("candidate", family / "theory/real_dense_v1/run_v1")):
        mapping = manifest[group + "_sha256"]
        review.require(isinstance(mapping, dict) and bool(mapping), "manifest:nonempty_" + group)
        for name, expected in mapping.items():
            review.file(base / review.safe_relative(name), expected, group + "/" + name)
            review.check(before[group + "/" + name] == expected, "record:bound_" + group + "/" + name)
    profile_path = study / "fresh64/RUNTIME_PROFILE.json"
    review.file(profile_path, protocol["arithmetic_profile"]["sha256"], "RUNTIME_PROFILE.json")
    profile = read_json(profile_path)
    for name, expected in profile["model_files"].items():
        review.check(before["model/" + name] == expected, "record:model_identity_" + name)
    review.check(r["parent_state_before"] == r["parent_state_after"] == profile["parent_state_sha256"], "record:parent_state")
    review.check(r["head_before"]["sha256"] == profile["parent_head_sha256"], "record:head_identity")
    review.check(r["software"]["python"] == profile["python"] and r["software"]["packages"] == profile["packages"]
                 and r["software"]["torch_threads"] == 2 and r["software"]["interop_threads"] == 1
                 and r["software"]["deterministic_algorithms"] is True and r["software"]["device"] == "cpu", "record:runtime_profile")
    artifacts = r["artifacts"]
    review.require(BASE_ARTIFACTS <= set(artifacts), "artifact:all_required_files")
    review.require(all(Path(name).name == name and (name in BASE_ARTIFACTS or re.fullmatch(r"HIT_\d{5}\.npz", name))
                       for name in artifacts), "artifact:closed_success_allowlist")
    review.require({p.name for p in root.iterdir()} == set(artifacts) | {"RESULTS.json", "COMPLETION.json"}, "artifact:directory_inventory")
    for name, expected in artifacts.items():
        review.file(root / name, expected, "run/" + name)
    review.check(read_json(root / "ROUTES_BEFORE.json") == read_json(root / "ROUTES_AFTER.json")
                 and r["routing"]["all_equal"] is True, "record:route_snapshots")
    running, samples = read_json(root / "RUNNING.json"), read_json(root / "SAMPLES.json")
    review.check(running["manifest_sha256"] == args.manifest_sha256 and running["completed"] is False
                 and running["sampler_calls_started"] == running["sampler_calls_completed"] == 0, "record:initial_running")
    review.require(samples["schema"] == "pft.dense-field.iid5391.samples.v1"
                   and samples["manifest_sha256"] == args.manifest_sha256, "sampling:identity")
    review.require(samples["tokens"] == {"shape": [340240], "dtype": "int64", "sha256": TOKENS_SHA}, "sampling:fixed_complete_token_identity")
    review.require(samples["sample_size"] == N and samples["population_size"] == 340112
                   and samples["first_eligible_label"] == 128 and samples["last_eligible_label"] == 340239,
                   "sampling:finite_population")
    review.check(samples["corpus_sha256"] == protocol["corpus"]["sha256"]
                 and samples["tokenizer_sha256"] == profile["model_files"]["tokenizer.json"], "sampling:corpus_tokenizer_identity")
    review.check(samples["sampling_with_replacement"] is True and samples["prior_panel_exclusion"] is False
                 and samples["support_conditioning"] is False and samples["model_loaded_before_samples_durable"] is False
                 and r["samples_durable"] is True, "sampling:recorded_design")
    with np.load(root / "POSITIONS_LABELS.npz", allow_pickle=False) as pack:
        review.require(set(pack.files) == {"positions", "labels"}, "sampling:npz_keys")
        positions, labels = pack["positions"], pack["labels"]
    review.require(positions.dtype == labels.dtype == np.int64 and positions.shape == labels.shape == (N,), "sampling:shape_dtype")
    review.require(positions.tolist() == samples["positions"] and np.all((positions >= 128) & (positions < 340240))
                   and np.all((labels >= 0) & (labels < VOCAB)), "sampling:ordered_positions_labels")
    unique_positions = len(np.unique(positions))
    review.check(samples["duplicates_retained"] == N - unique_positions, "sampling:duplicates_retained")
    arrays = {}
    for name, (shape, dtype) in ARRAY_SPECS.items():
        a = np.load(root / (name + ".npy"), allow_pickle=False, mmap_mode="r")
        review.require(a.shape == shape and str(a.dtype) == dtype and not a.flags.writeable
                       and np.isfinite(a).all(), "array_contract:" + name)
        arrays[name] = a
    review.require(np.all(arrays["ACTIVE"] <= 1) and np.all(arrays["ACTIVE"].sum(axis=1) <= 1), "array_contract:binary_disjoint_active")
    with (root / "ROWS.jsonl").open(encoding="utf-8") as stream:
        rows = [json.loads(line) for line in stream]
    review.require(len(rows) == N, "rows:complete_count")
    duplicate_refs, native_hits = {}, []
    for j, row in enumerate(rows):
        payload = {k: v for k, v in row.items() if k != "payload_sha256"}
        encoded = json.dumps(payload, sort_keys=True, separators=(",", ":"), allow_nan=False)
        review.check(hashlib.sha256(encoded.encode()).hexdigest() == row["payload_sha256"], "row_payload:" + str(j))
        review.check(row["draw"] == j and row["label_position"] == int(positions[j])
                     and row["target_label"] == int(labels[j]), "row_order:" + str(j))
        cells = np.flatnonzero(arrays["ACTIVE"][j]).tolist()
        review.check(row["active_cells"] == cells and row["support_hit"] == bool(cells), "row_support:" + str(j))
        for key, name in (("hidden", "HIDDEN"), ("active", "ACTIVE"), ("gain", "GAIN"), ("distance2", "DISTANCES2")):
            review.check(raw_hash(arrays[name][j]) == row[key + "_sha256"], "row_array_hash:" + str(j) + "/" + key)
        position = int(positions[j])
        if position in duplicate_refs:
            earlier = duplicate_refs[position]
            review.check(words_equal(arrays["HIDDEN"][j], arrays["HIDDEN"][earlier])
                         and words_equal(arrays["ACTIVE"][j], arrays["ACTIVE"][earlier])
                         and row["parent_logits_sha256"] == rows[earlier]["parent_logits_sha256"]
                         and row["candidate_logits_sha256"] == rows[earlier]["candidate_logits_sha256"]
                         and labels[j] == labels[earlier], "duplicate_determinism:" + str(j))
        else:
            duplicate_refs[position] = j
        if cells:
            native_hits.append(j)
        else:
            review.check(row["parent_alias_returned"] is True and row["all_logit_words_equal"] is True
                         and row["parent_logits_sha256"] == row["candidate_logits_sha256"]
                         and row["nll_change_f64_descriptive"] == row["effective_logit_oscillation"] == 0.0,
                         "inactive_record:" + str(j))
    expected_hits = {"HIT_%05d.npz" % j for j in native_hits}
    review.check(set(artifacts) - BASE_ARTIFACTS == expected_hits, "hit_archive:complete_inventory")
    field_path = family / "cloud_fit_v1/run_v1/FIELD.npz"
    review.file(field_path, FIELD_SHA, "FIELD.npz")
    with np.load(field_path, allow_pickle=False) as pack:
        centers_f32, radii = pack["centers"], pack["radii2"]
    review.require(centers_f32.dtype == np.float32 and centers_f32.shape == (CELLS, WIDTH)
                   and radii.dtype == np.float64 and radii.shape == (CELLS,)
                   and np.isfinite(centers_f32).all() and np.isfinite(radii).all() and np.all(radii > 0), "geometry:fixed_contract")
    centers = centers_f32.astype(np.float64)
    norms = np.sum(centers * centers, axis=1, dtype=np.float64)
    review.require(np.all(norms > 0), "geometry:runtime_norms_positive")
    review.check(r["field_before"] == r["field_after"], "record:field_history")
    for key, value in (("centers", centers), ("radii2", radii), ("norms2", norms)):
        review.check(r["field_before"][key] == dict(record(value), writeable=False), "geometry:runtime_" + key)
    review.check(r["field_before"]["coefficients"] == {
        "shape": [CELLS, VOCAB], "dtype": "float64", "sha256": COEFFICIENT_SHA, "writeable": False}, "record:fixed_coefficients")
    recomputed = {name: np.empty((N, CELLS), dtype=np.uint8 if name == "ACTIVE" else np.float64)
                  for name in ("ACTIVE", "DISTANCES2", "GAIN", "GATES")}
    for start in range(0, N, 128):
        stop = min(start + 128, N)
        h = arrays["HIDDEN"][start:stop].astype(np.float64)
        difference = h[:, None, :] - centers[None, :, :]
        d2 = np.sum(difference * difference, axis=2, dtype=np.float64)
        active = d2 < radii[None, :]
        gates = np.where(active, (1.0 - d2 / radii[None, :]) ** 2, 0.0)
        dots = np.sum(h[:, None, :] * centers[None, :, :], axis=2, dtype=np.float64)
        gain = gates * (dots / norms[None, :])
        for name, value in (("ACTIVE", active.astype(np.uint8)), ("DISTANCES2", d2), ("GAIN", gain), ("GATES", gates)):
            recomputed[name][start:stop] = value
    routing = {}
    for name, value in recomputed.items():
        equal = words_equal(value, arrays[name])
        review.check(equal, "native_routing_bitwise:" + name)
        routing[name] = {"bitwise_equal": equal, "recomputed_array": record(value),
                         "maximum_absolute_difference": float(np.max(np.abs(value.astype(np.float64) - arrays[name])))}
    ratios = recomputed["DISTANCES2"] / radii[None, :]
    review.require(np.isfinite(ratios).all() and np.all(ratios >= 0), "margin:finite_ratios")
    minimum_ratios = ratios.min(axis=1)
    review.check(np.array_equal(minimum_ratios, np.asarray([row["minimum_distance2_over_radius2"] for row in rows])), "native_routing:recorded_minimum_ratios")
    hit_count = int(np.count_nonzero(recomputed["ACTIVE"].any(axis=1)))
    review.check(np.all(recomputed["ACTIVE"].sum(axis=1) <= 1), "native_routing:disjoint_support")
    review.check(hit_count == len(native_hits) == r["support_hits"], "native_routing:complete_hit_count")
    hit_details = []
    for j in native_hits:
        with np.load(root / ("HIT_%05d.npz" % j), allow_pickle=False) as pack:
            expected = {"hidden", "parent_logits", "candidate_logits", "field_active", "field_gates",
                        "field_gain", "field_distances2", "context", "target_label"}
            review.require(set(pack.files) == expected, "hit_archive:array_keys_" + str(j))
            values = {name: pack[name] for name in pack.files}
        for name, value in values.items():
            review.require(value.dtype.kind in "biuf" and np.isfinite(value).all(), "hit_archive:finite_" + str(j) + "/" + name)
        for key, mapped in (("hidden", "HIDDEN"), ("field_gates", "GATES"), ("field_gain", "GAIN"), ("field_distances2", "DISTANCES2")):
            review.check(words_equal(values[key][0], arrays[mapped][j]), "hit_archive:row_" + str(j) + "/" + key)
        review.check(np.array_equal(values["field_active"], arrays["ACTIVE"][j:j + 1].astype(bool))
                     and np.array_equal(values["target_label"], labels[j:j + 1]), "hit_archive:labels_support_" + str(j))
        context = values["context"]
        review.require(context.dtype == np.int64 and context.shape == (WIDTH,)
                       and np.all((context >= 0) & (context < VOCAB)), "hit_archive:context_" + str(j))
        old, new = values["parent_logits"], values["candidate_logits"]
        for key, value in (("parent_logits", old), ("candidate_logits", new)):
            review.require(value.dtype == np.float32 and value.shape == (1, VOCAB), "hit_archive:full_logits_" + str(j))
            review.check(raw_hash(value) == rows[j][key + "_sha256"], "hit_archive:logit_hash_" + str(j) + "/" + key)
        delta = new.astype(np.float64) - old.astype(np.float64)
        oscillation = float(delta.max() - delta.min())
        losses = []
        for logits in (old, new):
            shifted = logits[0].astype(np.float64)
            shifted -= shifted.max()
            losses.append(float(np.log(np.exp(shifted).sum(dtype=np.float64)) - shifted[labels[j]]))
        change = losses[1] - losses[0]
        review.check(oscillation == rows[j]["effective_logit_oscillation"] and oscillation <= 18,
                     "hit_archive:oscillation_" + str(j))
        review.check(math.isclose(change, rows[j]["nll_change_f64_descriptive"], rel_tol=2e-12, abs_tol=2e-12),
                     "hit_archive:descriptive_nll_" + str(j))
        hit_details.append({"draw": j, "oscillation": oscillation, "nll_change": change})
    expected_counts = {key: (N * WIDTH if key.startswith("input_tokens") else N) for key in (
        "backbone_calls_started", "backbone_calls", "head_calls_started", "head_calls",
        "prompts_started", "prompts", "input_tokens_started", "input_tokens")}
    review.check(r["model_counts"] == expected_counts, "counts:model_record")
    for key in ("calls_started", "calls_completed", "rows_started", "rows_completed"):
        review.check(r["field_cost"][key] == N, "counts:field_" + key)
    review.check(r["field_cost"]["failed_calls"] == 0, "counts:field_failures")
    review.check(r["sampler_calls_started"] == r["sampler_calls_completed"] == N, "counts:sampler")
    review.check(all(r["checks"].values()) and bool(r["checks"]), "record:original_operational_gates")
    exact_design = 20 * 1799**N <= 1800**N
    previous_fails = 20 * 1799**(N - 1) > 1800**(N - 1)
    review.require(exact_design and previous_fails, "statistics:exact_fixed_n_design")
    zero_gate = bool(hit_count == 0 and exact_design and all(r["checks"].values()))
    review.check(zero_gate == r["registered_zero_hit_risk_gate_passed"] == completion["gate_passed"]
                 == r["inference"]["gate_passed"], "statistics:registered_gate_consistency")
    review.check(r["inference"]["support_probability_upper"] == ("1/1800" if zero_gate else None)
                 and r["inference"]["absolute_expected_nll_change_upper"] == ("1/100" if zero_gate else None)
                 and r["inference"]["global_familywise_confidence_claim"] is False, "statistics:reported_scope")
    for path, (label, old) in review.files.items():
        review.check(path.stat().st_size == old["bytes"] and digest(path) == old["sha256"], "inputs_unchanged:" + label)
    out.update(original_result=result_identity, checked_files=len(review.files), original_artifacts=len(artifacts),
               complete_draws_verified=N, support_pairs_verified=N * CELLS, coordinate_terms=N * CELLS * WIDTH,
               unique_positions=unique_positions, duplicate_draws_retained=N - unique_positions,
               recomputed_support_hits=hit_count, routing=routing, hit_details=hit_details,
               rounding_margin_bound=margin_bound(ratios),
               registered_zero_hit_gate_recomputed=zero_gate,
               exact_integer_design=exact_design, previous_n_insufficient=previous_fails)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-dir", type=Path, required=True)
    parser.add_argument("--manifest-sha256", required=True)
    parser.add_argument("--results-sha256", required=True)
    parser.add_argument("--output-dir", type=Path)
    args = parser.parse_args()
    for value in (args.manifest_sha256, args.results_sha256):
        if not re.fullmatch("[0-9a-f]{64}", value):
            parser.error("expected lowercase full SHA256")
    output = args.output_dir or args.run_dir.parent / "independent_0bf8"
    if output.resolve().is_relative_to(args.run_dir.resolve()):
        parser.error("output must be outside original run directory")
    try:
        output.mkdir(parents=False, exist_ok=False)
    except OSError as exc:
        print(json.dumps({"completed": False, "failure": "create_only_output_" + type(exc).__name__}))
        return 2
    start, cpu = time.monotonic(), time.process_time()
    review = Review()
    observed_resources = resource_snapshot()
    review.check(observed_resources.get("complete", False), "execution_resources:observed")
    review.check(observed_resources.get("cpu_quota_us") == 2 * observed_resources.get("cpu_period_us", 0),
                 "execution_resources:two_cpu_quota")
    review.check(observed_resources.get("memory_max_bytes") == 2147483648, "execution_resources:two_gib_memory")
    review.check(observed_resources.get("nice") == 15, "execution_resources:nice15")
    result = {"schema": "pft.dense-population.independent-hidden-readback.0bf8.v1", "completed": False,
        "model_calls": 0, "fitting_calls": 0, "sample_draws": 0, "runner_imported": False,
        "corpus_read_or_retokenized": False, "new_base_model_parameter_reads": False,
        "script_sha256": digest(Path(__file__)), "numpy": np.__version__, "python": sys.version.split()[0],
        "observed_resources": observed_resources,
        "external_authoritative_exit0_receipt_still_required": True, "new_confidence_claim_issued": False,
        "limits": ["Checks stored arrays and records; does not independently regenerate model hidden or observe historical calls.",
                   "Original CPU/backend arithmetic and finite outputs at unsampled population points remain assumptions.",
                   "No independent entropy or sampling-time certification; saved duplicate rows are retained.",
                   "Inactive full logits are not archived here; only native supports and recorded alias/hash checks can be replayed.",
                   "Passing numerical readback is distinct from passing the registered zero-hit test and from external delivery acceptance."]}
    try:
        verify(args, review, result)
        result["completed"] = True
    except Exception as exc:
        result["failure"] = {"type": type(exc).__name__,
                             "check": str(exc) if isinstance(exc, VerificationFailure) else "internal_readback_error"}
    result.update(all_independent_checks_passed=result["completed"] and review.failure_count == 0,
                  checks_by_group=review.counts, failed_checks_total=review.failure_count,
                  failed_check_examples=review.failures, wall_seconds=time.monotonic() - start,
                  cpu_seconds=time.process_time() - cpu, maximum_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    with (output / "RESULTS.json").open("x", encoding="utf-8") as stream:
        json.dump(result, stream, ensure_ascii=False, indent=2, allow_nan=False)
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())
    print(json.dumps({k: result[k] for k in ("completed", "all_independent_checks_passed", "failed_checks_total", "wall_seconds")}))
    return 0 if result["all_independent_checks_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
