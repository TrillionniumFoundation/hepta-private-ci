"""Lossless public projection of closed saved summaries; no model or scorer."""
import argparse
import csv
import datetime
import hashlib
import json
import os
from pathlib import Path
import shutil
import sys
import time
import traceback
from render_results import report

HERE = Path(__file__).resolve().parent
METRICS = ("quality", "utility", "macs", "text_accuracy", "foreground_mse")
ROUTES = ("STOP", "T", "TI", "I", "IT")
ROOTS = {
    "evaluation_run": ("joint_low_cost_evaluation_run_20261221", "70aa294a237fad53f5062cee12ec84fc6bc060169903730feadd4ea2138f98de", 289),
    "evaluation_execution": ("joint_low_cost_evaluation_execution_20261221", "1e3d06e78134852c6cd4f8dffd311a10055a7175ae603107ba70524ab650d305", 16),
    "audit_run": ("joint_low_cost_evaluation_saved_audit_run_20261221", "350b67056fea0191f179a71051de3ce01cc94b0407e89a8554f6cc889b4d198d", 3),
    "audit_execution": ("joint_low_cost_evaluation_saved_audit_execution_20261221", "884dc7b0931826d400f06cc8901473c0a1190a8ee8771fa6c3f637a53190691c", 11)}
TRAIN_RECEIPT_SHA = "2ba127f5cdb2ecb61607729dfe2c9541e6a954661dfab8dbdf9d2e6908f2272b"


def need(value, message):
    if not value:
        raise ValueError(message)


def identity(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1048576), b""):
            digest.update(block)
    return dict(bytes=path.stat().st_size, sha256=digest.hexdigest())


def load(path):
    return json.loads(path.read_bytes())


def save(path, value):
    with path.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")


def inventory(root, excluded="MANIFEST.json"):
    paths = sorted(root.rglob("*"))
    need(not root.is_symlink() and not any(p.is_symlink() for p in paths), "Unexpected symlink")
    return {p.relative_to(root).as_posix(): identity(p) for p in paths if p.is_file() and p != root / excluded}


def verified_roots(base):
    observed = {}
    for key, (name, digest, count) in ROOTS.items():
        folder = base / name
        need(identity(folder / "MANIFEST.json")["sha256"] == digest, "Root manifest changed: " + key)
        files = load(folder / "MANIFEST.json")
        need(len(files) == count and files == inventory(folder), "Closed root changed: " + key)
        observed[key] = dict(manifest_sha256=digest, members=count)
    return observed


def cell(value):
    if value is None:
        return ""
    if type(value) is float:
        return repr(value)
    if type(value) is bool:
        return "true" if value else "false"
    return str(value)


def csv_file(path, fields, rows, expected):
    need(len(rows) == expected, "CSV count: " + path.name)
    with path.open("x", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows({key: cell(row[key]) for key in fields} for row in rows)
    with path.open(encoding="utf-8", newline="") as stream:
        saved = list(csv.DictReader(stream))
    need(len(saved) == expected, "CSV readback count")
    for original, copy in zip(rows, saved, strict=True):
        for name in fields:
            need(copy[name] == cell(original[name]), "CSV field roundtrip")
            if type(original[name]) is float:
                need(float(copy[name]).hex() == original[name].hex(), "CSV F64 precision loss")
    return dict(rows=expected, columns=len(fields), **identity(path))


def project_tables(score):
    data = {name: load(score / (name + ".json")) for name in
            ("policy_summary", "class_summary", "paired_summary", "paired_classes", "train_validation_gap", "training_context")}
    output = {}
    for source, name, count, classified in (("policy_summary", "policies.csv", 64, False),
                                          ("class_summary", "classes.csv", 640, True)):
        fields = ["seed", "policy", "mode"] + (["digit"] if classified else []) + ["n", *METRICS]
        fields += ["route_" + name for name in ROUTES]
        rows = []
        for row in data[source]:
            flat = {key: row[key] for key in fields if not key.startswith("route_")}
            flat.update({"route_" + route: row["route_probability"][i] if row["route_probability"] is not None else None
                         for i, route in enumerate(ROUTES)})
            rows.append(flat)
        output[name] = csv_file(HERE / name, fields, rows, count)
    for source, name, count, classified in (("paired_summary", "pairs.csv", 240, False),
                                          ("paired_classes", "paired_classes.csv", 2400, True)):
        meta = ["seed", "policy", "mode", "comparator", "comparator_mode"] + (["digit"] if classified else [])
        statistics = ["n", "mean", "minimum", "maximum", "positive", "negative", "zero", "higher_is_better"]
        fields = meta + ["metric", *statistics, "sign_rule", "per_input_file"]
        rows = []
        for row in data[source]:
            for metric in METRICS:
                rows.append(dict(**{key: row[key] for key in meta}, metric=metric,
                    **{key: row["metrics"][metric][key] for key in statistics},
                    sign_rule=row["sign_rule"], per_input_file=row["per_input_file"]))
        output[name] = csv_file(HERE / name, fields, rows, count)
    fields = ["seed", "training_arm", "stage", "validation_policy", "validation_mode", "metric", "train_rows",
              "validation_rows", "training", "validation", "train_minus_validation"]
    rows = []
    for row in data["train_validation_gap"]:
        for metric in ("quality", "utility", "macs"):
            flat = {key: row[key] for key in fields if key not in ("metric", "training", "validation", "train_minus_validation")}
            flat.update(metric=metric, **{key: row[key][metric] for key in ("training", "validation", "train_minus_validation")})
            rows.append(flat)
    output["train_validation_gaps.csv"] = csv_file(HERE / "train_validation_gaps.csv", fields, rows, 72)
    return data, output


def public_audit(base, destination):
    destination.mkdir(exist_ok=False)
    raw = base / ROOTS["audit_run"][0]
    execution = base / ROOTS["audit_execution"][0]
    audit = load(raw / "AUDIT.json")
    actual, terminal = load(execution / "ACTUAL_WAIT.json"), load(execution / "TOOL_TERMINAL.json")
    need(audit["passed"] is True and audit["exit_code"] == actual["actual_exit_code"] == terminal["exit_code"] == 0
         and actual["passed"] is True and actual["timed_out"] is False, "Audit real exit")
    # Successful scientific report contains no host paths; preserve its exact bytes.
    for name in ("AUDIT.json", "REPORT_ZH.md", "START.json"):
        content = (raw / name).read_bytes()
        need(not any(value in content for value in (b"/workspace/", b"/home/", b"ssh://", b'"launch_nonce"')), "Private path in public audit")
        (destination / name).write_bytes(content)
    shutil.copyfile(raw / "MANIFEST.json", destination / "ORIGINAL_RUN_MANIFEST.json")
    shutil.copyfile(execution / "MANIFEST.json", destination / "ORIGINAL_EXECUTION_MANIFEST.json")
    selected = ("source_publication", "source_freeze_sha256", "started_utc", "ended_utc", "actual_exit_code", "timed_out",
                "wall_seconds", "child_wait_wall_seconds", "source_unchanged", "stdout.txt", "stderr.txt")
    binding = dict(schema="hepta.saved-evaluation-audit.public-actual-exit.v1",
        **{key: actual[key] for key in selected}, output_complete=actual["output_complete"], exit_confirmed=actual["exit_confirmed"],
        actual_wait_identity=identity(execution / "ACTUAL_WAIT.json"), tool_terminal_identity=identity(execution / "TOOL_TERMINAL.json"),
        tool_exit_code=terminal["exit_code"], audit_result_identity=identity(raw / "AUDIT.json"),
        source_manifest_sha256=ROOTS["audit_run"][1], execution_manifest_sha256=ROOTS["audit_execution"][1],
        same_author_as_score=True, author_independent=False, audit_json_is_exact_copy=True)
    save(destination / "ACTUAL_EXIT_BINDING.json", binding)
    return audit, binding, load(execution / "READBACK.json")


def main():
    parser = argparse.ArgumentParser(__doc__)
    parser.add_argument("--workspace", required=True, type=Path)
    parser.add_argument("--audit-output", type=Path, default=HERE.parent / "saved_audit_results_20261221")
    args = parser.parse_args()
    sources = ("project_results.py", "render_results.py")
    need({p.name for p in HERE.iterdir()} == set(sources), "Public output already contains artifacts")
    need(not args.audit_output.exists(), "Audit public output already exists")
    for name, _, _ in ROOTS.values():
        protected = (args.workspace / name).resolve()
        need(not HERE.resolve().is_relative_to(protected) and not args.audit_output.resolve().is_relative_to(protected), "Output inside sealed root")
    before_sources = {name: identity(HERE / name) for name in sources}
    disk = os.statvfs(args.workspace)
    space_before = disk.f_bavail * disk.f_frsize
    need(space_before >= 32*1024*1024, "Insufficient space for small projection")
    started = time.monotonic()
    before = verified_roots(args.workspace)
    run = args.workspace / ROOTS["evaluation_run"][0]
    execution = args.workspace / ROOTS["evaluation_execution"][0]
    export_result, score_result = load(run / "export/RESULT.json"), load(run / "score/RESULT.json")
    need(export_result["passed"] is True and score_result["passed"] is True
         and export_result["exit_code"] == score_result["exit_code"] == 0, "Original evaluation did not pass")
    receipts, receipt_identities = {}, {}
    for kind in ("export", "score"):
        path = execution / kind / "EXIT_RECEIPT.json"
        receipts[kind], receipt_identities[kind] = load(path), identity(path)
        need(receipts[kind]["actual_exit_code"] == 0 and receipts[kind]["terminal_state"] == "succeeded"
             and all(receipts[kind][k] is True for k in ("exit_confirmed", "output_complete", "output_durable")), "Actual exit gate")
    training_receipt = args.workspace / "joint_low_cost_source_review_20261221/TRAINING_EXIT_RECEIPT.json"
    receipt_identities["training"] = identity(training_receipt)
    need(receipt_identities["training"]["sha256"] == TRAIN_RECEIPT_SHA, "Training receipt changed")
    receipts["training"] = load(training_receipt)
    need(receipts["training"] == export_result["training_gate"]["receipt"]
         and receipts["training"]["completed_optimizer_updates"] == 7200, "Training reference changed")
    data, csv_identity = project_tables(run / "score")
    audit, binding, audit_readback = public_audit(args.workspace, args.audit_output)
    receipts["saved_audit"] = binding
    save(HERE / "ACTUAL_EXIT_RECEIPTS.json", dict(receipts=receipts, original_receipt_identities=receipt_identities))
    primary = [row for row in data["paired_summary"] if row["seed"] == "pooled"]
    classes = [row for row in data["paired_classes"] if row["seed"] == "pooled"]
    need(len(primary) == 12 and len(classes) == 120, "All pooled pairs and ten classes required")
    summary = dict(schema="hepta.joint-low-cost-evaluation.public-summary.v1",
        source_training_publication="ecbb793d13f54ffd9f432f40f889abe613f8a0e5",
        source_evaluation_publication="897d7ff62f206a54ffb616fa532b34701c9eb75c",
        source_audit_publication="8d7ffc831542b67def8a910d3e992775337c42b4",
        validation_rows=359, validation_previously_used=True, is_new_holdout=False,
        pooled_policies=[row for row in data["policy_summary"] if row["seed"] == "pooled"],
        pooled_comparisons=primary, all_comparisons=data["paired_summary"], pooled_classes=classes,
        training_fits=data["training_context"]["fits"], train_validation_gaps=data["train_validation_gap"],
        timing=dict(export_main_seconds=export_result["elapsed_seconds"], score_main_seconds=score_result["elapsed_seconds"],
            export_scope="Full-tree generation, coordinate checks, real paths, parity and persistence; excludes top-level startup/imports",
            inference_latency_benchmark=False), saved_audit=audit_readback,
        same_author_as_score=True, author_independent_audit=False,
        old_18_hia_profiles_cover_new_parameters=False, global_optimality_established=False,
        projection_reexecutes_model=False, projection_reexecutes_scorer=False,
        complete_csv_inventory=csv_identity, source_root_identities=before)
    save(HERE / "SUMMARY.json", summary)
    (HERE / "RESULTS_ZH.md").write_text(report(summary), encoding="utf-8")
    copied = HERE / "source_manifests"
    copied.mkdir(exist_ok=False)
    manifest_sources = {"evaluation_run.json": run / "MANIFEST.json",
        "evaluation_execution.json": execution / "MANIFEST.json",
        "export.json": run / "export/MANIFEST.json", "score.json": run / "score/MANIFEST.json"}
    for name, original in manifest_sources.items():
        shutil.copyfile(original, copied / name)
        need(identity(copied / name) == identity(original), "Original manifest copy changed")
    after = verified_roots(args.workspace)
    after_sources = {name: identity(HERE / name) for name in sources}
    need(before == after and before_sources == after_sources, "Source or sealed input changed")
    need(identity(training_receipt) == receipt_identities["training"], "Training receipt changed after projection")
    disk = os.statvfs(args.workspace)
    space_after = disk.f_bavail * disk.f_frsize
    projection = dict(schema="hepta.joint-low-cost-evaluation.public-projection.v1", passed=True,
        completed_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
        elapsed_seconds=time.monotonic()-started, source_before=before_sources, source_after=after_sources,
        input_roots_before=before, input_roots_after=after, source_and_input_unchanged=True,
        csv=csv_identity, sealed_root_payloads_verified=sum(value[2] for value in ROOTS.values()),
        free_bytes_before=space_before, free_bytes_after=space_after,
        new_models_executed=False, original_scorer_executed=False, target_file_opened=False,
        numpy_arrays_decoded=False, saved_output_bytes_hashed=True, science_outputs_modified=False,
        float_csv_representation="repr with binary64 hex equality after parsing",
        original_manifest_copies={name: identity(copied / name) for name in manifest_sources},
        saved_audit_public_directory=args.audit_output.name,
        saved_audit_original_payloads_copied_exactly=True,
        same_author_as_score=True, author_independent_audit=False)
    save(HERE / "PROJECTION.json", projection)
    for directory, schema in ((args.audit_output, "hepta.saved-evaluation-audit.public-manifest.v1"),
                              (HERE, "hepta.joint-low-cost-evaluation.public-manifest.v1")):
        files = inventory(directory, "PUBLIC_MANIFEST.json")
        save(directory / "PUBLIC_MANIFEST.json", dict(schema=schema, files=files,
            members=len(files), total_bytes=sum(value["bytes"] for value in files.values())))
        need(load(directory / "PUBLIC_MANIFEST.json")["files"] == inventory(directory, "PUBLIC_MANIFEST.json"),
             "Public manifest readback failed")
    print(json.dumps(dict(passed=True, csv_rows={name: item["rows"] for name, item in csv_identity.items()},
        public_manifest=identity(HERE / "PUBLIC_MANIFEST.json"),
        audit_public_manifest=identity(args.audit_output / "PUBLIC_MANIFEST.json"),
        free_bytes_after=space_after, elapsed_seconds=time.monotonic()-started), sort_keys=True))
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as error:
        failure = dict(schema="hepta.joint-low-cost-evaluation.public-projection-failure.v1", passed=False,
                       exception_type=type(error).__name__, message=str(error))
        try:
            save(HERE / "PROJECTION_FAILURE.json", failure)
        except Exception:
            pass
        traceback.print_exc()
        raise SystemExit(1)
