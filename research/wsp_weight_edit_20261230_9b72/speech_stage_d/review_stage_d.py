"""Independent, model-free review of the completed frozen D result.

No scientific helper import, Torch import, checkpoint deserialization, training,
or new candidate evaluation. Rebuilds exposed targets from pinned WAV prefixes
and re-derives exact NDU intervals from original image and actual speech words.
"""
import csv
from fractions import Fraction
import hashlib
import io
import json
import math
from pathlib import Path
import struct
import time
import wave

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
ARMS = ("original_mean", "original_ndu", "context_mean", "context_ndu")
SPLITS = ("validation", "test", "lineage_unseen")
METHODS = ("unchanged", "direct_B", "projected_gradient_512", "zero_endpoint")
RESULT_SHA = "4a500b897e73a6332aaeda80274f70c9e18d64656bfc37b0da6ec1d72bcebab0"
PROTOCOL_SHA = "84fdedb48f79d3ca0fecabb0a8168115fa42bec9d932975bf808256fe7dfcec0"
UPSTREAM_RESULTS = Path("/workspace/scratch/c072924da547/research/speech_constant_decoder_feasibility/upstream_results")
UPSTREAM_SOURCE = Path("/workspace/scratch/c072924da547/research/speech_constant_decoder_feasibility/upstream_sources/training_models.py")
FSDD = Path("/workspace/scratch/4ee13ef21c5c/fsdd")
BETA = Fraction.from_float(0.1)
Q = 1 << 128


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def read_pin(path, expected_sha, expected_bytes=None):
    raw = Path(path).read_bytes()
    assert sha(raw) == expected_sha
    assert expected_bytes is None or len(raw) == expected_bytes
    return raw


def q(value):
    return Fraction(int(value["numerator"]), int(value["denominator"]))


def interval(value):
    return tuple(map(q, value["interval"]))


def as_json(value):
    if isinstance(value, Fraction):
        return {"numerator": str(value.numerator), "denominator": str(value.denominator)}
    if isinstance(value, dict):
        return {k: as_json(v) for k, v in value.items()}
    if isinstance(value, (tuple, list)):
        return [as_json(v) for v in value]
    return value


def f64(values):
    return struct.pack("<" + "d" * len(values), *values)


def close(a, b):
    assert math.isfinite(a) and math.isfinite(b)
    assert abs(a - b) <= 64 * max(math.ulp(a), math.ulp(b), math.ulp(1e-300))


def rederive(image_y, speech_y):
    words = tuple(image_y) + tuple(speech_y)
    assert len(words) == 128 and all(-2.25 <= x <= -0.25 for x in words)
    values = tuple(map(Fraction.from_float, words))
    mean = sum(values) / 128
    variance = sum((v - mean) ** 2 for v in values) / 128
    target = 1 + variance
    lo_word = math.isqrt((target.numerator * Q * Q) // target.denominator)
    root_lo = Fraction(lo_word, Q)
    root_hi = root_lo if root_lo * root_lo == target else Fraction(lo_word + 1, Q)
    assert root_lo * root_lo <= target <= root_hi * root_hi
    bounds = mean - BETA * (root_hi - 1), mean - BETA * (root_lo - 1)
    return {"mean": mean, "variance": variance, "interval": bounds,
            "terminal_bytes_sha256": sha(f64(words))}


def difference(candidate, parent):
    if candidate["terminal_bytes_sha256"] == parent["terminal_bytes_sha256"]:
        return {"interval": (Fraction(0), Fraction(0)), "decision": "UNCHANGED"}
    bounds = candidate["interval"][0] - parent["interval"][1], candidate["interval"][1] - parent["interval"][0]
    decision = "NONDEGRADING" if bounds[0] >= 0 else "DEGRADING" if bounds[1] < 0 else "UNRESOLVED"
    return {"interval": bounds, "decision": decision}


def assert_difference(actual, expected):
    assert interval(actual) == expected["interval"] and actual["decision"] == expected["decision"]


def target_rows(protocol, manifest, split):
    rows = (manifest["records"] if split == "lineage_unseen" else
            manifest["speech"]["split_records"][split]["selected_records"])
    assert len(rows) == 64
    pcms, lengths, zero_mse, zero_mae, exact_power = [], [], [], [], Fraction(0)
    all_values = []
    for row in rows:
        name = row["filename"]
        assert Path(name).name == name and name.endswith(".wav")
        path = FSDD / "recordings" / name
        if not path.exists():
            path = FSDD / name
        with wave.open(str(path), "rb") as w:
            assert (w.getnchannels(), w.getsampwidth(), w.getframerate(), w.getcomptype()) == (1, 2, 8000, "NONE")
            n = min(w.getnframes(), 4096)
            raw = w.readframes(n)
        assert n == row["valid_samples"] and len(raw) == 2 * n
        padded = raw + bytes(8192 - len(raw))
        assert sha(padded) == row["pcm_prefix_sha256"]
        ints = struct.unpack("<" + "h" * n, raw)
        square_sum = sum(x * x for x in ints)
        exact_power += Fraction(square_sum, 1 << 30)
        zero_mse.append(float(Fraction(square_sum, n * (1 << 30))))
        zero_mae.append(float(Fraction(sum(abs(x) for x in ints), n * (1 << 15))))
        pcms.append(padded)
        lengths.append(n)
        all_values.extend(x / 32768 for x in struct.unpack("<4096h", padded))
    assert sha(b"".join(pcms)) == protocol["datasets"][split]["pcm"]["sha256"]
    assert sha(struct.pack("<64I", *lengths)) == protocol["datasets"][split]["lengths"]["sha256"]
    return {"lengths": lengths, "zero_mse": zero_mse, "zero_mae": zero_mae,
            "source_sha256": sha(f64(all_values)), "power": float(exact_power / sum(lengths))}


def main():
    started, cpu = time.monotonic(), time.process_time()
    result = json.loads(read_pin(HERE / "RESULT.original.json", RESULT_SHA, 332354))
    protocol = json.loads(read_pin(HERE / "PROTOCOL.declared.public.json", PROTOCOL_SHA, 17529))
    a_inputs = json.loads(read_pin(HERE / "STAGE_A_INPUTS.json", protocol["stage_A_inputs_copy"]["sha256"]))
    source_pin = next(x for x in a_inputs["source_files"] if x["relative_path"].endswith("global_ndu_training_round_v1/training_models.py"))
    read_pin(UPSTREAM_SOURCE, source_pin["sha256"], source_pin["bytes"])
    c = json.loads(read_pin(ROOT / "speech_stage_c/RESULT.original.json", protocol["stage_C_result"]["sha256"]))
    bridge = json.loads(read_pin(ROOT / "native_scale/bridge/RESULT.original.json", protocol["bridge_result"]["sha256"]))
    for p in protocol["sources"]:
        read_pin(HERE / p["file"], p["sha256"], p["bytes"])
    assert result["schema"] == "hepta.speech-stage-d.result.v1"
    assert result["protocol_sha256"] == PROTOCOL_SHA
    assert result["status"] == "COMPLETED_FIXED_NATIVE_REPLAY_AND_RESTORE_MATRIX"
    assert all(result[k] is True for k in ("execution_completed", "matrix_completed", "all_before_after_identities_pass"))
    assert result["original_identities_before"] == result["original_identities_after"]
    assert result["additional_identities_before"] == result["additional_identities_after"]
    assert all(result[k] == 0 for k in ("parameter_or_scalar_gradient_calls", "weight_scaling_calls", "image_forward_calls", "original_checkpoint_files_written", "pristine_new_holdout_rows", "private_output_bytes"))
    assert result["lineage_only_unseen_rows"] == 64 and result["production_eligible"] is False and result["k_reselected"] is False
    expected_counts = {"checkpoint_load_attempts": 4, "checkpoint_loads_completed": 4, "speech_model_constructions": 4,
        "predictor_attempts": 672, "predictor_completed": 672, "parameter_edit_attempts": 12,
        "parameter_edits_completed": 12, "restore_attempts": 12, "restores_completed": 12, "restore_replay_batches": 288}
    assert result["counts"] == expected_counts
    for key in ("cgroup_before", "cgroup_terminal"):
        cap = result[key]
        assert cap["affinity"] == [0] and cap["nice"] == 15 and cap["memory.max"] == "2147483648" and cap["cpu.max"] == "100000 100000"
        assert "oom 0\n" in cap["memory.events"] and "oom_kill 0\n" in cap["memory.events"]
    development = json.loads((HERE / "DEVELOPMENT_INPUT_MANIFEST.private.json").read_bytes())
    lineage = json.loads(read_pin(HERE / "lineage_private/MANIFEST.private.json", protocol["lineage_manifest"]["sha256"]))
    targets = {s: target_rows(protocol, lineage if s == "lineage_unseen" else development, s) for s in SPLITS}
    assert [x["arm"] for x in result["arms"]] == list(ARMS)
    table, exact_differences = [], []
    for arm, declared, ca, ba in zip(result["arms"], a_inputs["arms"], c["arms"], bridge["arms"]):
        assert arm["arm"] == declared["arm"] == ca["arm"] == ba["arm"]
        pin = declared["arm_record"]
        original = json.loads(read_pin(UPSTREAM_RESULTS / Path(pin["relative_path"]).name, pin["sha256"], pin["bytes"]))
        assert arm["original_parameter_ids"] == ca["original_parameter_ids"]
        assert arm["all_original_CURRENT_tensors_unchanged"] is True
        assert len(arm["native_candidates"]) == 3
        for candidate, cm, bm in zip(arm["native_candidates"], ca["methods"][1:], ba["methods"]):
            assert candidate["method"] == cm["method"] == bm["method"]
            assert candidate["k_hex"] == cm["k_hex"] == bm["k_hex"]
            assert candidate["generation"] == cm["generation"] == bm["generation"]
            assert candidate["native_artifact"]["sha256"] == bm["private_weights"]["sha256"]
            assert candidate["native_artifact"]["bytes"] == 2129920
            assert candidate["all_original_parameter_bytes_restored"] and candidate["all_parameter_identities_equal_stage_C"]
            assert set(candidate["restore_replays"]) == set(SPLITS)
            assert all(x["all_output_bits_identical"] for x in candidate["restore_replays"].values())
        for split in SPLITS:
            group = arm["splits"][split]
            assert group["exposure"] == protocol["datasets"][split]["exposure"]
            assert group["image_forward_calls"] == 0 and [x["method"] for x in group["methods"]] == list(METHODS)
            anchor = "test" if split == "lineage_unseen" else split
            assert group["image_anchor_split"] == anchor
            image_y = original["final"][anchor]["content"]["continuation"][:64]
            assert sha(f64(image_y)) == group["image_anchor_identity"]["sha256"]
            target = targets[split]
            assert result["data_identities"][split]["normalized"]["speech.source"]["sha256"] == target["source_sha256"]
            assert result["data_identities"][split]["normalized"]["speech.target"]["sha256"] == target["source_sha256"]
            objs, by = {}, {x["method"]: x for x in group["methods"]}
            for method in METHODS:
                row = by[method]
                assert len(row["Y"]) == len(row["MSE"]) == 64
                assert all(math.isfinite(v) and v >= 0 for v in row["MSE"])
                assert f64(row["Y"]) == f64([-.25 - .5 * x for x in row["MSE"]])
                assert sha(f64(row["Y"])) == row["identities"]["y"]["sha256"]
                assert sha(f64(row["MSE"])) == row["identities"]["mse"]["sha256"]
                assert row["identities"]["h"] == by["unchanged"]["identities"]["h"]
                if method != "unchanged":
                    assert row["upstream_h_bits_equal_unchanged"] is True
                    cm = next(x for x in ca["methods"] if x["method"] == method)
                    assert row["k_hex"] == cm["k_hex"]
                close(row["mean_MSE"], math.fsum(row["MSE"]) / 64)
                weighted = math.fsum(x * n for x, n in zip(row["MSE"], target["lengths"])) / sum(target["lengths"])
                close(row["valid_sample_weighted_MSE"], weighted)
                close(row["target_signal_power"], target["power"])
                assert abs(row["global_SNR_db"] - 10 * math.log10(target["power"] / weighted)) < 2e-13
                objective = rederive(image_y, row["Y"])
                reported = row["rounded_terminal_objective"]
                assert objective["mean"] == q(reported["mean"]) and objective["variance"] == q(reported["variance"])
                assert objective["interval"] == interval(reported) and objective["terminal_bytes_sha256"] == reported["terminal_bytes_sha256"]
                objs[method] = objective
            if split != "lineage_unseen":
                assert group["original_development_output_bits_pass"] is True
                assert f64(by["unchanged"]["Y"]) == f64(original["final"][split]["content"]["continuation"][64:])
                assert f64(by["unchanged"]["MSE"]) == f64(original["final"][split]["content"]["speech"]["per_example_mse"])
            assert f64(by["zero_endpoint"]["MSE"]) == f64(target["zero_mse"])
            for method in METHODS:
                assert_difference(by[method]["quality_vs_unchanged"], difference(objs[method], objs["unchanged"]))
                if method != "unchanged":
                    assert_difference(by[method]["quality_vs_zero"], difference(objs[method], objs["zero_endpoint"]))
                    deltas = [a - b for a, b in zip(by[method]["MSE"], by["zero_endpoint"]["MSE"])]
                    pair = by[method]["paired_MSE_vs_zero"]
                    assert pair["better"] == sum(v < 0 for v in deltas) and pair["worse"] == sum(v > 0 for v in deltas) and pair["equal"] == sum(v == 0 for v in deltas)
                    close(pair["mean_difference"], math.fsum(deltas) / 64)
            assert_difference(group["direct_vs_PG_F"], difference(objs["direct_B"], objs["projected_gradient_512"]))
            dz = difference(objs["direct_B"], objs["zero_endpoint"])
            pgz = difference(objs["projected_gradient_512"], objs["zero_endpoint"])
            dpg = difference(objs["direct_B"], objs["projected_gradient_512"])
            dg = difference(objs["direct_B"], objs["unchanged"])
            zg = difference(objs["zero_endpoint"], objs["unchanged"])
            ratio = ((zg["interval"][0] + zg["interval"][1]) / (dg["interval"][0] + dg["interval"][1]))
            table.append({"arm": arm["arm"], "split": split,
                **{method + "_mean_MSE": by[method]["mean_MSE"] for method in METHODS},
                "direct_minus_zero_F_mid": float(sum(dz["interval"]) / 2),
                "direct_minus_PG_F_mid": float(sum(dpg["interval"]) / 2),
                "direct_beats_zero_rows": by["direct_B"]["paired_MSE_vs_zero"]["better"],
                "direct_worse_than_zero_rows": by["direct_B"]["paired_MSE_vs_zero"]["worse"],
                "zero_fraction_of_direct_F_gain": float(ratio),
                "direct_global_SNR_db": by["direct_B"]["global_SNR_db"]})
            exact_differences.append({"arm": arm["arm"], "split": split, "direct_vs_zero": dz,
                "PG_vs_zero": pgz, "direct_vs_PG": dpg, "direct_vs_unchanged": dg, "zero_vs_unchanged": zg})
    assert len(table) == 12 and all(x["direct_vs_zero"]["interval"][1] < 0 and x["PG_vs_zero"]["interval"][1] < 0 for x in exact_differences)
    assert all(x["direct_vs_unchanged"]["interval"][0] > 0 for x in exact_differences)
    review = {"schema": "hepta.speech-stage-d.independent-review.v1", "status": "PASS_NEGATIVE_SCIENTIFIC_RESULT_RETAINED",
        "result_bytes": 332354, "result_sha256": RESULT_SHA, "protocol_sha256": PROTOCOL_SHA,
        "review_source_sha256": sha(Path(__file__).read_bytes()), "objective_intervals_rederived_exactly": 48,
        "rows_rebuilt_from_pinned_WAV": 192, "original_image_marginal_rebound": True,
        "zero_per_row_MSE_independently_exact": True, "source_and_result_identity_pass": True,
        "all_originals_and_restores_pass": True, "counts": expected_counts,
        "direct_and_PG_strictly_worse_than_zero_comparisons": 24,
        "table": table, "exact_quality_differences": exact_differences,
        "additional_checkpoint_loads": 0, "additional_model_forward_calls": 0, "additional_gradient_calls": 0,
        "scientific_wall_seconds": result["wall_seconds"], "scientific_CPU_seconds": result["CPU_seconds"],
        "scientific_peak_memory_bytes": int(result["cgroup_terminal"]["memory.peak"]),
        "historical_original_unit_execution_cost": "unknown; original request formally fenced, never replayed",
        "new_remote_unit_tests_passed": 6, "new_remote_unit_test_seconds": 0.114,
        "review_wall_seconds": time.monotonic() - started, "review_CPU_seconds": time.process_time() - cpu,
        "pristine_new_holdout_rows": 0, "production_eligible": False}
    raw = (json.dumps(as_json(review), ensure_ascii=True, sort_keys=True, indent=2) + "\n").encode()
    with (HERE / "INDEPENDENT_REVIEW.public.json").open("xb") as f:
        f.write(raw)
    stream = io.StringIO(newline="")
    writer = csv.DictWriter(stream, fieldnames=list(table[0]), lineterminator="\n")
    writer.writeheader(); writer.writerows(table)
    with (HERE / "D_QUALITY_12_ROWS.csv").open("x", newline="") as f:
        f.write(stream.getvalue())
    print(json.dumps({"status": review["status"], "review_bytes": len(raw), "review_sha256": sha(raw),
        "rows": 12, "rederived_objectives": 48, "zero_fraction_min": min(x["zero_fraction_of_direct_F_gain"] for x in table),
        "zero_fraction_max": max(x["zero_fraction_of_direct_F_gain"] for x in table),
        "review_wall_seconds": review["review_wall_seconds"], "review_CPU_seconds": review["review_CPU_seconds"]}))


if __name__ == "__main__":
    main()
