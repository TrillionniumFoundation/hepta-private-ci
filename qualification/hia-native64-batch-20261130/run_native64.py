"""Execute frozen real native64 heads through original Rust and pinned HIA."""
import argparse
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

import compile_native64 as scalar
from compile_bytebatch import program as buffer_program
from native64_cases import EXPORTS, SIGNATURES, binding_refusals, buffer_case
from native64_cases import checked_native, negative_cases, packed, serialized, sha

HERE = Path(__file__).resolve().parent


def save(path, value):
    with path.open("x") as stream:
        json.dump(serialized(value), stream, sort_keys=True, indent=2, allow_nan=False)
        stream.write("\n")


def run(args):
    started = time.perf_counter()
    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=False)
    (out / "logs").mkdir()
    plan = json.loads((HERE / "PROTOCOL.json").read_bytes())
    commands, observations, preparations, admissions, counts = [], [], [], [], {}
    self_cpu_start = resource.getrusage(resource.RUSAGE_SELF)
    child_cpu_start = resource.getrusage(resource.RUSAGE_CHILDREN)
    def command(name, argv, cwd, timeout=1200):
        before = resource.getrusage(resource.RUSAGE_CHILDREN)
        tick = time.perf_counter()
        with (out / "logs" / (name + ".log")).open("xb") as stream:
            proc = subprocess.run(list(map(str, argv)), cwd=cwd, stdout=stream,
                                  stderr=subprocess.STDOUT, timeout=timeout)
        after = resource.getrusage(resource.RUSAGE_CHILDREN)
        record = {"name": name, "argv": list(map(str, argv)), "cwd": str(cwd),
                  "returncode": proc.returncode, "wall_seconds": time.perf_counter() - tick,
                  "child_cpu_seconds": after.ru_utime + after.ru_stime - before.ru_utime - before.ru_stime}
        commands.append(record)
        save(out / "logs" / (name + ".json"), record)
        print(json.dumps(record), flush=True)
        if proc.returncode:
            raise RuntimeError("command failed: " + name)
        return (out / "logs" / (name + ".log")).read_bytes()
    try:
        if platform.system() != "Linux" or platform.machine() not in {"x86_64", "amd64"}:
            raise ValueError("explicit Linux x86-64 diagnostic")
        if any(k.startswith("HEPTA_HIA_") and v for k, v in os.environ.items()):
            raise ValueError("mixed installed HIA selectors")
        subject, reference = args.subject.resolve(), args.reference.resolve()
        for label, path, expected in [("subject", subject, plan["subject_commit"]),
                                      ("reference", reference, plan["reference_caller_commit"])]:
            if command(label + "-head", ["git", "rev-parse", "HEAD"], path).decode().strip() != expected:
                raise ValueError(label + " commit")
            command(label + "-clean", ["git", "diff", "--exit-code"], path)
            command(label + "-index-clean", ["git", "diff", "--cached", "--exit-code"], path)
        frozen = json.loads((HERE / "FROZEN_INPUTS.json").read_bytes())
        for name, pin in frozen["files"].items():
            raw = (HERE / name).read_bytes()
            if len(raw) != pin["bytes"] or sha(raw) != pin["sha256"]:
                raise ValueError("frozen input " + name)
        if sha((HERE / "PROTOCOL.json").read_bytes()) != frozen["protocol_sha256"]:
            raise ValueError("frozen protocol")
        subset = json.loads((HERE / "TRAINING_PREFIX.json").read_bytes())
        if (subset["source_sha256"] != plan["inputs"]["parent_training_source"]["sha256"]
                or subset["array_role"] != "parent" or subset["source_rows"] != 125
                or [r["index"] for r in subset["rows"]] != frozen["frozen_row_ids"]
                or len(subset["rows"]) != 64):
            raise ValueError("parent training prefix")
        features = [[pixel * (scalar.Q // 16) for pixel in row["pixels"]] for row in subset["rows"]]
        if any(len(row["pixels"]) != 64 or any(type(p) is not int or not 0 <= p <= 16 for p in row["pixels"])
               for row in subset["rows"]):
            raise ValueError("pixel domain")
        prior = reference / "qualification/hia-rust-boundary-20261130"
        caller = prior / "hia_q24_boundary.rs"
        if sha(caller.read_bytes()) != plan["reference_caller_sha256"]:
            raise ValueError("reference caller hash")
        sys.path.insert(0, str(prior))
        from boundary_codec import action_digest, input_digest, load_head, request
        source_files = subprocess.check_output(["git", "ls-files", "codex-rs/hepta-neuron",
            "codex-rs/hepta-types", "codex-rs/hepta-infer-core", "codex-rs/Cargo.toml",
            "codex-rs/Cargo.lock", "codex-rs/rust-toolchain.toml", "justfile"],
            cwd=subject, text=True).splitlines()
        save(out / "SOURCE.json", {"subject_commit": plan["subject_commit"],
            "reference_commit": plan["reference_caller_commit"],
            "source_files": {p: sha((subject / p).read_bytes()) for p in source_files if (subject / p).is_file()},
            "research_files": {p.name: sha(p.read_bytes()) for p in HERE.iterdir() if p.is_file()},
            "python": sys.version, "platform": platform.platform(),
            "workflow_run": os.environ.get("GITHUB_RUN_ID")})
        target = subject / "codex-rs/hepta-neuron/examples/hia_q24_boundary.rs"
        if target.exists():
            raise ValueError("caller already exists")
        shutil.copyfile(caller, target)
        cargo = subject / "codex-rs"
        command("cargo-build", ["cargo", "build", "--locked", "--release", "-p",
            "codex-hepta-neuron", "--example", "hia_q24_boundary"], cargo)
        binary = cargo / "target/release/examples/hia_q24_boundary"
        save(out / "RUST_BINARY.json", {"sha256": sha(binary.read_bytes()), "bytes": binary.stat().st_size})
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
            raise ValueError("HIA commit")
        command("hia-clean", ["git", "diff", "--exit-code"], upstream)
        command("hia-index-clean", ["git", "diff", "--cached", "--exit-code"], upstream)
        sys.path.insert(0, str(upstream))
        from hepta.hia_program import verify_program
        from hepta.hia_program_native import build_program_machine
        from hepta.hia_agent_runner import run_native_batch
        save(out / "HIA_SOURCE_PINS.json", {p.relative_to(upstream).as_posix(): sha(p.read_bytes())
            for p in sorted((upstream / "hepta").rglob("*.py"))})
        builds = []
        def build(label, core, exports=()):
            tick = time.perf_counter()
            before = resource.getrusage(resource.RUSAGE_CHILDREN)
            checked = verify_program(core)
            (out / (label + ".core.json")).write_bytes(checked.canonical_bytes)
            receipt = build_program_machine(checked, out / (label + ".so"),
                linker="ld", foreign_buffer_exports=exports)
            after = resource.getrusage(resource.RUSAGE_CHILDREN)
            receipt["wall_seconds"] = time.perf_counter() - tick
            receipt["link_child_cpu_seconds"] = after.ru_utime + after.ru_stime - before.ru_utime - before.ru_stime
            builds.append({"name": label, **receipt})
            save(out / (label + "_BUILD.json"), receipt)
            return (out / (label + ".so")).read_bytes(), checked
        buffered, buffer_core = build("borrowed", buffer_program(), EXPORTS)
        if sha(buffer_core.canonical_bytes) != json.loads((HERE / "PRECHECK_RESULT.json").read_bytes())["core_sha256"]:
            raise ValueError("prechecked generic Core differs")
        counts = {"rust_complete_heads": 0, "rust_measured_repeat_heads": 0,
                  "first_scalar_returns": 0, "warm_measured_scalar_calls": 0,
                  "first_buffer_calls": 0, "warm_measured_buffer_calls": 0}
        contexts = {}
        for label in ["parent", "child"]:
            directory = out / label
            directory.mkdir()
            raw = (HERE / (label + ".artifact.json")).read_bytes()
            if sha(raw) != plan["inputs"][label]["sha256"]:
                raise ValueError("native artifact identity")
            (directory / "artifact.json").write_bytes(raw)
            head = load_head(raw, scalar)
            layout = scalar.layout(64)
            core, binding = scalar.compile_head(head, layout)
            save(directory / "BINDING.json", binding)
            scalar_elf, _ = build(label + "_scalar", core)
            signatures = {e["function"]: {"params": ["i64"] * 64, "returns": ["i64"]} for e in binding["exports"]}
            requests = {"schema": "hepta.research.rust-hia-cases.v1", "warm_repetitions": 5,
                        "cases": [{"id": "digits_" + str(r["index"]), "features_q24": f, "mode": "normal"}
                                  for r, f in zip(subset["rows"], features)]}
            save(directory / "REQUESTS.json", requests)
            command(label + "-rust", [binary, directory / "artifact.json", directory / "REQUESTS.json",
                directory / "RUST.json"], cargo)
            rust_raw = json.loads((directory / "RUST.json").read_bytes())
            rust = rust_raw["result"]
            if (rust_raw["request_sha256"] != sha((directory / "REQUESTS.json").read_bytes())
                    or rust["status"] != "completed" or rust["artifact_sha256"] != sha(raw)
                    or rust["head_digest"] != head["head_digest"] or len(rust["cases"]) != 64):
                raise ValueError("Rust response identity")
            tick = time.perf_counter_ns()
            for given, f, row in zip(requests["cases"], features, rust["cases"]):
                scalar.bound_arguments(head, layout, core, binding, request(head, binding, f, scalar))
                if (row["id"] != given["id"] or row["status"] != "returned" or len(row["values"]) != 12
                        or row["input_digest"] != input_digest(f, scalar)
                        or row["feature_digest"] != scalar.feature_digest(f)
                        or row["action_digest"] != action_digest(head, f, row["values"], scalar)
                        or row["abstain"] != (row["values"][-1] > head["abstain_threshold_q24"])):
                    raise ValueError("Rust output binding")
            admission_ns = time.perf_counter_ns() - tick
            admissions.append({"head": label, "source_and_digest_check_ns": str(admission_ns)})
            counts["rust_complete_heads"] += 64
            counts["rust_measured_repeat_heads"] += 64 * 5
            contexts[label] = (head, layout, core, binding, scalar_elf, signatures, rust["cases"])
            for n in plan["selection"]["batch_sizes"]:
                tick = time.perf_counter_ns()
                values = [row["values"] for row in rust["cases"][:n]]
                cases = [{"function": "row_" + str(i), "arguments": f,
                          "expected": {"status": "returned", "values": [v[i]]}}
                         for f, v in zip(features[:n], values) for i in range(12)]
                scalar_preparation_ns = time.perf_counter_ns() - tick
                tick = time.perf_counter_ns()
                bcase = buffer_case(head["weights_q24"], head["bias_q24"],
                    [x for f in features[:n] for x in f], n, [x for v in values for x in v])
                buffer_preparation_ns = time.perf_counter_ns() - tick
                preparations.append({"head": label, "batch": n,
                    "scalar_cases_ns": str(scalar_preparation_ns),
                    "buffer_packing_and_expected_hash_ns": str(buffer_preparation_ns)})
                save(directory / ("BATCH_" + str(n) + "_BINDING.json"), {
                    "canonical_head_artifact_sha256": sha(raw), "head_digest": head["head_digest"],
                    "encoder_digest": head["encoder_digest"], "generation": head["generation"],
                    "cell_id": head["cell_id"], "layout_sha256": binding["layout_sha256"],
                    "buffer_core_sha256": sha(buffer_core.canonical_bytes), "buffer_elf_sha256": sha(buffered),
                    "argument_snapshot_sha256": sha(scalar.wire(bcase["arguments"])),
                    "buffer_pins": bcase["expected"]["buffers"][:3],
                    "source_row_ids": frozen["frozen_row_ids"][:n],
                    "feature_digests": [scalar.feature_digest(f) for f in features[:n]],
                    "native_kernel_authenticates_head_identity": False,
                    "binding_owner": "source-pinned canonical Rust artifact and frozen research ingress",
                    "authority": "DENY_ALL"})
                for phase, warmup, repetitions in [("cold", 0, 1), ("warm", 1, 5)]:
                    for mode, elf, sig, workload in [("scalar", scalar_elf, signatures, cases),
                                                    ("buffer", buffered, SIGNATURES, [bcase])]:
                        name = label + "-" + str(n) + "-" + mode + "-" + phase
                        native = checked_native(run_native_batch, elf, sig, workload,
                            repetitions=repetitions, warmup=warmup, buffer=mode == "buffer",
                            record=lambda value, name=name: save(out / (name + "_NATIVE.json"), value))
                        observations.append({"name": name, "head": label, "batch": n, "mode": mode,
                            "phase": phase,
                            "child_wall_ns": native["wall_ns"], "outer_invocation_wall_ns": native["outer_invocation_wall_ns"],
                            "ffi_ns": native["report"]["total_native_ns"],
                            "measured_calls": native["report"]["measured_calls"],
                            "readback_check_ns": native["checked_after_readback_ns"]})
                        key = ("first_scalar_returns" if phase == "cold" else "warm_measured_scalar_calls") if mode == "scalar" else (
                            "first_buffer_calls" if phase == "cold" else "warm_measured_buffer_calls")
                        counts[key] += native["report"]["measured_calls"]
        head, layout, core, binding, scalar_elf, signatures, parent_rust = contexts["parent"]
        refusals = binding_refusals(head, layout, core, binding, features[0], request)
        save(out / "INGRESS_REFUSALS.json", refusals)
        negatives = []
        for name, case, is_buffer in negative_cases(head, features[0]):
            result = run_native_batch(buffered if is_buffer else scalar_elf,
                SIGNATURES if is_buffer else signatures, [case], timeout_ms=3000,
                memory_bytes=268435456, foreign_buffer_exports=EXPORTS if is_buffer else (),
                capture_buffers=is_buffer)
            save(out / (name + "_NEGATIVE.json"), result)
            if result["status"] != "trapped" or result["returncode"] != -6 or result["termination_confirmed"] is not True:
                raise ValueError("negative control failed " + name)
            partial_prefix_match = None
            if name == "buffer_negative_uncertainty":
                actual = result["captured_buffers"][3]["data"]
                prefix = packed(parent_rust[0]["values"][:-1])
                if actual != prefix + bytes(8) or not any(prefix):
                    raise ValueError("late trap did not preserve the expected actual partial write")
                partial_prefix_match = True
            negatives.append({"case": name, "status": result["status"], "returncode": result["returncode"],
                              "partial_prefix_matches_Rust": partial_prefix_match,
                              "partial_output_accepted": False})
        if [n["case"] for n in negatives] != plan["negative_cases"] or [r["case"] for r in refusals] != plan["ingress_refusals"]:
            raise ValueError("control identity")
        if any(counts[key] != plan["expected"][key] for key in counts):
            raise ValueError("frozen execution counts")
        save(out / "RESULT.json", {"status": "passed", "counts": counts, "negative_cases": negatives,
            "ingress_refusals": refusals, "observations": observations, "builds": builds,
            "preparations": preparations, "head_admissions": admissions,
            "self_cpu_seconds": resource.getrusage(resource.RUSAGE_SELF).ru_utime + resource.getrusage(resource.RUSAGE_SELF).ru_stime - self_cpu_start.ru_utime - self_cpu_start.ru_stime,
            "child_cpu_seconds": resource.getrusage(resource.RUSAGE_CHILDREN).ru_utime + resource.getrusage(resource.RUSAGE_CHILDREN).ru_stime - child_cpu_start.ru_utime - child_cpu_start.ru_stime,
            "wall_seconds_before_repository_gates": time.perf_counter() - started,
            "production_authority": "DENY_ALL", "training": False, "uci_read_or_scored": False,
            "whole_model_equivalence": False, "statistical_speedup": False, "runtime_adoption": False})
        command("crate-tests", ["just", "test", "-p", "codex-hepta-neuron"], cargo)
        command("just-fmt", ["just", "fmt"], cargo)
        changed = target.read_bytes() != caller.read_bytes()
        diff = command("format-diff", ["git", "diff", "--exit-code"], subject)
        command("format-index-diff", ["git", "diff", "--cached", "--exit-code"], subject)
        save(out / "GATES.json", {"caller_format_changed": changed,
             "tracked_diff": diff.decode(), "wall_seconds": time.perf_counter() - started,
             "child_cpu_seconds": resource.getrusage(resource.RUSAGE_CHILDREN).ru_utime + resource.getrusage(resource.RUSAGE_CHILDREN).ru_stime - child_cpu_start.ru_utime - child_cpu_start.ru_stime})
        if changed:
            raise ValueError("caller format changed")
    except BaseException as error:
        save(out / "FAILURE.json", {"error": str(error), "type": type(error).__name__,
            "traceback": traceback.format_exc(), "counts_completed": counts,
            "wall_seconds": time.perf_counter() - started, "production_authority": "DENY_ALL"})
        raise
    finally:
        save(out / "COMMANDS.json", commands)
        save(out / "MANIFEST.json", {"files": {p.relative_to(out).as_posix(): {
            "bytes": p.stat().st_size, "sha256": sha(p.read_bytes())}
            for p in sorted(out.rglob("*")) if p.is_file() and "upstream" not in p.relative_to(out).parts}})


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--subject", type=Path, required=True)
    parser.add_argument("--reference", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    run(parser.parse_args())
