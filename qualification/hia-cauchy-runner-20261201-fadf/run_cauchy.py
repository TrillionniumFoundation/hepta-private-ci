"""Execute the unchanged #7777 numerical/cost protocol on real Rust and HIA."""
import argparse
import json
import os
from pathlib import Path
import platform
import shutil
import signal
import struct
import sys
import traceback

from cases import artifact_controls, batches, buffer_case, check_rust, ingress_controls
from cases import native_call, native_controls, packed
from runner_io import Evidence, checked_head, elapsed, save, sha, usage

HERE = Path(__file__).resolve().parent
FREEZE = HERE.parent / "hia-cauchy-encoder-20261201"
FREEZE_COMMIT = "45f0a6017294b0e4e5242247e168b1d14862c195"
FREEZE_SHA = "7af9e95df9f1fbf4fef259f0166be1024423e80f39e3519c52fa3e14953b7612"


def run(args):
    evidence = Evidence(args.output)
    out, started, counts = evidence.root, usage(), {}
    signal.signal(signal.SIGTERM, lambda *_: (_ for _ in ()).throw(KeyboardInterrupt("SIGTERM")))
    subject = args.subject.resolve()
    research = HERE.parents[1]
    injected = subject / "codex-rs/hepta-neuron/examples/hia_cauchy_encoder_probe.rs"
    try:
        if platform.system() != "Linux" or platform.machine() not in {"x86_64", "amd64"}:
            raise ValueError("frozen Linux x86-64 execution profile")
        if any(k.startswith("HEPTA_HIA_") and v for k, v in os.environ.items()):
            raise ValueError("mixed installed HIA selectors")
        tree = checked_head(evidence, "research", research, os.environ["EXPECTED_SOURCE"])
        frozen_raw = (FREEZE / "FROZEN.json").read_bytes()
        if sha(frozen_raw) != FREEZE_SHA:
            raise ValueError("original frozen manifest differs")
        frozen = json.loads(frozen_raw)
        for name, pin in frozen["files"].items():
            raw = (FREEZE / name).read_bytes()
            if len(raw) != pin["bytes"] or sha(raw) != pin["sha256"]:
                raise ValueError("original frozen file differs: " + name)
        plan = json.loads((FREEZE / "PROTOCOL.json").read_bytes())
        subject_tree = checked_head(evidence, "subject", subject, plan["subject_commit"])
        encoder_source = subject / plan["subject_encoder_path"]
        if sha(encoder_source.read_bytes()) != plan["subject_encoder_sha256"]:
            raise ValueError("original Cauchy source differs")
        shutil.copytree(FREEZE, out / "frozen")
        shutil.copytree(HERE, out / "runner")
        source_paths = evidence.command("source-paths", ["git", "ls-files", "codex-rs/hepta-neuron",
            "codex-rs/hepta-types", "codex-rs/hepta-infer-core", "codex-rs/Cargo.toml", "codex-rs/Cargo.lock",
            "codex-rs/rust-toolchain.toml", "codex-rs/rustfmt.toml", "scripts", "justfile"], subject).decode().splitlines()
        before_source = {p: sha((subject / p).read_bytes()) for p in source_paths if (subject / p).is_file()}
        for path in before_source:
            destination = out / "SUBJECT_SOURCE" / path
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(subject / path, destination)
        save(out / "SOURCE.json", {"research_commit": os.environ["EXPECTED_SOURCE"], "research_tree": tree,
            "freeze_commit": FREEZE_COMMIT, "freeze_manifest_sha256": FREEZE_SHA,
            "subject_commit": plan["subject_commit"], "subject_tree": subject_tree, "files": before_source,
            "python": sys.version, "platform": platform.platform(), "cpu_count": os.cpu_count(),
            "cpu_affinity": sorted(os.sched_getaffinity(0)), "workflow_run": os.environ.get("GITHUB_RUN_ID"),
            "workflow_checkout_cpu": "not measured; checkout step wall durations are outside runner cost"})
        for name, argv in [("rustc", ["rustc", "-vV"]), ("cargo", ["cargo", "--version"]),
                           ("ld", ["ld", "--version"]), ("just", ["just", "--version"]),
                           ("nextest", ["cargo", "nextest", "--version"])]:
            evidence.command("tool-" + name, argv, subject)
        rustc = Path(evidence.command("rustc-path", ["rustup", "which", "rustc"], subject).decode().strip())
        save(out / "TOOL_EXECUTABLES.json", {str(p.resolve()): sha(p.resolve().read_bytes())
             for p in [rustc, Path(sys.executable), Path(shutil.which("ld"))]})
        evidence.command("research-format-preflight", ["just", "fmt", "--check", "--base", FREEZE_COMMIT], research / "codex-rs")
        if injected.exists():
            raise ValueError("probe injection path already exists")
        shutil.copyfile(HERE / injected.name, injected)
        cargo = subject / "codex-rs"
        evidence.command("probe-format-preflight", ["rustfmt", "--edition", "2024", "--check",
            "--config-path", cargo / "rustfmt.toml", injected], cargo)
        evidence.command("rust-build", ["cargo", "build", "--locked", "--release", "-p",
            "codex-hepta-neuron", "--example", "hia_cauchy_encoder_probe", "--target-dir", cargo / "target"],
            cargo, plan["budgets"]["build_timeout_seconds"])
        binary = cargo / "target/release/examples/hia_cauchy_encoder_probe"
        (out / "bin").mkdir()
        shutil.copyfile(binary, out / "bin" / binary.name)
        binary_sha = sha(binary.read_bytes())
        save(out / "RUST_BINARY.json", {"sha256": binary_sha, "bytes": binary.stat().st_size,
            "probe_sha256": sha(injected.read_bytes()), "original_encoder_sha256": plan["subject_encoder_sha256"]})
        upstream = out / "upstream"
        upstream.mkdir()
        evidence.command("hia-init", ["git", "init", "-q"], upstream)
        evidence.command("hia-origin", ["git", "remote", "add", "origin",
            "https://github.com/" + plan["compiler_repository"] + ".git"], upstream)
        evidence.command("hia-fetch", ["git", "fetch", "--depth=1", "--filter=blob:none",
            "origin", plan["compiler_revision"]], upstream, 120)
        evidence.command("hia-sparse-init", ["git", "sparse-checkout", "init", "--cone"], upstream)
        evidence.command("hia-sparse-set", ["git", "sparse-checkout", "set", "hepta", "docs"], upstream)
        evidence.command("hia-checkout", ["git", "checkout", "--detach", "FETCH_HEAD"], upstream, 120)
        checked_head(evidence, "hia", upstream, plan["compiler_revision"])
        shutil.copytree(upstream / "hepta", out / "HIA_SOURCE")
        hia_pins = {p.relative_to(upstream).as_posix(): sha(p.read_bytes())
            for p in sorted((upstream / "hepta").rglob("*.py"))}
        (out / "HIA_DOCS").mkdir()
        for name in ("HIA_CORE_LOWERING_ABI.json", "HIA_CORE_EMITTER_ABI.json",
                     "HIA_BYTE_WRAPPER_ABI.json", "HIA_MACHINE_OBJECT_ABI.json"):
            shutil.copyfile(upstream / "docs" / name, out / "HIA_DOCS" / name)
            hia_pins["docs/" + name] = sha((upstream / "docs" / name).read_bytes())
        save(out / "HIA_SOURCE_PINS.json", hia_pins)
        sys.path[:0] = [str(FREEZE), str(upstream)]
        import compile_cauchy as compiler
        import ingress
        from hepta.hia_program import verify_program
        from hepta.hia_program_native import build_program_machine
        from hepta.hia_agent_runner import run_native_batch
        unit_log = evidence.command("frozen-unit-controls", [sys.executable, "-B", "-m", "unittest", "-v", "test_ingress.py"], FREEZE)
        if b"Ran 3 tests" not in unit_log or any(("test_" + n).encode() not in unit_log for n in plan["unit_controls"]):
            raise ValueError("frozen unit control cardinality")
        before = usage()
        raw = (FREEZE / "encoder.json").read_bytes()
        encoder = ingress.admit_encoder(raw, plan["inputs"]["encoder"]["sha256"])
        prefix = json.loads((FREEZE / "TRAINING_PREFIX.json").read_bytes())
        if prefix["source_sha256"] != plan["inputs"]["original_training_sha256"]:
            raise ValueError("original training source identity")
        workload = batches(prefix, encoder, plan, ingress)
        save(out / "PREPARATION.json", {"cost": elapsed(before), "encoder": encoder.__dict__,
            "layout_sha256": ingress.LAYOUT_SHA256, "batches": workload})
        before = usage()
        build, link_commands = None, []
        signal.signal(signal.SIGALRM, lambda *_: (_ for _ in ()).throw(TimeoutError("frozen HIA build timeout")))
        signal.setitimer(signal.ITIMER_REAL, plan["budgets"]["build_timeout_seconds"])
        try:
            checked = verify_program(compiler.program())
            (out / "cauchy.core.json").write_bytes(checked.canonical_bytes)
            build = build_program_machine(checked, out / "cauchy.so", linker="ld",
                command_log=link_commands, foreign_buffer_exports=compiler.EXPORTS)
        finally:
            signal.setitimer(signal.ITIMER_REAL, 0)
            save(out / "HIA_BUILD.json", {"receipt": build, "commands": link_commands, "cost": elapsed(before)})
        artifact = (out / "cauchy.so").read_bytes()

        def rust_call(name, cases, phase, artifact_path=FREEZE / "encoder.json"):
            request = {"schema": "hepta.research.cauchy-owner-probe.v1", "warmup": phase["warmup"],
                       "repetitions": phase["repetitions"], "cases": cases}
            request_path, result_path = out / "rust" / (name + ".input.json"), out / "rust" / (name + ".result.json")
            save(request_path, request)
            if sha(binary.read_bytes()) != binary_sha:
                raise ValueError("Rust executable changed")
            evidence.command("rust-" + name, [sys.executable, "-B", HERE / "probe_exec.py", binary,
                artifact_path, request_path, result_path], cargo, plan["budgets"]["native_timeout_ms"] / 1000)
            document = json.loads(result_path.read_bytes())
            if document["request_sha256"] != sha(request_path.read_bytes()):
                raise ValueError("Rust request receipt changed")
            return document, request_path.read_bytes()

        observations, snapshots = [], {}
        counts = {"hia_first_calls": 0, "hia_warm_measured_calls": 0, "hia_warmup_calls": 0,
            "rust_measured_encoder_forwards": 0, "rust_warmup_encoder_forwards": 0,
            "rust_positive_forwards": 0, "hia_positive_forwards": 0, "cold_words": 0, "warm_words": 0}
        for name, cases in workload:
            preparation = usage()
            requests = [ingress.request(encoder, c["features_q24"]) for c in cases]
            pixels = b"".join(ingress.admit_input(encoder, request) for request in requests)
            save(out / "hia" / (name + ".admission.json"), {"cost": elapsed(preparation),
                "requests": requests, "packed_pixels_sha256": sha(pixels), "packed_pixels_bytes": len(pixels)})
            for phase in plan["phases"]:
                label = name + "-" + phase["name"]
                rust, request_raw = rust_call(label, cases, phase)
                features = check_rust(rust, request_raw, encoder, cases, phase, ingress)
                if name in snapshots and features != snapshots[name]:
                    raise ValueError("cold/warm Rust features differ")
                snapshots[name] = features
                preparation = usage()
                case = buffer_case(encoder.centers, pixels, encoder.scale, len(cases), features)
                save(out / "hia" / (label + ".case.json"), {"case": case, "cost": elapsed(preparation)})
                native, cost = native_call(run_native_batch, artifact, compiler.SIGNATURES, compiler.EXPORTS,
                    case, phase, out / "hia" / (label + ".result.json"))
                readback = usage()
                actual = native["captured_buffers"][2]["data"]
                observed = list(struct.unpack("<" + "q" * (len(actual) // 8), actual))
                if observed != [w for row in features for w in row]:
                    raise ValueError("full actual HIA feature words differ")
                native_features = [ingress.digest_vector(observed[i:i + 64], feature=True).hex()
                                   for i in range(0, len(observed), 64)]
                native_pixels = native["captured_buffers"][1]["data"]
                native_inputs = [ingress.digest_vector([v * ingress.GRID for v in native_pixels[i:i + 64]]).hex()
                                 for i in range(0, len(native_pixels), 64)]
                if native_features != [r["feature_digest"] for r in rust["result"]["records"][:len(cases)]] or native_inputs != [r["input_digest"] for r in requests]:
                    raise ValueError("native complete feature/input digest readback")
                observations.append({"batch": name, "phase": phase["name"], "native_cost": cost,
                    "ffi_ns": native["report"]["total_native_ns"], "rust": rust["result"],
                    "native_feature_digests": native_features, "native_input_digests": native_inputs,
                    "checked_readback_cost": elapsed(readback),
                    "encoder_digest": encoder.encoder_digest, "layout_sha256": ingress.LAYOUT_SHA256,
                    "core_sha256": sha(checked.canonical_bytes), "elf_sha256": sha(artifact)})
                counts["rust_measured_encoder_forwards"] += len(cases) * phase["repetitions"]
                counts["rust_warmup_encoder_forwards"] += len(cases) * phase["warmup"]
                counts["rust_positive_forwards"] += rust["result"]["driver_cost_total"]["forward_calls"]
                counts["hia_positive_forwards"] += len(cases) * (native["report"]["measured_calls"] + phase["warmup"])
                counts[phase["name"] + "_words"] += len(observed)
                counts["hia_first_calls" if phase["name"] == "cold" else "hia_warm_measured_calls"] += native["report"]["measured_calls"]
                counts["hia_warmup_calls"] += phase["warmup"]
        first = workload[0][1][0]["features_q24"]
        refusals = ingress_controls(encoder, first, plan, ingress)
        save(out / "INGRESS_REFUSALS.json", refusals)
        controls = native_controls(encoder, ingress.pixels(first))
        if [n for n, _ in controls] != plan["native_negatives"]:
            raise ValueError("native control identities")
        for name, case in controls:
            save(out / "controls" / (name + ".case.json"), case)
            result, _ = native_call(run_native_batch, artifact, compiler.SIGNATURES, compiler.EXPORTS,
                case, plan["phases"][0], out / "controls" / (name + ".result.json"))
            if name == "late_invalid_pixel" and result["captured_buffers"][2]["data"] != packed(snapshots["train-1"][0]) + bytes([165]) * 512:
                raise ValueError("late trap partial output differs")
        owner_cases = [{"id": n, "mode": n, "features_q24": first} for n in plan["rust_owner_negatives"]]
        owner, _ = rust_call("owner-refusals", owner_cases, plan["phases"][0])
        expected_errors = ["EncoderBindingMismatch", "GenerationMismatch", "InputDigestMismatch",
            "Driver(Rejected)", "Driver(Rejected)", "Driver(Rejected)", "Driver(Rejected)", "EmptyInput"]
        if (owner["result"]["status"] != "completed" or owner["result"]["encoder_digest"] != encoder.encoder_digest
                or owner["result"]["generation"] != 2
                or [r["id"] for r in owner["result"]["records"]] != plan["rust_owner_negatives"]
                or any(r["status"] != "refused" or r["mode"] != r["id"] for r in owner["result"]["records"])
                or [r.get("error") for r in owner["result"]["records"]] != expected_errors
                or owner["result"]["driver_cost_total"]["forward_calls"] != 0):
            raise ValueError("actual Rust owner refusal controls")
        artifacts = artifact_controls(raw, ingress)
        if [n for n, _ in artifacts] != plan["cold_artifact_refusals"]:
            raise ValueError("artifact control identities")
        for name, changed in artifacts:
            path = out / "controls" / (name + ".encoder.json")
            path.write_bytes(changed)
            try:
                ingress.admit_encoder(changed, sha(changed))
            except ValueError as error:
                save(out / "controls" / (name + ".ingress.json"), {"status": "refused", "error": str(error)})
            else:
                raise ValueError("artifact ingress accepted " + name)
            result, _ = rust_call(name, workload[0][1], plan["phases"][0], path)
            if (result["result"]["status"] != "artifact_refused" or result["result"]["records"]
                    or result["result"]["artifact_sha256"] != sha(changed)):
                raise ValueError("actual Rust canonical decoder accepted " + name)
        expected = plan["expected"]
        for key in list(counts)[:5]:
            if counts[key] != expected[key]:
                raise ValueError("frozen count " + key)
        if (counts["rust_positive_forwards"] != expected["all_positive_encoder_forwards_per_implementation"]
                or counts["hia_positive_forwards"] != expected["all_positive_encoder_forwards_per_implementation"]
                or counts["cold_words"] != expected["observed_feature_words_per_snapshot_phase"]
                or counts["warm_words"] != expected["observed_feature_words_per_snapshot_phase"]
                or counts["rust_positive_forwards"] * 64 != expected["all_positive_feature_words_per_implementation"]):
            raise ValueError("complete frozen forward/feature counts")
        save(out / "NUMERICAL_RESULT.json", {"status": "passed", "counts": counts, "observations": observations,
            "cost_before_repository_gates": elapsed(started), "cost_scope": plan["cost_scope"],
            "native_controls": plan["native_negatives"], "owner_controls": plan["rust_owner_negatives"],
            "artifact_controls": plan["cold_artifact_refusals"], "authority": "DENY_ALL"})
        if injected.read_bytes() != (HERE / injected.name).read_bytes():
            raise ValueError("injected probe changed")
        injected.unlink()
        evidence.command("original-crate-tests", ["just", "test", "-p", "codex-hepta-neuron", "--locked", "--retries", "0"], cargo)
        evidence.command("scoped-fix", ["just", "fix", "-p", "codex-hepta-neuron"], cargo)
        evidence.command("final-format", ["just", "fmt", "--base", plan["subject_commit"]], cargo)
        evidence.command("research-final-format", ["just", "fmt", "--base", FREEZE_COMMIT], research / "codex-rs")
        checked_head(evidence, "subject-final", subject, plan["subject_commit"])
        after_source = {p: sha((subject / p).read_bytes()) for p in before_source}
        save(out / "SOURCE_AFTER.json", after_source)
        if after_source != before_source or sha(binary.read_bytes()) != binary_sha:
            raise ValueError("original source or measured executable changed")
        checked_head(evidence, "research-final", research, os.environ["EXPECTED_SOURCE"])
        checked_head(evidence, "hia-final", upstream, plan["compiler_revision"])
        save(out / "RESULT.json", {"status": "passed", "counts": counts, "cost": elapsed(started),
            "training": False, "final_source_read": False, "final_scoring": False, "head_evaluated": False,
            "bp_replacement": False, "statistical_speedup": False, "authority": "DENY_ALL"})
    except BaseException as error:
        save(out / "FAILURE.json", {"error": str(error), "type": type(error).__name__,
            "traceback": traceback.format_exc(), "counts_completed": counts, "cost": elapsed(started)})
        raise
    finally:
        try:
            evidence.command("final-source-diff", ["git", "diff", "--binary"], subject)
            evidence.command("final-research-diff", ["git", "diff", "--binary"], research)
        finally:
            evidence.finalize()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--subject", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    run(parser.parse_args())
