"""Run the frozen real Rust codec/evaluate to fresh native HIA boundary."""
import argparse
import copy
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import platform
import resource
import shutil
import subprocess
import sys
import time
import traceback

from boundary_codec import action_digest, input_digest, load_head, request, wire_head

HERE = Path(__file__).resolve().parent


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def save(path, value):
    with path.open("x") as stream:
        json.dump(value, stream, sort_keys=True, indent=2, allow_nan=False)
        stream.write("\n")


def run(args):
    started = time.perf_counter()
    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=False)
    logs = out / "logs"
    logs.mkdir()
    plan = json.loads((HERE / "PROTOCOL.json").read_bytes())
    commands = []
    def command(name, argv, cwd, timeout=900):
        before = resource.getrusage(resource.RUSAGE_CHILDREN)
        tick = time.perf_counter()
        log = logs / (name + ".log")
        with log.open("xb") as stream:
            proc = subprocess.run(list(map(str, argv)), cwd=cwd, stdout=stream,
                                  stderr=subprocess.STDOUT, timeout=timeout, check=False)
        after = resource.getrusage(resource.RUSAGE_CHILDREN)
        record = {"name": name, "argv": list(map(str, argv)), "cwd": str(cwd),
                  "exit_code": proc.returncode, "wall_seconds": time.perf_counter() - tick,
                  "child_cpu_seconds": after.ru_utime + after.ru_stime - before.ru_utime - before.ru_stime}
        commands.append(record)
        save(logs / (name + ".json"), record)
        print(json.dumps(record), flush=True)
        if proc.returncode:
            print(log.read_text(errors="replace")[-6000:], flush=True)
            raise RuntimeError("command failed: " + name)
        return log.read_bytes()
    try:
        subject, prior = args.subject.resolve(), args.prior.resolve()
        for label, path, expected in [("subject", subject, plan["subject_commit"]),
                                      ("prior", prior, plan["prior_evidence_commit"])]:
            actual = command(label + "-head", ["git", "rev-parse", "HEAD"], path).decode().strip()
            if actual != expected:
                raise ValueError(label + " source commit")
            command(label + "-clean", ["git", "diff", "--exit-code"], path)
        source_files = subprocess.check_output(
            ["git", "ls-files", "codex-rs/hepta-neuron", "codex-rs/hepta-types",
             "codex-rs/hepta-infer-core", "codex-rs/Cargo.toml", "codex-rs/Cargo.lock",
             "codex-rs/rust-toolchain.toml", "justfile"], cwd=subject, text=True).splitlines()
        save(out / "SOURCE.json", {"subject_commit": plan["subject_commit"],
             "prior_commit": plan["prior_evidence_commit"], "source_files":
             {p: sha((subject / p).read_bytes()) for p in source_files if (subject / p).is_file()},
             "research_files": {p.name: sha(p.read_bytes()) for p in HERE.iterdir() if p.is_file()},
             "platform": platform.platform(), "python": sys.version,
             "workflow_run": os.environ.get("GITHUB_RUN_ID"), "attempt": os.environ.get("GITHUB_RUN_ATTEMPT")})
        previous = prior / plan["prior_path"]
        compiler_path = previous / "generation-domain-v2/compile_cell_head_hia.py"
        if sha(compiler_path.read_bytes()) != plan["corrected_compiler_sha256"]:
            raise ValueError("corrected compiler source")
        spec = importlib.util.spec_from_file_location("q24_lowering", compiler_path)
        compiler = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(compiler)
        target = subject / "codex-rs/hepta-neuron/examples/hia_q24_boundary.rs"
        if target.exists():
            raise ValueError("research example already exists")
        target.parent.mkdir(exist_ok=True)
        shutil.copyfile(HERE / "hia_q24_boundary.rs", target)
        cargo = subject / "codex-rs"
        command("cargo-build", ["cargo", "build", "--locked", "--release", "-p",
                               "codex-hepta-neuron", "--example", "hia_q24_boundary"], cargo, 1200)
        binary = cargo / "target/release/examples/hia_q24_boundary"
        save(out / "RUST_BINARY.json", {"sha256": sha(binary.read_bytes()),
                                      "bytes": binary.stat().st_size, "build": commands[-1]})
        upstream = out / "upstream"
        upstream.mkdir()
        command("hia-init", ["git", "init", "-q"], upstream)
        command("hia-origin", ["git", "remote", "add", "origin",
                               "https://github.com/" + plan["compiler_repository"] + ".git"], upstream)
        command("hia-fetch", ["git", "fetch", "--depth=1", "--filter=blob:none",
                              "origin", plan["compiler_revision"]], upstream, 120)
        command("hia-sparse-init", ["git", "sparse-checkout", "init", "--cone"], upstream)
        command("hia-sparse-set", ["git", "sparse-checkout", "set", "hepta", "docs"], upstream)
        command("hia-checkout", ["git", "checkout", "--detach", "FETCH_HEAD"], upstream, 120)
        if command("hia-head", ["git", "rev-parse", "HEAD"], upstream).decode().strip() != plan["compiler_revision"]:
            raise ValueError("HIA source identity")
        if any(k.startswith("HEPTA_HIA_") and v for k, v in os.environ.items()):
            raise ValueError("mixed installed HIA selectors")
        sys.path.insert(0, str(upstream))
        from hepta.hia_program import verify_program
        from hepta.hia_program_native import build_program_machine
        from hepta.hia_agent_runner import run_native_batch
        pins = {p.relative_to(upstream).as_posix(): sha(p.read_bytes())
                for p in sorted((upstream / "hepta").rglob("*.py"))}
        save(out / "HIA_SOURCE_PINS.json", pins)
        exact = warm_calls = traps = binding_refusals = codec_refusals = 0
        for fixture in plan["fixtures"]:
            directory = out / fixture
            directory.mkdir()
            original_head = json.loads((previous / (fixture.upper() + "_HEAD.json")).read_bytes())
            raw = wire_head(original_head)
            head = load_head(raw, compiler)
            artifact = directory / "artifact.json"
            artifact.write_bytes(raw)
            feature_layout = compiler.layout(head["input_width"])
            program, binding = compiler.compile_head(head, feature_layout)
            checked = verify_program(program)
            if checked.sha256 != binding["canonical_core_sha256"]:
                raise AssertionError("Core digest")
            save(directory / "BINDING.json", {"artifact_sha256": sha(raw), "compiler_binding": binding})
            (directory / "program.core.json").write_bytes(compiler.wire(program))
            tick = time.perf_counter()
            cpu = resource.getrusage(resource.RUSAGE_CHILDREN)
            build_log = []
            receipt = build_program_machine(checked, directory / "program.so",
                                            kind="shared", linker="ld", command_log=build_log)
            after = resource.getrusage(resource.RUSAGE_CHILDREN)
            save(directory / "BUILD.json", {"receipt": receipt, "commands": build_log,
                 "wall_seconds": time.perf_counter() - tick,
                 "link_child_cpu_seconds": after.ru_utime + after.ru_stime - cpu.ru_utime - cpu.ru_stime})
            valid = copy.deepcopy(plan["primary_valid"]) if fixture == "primary" else [
                {"id": "cancellation-valid", "features_q24":
                 json.loads((previous / "PROTOCOL.json").read_bytes())["cancellation_vector"], "mode": "normal"}]
            negatives = [{k: v for k, v in row.items() if k != "row"} for row in plan["native_negative"]] if fixture == "primary" else []
            for row in negatives:
                row["features_q24"] = [int(x) for x in row["features_q24"]]
            mutations = [{"id": mode, "features_q24": [0, 0, 0], "mode": mode}
                         for mode in plan["binding_controls"]] if fixture == "primary" else []
            cases = valid + negatives + mutations
            request_path = directory / "REQUESTS.json"
            save(request_path, {"schema": "hepta.research.rust-hia-cases.v1",
                                "warm_repetitions": 5, "cases": cases})
            rust_path = directory / "RUST.json"
            command(fixture + "-rust", [binary, artifact, request_path, rust_path], cargo, 30)
            rust = json.loads(rust_path.read_bytes())
            data = rust["result"]
            if (data["status"] != "completed" or data["artifact_sha256"] != sha(raw)
                    or data["head_digest"] != head["head_digest"]
                    or rust["request_sha256"] != sha(request_path.read_bytes())
                    or len(data["cases"]) != len(cases)
                    or [r["id"] for r in data["cases"]] != [r["id"] for r in cases]):
                raise AssertionError("Rust readback identity or cardinality")
            rows = {r["id"]: r for r in data["cases"]}
            native_cases = []
            for case in valid:
                result = rows[case["id"]]
                features = case["features_q24"]
                arguments = compiler.bound_arguments(head, feature_layout, program, binding,
                                                      request(head, binding, features, compiler))
                values = result.get("values")
                if result["status"] != "returned" or len(values) != head["action_width"] + 2:
                    raise AssertionError("Rust valid case")
                if (result["feature_digest"] != compiler.feature_digest(features)
                        or result["input_digest"] != input_digest(features, compiler)
                        or result["action_digest"] != action_digest(head, features, values, compiler)
                        or result["abstain"] != (values[-1] > head["abstain_threshold_q24"])):
                    raise AssertionError("Rust digest or abstention parity")
                native_cases.extend({"function": "row_" + str(i), "arguments": arguments,
                                     "expected": {"status": "returned", "values": [value]}}
                                    for i, value in enumerate(values))
            signatures = {f["name"]: {"params": [p["type"] for p in f["params"]], "returns": f["returns"]}
                          for f in program["functions"]}
            image = (directory / "program.so").read_bytes()
            for label in ("cold_native", "warm_native"):
                config = plan[label]
                observed = run_native_batch(image, signatures, native_cases, **config,
                    timeout_ms=plan["native_case_timeout_ms"], memory_bytes=plan["native_memory_bytes"])
                save(directory / (label.upper() + ".json"), {"cases": native_cases, "native": observed})
                report = observed.get("report", {})
                values = report.get("observations", [])
                if (observed["status"] != "returned" or observed["termination_confirmed"] is not True
                        or len(values) != len(native_cases) or report.get("complete") is not True
                        or report.get("artifact_sha256") != sha(image)
                        or report.get("measured_calls") != len(native_cases) * config["repetitions"]):
                    raise AssertionError("HIA cardinality, artifact or completion")
                for case, value in zip(native_cases, values):
                    if value["status"] != "returned" or value["mismatch"] or value["values"] != case["expected"]["values"]:
                        raise AssertionError("fresh Rust/HIA output mismatch")
                if label == "cold_native":
                    exact += len(native_cases)
                else:
                    warm_calls += report["measured_calls"]
            if fixture == "primary":
                for index, (control, case) in enumerate(zip(plan["native_negative"], negatives)):
                    rejected = rows[case["id"]]
                    status, error = ("encoder_refused", "InputRangeViolation") if index < 4 else (
                                     "head_refused", "OutputRangeViolation")
                    if (rejected["status"], rejected["error"]) != (status, error):
                        raise AssertionError("Rust negative boundary")
                    native_case = {"function": "row_" + str(control["row"]),
                                   "arguments": case["features_q24"]}
                    observed = run_native_batch(image, signatures, [native_case], warmup=0, repetitions=1,
                        timeout_ms=plan["native_case_timeout_ms"], memory_bytes=plan["native_memory_bytes"])
                    save(directory / ("NEGATIVE_" + str(index) + ".json"),
                         {"case": native_case, "rust": rejected, "native": observed})
                    if (observed["status"] != "trapped" or observed["termination_confirmed"] is not True
                            or observed["returncode"] != -6):
                        raise AssertionError("HIA negative case did not terminate with its trap")
                    traps += 1
                binding_records = []
                for case in mutations:
                    changed = request(head, binding, [0, 0, 0], compiler)
                    name = case["mode"]
                    if name == "encoder_mismatch":
                        changed["encoder_digest"] = sha(b"wrong-boundary-encoder")
                    elif name == "generation_mismatch":
                        changed["generation"] += 1
                    elif name == "cell_mismatch":
                        changed["cell_ids"] = ["wrong-boundary-cell"]
                    elif name == "feature_width_mismatch":
                        changed["features_q24"].pop()
                        changed["feature_digest"] = compiler.feature_digest(changed["features_q24"])
                    else:
                        raise AssertionError("unknown binding mutation")
                    if rows[case["id"]]["status"] != "head_refused":
                        raise AssertionError("Rust binding accepted")
                    try:
                        compiler.bound_arguments(head, feature_layout, program, binding, changed)
                    except ValueError as error:
                        binding_records.append({"id": name, "hia_host_error": str(error),
                                                "rust": rows[case["id"]]})
                        binding_refusals += 1
                    else:
                        raise AssertionError("HIA host binding accepted")
                save(directory / "BINDING_CONTROLS.json", binding_records)
                codec_records = []
                for name in plan["codec_controls"]:
                    modified = copy.deepcopy(head)
                    if name == "zero_generation_recomputed_digest":
                        modified["generation"] = 0
                        modified["head_digest"] = compiler.head_digest(modified)
                        changed = wire_head(modified)
                        expected = "Identity"
                    elif name == "stale_parameter_digest":
                        modified["weights_q24"][0] += 1
                        changed = wire_head(modified)
                        expected = "Head(ParameterDigestMismatch)"
                    elif name == "noncanonical_trailing_space":
                        changed = raw + b" "
                        expected = "NonCanonical"
                    elif name == "unknown_field":
                        body = json.loads(raw)
                        body["unknown"] = 1
                        changed = json.dumps(body, separators=(",", ":")).encode()
                        expected = "Encoding"
                    else:
                        raise AssertionError("unknown codec mutation")
                    changed_path = directory / (name + ".artifact.json")
                    changed_path.write_bytes(changed)
                    refused_path = directory / (name + ".RUST.json")
                    command(name + "-rust", [binary, changed_path, request_path, refused_path], cargo, 30)
                    refused = json.loads(refused_path.read_bytes())["result"]
                    if (refused["status"] != "artifact_refused" or refused["error"] != expected
                            or refused["artifact_sha256"] != sha(changed) or refused["cases"] != []):
                        raise AssertionError("Rust codec boundary")
                    try:
                        load_head(changed, compiler)
                    except (ValueError, TypeError) as error:
                        codec_records.append({"id": name, "artifact_sha256": sha(changed),
                                              "hia_host_error": str(error), "rust": refused})
                        codec_refusals += 1
                    else:
                        raise AssertionError("HIA artifact ingress accepted")
                save(directory / "CODEC_CONTROLS.json", codec_records)
        counts = {"exact_first_scalar_returns": exact, "warm_measured_scalar_calls": warm_calls,
                  "negative_native_traps": traps, "binding_refusals": binding_refusals,
                  "codec_refusals": codec_refusals}
        if any(value != plan["expected_" + key] for key, value in counts.items()):
            raise AssertionError("fixed complete roster")
        if any(sha((upstream / p).read_bytes()) != expected for p, expected in pins.items()):
            raise AssertionError("HIA source changed")
        command("subject-tracked-source-final", ["git", "diff", "--exit-code"], subject)
        command("hia-tracked-source-final", ["git", "diff", "--exit-code"], upstream)
        save(out / "CROSS_RUNTIME_RESULT.json", {"status": "passed", "counts": counts,
             "protocol_sha256": sha((HERE / "PROTOCOL.json").read_bytes()),
             "wall_seconds_before_repository_gates": time.perf_counter() - started,
             "original_rust_executed": True, "fresh_hia_native_executed": True,
             "authority": "DENY_ALL", "training_benefit_proved": False,
             "runtime_adoption": False, "whole_model_equivalence": False})
        command("crate-tests", ["just", "test", "-p", "codex-hepta-neuron"], cargo, 1200)
        command("repository-fmt", ["just", "fmt"], cargo, 300)
        shutil.copyfile(target, out / "RUST_CALLER_FORMATTED.rs")
        diff = command("format-diff", ["git", "diff", "--", "codex-rs"], subject)
        (out / "FORMAT_DIFF.patch").write_bytes(diff)
        caller_format_changed = target.read_bytes() != (HERE / "hia_q24_boundary.rs").read_bytes()
        save(out / "GATES.json", {"crate_tests_completed": True, "just_fmt_completed": True,
             "tracked_format_diff": bool(diff), "caller_format_changed": caller_format_changed,
             "wall_seconds_from_entry": time.perf_counter() - started})
        if diff or caller_format_changed:
            raise RuntimeError("format gate changed source; formatted output and diff retained")
    except Exception as error:
        save(out / "FAILURE.json", {"status": "failed", "error_type": type(error).__name__,
             "error": str(error), "traceback": traceback.format_exc(),
             "wall_seconds": time.perf_counter() - started, "runtime_adoption": False})
        raise
    finally:
        save(out / "COMMANDS.json", commands)
        files = {p.relative_to(out).as_posix(): {"bytes": p.stat().st_size, "sha256": sha(p.read_bytes())}
                 for p in out.rglob("*") if p.is_file() and "upstream" not in p.relative_to(out).parts}
        save(out / "MANIFEST.json", {"files": files, "runtime_adoption": False})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("subject", "prior", "output"):
        parser.add_argument("--" + name, required=True, type=Path)
    run(parser.parse_args())
