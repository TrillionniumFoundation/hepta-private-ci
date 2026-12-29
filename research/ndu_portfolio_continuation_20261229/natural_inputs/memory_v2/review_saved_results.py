"""Verify the exact public memory-v2 archive without loading private weights or retraining."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import zipfile

ARCHIVE_SHA256 = "038b56f09643de62ae7e90bfd5cb413e6e9d9e0d5e17d6d7d73bf90672a23f2f"
PROTOCOL_SHA256 = "070567ab3f1739a04f658d4eba1ab80cb564b727749f1296cfd5d0a7539dae85"
PROFILES = ("default", "range_only", "duration_spectrum")
LAGS = (0, 16, 32, 64, 128, 256)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def put(path, raw):
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        assert path.read_bytes() == raw, str(path)
    else:
        path.write_bytes(raw)
    return dict(bytes=len(raw), sha256=sha(raw))


def inspect_values(value):
    if isinstance(value, float):
        assert math.isfinite(value)
    elif isinstance(value, dict):
        assert not set(value) & {"generated_hex", "generated_text_utf8_replacement"}
        for item in value.values():
            inspect_values(item)
    elif isinstance(value, list):
        for item in value:
            inspect_values(item)


def review(archive_path, natural_root):
    raw = archive_path.read_bytes()
    assert len(raw) == 58946 and sha(raw) == ARCHIVE_SHA256
    out = natural_root / "memory_v2"
    with zipfile.ZipFile(archive_path) as archive:
        assert archive.testzip() is None
        names = archive.namelist()
        assert len(names) == len(set(names)) == 27
        assert all(not Path(n).is_absolute() and ".." not in Path(n).parts for n in names)
        assert not any(n.endswith(".pt") or n.endswith("pg11.txt") or "PRIVATE" in n for n in names)
        freeze_raw = archive.read("MEMORY_RUN_FREEZE.json")
        assert sha(freeze_raw) == PROTOCOL_SHA256
        assert (natural_root / "MEMORY_RUN_FREEZE.json").read_bytes() == freeze_raw
        freeze = json.loads(freeze_raw)
        receipt = json.loads(archive.read("RUN_RECEIPT.json"))
        aggregate = json.loads(archive.read("results/MEMORY_AGGREGATE.json"))
        partial = json.loads(archive.read("results/MEMORY_AGGREGATE.partial.json"))
        assert receipt["protocol_sha256"] == PROTOCOL_SHA256
        assert receipt["source_identities"] == freeze["source_identities"]
        assert receipt["configuration"] == freeze["configuration"]
        assert receipt["all_passed"] and receipt["exit_code"] == 0 and not receipt["timed_out"]
        assert receipt["scientific_phase_seconds"] < freeze["budget"]["scientific_timeout_seconds"]
        source_checks = {}
        for name, pin in freeze["source_identities"].items():
            if pin["role"] != "scientific_source":
                continue
            data = archive.read("source/" + name)
            assert len(data) == pin["bytes"] and sha(data) == pin["sha256"], name
            if "/natural_inputs/" in name:
                assert (natural_root / Path(name).name).read_bytes() == data
                assert aggregate["source_sha256"][Path(name).name] == sha(data)
            source_checks[name.removeprefix("science_repo/")] = dict(bytes=len(data), sha256=sha(data))
        assert len(source_checks) == 9
        assert aggregate["execution_passed"] and aggregate["same_seed_window_stream_across_profiles"]
        assert aggregate["selected_trained_checkpoint_in_every_arm"]
        assert aggregate["profiles"] == list(PROFILES) == freeze["profile_order"]
        assert [r["profile"] for r in aggregate["runs"]] == list(PROFILES)
        assert aggregate["runs"] == partial["runs"]
        for key, value in freeze["configuration"].items():
            assert aggregate["configuration"][key.replace("-", "_")] == value
        source = aggregate["source"]
        assert source["original_sha256"] == freeze["source_identities"]["private_input/pg11.txt"]["sha256"]
        assert source["splits"] == {"train": list(range(1, 9)), "validation": [9, 10], "test": [11, 12]}
        targets = {k: sum(source["chapters"][i-1]["bytes"]-1 for i in v) for k, v in source["splits"].items()}
        assert targets == {"train": 104061, "validation": 26149, "test": 23638}
        public_names = ["RUN_RECEIPT.json", "logs/memory.stdout.log", "logs/memory.stderr.log",
                        "results/MEMORY_AGGREGATE.json", "results/MEMORY_AGGREGATE.partial.json"]
        summaries, warning_checks = [], {}
        for run in aggregate["runs"]:
            profile, training, probe = run["profile"], run["training"], run["probe"]
            stem = "results/" + profile + "_mean_2931"
            config_raw = archive.read(stem + "_config.json")
            config = json.loads(config_raw)
            assert config == run["profile_configuration"]
            assert sha(config_raw) == run["config_file_sha256"] == probe["config_file_sha256"]
            identity_raw = json.dumps(config["identity"], sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
            assert sha(identity_raw) == config["configuration_sha256"] == probe["configuration_sha256"]
            assert config["checkpoint_sha256"] == training["checkpoint_sha256"] == probe["checkpoint_sha256"]
            assert training["parameters"] == 25088 and training["seed"] == run["seed"] == 2931
            assert training["train_token_updates"] == 204800
            assert training["test"]["target_bytes"] == targets["test"]
            assert [h["step"] for h in training["validation_history"]] == [0, 100, 200, 300, 400]
            assert all(h["validation"]["target_bytes"] == targets["validation"] for h in training["validation_history"])
            selected = min(training["validation_history"], key=lambda h: h["validation"]["nll_nats_per_byte"])["step"]
            assert training["selected_step"] == selected == 400
            assert training["first_update_gradient"]["all_three_groups_receive_gradient"]
            assert training["selected_parameter_change"]["all_three_groups_changed"]
            assert training["selected_checkpoint_has_trained_all_three_groups"]
            assert run["execution_passed"] and run["independent_probe_exit_code"] == 0
            assert run["independent_probe_seconds"] < freeze["configuration"]["probe-timeout"]
            assert probe == json.loads(archive.read(stem + "_probe/MEMORY_PROBE.json"))
            assert probe["configuration_bound_reload"] and probe["teacher_forced_common_future"]
            assert not probe["prefix_graph_detached"] and probe["all_lags_retained"]
            assert [r["lag_tokens"] for r in probe["lags"]] == list(LAGS)
            assert all(r["suffix_target_bytes"] == 16 and len(r["state_difference_linf_by_layer"]) == 2 for r in probe["lags"])
            generation = probe["generation"]
            assert generation["generated_bytes"] == 64 and generation["sample_seed"] == 2943
            assert generation["prompt"] == "A quiet lantern stood beside the window"
            assert generation["recurrent_state_reused_for_every_generated_byte"]
            assert generation["initial_state"]["tensor_shapes"] == [[1, 32]] * 4
            stdout = json.loads(archive.read(stem + "_probe.stdout.log"))
            assert stdout["lag_count"] == 6 and stdout["configuration_sha256"] == config["configuration_sha256"]
            warning_raw = archive.read(stem + "_probe.stderr.log")
            assert b"UserWarning: Converting a tensor with requires_grad=True to a scalar" in warning_raw
            assert b"initial_delta = " in warning_raw and b"Traceback" not in warning_raw
            warning_checks[profile] = dict(bytes=len(warning_raw), sha256=sha(warning_raw), preserved=True)
            public_names += [stem + suffix for suffix in ("_config.json", "_probe/MEMORY_PROBE.json", "_probe.stdout.log", "_probe.stderr.log")]
            summaries.append(dict(profile=profile, parameters=training["parameters"], selected_step=selected,
                test_nll_nats_per_byte=training["test"]["nll_nats_per_byte"], test_bits_per_byte=training["test"]["bits_per_byte"],
                test_chunk_entropic_risk_nats=training["test"]["chunk_entropic_risk_nats"], training_token_updates=training["train_token_updates"],
                arm_elapsed_seconds=training["elapsed_seconds"], independent_probe_seconds=run["independent_probe_seconds"],
                checkpoint_sha256=training["checkpoint_sha256"], config_file_sha256=run["config_file_sha256"],
                independent_reload_and_generation=True, all_six_lag_records=probe["lags"]))
        assert set(names) == set(public_names) | {"MEMORY_RUN_FREEZE.json"} | {"source/" + k for k, v in freeze["source_identities"].items() if v["role"] == "scientific_source"}
        assert archive.read("logs/memory.stderr.log") == b""
        for name in public_names:
            if name.endswith(".json"):
                inspect_values(json.loads(archive.read(name)))
        files = {name: put(out / name, archive.read(name)) for name in public_names}
        result = dict(schema="hepta.natural-memory-saved-evidence-review.v1", passed=True,
            archive_bytes=len(raw), archive_sha256=ARCHIVE_SHA256, protocol_sha256=PROTOCOL_SHA256,
            source_checks=source_checks, files=files, split_target_counts=targets, runs=summaries,
            bigram_test_nll_nats_per_byte=aggregate["baseline_bigram"]["test"]["nll_nats_per_byte"],
            scientific_phase_seconds=receipt["scientific_phase_seconds"], aggregate_elapsed_seconds=aggregate["elapsed_seconds"],
            probe_warning_checks=warning_checks, new_scientific_model_executions_in_this_review=0,
            private_checkpoint_deserialized_by_this_review=False,
            limitations=["Checks immutable stored evidence; no second training run or private model deserialization.",
                "One seed, one within-book split, one training-only prefix pair; no general long-context-quality claim.",
                "All three arms use mean NLL; entropic risk is an evaluation statistic, not a global NDU objective.",
                "Duration spectrum preserves a finite prefix effect at lag 256 but has worse held-out NLL.",
                "Default/range finite-prefix state and logit differences are zero at lags 64/128/256 despite nonzero autograd values.",
                "No 400-step GRU control; old 100-step pilot has a different seed and update budget.",
                "The reviewed same-book test has now been observed and is not an untouched confirmation set for subsequent tuning."])
        identity = put(out / "INDEPENDENT_REVIEW.json", (json.dumps(result, indent=2, sort_keys=True, allow_nan=False)+"\n").encode())
    return dict(passed=True, independent_review=identity, copied_public_files=len(files))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, required=True)
    parser.add_argument("--natural-root", type=Path, default=Path(__file__).resolve().parent.parent)
    args = parser.parse_args()
    print(json.dumps(review(args.archive, args.natural_root), indent=2))
