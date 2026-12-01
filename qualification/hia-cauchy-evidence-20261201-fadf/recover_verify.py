"""Read original evidence only; never compile or execute either model/runtime."""
import hashlib
import io
import json
from pathlib import Path
import re
import struct
import time
import zipfile

HERE = Path(__file__).resolve().parent
Q, GRID = 1 << 24, 1 << 20


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(words, feature=False):
    domain = b"hepta.neuron.shared-encoder." + (b"feature" if feature else b"input") + b".q24.v1"
    raw = domain + len(words).to_bytes(8, "big") + b"".join(struct.pack(">q", value) for value in words)
    return sha(raw)


def document(files, name):
    return json.loads(files[name])


def read_epoch(pin):
    for key in ("archive", "job_log"):
        expected = pin[key]
        raw = (HERE / expected["file"]).read_bytes()
        require(len(raw) == expected["bytes"] and sha(raw) == expected["sha256"], key + " bytes")
    with zipfile.ZipFile(io.BytesIO((HERE / pin["archive"]["file"]).read_bytes())) as archive:
        names = archive.namelist()
        require(len(names) == len(set(names)), "duplicate archive member")
        files = {name: archive.read(name) for name in names}
    manifest = document(files, "MANIFEST.json")["files"]
    require(len(manifest) == pin["manifest_entries"] and set(files) == set(manifest) | {"MANIFEST.json"},
            "complete original manifest membership")
    for name, expected in manifest.items():
        require(len(files[name]) == expected["bytes"] and sha(files[name]) == expected["sha256"], name)
    return files


def recover():
    started = time.perf_counter_ns()
    provenance = json.loads((HERE / "PROVENANCE.json").read_bytes())
    old = read_epoch(provenance["epochs"]["precheck"])
    failure = document(old, "FAILURE.json")
    old_commands = document(old, "COMMANDS.json")
    require(failure["counts_completed"] == {} and failure["error"] == "command failed: research-format-preflight",
            "original preflight failure")
    require([r["name"] for r in old_commands if r["returncode"] != 0] == ["research-format-preflight"],
            "original failed command")
    require(not any(r["name"] in {"rust-build", "hia-fetch", "frozen-unit-controls"} for r in old_commands)
            and not any(n in old for n in ["RESULT.json", "NUMERICAL_RESULT.json", "RUST_BINARY.json", "HIA_BUILD.json"]),
            "no numerical execution in preflight epoch")
    files = read_epoch(provenance["epochs"]["qualification"])
    require("FAILURE.json" not in files, "successful epoch failure marker")
    require(sha(files["frozen/FROZEN.json"]) == provenance["freeze_manifest_sha256"], "original freeze manifest")
    for name, pin in document(files, "frozen/FROZEN.json")["files"].items():
        raw = files["frozen/" + name]
        require(len(raw) == pin["bytes"] and sha(raw) == pin["sha256"], "frozen file " + name)
    plan = document(files, "frozen/PROTOCOL.json")
    source = document(files, "SOURCE.json")
    require(source["research_commit"] == provenance["epochs"]["qualification"]["research_commit"]
            and source["subject_commit"] == provenance["subject_commit"]
            and source["freeze_commit"] == provenance["freeze_commit"]
            and plan["compiler_revision"] == provenance["compiler_commit"], "source commit custody")
    require(source["files"] == document(files, "SOURCE_AFTER.json"), "original source unchanged")
    for name, expected in source["files"].items():
        require(sha(files["SUBJECT_SOURCE/" + name]) == expected, "retained Rust source " + name)
    for name, expected in document(files, "HIA_SOURCE_PINS.json").items():
        retained = "HIA_SOURCE/" + name[6:] if name.startswith("hepta/") else "HIA_DOCS/" + name[5:]
        require(sha(files[retained]) == expected, "retained HIA source " + name)
    rust_binary = document(files, "RUST_BINARY.json")
    require(sha(files["bin/hia_cauchy_encoder_probe"]) == rust_binary["sha256"]
            and len(files["bin/hia_cauchy_encoder_probe"]) == rust_binary["bytes"]
            and sha(files["runner/hia_cauchy_encoder_probe.rs"]) == rust_binary["probe_sha256"]
            and sha(files["SUBJECT_SOURCE/" + plan["subject_encoder_path"]]) == plan["subject_encoder_sha256"],
            "original Rust implementation and measured binary")
    build = document(files, "HIA_BUILD.json")
    require(sha(files["cauchy.so"]) == build["receipt"]["artifact_sha256"]
            and sha(files["cauchy.core.json"]) == build["receipt"]["core_sha256"], "actual HIA executable and Core")
    encoder_raw = files["frozen/encoder.json"]
    encoder, prefix = json.loads(encoder_raw), document(files, "frozen/TRAINING_PREFIX.json")
    encoder_sha = sha(encoder_raw)
    centers = bytes(word // GRID for center in encoder["centers"] for word in center["features_q24"])
    training = [[pixel * GRID for pixel in row["pixels"]] for row in prefix["rows"]]
    synthetic = [[0] * 64, [Q] * 64, [0 if i % 2 == 0 else Q for i in range(64)],
                 encoder["centers"][0]["features_q24"]]
    commands = document(files, "COMMANDS.json")
    command_map = {row["name"]: row for row in commands}
    require(len(commands) == len(command_map) and all(row["returncode"] == 0 and row["status"] == "completed"
            for row in commands), "complete successful command receipts")
    numeric = document(files, "NUMERICAL_RESULT.json")
    observations = {(row["batch"], row["phase"]): row for row in numeric["observations"]}
    require(len(observations) == 10, "exact five batches and two phases")
    counts = dict(hia_first_calls=0, hia_warm_measured_calls=0, hia_warmup_calls=0,
        rust_measured_encoder_forwards=0, rust_warmup_encoder_forwards=0,
        rust_positive_forwards=0, hia_positive_forwards=0, cold_words=0, warm_words=0)
    costs, first_features = [], None
    for batch in plan["batches"]:
        name, n = batch["name"], batch["rows"]
        inputs = training[:n] if batch["role"] == "training" else synthetic
        expected_cases = [{"id": name + "-" + str(i), "mode": "normal", "features_q24": values}
                          for i, values in enumerate(inputs)]
        for phase in plan["phases"]:
            label = name + "-" + phase["name"]
            request_raw = files["rust/" + label + ".input.json"]
            request = json.loads(request_raw)
            require(request["cases"] == expected_cases and request["warmup"] == phase["warmup"]
                    and request["repetitions"] == phase["repetitions"], "frozen Rust workload")
            rust = document(files, "rust/" + label + ".result.json")
            result = rust["result"]
            require(rust["request_sha256"] == sha(request_raw) and result["status"] == "completed"
                    and result["encoder_digest"] == encoder_sha and result["artifact_sha256"] == encoder_sha
                    and result["generation"] == 2, "actual Rust result identity")
            rounds = phase["warmup"] + phase["repetitions"]
            require(len(result["records"]) == n * rounds, "actual Rust cardinality")
            features = [row["features_q24"] for row in result["records"][:n]]
            for position, row in enumerate(result["records"]):
                index, iteration = position % n, position // n
                values = row["features_q24"]
                require(row["id"] == expected_cases[index]["id"] and row["iteration"] == iteration
                        and row["warmup"] == (iteration < phase["warmup"]) and row["status"] == "encoded"
                        and row["encoder_digest"] == encoder_sha and row["generation"] == 2
                        and row["input_digest"] == digest(inputs[index]) and row["feature_digest"] == digest(values, True)
                        and len(values) == 64 and values == features[index], "complete actual Rust record")
            if name == "train-1":
                first_features = features[0]
            for scope, count in [("total", n * rounds), ("warmup", n * phase["warmup"]),
                                 ("measured", n * phase["repetitions"])]:
                physical = result["driver_cost_" + scope]
                require((physical["forward_calls"], physical["distance_terms"], physical["integer_divisions"])
                        == (count, count * 4096, count * 64), "physical Driver accounting")
            invocation = document(files, "hia/" + label + ".result.json")
            native, report = invocation["native"], invocation["native"]["report"]
            require(native["started"] and native["termination_confirmed"] and native["status"] == "returned"
                    and native["returncode"] == 0 and report["complete"]
                    and report["artifact_sha256"] == sha(files["cauchy.so"])
                    and report["planned_cases"] == report["completed_cases"] == 1
                    and report["warmup"] == phase["warmup"] and report["repetitions"] == phase["repetitions"]
                    and report["measured_calls"] == phase["repetitions"], "actual native execution receipt")
            captured = native["captured_buffers"]
            raw_buffers = [bytes.fromhex(row["data"]["bytes_hex"]) for row in captured]
            require([row["argument"] for row in captured] == [0, 1, 2]
                    and raw_buffers[:2] == [centers, bytes(value // GRID for row in inputs for value in row)],
                    "actual read-only native snapshots")
            words = struct.unpack("<" + "q" * (len(raw_buffers[2]) // 8), raw_buffers[2])
            require(list(words) == [word for row in features for word in row], "all actual native output words")
            expected = document(files, "hia/" + label + ".case.json")["case"]["expected"]
            require(len(report["observations"]) == 1 and not report["observations"][0]["mismatch"]
                    and all(report["observations"][0][key] == value for key, value in expected.items()),
                    "all native repetitions checked against complete Rust output")
            for row, raw in zip(captured, raw_buffers, strict=True):
                require(row["byte_length"] == len(raw) and row["sha256"] == sha(raw), "native snapshot digest")
            obs = observations[(name, phase["name"])]
            require(obs["native_feature_digests"] == [digest(row, True) for row in features]
                    and obs["native_input_digests"] == [digest(row) for row in inputs], "domain-separated readback")
            counts["rust_positive_forwards"] += result["driver_cost_total"]["forward_calls"]
            counts["hia_positive_forwards"] += n * (report["measured_calls"] + report["warmup"])
            counts["rust_measured_encoder_forwards"] += n * phase["repetitions"]
            counts["rust_warmup_encoder_forwards"] += n * phase["warmup"]
            counts["hia_first_calls" if phase["name"] == "cold" else "hia_warm_measured_calls"] += report["measured_calls"]
            counts["hia_warmup_calls"] += report["warmup"]
            counts[phase["name"] + "_words"] += len(words)
            measured = [row for row in result["records"] if not row["warmup"]]
            cpu = command_map["rust-" + label]
            costs.append({"batch": name, "phase": phase["name"], "measured_rows": len(measured),
                "hia_ffi_us_per_row": int(report["total_native_ns"]) / len(measured) / 1000,
                "rust_driver_us_per_row": result["driver_cost_measured"]["elapsed_nanos"] / len(measured) / 1000,
                "rust_owner_us_per_row": sum(int(row["owner_ns"]) for row in measured) / len(measured) / 1000,
                "hia_outer_cost": invocation["cost"],
                "rust_outer_cost": {key: cpu[key] for key in ("self_cpu_seconds", "child_cpu_seconds", "wall_ns")}})
    result = document(files, "RESULT.json")
    require(counts == numeric["counts"] == result["counts"] and result["status"] == numeric["status"] == "passed",
            "independent aggregate counts")
    require(counts["rust_positive_forwards"] == counts["hia_positive_forwards"] == 763
            and counts["rust_warmup_encoder_forwards"] == 109
            and counts["cold_words"] == counts["warm_words"] == 6976, "frozen physical and snapshot totals")
    for name in plan["native_negatives"]:
        native = document(files, "controls/" + name + ".result.json")["native"]
        case = document(files, "controls/" + name + ".case.json")
        require(native["started"] and native["termination_confirmed"] and native["status"] == "trapped"
                and native["returncode"] == -6, "actual named SIGABRT control " + name)
        captured = [bytes.fromhex(row["data"]["bytes_hex"]) for row in native["captured_buffers"]]
        require(captured[:2] == [bytes.fromhex(case["arguments"][i]["bytes_hex"]) for i in (0, 1)],
                "control read-only snapshots")
        if name == "late_invalid_pixel":
            require(captured[2] == struct.pack("<64q", *first_features) + bytes([165]) * 512,
                    "exact late-refusal partial output without successful-batch authority")
    owner = document(files, "rust/owner-refusals.result.json")["result"]
    require([r["id"] for r in owner["records"]] == plan["rust_owner_negatives"]
            and [r["error"] for r in owner["records"]] == ["EncoderBindingMismatch", "GenerationMismatch",
                "InputDigestMismatch", "Driver(Rejected)", "Driver(Rejected)", "Driver(Rejected)", "Driver(Rejected)", "EmptyInput"]
            and all(r["status"] == "refused" for r in owner["records"])
            and owner["driver_cost_total"]["forward_calls"] == 0, "eight real owner refusals")
    ingress = document(files, "INGRESS_REFUSALS.json")
    require([r["case"] for r in ingress] == plan["ingress_refusals"]
            and all(r["status"] == "refused" for r in ingress), "eight frozen ingress refusals")
    for name in plan["cold_artifact_refusals"]:
        rejected = document(files, "rust/" + name + ".result.json")["result"]
        require(rejected["status"] == "artifact_refused" and rejected["records"] == []
                and rejected["artifact_sha256"] == sha(files["controls/" + name + ".encoder.json"])
                and document(files, "controls/" + name + ".ingress.json")["status"] == "refused", "artifact refusal")
    log = re.sub(rb"\x1b\[[0-9;]*m", b"", files["logs/original-crate-tests.log"])
    require(b"239 tests run: 239 passed, 0 skipped" in log, "actual complete original crate result")
    unit = files["logs/frozen-unit-controls.log"]
    require(b"Ran 3 tests" in unit and unit.rstrip().endswith(b"OK")
            and all(("test_" + n).encode() in unit for n in plan["unit_controls"]), "three frozen unit controls")
    names = [r["name"] for r in commands]
    ordered = ["original-crate-tests", "scoped-fix", "final-format", "research-final-format"]
    require([names.index(n) for n in ordered] == sorted(names.index(n) for n in ordered)
            and not any("test" in n for n in names[names.index("scoped-fix") + 1:]), "no tests after fix/format")
    for name in ["subject-final-clean", "subject-final-index-clean", "subject-final-untracked",
                 "research-final-clean", "research-final-index-clean", "research-final-untracked",
                 "hia-final-clean", "hia-final-index-clean", "hia-final-untracked",
                 "final-source-diff", "final-research-diff"]:
        require(files["logs/" + name + ".log"] == b"", "retained clean source " + name)
    return {"schema": "hepta.research.cauchy-recovery.v1", "status": "passed", "model_execution": False,
        "manifest_entries": {k: v["manifest_entries"] for k, v in provenance["epochs"].items()},
        "counts": counts, "native_controls": len(plan["native_negatives"]), "owner_controls": len(owner["records"]),
        "ingress_controls": len(ingress), "artifact_controls": len(plan["cold_artifact_refusals"]),
        "frozen_unit_controls": 3, "original_crate_passed": 239, "original_crate_skipped": 0,
        "observed_costs": costs, "runner_cost_through_success_marker": result["cost"],
        "hia_build_cost": build["cost"], "rust_build_cost": command_map["rust-build"],
        "recovery_wall_ns": time.perf_counter_ns() - started, "authority": "DENY_ALL"}


if __name__ == "__main__":
    print(json.dumps(recover(), indent=2, sort_keys=True, allow_nan=False))
