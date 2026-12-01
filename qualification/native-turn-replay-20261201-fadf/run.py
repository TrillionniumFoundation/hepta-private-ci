"""Qualify the exact unified native Cell/observation/Replay source on Unix."""

import argparse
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

from report import checked_pins, original_report, require

HERE = Path(__file__).resolve().parent
PRODUCT = "e978f1f51a70073cf0c6a3fce5f545b6014031bd"
FORMAT_BASE = "343cbf11238db2a320bbbe7f34df92bd3614bf98"
TMP_COMMIT = "ab037520e7eec04f6fbb6e457dcd866f832194a4"
TMP_PINS = {
    "short_tmp.py": "4433971929bad54a6961bc064fc8914d21e2e3a12ee8d0242bc8b333c5307845",
    "test_short_tmp.py": "fc1a9c7b8d36bb708cde15378d64c6944bb76a6aefae7028c8110415b45908a3",
}
PACKAGES = {
    "codex-hepta-neuron": "codex-rs/hepta-neuron",
    "codex-hepta-agentd": "codex-rs/hepta-agentd",
    "codex-skills-extension": "codex-rs/ext/skills",
    "codex-utils-pty": "codex-rs/utils/pty",
    "codex-http-client": "codex-rs/http-client",
    "codex-hepta-infer-worker-host": "codex-rs/hepta-infer-worker-host",
    "codex-hepta-memory": "codex-rs/hepta-memory",
}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def run(args):
    repo = HERE.parents[1]
    original_path = repo / "qualification/native-cell-integration-20261201/run_ci.py"
    require(sha(original_path.read_bytes()) ==
            "45c1818501555979749acadb3c967ad751cbe91d3e894e08230442381cb2aad0",
            "original qualification helper changed")
    original = load(original_path, "original_cell_qualification")
    output = args.output.resolve()
    require(not output.is_relative_to(repo), "evidence must be outside source")
    output.mkdir(parents=True, exist_ok=False)
    logs = output / "logs"
    logs.mkdir()
    commands, tmp = [], None
    tick, status = time.perf_counter(), "incomplete"

    def command(name, argv, cwd=None):
        before = resource.getrusage(resource.RUSAGE_CHILDREN)
        began = time.perf_counter()
        with (logs / (name + ".log")).open("xb") as stream:
            code = original.run_process(argv, cwd or repo / "codex-rs", stream, 2700)
        after = resource.getrusage(resource.RUSAGE_CHILDREN)
        record = dict(name=name, argv=[str(v) for v in argv], exit_code=code,
                      wall_seconds=time.perf_counter() - began,
                      child_cpu_seconds=after.ru_utime + after.ru_stime
                      - before.ru_utime - before.ru_stime)
        commands.append(record)
        original.save(logs / (name + ".json"), record)
        print(json.dumps(record), flush=True)
        print((logs / (name + ".log")).read_text(errors="replace")[-16000:], flush=True)
        return code

    try:
        head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=repo, text=True).strip()
        require(head == os.environ["EXPECTED_SOURCE"], "unexpected qualifier head")
        require(not subprocess.check_output(["git", "status", "--porcelain"], cwd=repo),
                "initial source is dirty")
        require(subprocess.run(["git", "merge-base", "--is-ancestor", PRODUCT, "HEAD"],
                               cwd=repo).returncode == 0, "missing exact product ancestor")
        # This stage may add reporting configuration but cannot edit product Rust.
        product_delta = subprocess.check_output(
            ["git", "diff", "--name-only", PRODUCT, "HEAD", "--", "codex-rs"],
            cwd=repo, text=True).splitlines()
        require(set(product_delta) <= {"codex-rs/.config/nextest.toml"},
                "qualification changed the frozen product")
        pins = checked_pins(repo, HERE / "SOURCE_PINS.json", sha)
        helper_root = args.tmp_helper.resolve().parent
        for name, expected in TMP_PINS.items():
            raw = (helper_root / name).read_bytes()
            require(sha(raw) == expected, "owned temporary helper changed")
            (output / name).write_bytes(raw)
        helper_repo = helper_root.parents[1]
        require(subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=helper_repo,
                                        text=True).strip() == TMP_COMMIT,
                "owned temporary helper source identity")
        controls = args.controls_log.read_bytes()
        require(b"Ran 8 tests" in controls and controls.rstrip().endswith(b"OK"),
                "original temporary-root controls did not complete")
        (output / "TEMP_CONTROLS.log").write_bytes(controls)
        paths = subprocess.check_output([
            "git", "ls-files", "AGENTS.md", "justfile", "scripts/just-shell.py",
            "scripts/run-nextest.py", "scripts/format.py", "codex-rs/Cargo.toml",
            "codex-rs/Cargo.lock", "MODULE.bazel", "MODULE.bazel.lock",
            "codex-rs/.config/nextest.toml", "codex-rs/rust-toolchain.toml",
            *PACKAGES.values(), str(HERE.relative_to(repo)),
            ".github/workflows/hepta-native-turn-replay-qualification.yml",
            "qualification/native-cell-integration-20261201/run_ci.py",
        ], cwd=repo, text=True).splitlines()
        original.save(output / "SOURCE.json", dict(
            commit=head, tree=subprocess.check_output(["git", "rev-parse", "HEAD^{tree}"],
                                                       cwd=repo, text=True).strip(),
            product_source=PRODUCT, format_base=FORMAT_BASE,
            files={p: sha((repo / p).read_bytes()) for p in paths if (repo / p).is_file()},
            packages=PACKAGES, platform=platform.platform(), python=sys.version,
            original_command_timeout_seconds=2700, retries=0, test_threads=2,
            temporary_root_scope="Explicit canonical private short TMP fixture only; "
                                 "no default long-path production claim.",
            source_pins=pins, temporary_helper_commit=TMP_COMMIT,
        ))
        tmp = load(args.tmp_helper.resolve(), "qualified_owned_tmp").OwnedTempRoot()
        with tmp:
            require(command("preflight-format", ["just", "fmt", "--check", "--base",
                                                 FORMAT_BASE]) == 0, "source format preflight")
            require(command("fixture-binaries", [
                "cargo", "build", "--locked", "-p", "codex-cli", "--bin", "codex",
                "-p", "codex-hepta-infer-worker-host", "--bin", "test_final_use_issuer",
            ]) == 0, "source-built fixture binaries")
            metadata_path = output / "CARGO_METADATA.json"
            # Keep Cargo warnings in the complete command log; JSON is stdout only.
            metadata_capture = (
                "import subprocess,sys; "
                "f=open(sys.argv[1],'xb'); "
                "sys.exit(subprocess.call(sys.argv[2:],stdout=f))"
            )
            require(command("cargo-metadata", [sys.executable, "-c", metadata_capture,
                    str(metadata_path), "cargo", "metadata", "--locked", "--no-deps",
                    "--format-version=1"]) == 0, "Cargo metadata")
            metadata = json.loads(metadata_path.read_bytes())
            target = Path(metadata["target_directory"])
            binaries = {name: target / "debug" / name for name in ["codex", "test_final_use_issuer"]}
            identities = {}
            for name, path in binaries.items():
                require(path.is_file(), "source-built binary absent: " + name)
                identities[name] = dict(path=str(path), bytes=path.stat().st_size,
                                        sha256=sha(path.read_bytes()))
            original.save(output / "FIXTURE_BINARIES.json", identities)
            os.environ["HEPTA_COGNITIVE_TEST_CODEX_EXE"] = str(binaries["codex"])
            junit = repo / "codex-rs/target/nextest/local/junit.xml"
            require(not junit.exists(), "stale local-profile JUnit report")
            selectors = [value for package in PACKAGES for value in ("-p", package)]
            code = command("all-seven-original-packages", [
                "just", "test", "--locked", *selectors, "--test-threads", "2", "--retries", "0",
            ])
            if junit.is_file():
                shutil.copyfile(junit, output / "ORIGINAL.junit.xml")
            require(code == 0, "complete original package command failed")
            report = original_report(output / "ORIGINAL.junit.xml",
                (logs / "all-seven-original-packages.log").read_text(errors="replace"), PACKAGES)
            original.save(output / "ORIGINAL_TEST_RESULT.json", report)
            require(command("scoped-fix", ["just", "fix", *selectors]) == 0, "scoped fix")
            require(command("final-format", ["just", "fmt", "--base", FORMAT_BASE]) == 0,
                    "final format")
            require(command("diff-check", ["git", "diff", "--check"]) == 0, "diff check")
            require(not original.changed_sources(repo), "post-tool source changed; retain and review")
            for name, path in binaries.items():
                require(sha(path.read_bytes()) == identities[name]["sha256"],
                        "fixture executable changed after measured tests")
        require(tmp.cleaned and not tmp.path.exists() and tmp.cleanup_error is None,
                "owned temporary root did not clean")
        original.save(output / "QUALIFICATION.json", dict(
            status="passed", required_native_cases=report["required"], counts=report["counts"],
            complete_packages=list(PACKAGES), tests_after_fix_or_fmt=False,
            provider_scope="Controlled HTTP-SSE responses, real source-built native path and owner Memory",
            owner_actions="Explicit fixture-owner actions, not external user consent evidence",
            semantic_encoder_adapter=False, teacher_correctness=False, training=False,
            cold_rehydrate=False, adoption=False, reward=False, authority="DENY_ALL",
        ))
        status = "completed"
    finally:
        primary = sys.exc_info()
        try:
            if tmp is not None:
                original.save(output / "TEMP_ROOT.json", dict(
                    created=tmp.created, parent=tmp.parent, cleaned=tmp.cleaned,
                    root_exists=tmp.path.exists(), cleanup_error=tmp.cleanup_error))
        except Exception as error:
            print("TEMP_EVIDENCE_ERROR " + repr(error), file=sys.stderr)
            if primary[0] is None:
                raise
        finally:
            original.seal_evidence(repo, output, status, commands, tick,
                scope="Seven complete original packages plus source-built CLI physical fixture. "
                      "The five required native cases must each pass exactly once. No filters, "
                      "zero retries, two threads, unchanged original per-test deadlines. "
                      "Waited child CPU and wrapper wall exclude checkout/tool setup and are not "
                      "billable useful-learning or performance evidence.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--tmp-helper", type=Path, required=True)
    parser.add_argument("--controls-log", type=Path, required=True)
    run(parser.parse_args())
