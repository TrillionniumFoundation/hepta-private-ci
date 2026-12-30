"""Verify one collected frozen PenDigits ablation without rerunning a model.

Replays only pooling and the scalar reduced recurrence from stored trace values.
All three variants and all original rows are retained in the descriptive report.
"""

import argparse
import hashlib
import json
import math
from pathlib import Path
import struct
import time


ROWS = 3498
WIDTH = 24
STEPS = 8
MODEL_SHA = "2efca33c1270f0f38ca8489db93dbc4ca3326111a48700a3014efe792dcc4f74"
CSV_SHA = "8bd03229c5c5291fefe43e45465dd948d2645bf23328b9d993e0b777666b2015"
PRED = struct.Struct("<I4BH174f")
ENTRY = struct.Struct("<7f")
PAIRS = ((0, 1), (0, 2), (1, 2))
NAMES = ("original", "same_events_without_bump", "reset_free_base")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def load(path, expected=None, maximum=4 << 20):
    path = Path(path)
    require(path.is_file() and not path.is_symlink(), "missing ordinary file: " + str(path))
    with path.open("rb") as stream:
        raw = stream.read(maximum + 1)
    require(len(raw) <= maximum, "file exceeds bound: " + str(path))
    if expected is not None:
        require(len(raw) == expected["bytes"] and sha(raw) == expected["sha256"],
                "file identity differs: " + str(path))
    return raw


def f32(value):
    return struct.unpack("<f", struct.pack("<f", value))[0]


def bits(value):
    return struct.pack("<f", value)


def equal_f32(left, right, message):
    require(bits(left) == bits(right), message)


def peak():
    return {"value": 0.0, "row": None, "coordinate": None}


def update_peak(record, value, row, coordinate):
    if value > record["value"]:
        record.update(value=value, row=row, coordinate=coordinate)


def truth_labels(raw):
    labels = []
    canonical = bytearray(b"PEN8RAW1" + struct.pack("<I", ROWS))
    for line in raw.decode("ascii").splitlines():
        fields = [value.strip() for value in line.split(",")]
        require(len(fields) == 17 and all(value.isascii() and value.isdecimal() for value in fields),
                "invalid original CSV fields")
        values = [int(value) for value in fields]
        require(all(0 <= value <= 100 for value in values[:16]) and 0 <= values[16] <= 9,
                "invalid original CSV numeric range")
        canonical.extend(values[:16])
        labels.append(values[16])
    require(len(labels) == ROWS, "original CSV row count differs")
    require(sha(canonical) == "6d1a47dcee9ee65376e3b46b621250de4ea71ae548405531311ab67ee82eca81",
            "historical coordinate ordering differs")
    return labels


def predictions(raw, labels):
    require(len(raw) == 12 + ROWS * PRED.size and raw[:12] == b"HCPABL01" + struct.pack("<I", ROWS),
            "prediction layout differs")
    rows = []
    for index in range(ROWS):
        values = PRED.unpack_from(raw, 12 + index * PRED.size)
        require(values[0] == index and values[1] == labels[index], "prediction row or true label differs")
        require(all(math.isfinite(value) for value in values[6:]), "nonfinite stored prediction")
        logits = [values[6 + k * 10:16 + k * 10] for k in range(3)]
        classes = list(values[2:5])
        for k in range(3):
            require(classes[k] == max(range(10), key=lambda c: logits[k][c]), "argmax or tie rule differs")
        rows.append({"truth": values[1], "classes": classes, "spikes": values[5],
                     "logits": logits, "features": [values[36 + k * 48:84 + k * 48] for k in range(3)]})
    return rows


def classification(rows):
    correct = [0] * 3
    confusion = [[[0] * 10 for _ in range(10)] for _ in range(3)]
    paired = [[[0] * 2 for _ in range(2)] for _ in PAIRS]
    disagreements = [0] * 3
    logit_delta = [peak() for _ in PAIRS]
    feature_delta = [peak() for _ in PAIRS]
    tie_counts = [0] * 3
    margins = [[] for _ in range(3)]
    changed = []
    for index, row in enumerate(rows):
        truth, classes = row["truth"], row["classes"]
        for variant in range(3):
            score = row["logits"][variant]
            ordered = sorted(range(10), key=lambda c: (-score[c], c))
            gap = score[ordered[0]] - score[ordered[1]]
            correct[variant] += int(classes[variant] == truth)
            confusion[variant][truth][classes[variant]] += 1
            tie_counts[variant] += int(score.count(score[ordered[0]]) > 1)
            margins[variant].append({"row": index, "truth": truth, "prediction": classes[variant],
                                     "runner_up": ordered[1], "top_two_margin": gap,
                                     "truth_margin": score[truth] - max(v for k, v in enumerate(score) if k != truth)})
        for pair, (left, right) in enumerate(PAIRS):
            paired[pair][int(classes[left] == truth)][int(classes[right] == truth)] += 1
            disagreements[pair] += int(classes[left] != classes[right])
            for coordinate, (a, b) in enumerate(zip(row["logits"][left], row["logits"][right])):
                update_peak(logit_delta[pair], abs(f32(a - b)), index, coordinate)
            for coordinate, (a, b) in enumerate(zip(row["features"][left], row["features"][right])):
                update_peak(feature_delta[pair], abs(a - b), index, coordinate)
        if len(set(classes)) > 1:
            changed.append({"row": index, "truth": truth, "predictions": classes,
                            "top_two_margins": [margins[k][-1]["top_two_margin"] for k in range(3)]})
    return {"correct": correct, "accuracy": [count / ROWS for count in correct],
            "confusion_truth_then_prediction": confusion, "paired_correctness": paired,
            "class_disagreements": disagreements, "maximum_logit_delta_f32": logit_delta,
            "maximum_feature_delta_from_stored_values": feature_delta, "top_tie_rows": tie_counts,
            "smallest_margin_rows": [sorted(group, key=lambda r: (r["top_two_margin"], r["row"]))[:16] for group in margins],
            "all_changed_prediction_rows": changed}


def traces(results, execution, predictions_rows):
    raw_delta = peak()
    max_bump = 0.0
    min_bump = math.inf
    clamps = 0
    drive_range = [math.inf, -math.inf]
    voltage_range = [math.inf, -math.inf]
    decay = f32(math.exp(-0.2))
    entries = 0
    for part in range(7):
        name = "results/TRACES.part%03d.bin" % part
        raw = load(results / Path(name).name, execution["outputs"][name])
        count = min(512, ROWS - part * 512)
        require(raw[:12] == b"HCPABT01" + struct.pack("<I", count) and len(raw) == 12 + count * 5380,
                "trace part layout differs")
        for offset in range(count):
            index = part * 512 + offset
            cursor = 12 + offset * 5380
            require(struct.unpack_from("<I", raw, cursor)[0] == index, "trace row ordering differs")
            sums = [[0.0] * WIDTH for _ in range(3)]
            last = [[0.0] * WIDTH for _ in range(3)]
            reduced = [0.0] * WIDTH
            for entry in range(STEPS * WIDTH):
                drive, voltage, filtered, base, reduced_base, bump, output = ENTRY.unpack_from(raw, cursor + 4 + entry * ENTRY.size)
                require(all(math.isfinite(v) for v in (drive, voltage, filtered, base, reduced_base, bump, output)),
                        "nonfinite stored trace")
                cell = entry % WIDTH
                phase_raw = f32(2.0 * voltage)
                phase = min(max(phase_raw, 0.0), 1.0)
                clamps += int(phase != phase_raw)
                no_bump = f32(filtered + phase)
                equal_f32(base, f32(filtered + phase_raw), "stored raw base differs")
                equal_f32(output, f32(no_bump + bump), "stored phase output differs")
                twice_drive = f32(2.0 * drive)
                reduced[cell] = f32(twice_drive + f32(f32(reduced[cell] - twice_drive) * decay))
                equal_f32(reduced_base, reduced[cell], "stored scalar reduced recurrence differs")
                for variant, value in enumerate((output, no_bump, reduced_base)):
                    sums[variant][cell] = f32(sums[variant][cell] + value)
                    last[variant][cell] = value
                update_peak(raw_delta, abs(f32(base - reduced_base)), index, entry)
                max_bump, min_bump = max(max_bump, bump), min(min_bump, bump)
                drive_range = [min(drive_range[0], drive), max(drive_range[1], drive)]
                voltage_range = [min(voltage_range[0], voltage), max(voltage_range[1], voltage)]
                entries += 1
            for variant in range(3):
                pooled = [f32(value / STEPS) for value in sums[variant]] + last[variant]
                for coordinate, (actual, expected) in enumerate(zip(pooled, predictions_rows[index]["features"][variant])):
                    equal_f32(actual, expected, "pooled feature differs at row %d variant %d coordinate %d" % (index, variant, coordinate))
    return {"entries_checked": entries, "pooled_feature_values_checked": ROWS * 3 * 48,
            "reduced_recurrence_steps_replayed": entries, "decay_f32_bits_hex_le": bits(decay).hex(),
            "maximum_raw_base_reduction_delta_f32": raw_delta, "bump_range": [min_bump, max_bump],
            "phase_clamps": clamps, "observed_drive_range": drive_range, "observed_voltage_range": voltage_range}


def analyze(args):
    started = time.monotonic()
    execution_raw = load(args.execution)
    require(sha(execution_raw) == args.execution_sha256, "execution record differs from caller's pin")
    execution = json.loads(execution_raw)
    require(execution["state"] == "succeeded" and execution["program_started"] and execution["returncode"] == 0,
            "the original execution was not successful")
    require(execution["all_input_bytes_unchanged_after_program"] is True, "original input stability check absent")
    require(execution["inputs"]["model.bin"] == {"bytes": 10664, "sha256": MODEL_SHA}, "model pin differs")
    csv = load(args.csv, {"bytes": 234366, "sha256": CSV_SHA})
    require(execution["inputs"]["pendigits.tes"] == {"bytes": len(csv), "sha256": sha(csv)}, "CSV execution pin differs")
    results = Path(args.results)
    identities = {}
    for name, pin in execution["outputs"].items():
        require(name.startswith("results/") and Path(name).name == name[len("results/"):], "unexpected output name")
        raw = load(results / Path(name).name, pin)
        identities[name] = {"bytes": len(raw), "sha256": sha(raw)}
    require(len(identities) == 9, "complete original output set differs")
    original = json.loads(load(results / "RESULT.json", execution["outputs"]["results/RESULT.json"]))
    require(original["rows"] == ROWS and original["variants"] == list(NAMES), "original run identity differs")
    require(original["model_sha256"] == MODEL_SHA and original["test_csv_sha256"] == CSV_SHA, "original input pins differ")
    require(original["production_reference_bitwise_parity_rows"] == ROWS and original["training_updates"] == 0
            and original["native_hia_calls"] == 0, "original execution scope differs")
    rows = predictions(load(results / "PREDICTIONS.bin", execution["outputs"]["results/PREDICTIONS.bin"]), truth_labels(csv))
    metrics = classification(rows)
    trace_metrics = traces(results, execution, rows)
    require(metrics["correct"] == original["correct"], "correct counts differ")
    require(metrics["confusion_truth_then_prediction"] == original["confusion_truth_then_prediction"], "confusion matrices differ")
    require(metrics["paired_correctness"][:2] == original["paired_correctness_original_then_ablation"], "paired counts differ")
    require(metrics["class_disagreements"][:2] == original["class_disagreements_from_original"]
            and metrics["class_disagreements"][2] == original["class_disagreements_between_bases"], "class disagreement counts differ")
    for i in range(2):
        equal_f32(metrics["maximum_logit_delta_f32"][i]["value"], original["maximum_logit_delta_from_original"][i], "maximum logit delta differs")
    equal_f32(metrics["maximum_logit_delta_f32"][2]["value"], original["maximum_logit_delta_between_bases"], "base logit delta differs")
    equal_f32(trace_metrics["maximum_raw_base_reduction_delta_f32"]["value"], original["maximum_raw_base_reduction_delta"], "state delta differs")
    equal_f32(trace_metrics["bump_range"][1], original["maximum_phase_bump"], "bump maximum differs")
    require(trace_metrics["phase_clamps"] == original["phase_clamps"], "clamp count differs")
    spikes = sum(row["spikes"] for row in rows)
    require(spikes == original["original_spikes"], "spike count differs")
    return {"schema": "hepta.hcsn-pen-phase.independent-artifact-analysis.v1", "status": "verified",
            "execution_sha256": sha(execution_raw), "source_sha256": sha(Path(__file__).read_bytes()),
            "rows": ROWS, "variants": NAMES, "pair_order": PAIRS, "files": identities,
            "metrics": metrics, "trace_checks": trace_metrics, "spikes_from_records": spikes,
            "wall_seconds": time.monotonic() - started,
            "new_model_predictions": 0, "training_updates": 0, "native_hia_calls": 0,
            "scope": "Exact stored-output classification, scalar reduced recurrence and pooling readback; no full model replay or new quality sample.",
            "limits": ["Previously exposed public test; descriptive comparison only.",
                       "No new writer grouping, significance, retraining, speedup or RSI inference.",
                       "No interval enclosure or full free/hit/remainder replay."]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("results", "csv", "execution", "execution-sha256", "output"):
        parser.add_argument("--" + name, required=True)
    args = parser.parse_args()
    output = Path(args.output)
    output.mkdir()
    start = time.monotonic()
    try:
        report = analyze(args)
    except Exception as error:
        failure = {"schema": "hepta.hcsn-pen-phase.independent-artifact-analysis.v1", "status": "failed",
                   "error_type": type(error).__name__, "error": str(error), "wall_seconds": time.monotonic() - start,
                   "execution_sha256_requested": args.execution_sha256,
                   "source_sha256": sha(Path(__file__).read_bytes()), "new_model_predictions": 0}
        with (output / "FAILED.json").open("x") as stream:
            json.dump(failure, stream, indent=2, allow_nan=False)
            stream.write("\n")
        raise
    with (output / "ANALYSIS.json").open("x") as stream:
        json.dump(report, stream, indent=2, allow_nan=False)
        stream.write("\n")
    print(json.dumps({"status": report["status"], "rows": ROWS, "correct": report["metrics"]["correct"],
                      "analysis_sha256": sha((output / "ANALYSIS.json").read_bytes())}))


if __name__ == "__main__":
    main()
