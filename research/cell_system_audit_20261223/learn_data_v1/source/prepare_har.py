"""Prepare the frozen HAR split. This executable never imports a model or learner."""
import sys
sys.dont_write_bytecode = True
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import argparse
import hashlib
import json
import os
import platform
import resource
import time
import traceback
from fractions import Fraction

from har_archive import CHANNELS, PREFIX, SourceArchive, put, put_json, put_jsonl, sha_bytes
from har_numeric import TOKEN, FEATURE_LIMIT, Q, channel_features, decimal_fraction, require, scale_record
from har_partition import partition, parse_integer_column

DESIGN_FREEZE = "54cfc72d3147ff3532396f8dbdaba47f00dc0e34684e3490c967fcf7032d20bd"

def check_sources(path, expected):
    raw = path.read_bytes()
    require(sha_bytes(raw) == expected, "source manifest identity")
    manifest = json.loads(raw)
    require(manifest["schema"] == "hepta.learn.har-data.source.v1", "source manifest schema")
    root = Path(__file__).resolve().parent
    expected_names = {x["path"] for x in manifest["files"]}
    actual_names = {p.name for p in root.iterdir() if p.suffix == ".py"}
    require(actual_names == expected_names, "exact Python source inventory")
    for entry in manifest["files"]:
        name = entry["path"]
        require(Path(name).name == name and name.endswith(".py"), "flat source name")
        file = root / name
        require(not file.is_symlink() and file.is_file(), "regular source file")
        body = file.read_bytes()
        require(len(body) == entry["bytes"] and sha_bytes(body) == entry["sha256"], "source changed " + name)
    return manifest

def sensor_rows(raw, expected_rows):
    require(raw.isascii(), "ASCII sensor matrix")
    lines = raw.splitlines()
    require(len(lines) == expected_rows, "sensor metadata row alignment")
    for row, line in enumerate(lines):
        require(0 < len(line) <= 8192, "bounded sensor row")
        tokens = line.decode("ascii").split()
        require(len(tokens) == 128, "128 raw samples per window")
        require(all(0 < len(t) <= 64 and TOKEN.fullmatch(t) is not None for t in tokens),
                "finite decimal sensor token")
        yield row, tokens

def load_metadata(archive, output):
    expected_labels = {1: "WALKING", 2: "WALKING_UPSTAIRS", 3: "WALKING_DOWNSTAIRS",
                       4: "SITTING", 5: "STANDING", 6: "LAYING"}
    raw_labels = archive.read(PREFIX + "activity_labels.txt")
    actual_labels = {}
    for line in raw_labels.decode("ascii").splitlines():
        fields = line.split()
        require(len(fields) == 2 and fields[0].isdecimal(), "activity label metadata")
        number = int(fields[0])
        require(number not in actual_labels, "duplicate activity label metadata")
        actual_labels[number] = fields[1]
    require(actual_labels == expected_labels, "official activity target mapping")
    put(output / "curator/original/activity_labels.txt", raw_labels)
    put(output / "curator/original/README.txt", archive.read(PREFIX + "README.txt"))
    columns = {}
    for split in ("train", "test"):
        for field, stem, low, high in (("subjects", "subject", 1, 30), ("labels", "y", 1, 6)):
            raw = archive.read(PREFIX + split + "/" + stem + "_" + split + ".txt")
            columns[(split, field)] = parse_integer_column(raw, low, high, split + " " + field)
            put(output / ("curator/original/" + stem + "_" + split + ".txt"), raw)
    require(sum(len(columns[(s, "subjects")]) for s in ("train", "test")) == 10299,
            "official dataset instance count")
    selected = partition(columns[("train", "subjects")], columns[("train", "labels")],
                         columns[("test", "subjects")], columns[("test", "labels")])
    return columns, selected

def fit_normalizer(archive, columns, selection, archive_sha, output):
    fit_rows = {selection["records"][key]["row_index_zero_based"] for key in selection["roles"]["T1"]}
    require(len(fit_rows) == 256, "unique T1 normalizer windows")
    scales = {}
    for channel in CHANNELS:
        raw = archive.read(PREFIX + "train/Inertial Signals/" + channel + "_train.txt")
        total, count = Fraction(0), 0
        for row, tokens in sensor_rows(raw, len(columns[("train", "subjects")])):
            if row in fit_rows:
                for token in tokens:
                    value = decimal_fraction(token)
                    total += value * value
                    count += 1
        require(count == 256 * 128, "T1-only normalizer sample count")
        scales[channel] = total / count
    normalizer = {
        "schema": "hepta.learn.har.normalizer.v1", "archive_sha256": archive_sha,
        "fit_role": "T1", "fit_record_ids": sorted(selection["roles"]["T1"]),
        "fit_samples_per_channel": 256 * 128,
        "channels": {channel: scale_record(scales[channel]) for channel in CHANNELS},
        "feature_order": list(CHANNELS), "features_per_channel": ["signed_mean", "mean_absolute"],
        "block_samples": 8, "rows": 16, "width": 12, "feature_divisor": 48,
        "Q": Q, "feature_abs_limit": FEATURE_LIMIT, "floating_operations": 0
    }
    receipt = put_json(output / "public/NORMALIZER.json", normalizer)
    return scales, receipt

def transform(archive, columns, selection, scales, normalizer_sha):
    records = selection["records"]
    features = {key: [[0] * 12 for _ in range(16)] for key in records}
    counters = {key: {} for key in records}
    for split in ("train", "test"):
        chosen = {meta["row_index_zero_based"]: key for key, meta in records.items() if meta["split"] == split}
        for channel_index, channel in enumerate(CHANNELS):
            raw = archive.read(PREFIX + split + "/Inertial Signals/" + channel + "_" + split + ".txt")
            seen = set()
            for row, tokens in sensor_rows(raw, len(columns[(split, "subjects")])):
                if row not in chosen:
                    continue
                key = chosen[row]
                pairs, counts = channel_features([decimal_fraction(t) for t in tokens], scales[channel])
                for block, pair in enumerate(pairs):
                    features[key][block][2 * channel_index:2 * channel_index + 2] = pair
                counters[key][channel] = counts
                seen.add(row)
            require(seen == set(chosen), "all selected channel rows transformed")
    inputs = {}
    for key, matrix in features.items():
        require(len(matrix) == 16 and all(len(row) == 12 for row in matrix), "fixed input shape")
        require(all(all(abs(x) <= FEATURE_LIMIT for x in row) and sum(abs(x) for x in row) <= Q // 4
                    for row in matrix), "actual integer input closed domain")
        meta = records[key]
        inputs[key] = {
            "schema": "hepta.learn.har.input.v1", "id": key, "subject": meta["subject"],
            "split": meta["split"], "original_row_index_zero_based": meta["row_index_zero_based"],
            "normalizer_sha256": normalizer_sha, "archive_sha256": archive.archive_sha256,
            "rows": 16, "width": 12, "x_q24": matrix, "modality": "Multimodal",
            "attention": "Causal", "mask": [1] * 16,
            "time_micros": [i * 160000 for i in range(16)], "xy": [[0, 0] for _ in range(16)]
        }
    return inputs, counters

def deliver(output, selection, inputs, counters):
    outputs = {}
    for role in ("T1", "T2", "G2"):
        rows = []
        for key in selection["roles"][role]:
            row = dict(inputs[key])
            row["target"] = selection["records"][key]["target"]
            row["original_label"] = selection["records"][key]["original_label"]
            rows.append(row)
        name = "train/" + role + ".jsonl"
        outputs[name] = put_jsonl(output / name, rows)
    for role in ("V1", "V2", "E"):
        feature_name = ("sealed/" if role == "E" else "validation/") + role + ".inputs.jsonl"
        target_name = ("sealed/" if role == "E" else "evaluator/") + role + ".labels.jsonl"
        ids = selection["roles"][role]
        outputs[feature_name] = put_jsonl(output / feature_name, [inputs[key] for key in ids])
        outputs[target_name] = put_jsonl(output / target_name, [
            {"id": key, "subject": selection["records"][key]["subject"],
             "target": selection["records"][key]["target"],
             "original_label": selection["records"][key]["original_label"]} for key in ids])
    counts = {}
    for role, keys in selection["roles"].items():
        role_counts = {}
        for key in keys:
            m = selection["records"][key]
            count_key = str(m["subject"]) + ":" + str(m["original_label"])
            role_counts[count_key] = role_counts.get(count_key, 0) + 1
        counts[role] = role_counts
    outputs["curator/SELECTED_IDS.json"] = put_json(output / "curator/SELECTED_IDS.json", selection)
    outputs["curator/PREPROCESS_COUNTS.json"] = put_json(output / "curator/PREPROCESS_COUNTS.json",
        {"per_unique_window": counters, "unique_windows": len(inputs),
         "per_role_subject_class_counts": counts,
         "G2_reuses_T1_T2_vectors_and_is_not_extra_independent_data": True})
    public_outputs = {name: receipt for name, receipt in outputs.items()
                      if name.startswith(("train/", "validation/"))}
    public = {"schema": "hepta.learn.har.public-manifest.v1", "files": public_outputs,
              "role_counts": {role: len(ids) for role, ids in selection["roles"].items()},
              "held_out_labels_in_public_inputs": False, "E_open": False,
              "subject_groups": selection["subjects"],
              "sealed_E_is_an_execution_access_rule_not_an_OS_security_boundary": True}
    outputs["PUBLIC_MANIFEST.json"] = put_json(output / "PUBLIC_MANIFEST.json", public)
    return outputs, counts

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-manifest", type=Path, required=True)
    parser.add_argument("--execution-go", type=Path, required=True)
    parser.add_argument("--archive", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    started, cpu = time.perf_counter_ns(), time.process_time_ns()
    os.umask(0o077)
    require(sys.flags.optimize == 0 and sys.flags.isolated == 1, "isolated nonoptimized Python required")
    go = json.loads(args.execution_go.read_bytes())
    require(go["schema"] == "hepta.learn.har-curator.go.v1" and go["status"] == "GO",
            "explicit curator execution GO")
    require(go["public_data_reads_authorized"] is True and go["model_calls"] == 0,
            "curator-only authorization")
    require(go["design_freeze_sha256"] == DESIGN_FREEZE, "frozen design identity")
    require(str(args.output.resolve()) == go["output"], "declared create-only output")
    check_sources(args.source_manifest, go["source_manifest_sha256"])
    output = args.output.resolve()
    output.mkdir(mode=0o700, parents=False, exist_ok=False)
    archive = None
    report = {"schema": "hepta.learn.har-curator.result.v1", "status": "FAIL",
              "archive_read_attempts": 0, "model_calls": 0, "training_runs": 0,
              "native_calls": 0, "reader_forwards": 0, "automatic_retry": False,
              "source_manifest_sha256": go["source_manifest_sha256"],
              "archive_sha256": go["archive_sha256"], "design_freeze_sha256": DESIGN_FREEZE}
    failure = None
    try:
        put_json(output / "BEGIN.json", {"argv": sys.argv, "go": go,
                 "python": sys.version, "platform": platform.platform(),
                 "python_executable_sha256": sha_bytes(Path(sys.executable).resolve().read_bytes())})
        report["archive_read_attempts"] = 1
        archive = SourceArchive(args.archive, go["archive_sha256"], go["container"])
        columns, selection = load_metadata(archive, output)
        scales, normalizer = fit_normalizer(archive, columns, selection, go["archive_sha256"], output)
        inputs, counters = transform(archive, columns, selection, scales, normalizer["sha256"])
        outputs, counts = deliver(output, selection, inputs, counters)
        check_sources(args.source_manifest, go["source_manifest_sha256"])
        report.update(status="DATA_PREPARED_NO_MODEL_EXECUTION", normalizer=normalizer,
                      outputs=outputs, role_counts={k: len(v) for k, v in selection["roles"].items()},
                      subject_class_counts=counts, unique_windows=len(inputs), E_open=False)
    except BaseException:
        failure = traceback.format_exc()
        report["error"] = failure
    finally:
        if archive is not None:
            report["archive_inventory"] = archive.outer_inventory
            report["inner_archive"] = archive.inner_identity
            report["selected_inventory"] = archive.inner_inventory
            report["confirmed_member_reads"] = archive.reads
            report["member_read_counts_exclude_unconfirmed_failure_reads"] = True
            archive.close()
        report["wall_ns_before_result"] = time.perf_counter_ns() - started
        report["process_cpu_ns_before_result"] = time.process_time_ns() - cpu
        report["process_peak_rss_bytes"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024
        report["output_bytes_before_result"] = sum(p.stat().st_size for p in output.rglob("*") if p.is_file())
        require(report["output_bytes_before_result"] <= 128 * 1024 * 1024, "curator output bound")
        receipt = put_json(output / "CURATOR_RESULT.json", report)
        print(json.dumps({"status": report["status"], "result": receipt, "model_calls": 0,
                          "role_counts": report.get("role_counts")}, sort_keys=True))
    if failure is not None:
        raise RuntimeError("HAR curator failed; original partial artifacts retained; no retry")

if __name__ == "__main__":
    main()
