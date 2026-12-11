"""Qualify the original seven packages plus the complete inference core package."""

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

HERE = Path(__file__).resolve().parent
HELPER_ROOT = HERE.parent / "dev-native-owner-worker-native-e3-20261201-fadf"
HELPER_SHA256 = {
    "report.py": "f74645cbb3570a61bb0af96332c4a59c5e5b436e80a9face42e6ca7cf0845f17",
    "bindings.py": "892bd51fa174bd4c8d9d572898649576e0a4f37a23d03f953b666c1c5ed91426",
    "report_controls.py": "8caa8bdda48a89fbb163c24ca2b71ce58fa85b9d889c82b71971a85930f38ae1",
}
for helper_name, helper_sha in HELPER_SHA256.items():
    helper_path = HELPER_ROOT / helper_name
    if helper_path.is_symlink() or hashlib.sha256(helper_path.read_bytes()).hexdigest() != helper_sha:
        raise ValueError("fixed epoch-3 qualification helper differs: " + helper_name)
for module_name in ("report", "bindings"):
    if module_name in sys.modules:
        raise ValueError("qualification helper was already imported: " + module_name)
for module_name in ("report", "bindings"):
    module_path = HELPER_ROOT / (module_name + ".py")
    module_spec = importlib.util.spec_from_file_location(module_name, module_path)
    if module_spec is None or module_spec.loader is None:
        raise ValueError("fixed qualification helper cannot load: " + module_name)
    module = importlib.util.module_from_spec(module_spec)
    sys.modules[module_name] = module
    module_spec.loader.exec_module(module)
    if sys.modules.get(module_name) is not module or Path(module.__file__).resolve() != module_path.resolve():
        raise ValueError("qualification helper import identity differs: " + module_name)

from report import (NATIVE_PARENT, check_explicit_parents, checked_pins, explicit_report,
                    inventory_report, original_report, require)
from bindings import bind_all

INPUTS = json.loads((HERE / "INPUTS.json").read_bytes())
PRODUCT = INPUTS["product_source"]
FORMAT_BASE = INPUTS["format_base"]
TMP_COMMIT = "ab037520e7eec04f6fbb6e457dcd866f832194a4"
TMP_PINS = {
    "short_tmp.py": "4433971929bad54a6961bc064fc8914d21e2e3a12ee8d0242bc8b333c5307845",
    "test_short_tmp.py": "fc1a9c7b8d36bb708cde15378d64c6944bb76a6aefae7028c8110415b45908a3",
}
PACKAGES = INPUTS["packages"]
ORIGINAL_PACKAGES = {
    "codex-hepta-neuron": "codex-rs/hepta-neuron",
    "codex-hepta-agentd": "codex-rs/hepta-agentd",
    "codex-skills-extension": "codex-rs/ext/skills",
    "codex-utils-pty": "codex-rs/utils/pty",
    "codex-http-client": "codex-rs/http-client",
    "codex-hepta-infer-worker-host": "codex-rs/hepta-infer-worker-host",
    "codex-hepta-memory": "codex-rs/hepta-memory",
}
EXPECTED_PACKAGES = {**ORIGINAL_PACKAGES, "codex-hepta-infer-core": "codex-rs/hepta-infer-core"}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def file_digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def run(args):
    require(os.environ.get("GITHUB_RUN_ATTEMPT") == "1"
            and os.environ.get("GITHUB_EVENT_NAME") == "pull_request",
            "only the first reviewed pull-request qualification attempt is allowed")
    require(INPUTS["schema"] == "hepta.dev-native-owner-worker-qualification.v2"
            and INPUTS["frozen"] is True, "qualification inputs are not frozen")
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

    def command(name, argv, cwd=None, environment=None):
        original.save(logs / (name + ".intent.json"), dict(
            name=name, argv=[str(v) for v in argv], cwd=str(cwd or repo / "codex-rs"),
            completion="unknown until result", environment_overrides=environment or {}))
        before = resource.getrusage(resource.RUSAGE_CHILDREN)
        began = time.perf_counter()
        environment = environment or {}
        previous = {name: os.environ.get(name) for name in environment}
        try:
            os.environ.update(environment)
            with (logs / (name + ".log")).open("xb") as stream:
                code = original.run_process(argv, cwd or repo / "codex-rs", stream, 2700)
        finally:
            for env_name, value in previous.items():
                if value is None:
                    os.environ.pop(env_name, None)
                else:
                    os.environ[env_name] = value
        after = resource.getrusage(resource.RUSAGE_CHILDREN)
        record = dict(name=name, argv=[str(v) for v in argv], exit_code=code,
                      environment_overrides=environment,
                      wall_seconds=time.perf_counter() - began,
                      child_cpu_seconds=after.ru_utime + after.ru_stime
                      - before.ru_utime - before.ru_stime)
        commands.append(record)
        original.save(logs / (name + ".json"), record)
        print(json.dumps(record), flush=True)
        print((logs / (name + ".log")).read_text(errors="replace")[-16000:], flush=True)
        return code

    def snapshot(label, binaries, expected=None):
        rows = {}
        for name, path in binaries.items():
            try:
                rows[name] = dict(path=str(path), bytes=path.stat().st_size,
                                  sha256=file_digest(path))
            except OSError as error:
                rows[name] = dict(path=str(path), error=type(error).__name__)
        original.save(output / (label + ".json"), rows)
        require(all("sha256" in row for row in rows.values()),
                "fixture binary snapshot failed: " + label)
        if expected is not None:
            for name, row in rows.items():
                require(row["sha256"] == expected[name]["sha256"]
                        and row["bytes"] == expected[name]["bytes"],
                        "fixture executable changed at " + label + ": " + name)
        return rows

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
        require(pins["product_source"] == PRODUCT, "source pin document product differs")
        require(pins["format_base"] == FORMAT_BASE, "source pin document format base differs")
        require(PACKAGES == EXPECTED_PACKAGES and len(INPUTS["explicit_parents"]) == 4,
                "frozen package or explicit-parent scope differs")
        check_explicit_parents(INPUTS["explicit_parents"])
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
        report_controls = args.report_controls_log.read_bytes()
        reported = json.loads(report_controls)
        require(reported == dict(status="PASS", pure_controls=39, native_test_executions=0,
                                 owner_executions=0, model_executions=0, http_requests=0),
                "pure report controls did not complete")
        (output / "REPORT_CONTROLS.log").write_bytes(report_controls)
        core_controls = args.core_scope_controls_log.read_bytes()
        require(json.loads(core_controls) == dict(status="PASS", pure_controls=17,
            inputs_sha256=sha((HERE / "INPUTS.json").read_bytes()), native_test_executions=0,
            owner_executions=0, model_executions=0, http_requests=0),
            "eight-package scope controls did not complete for these exact inputs")
        (output / "CORE_SCOPE_CONTROLS.log").write_bytes(core_controls)
        paths = subprocess.check_output([
            "git", "ls-files", "AGENTS.md", "justfile", "scripts/just-shell.py",
            "scripts/run-nextest.py", "scripts/format.py", "codex-rs/Cargo.toml",
            "codex-rs/.cargo/config.toml",
            "codex-rs/Cargo.lock", "MODULE.bazel", "MODULE.bazel.lock",
            "codex-rs/.config/nextest.toml", "codex-rs/rust-toolchain.toml",
            "codex-rs/rustfmt.toml", "codex-rs/hepta-agent-protocol",
            *PACKAGES.values(), str(HERE.relative_to(repo)),
            ".github/workflows/hepta-dev-native-owner-worker-native-e2.yml",
            "qualification/native-cell-integration-20261201/run_ci.py",
        ], cwd=repo, text=True).splitlines()
        paths = sorted(set(paths) | set(pins["files"]))
        original.save(output / "SOURCE.json", dict(
            commit=head, tree=subprocess.check_output(["git", "rev-parse", "HEAD^{tree}"],
                                                       cwd=repo, text=True).strip(),
            product_source=PRODUCT, format_base=FORMAT_BASE,
            files={p: sha((repo / p).read_bytes()) for p in paths if (repo / p).is_file()},
            packages=PACKAGES, platform=platform.platform(), python=sys.version,
            original_command_timeout_seconds=2700, retries=0, test_threads=2,
            binary_freeze_phase="After the complete eight-package inventory build; before every native test",
            fixture_binary_byte_retention="Frozen issuer bytes retained up to the original 4MiB bound; every test executable and six production executables retain hashes and sizes. Other executable bytes are not archived.",
            nextest_metadata_reference="nextest-rs/nextest@26ebeda79b9ae1d008cf64ddb01984bcaa6e1239",
            temporary_root_scope="Explicit canonical private short TMP fixture only; "
                                 "no default long-path production claim.",
            source_pins=pins, temporary_helper_commit=TMP_COMMIT,
        ))
        for path in paths:
            source = repo / path
            if source.is_file():
                require(not source.is_symlink(), "selected source is a symlink: " + path)
                target_copy = output / "SOURCE_BEFORE" / path
                target_copy.parent.mkdir(parents=True, exist_ok=True)
                with target_copy.open("xb") as stream:
                    stream.write(source.read_bytes())
        tmp = load(args.tmp_helper.resolve(), "qualified_owned_tmp").OwnedTempRoot()
        with tmp:
            require(command("preflight-format", ["just", "fmt", "--check", "--base",
                                                 FORMAT_BASE]) == 0, "source format preflight")
            require(command("fixture-binaries", [
                "cargo", "build", "--locked", "-p", "codex-cli", "--bin", "codex",
                "-p", "codex-hepta-agentd", "--bin", "codex-hepta-agentd",
                "--bin", "hepta-agentd-browser", "--bin", "hepta-dev-memory-owner",
                "-p", "codex-hepta-infer-worker-host", "--bin", "test_final_use_issuer",
                "--bin", "hepta-infer-worker",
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
            binaries = {name: target / "debug" / name for name in
                        ["codex", "codex-hepta-agentd", "hepta-agentd-browser", "hepta-dev-memory-owner",
                         "test_final_use_issuer", "hepta-infer-worker"]}
            snapshot("INITIAL_FIXTURE_BINARIES", binaries)
            os.environ["HEPTA_COGNITIVE_TEST_CODEX_EXE"] = str(binaries["codex"])
            junit = repo / "codex-rs/target/nextest/local/junit.xml"
            require(not junit.exists(), "stale local-profile JUnit report")
            selectors = [value for package in PACKAGES for value in ("-p", package)]
            build_environment = dict(CODEX_REPO_ROOT=str(repo),
                JUST_SHELL=str(repo / "scripts/just-shell.py"),
                NEXTEST_PROFILE="local", RUST_MIN_STACK="8388608")
            binary_list = output / "NEXTEST_INVENTORY.json"
            # Build the original seven plus complete core and enumerate every test harness. No tests run here.
            require(command("complete-test-inventory", [
                sys.executable, "-c", metadata_capture, str(binary_list),
                "cargo", "nextest", "list", "--locked", *selectors,
                "--cargo-metadata", str(metadata_path),
                "--message-format", "json",
            ], environment=build_environment) == 0, "complete original test inventory")
            require(not junit.exists(), "test report appeared during inventory preparation")
            inventory_report(binary_list, INPUTS)
            binding = bind_all(repo, metadata, binary_list, target, binaries, INPUTS)
            original.save(output / "NEXTEST_EXECUTABLE_BINDINGS.json", dict(
                metadata_sha256=file_digest(binary_list), **binding))
            identities = snapshot("FIXTURE_BINARIES", binaries)
            require(identities["test_final_use_issuer"]["bytes"] <= 4 * 1024 * 1024,
                    "retained issuer exceeds original artifact bound")
            retained = output / "FROZEN_test_final_use_issuer.bin"
            with binaries["test_final_use_issuer"].open("rb") as incoming, retained.open("xb") as outgoing:
                shutil.copyfileobj(incoming, outgoing)
            require(file_digest(retained) == identities["test_final_use_issuer"]["sha256"],
                    "retained issuer differs from actual test freeze")
            code = command("complete-eight-original-and-core-packages", [
                "just", "test", "--locked", *selectors, "--test-threads", "2", "--retries", "0",
            ])
            if junit.is_file():
                shutil.copyfile(junit, output / "ORIGINAL.junit.xml")
            snapshot("AFTER_NATIVE_TESTS", binaries, identities)
            require(code == 0, "complete original package command failed")
            report = original_report(output / "ORIGINAL.junit.xml",
                (logs / "complete-eight-original-and-core-packages.log").read_text(errors="replace"), binary_list, INPUTS)
            original.save(output / "ORIGINAL_TEST_RESULT.json", report)
            explicit_results = []
            environment = {"CARGO_BIN_EXE_" + name: str(binaries[name]) for name in
                ["codex-hepta-agentd", "hepta-agentd-browser", "hepta-dev-memory-owner",
                 "test_final_use_issuer", "hepta-infer-worker"]}
            environment["RUST_MIN_STACK"] = "8388608"
            for index, entry in enumerate(binding["explicit"]):
                profile = entry["profile"]
                name = "explicit-parent-" + str(index)
                parent_argv = [entry["binary_path"], "--exact", profile["case"],
                               "--ignored", "--nocapture"]
                if (profile["binary_id"], profile["case"]) == NATIVE_PARENT:
                    # Keep the single case's JSON and libtest result on separate lines.
                    parent_argv.extend(["--test-threads", "2"])
                code = command(name, parent_argv, cwd=Path(entry["cwd"]), environment=environment)
                snapshot("AFTER_EXPLICIT_PARENT_" + str(index), binaries, identities)
                require(code == 0, "explicit same-binary parent failed: " + profile["case"])
                result = explicit_report((logs / (name + ".log")).read_text(errors="replace"), profile)
                explicit_results.append(result)
                original.save(output / ("EXPLICIT_PARENT_" + str(index) + ".json"), result)
            native_results = [row["native_fixture"] for row in explicit_results
                              if (row["binary_id"], row["case"]) == NATIVE_PARENT]
            require(len(native_results) == 1 and
                    native_results[0]["live_worker_owner_combination"] is True,
                    "exact controlled Worker/owner physical result absent")
            fix_code = command("scoped-fix", ["just", "fix", *selectors])
            snapshot("AFTER_SCOPED_FIX", binaries, identities)
            require(fix_code == 0, "scoped fix")
            format_code = command("final-format", ["just", "fmt", "--base", FORMAT_BASE])
            snapshot("AFTER_FINAL_FORMAT", binaries, identities)
            require(format_code == 0, "final format")
            require(command("diff-check", ["git", "diff", "--check"]) == 0, "diff check")
            require(not original.changed_sources(repo), "post-tool source changed; retain and review")
        require(tmp.cleaned and not tmp.path.exists() and tmp.cleanup_error is None,
                "owned temporary root did not clean")
        original.save(output / "QUALIFICATION.json", dict(
            status="passed", required_native_cases=report["required"], counts=report["counts"],
            complete_packages=list(PACKAGES), tests_after_fix_or_fmt=False,
            fixture_binary_identity_stable_after_freeze=True,
            freeze_after_same_scope_build_before_native_tests=True,
            original_prebuild_identities_retained=True, full_inventory_gate=True,
            provider_scope="Controlled provider output with actual Worker/Agentd/App Server CLI and separately owned Provisional Memory, plus the original synthetic owner/Agentd fixtures",
            owner_actions="Actual separate owner Unix Bootstrap/Begin/Check/Ack/revoke and Provisional Memory writes, including one controlled live Worker record and cold reopen",
            explicit_parent_results=explicit_results,
            memory_rpc=True, memory_mutation=True, cross_uid_process_test=True,
            semantic_encoder_adapter=False, teacher_correctness=False, training=False,
            cold_store_reopen=True,
            live_worker_owner_combination=native_results[0]["live_worker_owner_combination"],
            external_user_trajectory=False, verified_replay=False, physical_cost_meter=False,
            adoption=False, reward=False, authority="DENY_ALL",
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
                scope="Original seven complete packages plus the complete inference core, followed by four exact same-binary privileged parents. "
                      "Every active inventory case must pass once; all original and explicit privileged ignored identities retained. No filters on complete packages, "
                      "zero retries, two threads, unchanged original per-test deadlines. "
                      "Waited child CPU and wrapper wall exclude checkout/tool setup and are not "
                      "billable useful-learning or performance evidence.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--tmp-helper", type=Path, required=True)
    parser.add_argument("--controls-log", type=Path, required=True)
    parser.add_argument("--report-controls-log", type=Path, required=True)
    parser.add_argument("--core-scope-controls-log", type=Path, required=True)
    run(parser.parse_args())
