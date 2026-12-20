"""Execute every predeclared observed-boundary projection, retaining all bytes."""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import resource
import struct
import time
from fractions import Fraction as F

from projection import MODES, numeric_decomposition, observed, project, self_check

HERE = Path(__file__).resolve().parent
EXTENSIONS = ("txt", "png", "wav", "avi")
BASE_ARMS = [f"{feature}_{form}_{objective}"
             for feature in ("constant", "raw", "centered")
             for form in ("direct", "residual") for objective in ("mse", "ndu")]
BASE_ARMS += ["input_copy", "wrong_input_cycle", "constant_p_gray127_silence"]


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def module(name, path, expected):
    assert sha(path.read_bytes()) == expected
    spec = importlib.util.spec_from_file_location(name, path)
    loaded = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(loaded)
    return loaded


def write_json(path, data):
    path.write_text(json.dumps(data, sort_keys=True, indent=2, allow_nan=False)+"\n")


def identity(path, relative):
    raw = path.read_bytes()
    return {"path": str(path.relative_to(relative)), "bytes": len(raw), "sha256": sha(raw)}


def score(old, decoded, raw, targets, target_raw, ids):
    values = [[old.quality(mode, decoded[i][m], targets[i][m])
               for m, mode in enumerate(MODES)] for i in ids]
    utility = [sum(row)/8+min(row)/2 for row in values]
    return {"packet_indices": ids,
            "quality_by_packet": [[old.pair(q) for q in row] for row in values],
            "mean_quality": [old.qrecord(sum(row[m] for row in values)/len(ids)) for m in range(4)],
            "joint_mean": old.qrecord(sum(utility)/len(ids)),
            "joint_ce": old.interval_record(old.ce_enclosure(tuple((1, q) for q in utility))),
            "net_ce_one_emission": old.interval_record(old.ce_enclosure(tuple((1, q-F(5, 32)) for q in utility))),
            "exact_text_matches": sum(raw[i][0] == target_raw[i][0] for i in ids),
            "text_bytes_hex": [raw[i][0].hex() for i in ids]}


def text_diagnostics(candidate, projected, original, target):
    assert len(original) == len(target) and all(c < 128 for c in target)
    fitted = tuple(candidate[:len(original)])
    fitted += (95,) * (len(original)-len(fitted))
    known = [i for i in range(len(original)) if observed("text", i, original)]
    assert all(original[i] == target[i] for i in known)
    if len(projected) != len(target):
        after, known_after = None, None
    else:
        after = sum(a != b for a, b in zip(projected, target))
        known_after = sum(projected[i] != target[i] for i in known)
    return {"target_length": len(target), "fixed_length_hamming_before": sum(a != b for a, b in zip(fitted, target)),
            "fixed_length_hamming_after": after, "known_count": len(known),
            "known_mismatches_before": sum(fitted[i] != target[i] for i in known),
            "known_mismatches_after": known_after,
            "hamming_before_convention": "candidate truncated/padded with underscore to the known input length"}


def main(archive, bank, output, commit):
    started, cpu = time.perf_counter(), time.process_time()
    manifest = json.loads((HERE/"SOURCE_MANIFEST.json").read_text())
    for row in manifest["files"]:
        source = HERE.parent/row["path"]
        assert source.stat().st_size == row["bytes"] and sha(source.read_bytes()) == row["sha256"]
    plan = json.loads((HERE/"PLAN.json").read_text())
    assert plan["variants"] == ["numeric", "all"]
    assert self_check()["passed"]
    review_path = HERE.parent/"convex_readout/independent_review.py"
    expected = next(row["sha256"] for row in manifest["files"] if row["path"] == "convex_readout/independent_review.py")
    review = module("projection_source_archive", review_path, expected)
    old = review.load_audit()
    files = review.archive_bytes(archive)
    original_manifest = json.loads(files["ARTIFACT_MANIFEST.json"])
    for row in original_manifest["files"]:
        raw = files["calculation/"+row["path"]]
        assert len(raw) == row["bytes"] and sha(raw) == row["sha256"]
    codec = module("projection_canonical_codec", HERE.parent/"persistent_s32/task/sources/neural_media_codecs.py",
                   "628752ca394611eaa66ceaaf615e0a2ba61605734c5545368aead03af2353b36")
    packer = module("projection_integer_packer", HERE.parent/"continuation_runtime/epic_original_source/epic_media_windows.py",
                    plan["corruption_source_sha256"])
    bank_raw = (bank/"BANK_MANIFEST.json").read_bytes()
    assert sha(bank_raw) == plan["bank_manifest_sha256"]
    packets = sorted(json.loads(bank_raw)["packets"], key=lambda p: p["embedding"]["name"])
    assert len(packets) == 16
    def bank_bytes(entry):
        raw = (bank/entry["name"]).read_bytes()
        assert len(raw) == entry["bytes"] and sha(raw) == entry["sha256"]
        return raw
    inputs_raw = [[bank_bytes(entry) for entry in packet["inputs"]] for packet in packets]
    inputs = [[old.decode(mode, row[m]) for m, mode in enumerate(MODES)] for row in inputs_raw]
    assert all(all(c < 128 for c in row[0]) for row in inputs)
    output.mkdir(parents=True, exist_ok=False)
    (output/"arms").mkdir()
    original_outputs, projected_outputs, payloads = {}, {}, []
    for arm in BASE_ARMS:
        raw = [[files[f"calculation/payloads/{arm}/{i:02}/output.{mode}.{ext}"]
                for mode, ext in zip(MODES, EXTENSIONS)] for i in range(16)]
        decoded = [[old.decode(mode, row[m]) for m, mode in enumerate(MODES)] for row in raw]
        original_outputs[arm] = raw
        for variant in plan["variants"]:
            name = arm+"__"+variant
            made = []
            for i, row in enumerate(decoded):
                folder = output/"payloads"/name/f"{i:02}"
                folder.mkdir(parents=True)
                result = []
                for m, (mode, ext) in enumerate(zip(MODES, EXTENSIONS)):
                    values = project(mode, row[m], inputs[i][m], variant == "all")
                    content = struct.pack("<16000h", *values) if mode == "audio" else bytes(values)
                    emitted = packer.pack(m, content, codec)
                    assert old.decode(mode, emitted) == values
                    path = folder/f"output.{mode}.{ext}"
                    path.write_bytes(emitted); payloads.append(identity(path, output))
                    result.append(emitted)
                made.append(result)
            projected_outputs[name] = made
            print(json.dumps({"event": "projection_fixed", "arm": name}), flush=True)
    assert len(payloads) == 1920
    write_json(output/"PREDICTIONS_FIXED_BEFORE_TARGET_READ.json", {
        "source_commit": commit, "plan_sha256": sha((HERE/"PLAN.json").read_bytes()),
        "parent_archive_sha256": plan["parent_archive_sha256"],
        "targets_opened_by_prediction_phase": False, "payloads": payloads})
    # No target byte is opened until every candidate above is fixed.
    target_raw = [[bank_bytes(entry) for entry in packet["targets"]] for packet in packets]
    targets = [[old.decode(mode, row[m]) for m, mode in enumerate(MODES)] for row in target_raw]
    summaries, comparisons = {}, {}
    decomposition_checks = 0
    for arm, raw in original_outputs.items():
        base = [[old.decode(mode, row[m]) for m, mode in enumerate(MODES)] for row in raw]
        comparisons[arm] = {split: score(old, base, raw, targets, target_raw, ids)
                            for split, ids in (("train", list(range(8, 16))), ("eval", list(range(8))))}
        for variant in plan["variants"]:
            name = arm+"__"+variant
            made = projected_outputs[name]
            actual = [[old.decode(mode, row[m]) for m, mode in enumerate(MODES)] for row in made]
            diagnostics = []
            for i in range(16):
                numeric = {mode: numeric_decomposition(mode, base[i][m], actual[i][m], inputs[i][m], targets[i][m])
                           for m, mode in enumerate(MODES) if m > 0}
                decomposition_checks += 3
                text = text_diagnostics(base[i][0], actual[i][0], inputs[i][0], targets[i][0])
                if variant == "all":
                    assert text["known_mismatches_after"] == 0
                    assert text["fixed_length_hamming_after"] <= text["fixed_length_hamming_before"]
                else:
                    assert made[i][0] == raw[i][0]
                diagnostics.append({"packet_index": i, "numeric": numeric, "text": text})
            scores = {split: score(old, actual, made, targets, target_raw, ids)
                      for split, ids in (("train", list(range(8, 16))), ("eval", list(range(8))))}
            for split, ids in (("train", list(range(8, 16))), ("eval", list(range(8)))):
                scores[split]["missing_region_mean_quality"] = {}
                for mode in MODES[1:]:
                    span = 65535 if mode == "audio" else 255
                    qs = [1-F(diagnostics[i]["numeric"][mode]["missing_squared_error"],
                              diagnostics[i]["numeric"][mode]["missing_count"]*span*span) for i in ids]
                    scores[split]["missing_region_mean_quality"][mode] = old.qrecord(sum(qs)/len(qs))
                scores[split]["known_numeric_mismatches_before"] = sum(diagnostics[i]["numeric"][m]["known_mismatches_before"] for i in ids for m in MODES[1:])
                scores[split]["known_numeric_mismatches_after"] = 0
            write_json(output/"arms"/(name+".json"), {"arm": name, "scores": scores, "diagnostics": diagnostics})
            summaries[name] = scores
    for variant in plan["variants"]:
        assert projected_outputs["input_copy__"+variant] == inputs_raw
    result = {"schema": "hepta.ndu.observed-boundary-projection-results.v1", "passed": True,
              "source_commit": commit, "source_manifest_sha256": sha((HERE/"SOURCE_MANIFEST.json").read_bytes()),
              "plan_sha256": sha((HERE/"PLAN.json").read_bytes()),
              "parent_archive_sha256": plan["parent_archive_sha256"],
              "bank_manifest_sha256": plan["bank_manifest_sha256"],
              "projected_arms": 30, "original_comparators": 15, "canonical_payloads": len(payloads),
              "exact_numeric_error_decompositions": decomposition_checks,
              "new_encoder_forward_calls": 0, "new_model_training_calls": 0,
              "evaluation_cohort_previously_studied": True, "semantic_validator_claimed": False,
              "modeled_one_emission_fee": ["5", "32"], "projection_cost_is_free_claimed": False,
              "wall_seconds": time.perf_counter()-started, "cpu_seconds": time.process_time()-cpu,
              "peak_rss": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
              "peak_rss_units": "KiB on Linux, bytes on Darwin",
              "summaries": summaries, "original_comparators_scores": comparisons}
    write_json(output/"RESULTS.json", result)
    artifacts = [identity(p, output) for p in sorted(output.rglob("*")) if p.is_file()]
    assert sum(row["bytes"] for row in artifacts) <= plan["compute"]["max_output_bytes"]
    write_json(output/"ARTIFACT_MANIFEST.json", {"files": artifacts, "count": len(artifacts),
               "total_bytes": sum(row["bytes"] for row in artifacts), "source_commit": commit})
    print(json.dumps({k:v for k,v in result.items() if k not in ("summaries", "original_comparators_scores")}), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--archive", type=Path, required=True)
    parser.add_argument("--bank", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--source-commit", required=True)
    args = parser.parse_args()
    main(args.archive, args.bank, args.output, args.source_commit)
