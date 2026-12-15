#!/usr/bin/env python3
"""Produce reviewable CI source and native evidence; never publish Git refs."""

import argparse
import gzip
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import signal
import stat
import subprocess
import sys
import time
import xml.etree.ElementTree as ET

TOOL_PATHS = {
    ".github/workflows/rust-consolidation-candidate.yml",
    ".github/scripts/rust_consolidation_candidate.py",
    ".github/scripts/rust_consolidation_inventory.py",
    ".github/scripts/rust_consolidation_inventory_inputs.json",
}
PACKAGES = (
    "codex-hepta-agentd",
    "codex-hepta-neuron",
    "codex-hepta-intelligence-eval",
    "codex-uds",
)


def digest(path: Path) -> str:
    value = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            value.update(chunk)
    return value.hexdigest()


def write_json(path: Path, value: object) -> None:
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    temporary.replace(path)


class Evidence:
    def __init__(self, checkout: Path, out: Path, seconds: int = 9000):
        self.root = checkout.resolve()
        self.out = out.resolve()
        self.out.mkdir(parents=True, exist_ok=True)
        if self.out.is_relative_to(self.root):
            raise ValueError("evidence must remain outside the checkout")
        self.index = self.out.with_name(self.out.name + "-source-index")
        self.started = time.monotonic()
        self.budget = seconds
        self.summary = {"schema": "rust-consolidation-candidate.v1", "commands": []}
        summary = self.out / "summary.json"
        if summary.is_file():
            self.summary = json.loads(summary.read_text(encoding="utf-8"))

    def git(self, *args: str, index: bool = False) -> bytes:
        env = os.environ.copy()
        env.update({"GIT_OPTIONAL_LOCKS": "0", "GIT_NO_REPLACE_OBJECTS": "1"})
        if index:
            env["GIT_INDEX_FILE"] = str(self.index)
        return subprocess.check_output(
            ["git", "-c", "core.autocrlf=false", *args], cwd=self.root, env=env
        )

    def save(self) -> None:
        write_json(self.out / "summary.json", self.summary)

    def tree(self) -> str:
        self.git("read-tree", "HEAD", index=True)
        self.git("add", "-u", "--", index=True)
        return self.git("write-tree", index=True).decode().strip()

    def snapshot(self, label: str) -> dict:
        tree = self.tree()
        count = total = 0
        manifest = self.out / (label + ".inputs.jsonl.gz")
        with manifest.open("wb") as raw, gzip.GzipFile(
            filename="", fileobj=raw, mode="wb", mtime=0
        ) as output:
            entries = self.git("ls-files", "--stage", "-z", index=True).split(b"\0")
            for item in entries:
                if not item:
                    continue
                prefix, name = item.split(b"\t", 1)
                mode, expected, stage = prefix.decode().split()
                relative = name.decode("utf-8")
                path = self.root / relative
                if stage != "0" or mode == "160000":
                    raise ValueError("unmerged index or gitlink cannot qualify tracked bytes")
                info = path.lstat()
                if stat.S_ISLNK(info.st_mode):
                    data = os.fsencode(os.readlink(path))
                    raw_hash = hashlib.sha256(data).hexdigest()
                    blob = hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()
                    size = len(data)
                else:
                    if not stat.S_ISREG(info.st_mode) or not path.resolve().is_relative_to(self.root):
                        raise ValueError("tracked input is not an in-checkout regular file: " + relative)
                    size = info.st_size
                    sha = hashlib.sha256()
                    git_hash = hashlib.sha1(b"blob " + str(size).encode() + b"\0")
                    with path.open("rb") as source:
                        for chunk in iter(lambda: source.read(1024 * 1024), b""):
                            sha.update(chunk)
                            git_hash.update(chunk)
                    raw_hash, blob = sha.hexdigest(), git_hash.hexdigest()
                if blob != expected:
                    raise ValueError("tracked raw bytes differ from candidate Git blob: " + relative)
                output.write((json.dumps({"path": relative, "mode": mode, "bytes": size,
                    "git_blob": blob, "sha256": raw_hash}, sort_keys=True) + "\n").encode())
                count += 1
                total += size
        untracked = [os.fsdecode(p) for p in self.git("ls-files", "--others", "--exclude-standard", "-z").split(b"\0") if p]
        record = {"head": self.git("rev-parse", "HEAD").decode().strip(),
            "head_tree": self.git("rev-parse", "HEAD^{tree}").decode().strip(),
            "worktree_tree": tree, "tracked_files": count, "tracked_bytes": total,
            "inputs_file": manifest.name, "inputs_sha256": digest(manifest),
            "untracked_nonignored": untracked}
        write_json(self.out / (label + ".source.json"), record)
        return record

    def run(self, label: str, command: list[str], *, cwd: Path | None = None,
            seconds: int = 1800, env_extra: dict | None = None, mutates: bool = False) -> int:
        before = self.tree()
        remaining = int(self.budget - (time.monotonic() - self.started))
        record = {"label": label, "argv": command, "cwd": str(cwd or self.root),
            "before_tree": before, "started_unix_ns": time.time_ns()}
        if remaining <= 30:
            record.update({"exit_code": None, "not_run": "overall evidence budget exhausted"})
            self.summary["commands"].append(record)
            self.save()
            return 124
        timeout = min(seconds, remaining - 15)
        env = os.environ.copy()
        env.update(env_extra or {})
        stdout = self.out / (label + ".stdout.log")
        stderr = self.out / (label + ".stderr.log")
        print("START", label, flush=True)
        start = time.monotonic()
        with stdout.open("wb") as out, stderr.open("wb") as err:
            options = {"start_new_session": True} if os.name != "nt" else {}
            process = subprocess.Popen(command, cwd=cwd or self.root, env=env,
                stdin=subprocess.DEVNULL, stdout=out, stderr=err, **options)
            try:
                result = process.wait(timeout=timeout)
            except subprocess.TimeoutExpired:
                if os.name == "nt":
                    subprocess.run(["taskkill", "/PID", str(process.pid), "/T", "/F"],
                        stdout=err, stderr=err, check=False)
                else:
                    os.killpg(process.pid, signal.SIGTERM)
                    try:
                        process.wait(timeout=10)
                    except subprocess.TimeoutExpired:
                        os.killpg(process.pid, signal.SIGKILL)
                process.wait()
                result = 124
                record["timed_out"] = True
        after = self.tree()
        record.update({"exit_code": result, "wall_seconds": time.monotonic() - start,
            "finished_unix_ns": time.time_ns(), "after_tree": after,
            "stdout": stdout.name, "stdout_sha256": digest(stdout),
            "stderr": stderr.name, "stderr_sha256": digest(stderr)})
        (self.out / (label + ".diff.patch")).write_bytes(self.git("diff", "--binary", before, after, "--"))
        record["process_exit_code"] = result
        if not mutates and before != after:
            record["input_mutation"] = True
            result = 125
        record["exit_code"] = result
        self.summary["commands"].append(record)
        self.save()
        print("END", label, "exit", result, flush=True)
        return result

    def export(self) -> dict:
        current = self.snapshot("final")
        head = current["head"]
        tree = current["worktree_tree"]
        patch = self.out / "candidate.patch"
        patch.write_bytes(self.git("diff", "--binary", head, tree, "--"))
        files = []
        for path in self.git("diff", "--name-only", "-z", head, tree, "--").split(b"\0"):
            if not path:
                continue
            relative = path.decode("utf-8")
            target = self.root / relative
            entry = {"path": relative, "deleted": not target.exists()}
            if target.is_file() and not target.is_symlink():
                content = target.read_bytes()
                entry.update({"bytes": len(content), "sha256": hashlib.sha256(content).hexdigest(),
                    "content": content.decode("utf-8")})
            files.append(entry)
        write_json(self.out / "candidate-files.json", files)
        result = {"checkout_head": head, "candidate_tree": tree,
            "patch": patch.name, "patch_sha256": digest(patch),
            "files": "candidate-files.json", "files_sha256": digest(self.out / "candidate-files.json"),
            "tracked_inputs_sha256": current["inputs_sha256"],
            "changes_require_review": bool(files), "final_source": current}
        write_json(self.out / "candidate-export.json", result)
        self.summary["export"] = result
        self.save()
        return result


def identity(evidence: Evidence, expected_source: str, format_base: str) -> None:
    for value in (expected_source, format_base, os.environ.get("GITHUB_SHA", "")):
        if not re.fullmatch(r"[0-9a-f]{40}", value):
            raise ValueError("source identities must be full commit SHA-1 values")
    head = evidence.git("rev-parse", "HEAD").decode().strip()
    if head != os.environ["GITHUB_SHA"]:
        raise ValueError("checkout HEAD differs from the workflow event")
    if os.environ.get("GITHUB_REF") != "refs/heads/integration/rust-next-reviewed-five-5ad999":
        raise ValueError("this workflow is restricted to the ordinary integration branch")
    evidence.git("cat-file", "-e", expected_source + "^{commit}")
    evidence.git("cat-file", "-e", format_base + "^{commit}")
    changed = {os.fsdecode(p) for p in evidence.git(
        "diff", "--name-only", "-z", expected_source, head, "--"
    ).split(b"\0") if p}
    if not changed.issubset(TOOL_PATHS):
        raise ValueError("workflow commit has unexpected product changes: " + repr(sorted(changed - TOOL_PATHS)))
    evidence.git("diff", "--cached", "--exit-code", "--")
    evidence.summary.update({"checkout_head": head, "expected_product_source": expected_source,
        "format_base": format_base, "current_runner_sha256": digest(Path(__file__)),
        "platform": sys.platform, "machine": os.environ.get("RUNNER_ARCH"),
        "run_id": os.environ.get("GITHUB_RUN_ID"), "run_attempt": os.environ.get("GITHUB_RUN_ATTEMPT"),
        "controls": {name: os.environ.get(name) for name in (
            "CARGO_BUILD_JOBS", "CARGO_INCREMENTAL", "CARGO_PROFILE_DEV_DEBUG",
            "CARGO_PROFILE_TEST_DEBUG", "CARGO_TARGET_DIR")},
        "requested_no_test_relaxation": True})
    evidence.summary.setdefault("initial_runner_sha256", digest(Path(__file__)))
    evidence.save()


def junit(evidence: Evidence, label: str, required: tuple[str, ...]) -> dict:
    source = evidence.root / "codex-rs/target/nextest/local/junit.xml"
    target = evidence.out / (label + ".junit.xml")
    if not source.is_file():
        raise ValueError(label + " did not produce original JUnit")
    shutil.copyfile(source, target)
    root = ET.parse(target).getroot()
    cases = []
    for case in root.iter("testcase"):
        skipped = case.find("skipped") is not None
        failed = case.find("failure") is not None or case.find("error") is not None
        cases.append({"name": case.get("name"), "classname": case.get("classname"),
            "time": case.get("time"), "skipped": skipped, "failed": failed,
            "retry_nodes": sum(len(case.findall(tag)) for tag in (
                "rerunFailure", "rerunError", "flakyFailure", "flakyError"))})
    passed = [item for item in cases if not item["skipped"] and not item["failed"]]
    missing = [name for name in required if not any((item["name"] or "").endswith(name) for item in passed)]
    command = next(row for row in reversed(evidence.summary["commands"]) if row["label"] == label)
    if not command["started_unix_ns"] <= source.stat().st_mtime_ns <= command["finished_unix_ns"]:
        raise ValueError(label + " JUnit timestamp is not from this command")
    record = {"file": target.name, "sha256": digest(target), "cases": cases,
        "passed": len(passed), "failed": sum(item["failed"] for item in cases),
        "skipped": sum(item["skipped"] for item in cases), "missing_required_passes": missing,
        "run_id": root.get("uuid"), "valid_pass": bool(passed) and not missing
        and not any(item["failed"] for item in cases) and command["exit_code"] == 0}
    evidence.summary.setdefault("junit", {})[label] = record
    evidence.save()
    return record


def native_test(evidence: Evidence, label: str, package: str,
                expression: str | None = None, required: tuple[str, ...] = (),
                extra_env: dict | None = None) -> bool:
    old = evidence.root / "codex-rs/target/nextest/local/junit.xml"
    if old.exists():
        old.unlink()
    command = ["just", "test", "-p", package, "--lib", "--locked", "--test-threads", "2",
        "--success-output", "final"]
    if expression:
        command.extend(["-E", expression])
    status = evidence.run(label, command, seconds=1800, env_extra=extra_env)
    try:
        receipt = junit(evidence, label, required)
    except (OSError, ValueError, ET.ParseError) as error:
        evidence.summary.setdefault("junit", {})[label] = {"valid_pass": False, "error": str(error)}
        evidence.save()
        return False
    return status == 0 and receipt["valid_pass"]


def codex_executable(evidence: Evidence) -> dict:
    metadata = json.loads((evidence.out / "cargo_metadata_locked.stdout.log").read_text(encoding="utf-8"))
    packages = [p for p in metadata["packages"] if p["name"] == "codex-cli"
        and Path(p["manifest_path"]).resolve() == evidence.root / "codex-rs/cli/Cargo.toml"]
    if len(packages) != 1:
        raise ValueError("metadata did not identify the actual workspace CLI")
    found = []
    for line in (evidence.out / "build_required_codex.stdout.log").read_text(encoding="utf-8").splitlines():
        try:
            value = json.loads(line)
        except json.JSONDecodeError:
            continue
        if value.get("reason") == "compiler-artifact" and value.get("package_id") == packages[0]["id"]:
            if value.get("target", {}).get("name") == "codex" and value.get("executable"):
                found.append(Path(value["executable"]).resolve())
    if len(set(found)) != 1:
        raise ValueError("actual source-built CLI artifact is missing or ambiguous")
    executable = found[0]
    target = Path(metadata["target_directory"]).resolve()
    if not executable.is_relative_to(target):
        raise ValueError("CLI output escaped the declared Cargo target directory")
    with executable.open("rb") as source:
        if source.read(4) != b"\x7fELF":
            raise ValueError("Linux CLI prerequisite is not an ELF executable")
    return {"path": str(executable), "sha256": digest(executable), "bytes": executable.stat().st_size,
        "package_id": packages[0]["id"], "source_tree": evidence.tree()}


def linux(evidence: Evidence, expected_source: str, format_base: str) -> bool:
    identity(evidence, expected_source, format_base)
    before = evidence.snapshot("before")
    evidence.summary["before"] = before
    nextest_config = evidence.root / "codex-rs/.config/nextest.toml"
    nextest_digest = digest(nextest_config)
    evidence.summary["original_nextest_config_sha256"] = nextest_digest
    if before["worktree_tree"] != before["head_tree"] or before["untracked_nonignored"]:
        raise ValueError("candidate checkout is not initially clean")
    evidence.save()
    cargo = evidence.root / "codex-rs"
    success = True
    phases = (
        ("versions_rust", ["rustc", "-Vv"], cargo, 60, False),
        ("versions_nextest", ["cargo", "nextest", "--version"], cargo, 60, False),
        ("versions_deny", ["cargo", "deny", "--version"], cargo, 60, False),
        ("format_initial", ["just", "fmt", "--base", format_base], evidence.root, 600, True),
        ("cargo_metadata_generate", ["cargo", "metadata", "--format-version=1"], cargo, 900, True),
        ("cargo_metadata_locked", ["cargo", "metadata", "--format-version=1", "--locked"], cargo, 900, False),
        ("cargo_deny", ["cargo", "deny", "--log-level", "warn", "--manifest-path", "./codex-rs/Cargo.toml",
            "--all-features", "check"], evidence.root, 1800, False),
        ("bazel_lock_update", ["just", "bazel-lock-update"], evidence.root, 1800, True),
        ("clippy_fix", ["just", "fix", *[arg for package in PACKAGES for arg in ("-p", package)],
            "--locked"], evidence.root, 3000, True),
        ("format_final", ["just", "fmt", "--base", format_base], evidence.root, 600, True),
        ("format_check", ["just", "fmt", "--base", format_base, "--check"], evidence.root, 600, False),
        ("bazel_lock_check", ["just", "bazel-lock-check"], evidence.root, 900, False),
    )
    for label, command, cwd, seconds, mutates in phases:
        success = (evidence.run(label, command, cwd=cwd, seconds=seconds, mutates=mutates, env_extra={"CARGO_NET_GIT_FETCH_WITH_CLI": "false"} if label == "cargo_deny" else None) == 0) and success
    if digest(nextest_config) != nextest_digest:
        raise ValueError("the original nextest retry/timeout configuration changed")
    prepared = evidence.snapshot("pre_native")
    evidence.summary["pre_native"] = prepared
    evidence.save()
    success = native_test(evidence, "native24_neuron", PACKAGES[1], "test(hcsn_native24_cyclic)") and success
    success = native_test(evidence, "ope_eval", PACKAGES[2], required=(
        "maximum_ess_requires_equal_original_propensity_ratios",
        "maximum_depth_ess_requires_equal_original_ratios_at_every_depth",
    )) and success
    success = native_test(evidence, "uds_linux", PACKAGES[3], required=(
        "regular_file_path_is_not_stale_socket_path", "bound_listener_path_is_stale_socket_path",
        "stopped_listener_path_can_be_cleaned_and_rebound",
    )) and success
    build = evidence.run("build_required_codex", ["cargo", "build", "--locked", "-p", "codex-cli",
        "--bin", "codex", "--message-format=json-render-diagnostics"], cwd=cargo, seconds=3600)
    runtime_env = None
    if build == 0:
        binary = codex_executable(evidence)
        evidence.summary["required_runtime_binary"] = binary
        evidence.save()
        runtime_env = {"CARGO_BIN_EXE_codex": binary["path"], "HEPTA_COGNITIVE_TEST_CODEX_EXE": binary["path"]}
        success = native_test(evidence, "native24_agentd", PACKAGES[0], "test(native24)", (
            "native24_research_cold_load_and_real_memory_revocation_destroy_the_resident",
            "native24_research_scope_payload_and_signed_selection_fail_closed",
            "native24_research_bootstrap_rejects_wrong_scope_and_workspace",
            "native24_unpublished_input_is_bounded_and_missing_authority_never_returns_a_model",
        ), runtime_env) and success
    else:
        success = False
        evidence.summary["native24_not_run"] = "required source-built Codex CLI did not complete"
    after = evidence.snapshot("post_native")
    stable = prepared["worktree_tree"] == after["worktree_tree"] and prepared["inputs_sha256"] == after["inputs_sha256"]
    if runtime_env:
        binary = evidence.summary["required_runtime_binary"]
        stable = stable and digest(Path(binary["path"])) == binary["sha256"]
    evidence.summary.update({"post_native": after, "native_inputs_unchanged": stable,
        "all_requested_commands_passed": success and stable, "native_tested_tree": prepared["worktree_tree"]})
    evidence.save()
    return success and stable


def windows(evidence: Evidence, expected_source: str, format_base: str, candidate: Path) -> bool:
    identity(evidence, expected_source, format_base)
    before = evidence.snapshot('before')
    if before['worktree_tree'] != before['head_tree'] or before['untracked_nonignored']:
        raise ValueError('Windows checkout is not initially clean')
    exported = json.loads((candidate / 'candidate-export.json').read_text(encoding='utf-8'))
    patch = candidate / 'candidate.patch'
    if exported['checkout_head'] != before['head'] or digest(patch) != exported['patch_sha256']:
        raise ValueError('candidate artifact is not bound to this checkout')
    if patch.stat().st_size:
        evidence.git('apply', '--check', str(patch))
        evidence.git('apply', '--binary', str(patch))
    if evidence.tree() != exported['candidate_tree']:
        raise ValueError('Windows candidate tree differs from Linux artifact')
    prepared = evidence.snapshot('pre_native')
    evidence.summary.update({'before': before, 'pre_native': prepared,
        'linux_candidate_tree': exported['candidate_tree']})
    evidence.save()
    success = native_test(evidence, 'uds_windows', 'codex-uds', required=(
        'regular_file_path_is_not_stale_socket_path', 'bound_listener_path_is_stale_socket_path',
        'stopped_listener_path_can_be_cleaned_and_rebound',
    ))
    after = evidence.snapshot('post_native')
    stable = prepared['worktree_tree'] == after['worktree_tree'] and prepared['inputs_sha256'] == after['inputs_sha256']
    evidence.summary.update({'post_native': after, 'native_inputs_unchanged': stable,
        'all_requested_commands_passed': success and stable, 'native_tested_tree': prepared['worktree_tree']})
    evidence.save()
    return success and stable


def finalize(evidence: Evidence, expected_source: str, format_base: str) -> None:
    identity(evidence, expected_source, format_base)
    exported = evidence.export()
    evidence.summary['export_matches_tested_tree'] = exported['candidate_tree'] == evidence.summary.get('native_tested_tree')
    evidence.summary['qualification_complete'] = bool(
        evidence.summary.get('all_requested_commands_passed')
        and evidence.summary['export_matches_tested_tree']
        and not exported['final_source']['untracked_nonignored'])
    evidence.summary['partial_files_are_not_an_atomic_global_snapshot'] = True
    evidence.save()
    entries = [{'path': str(p.relative_to(evidence.out)), 'bytes': p.stat().st_size,
        'sha256': digest(p)} for p in sorted(evidence.out.rglob('*'))
        if p.is_file() and p.name != 'OUTPUT_SHA256.json']
    write_json(evidence.out / 'OUTPUT_SHA256.json', entries)
    if os.environ.get('GITHUB_OUTPUT'):
        with Path(os.environ['GITHUB_OUTPUT']).open('a', encoding='utf-8') as output:
            output.write('candidate_ready=true\n')
            output.write('candidate_tree=' + exported['candidate_tree'] + '\n')


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=('linux', 'windows', 'finalize'))
    parser.add_argument('--checkout', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--expected-source', required=True)
    parser.add_argument('--format-base', required=True)
    parser.add_argument('--candidate', type=Path)
    args = parser.parse_args()
    evidence = Evidence(args.checkout, args.out, seconds=9000 if args.mode == 'linux' else 2400)
    try:
        if args.mode == 'finalize':
            finalize(evidence, args.expected_source, args.format_base)
            return 0
        if args.mode == 'linux':
            result = linux(evidence, args.expected_source, args.format_base)
        else:
            if args.candidate is None:
                raise ValueError('Windows needs the Linux candidate artifact')
            result = windows(evidence, args.expected_source, args.format_base, args.candidate)
        return 0 if result else 1
    except Exception as error:
        evidence.summary['runner_error'] = {'type': type(error).__name__, 'message': str(error)}
        evidence.summary['all_requested_commands_passed'] = False
        evidence.save()
        print('Candidate evidence incomplete:', type(error).__name__, str(error), file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
