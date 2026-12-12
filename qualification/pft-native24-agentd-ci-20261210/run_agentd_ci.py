#!/usr/bin/env python3
"""Original full-workspace recipes for the reviewed read-only adapter research."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tarfile
import time
import xml.etree.ElementTree as ET

PREFIX = "qualification/pft-native24-agentd-ci-20261210"
WORKFLOW = ".github/workflows/pft-native24-agentd.yml"
BASE = "7b19b2269f57776d464d0f5364dd601a2765ba2b"
BRANCH = "research/native24-owner-adapter-20261210-local"
TOOLS = [
    ("just", "https://github.com/casey/just/releases/download/1.58.0/"
     "just-1.58.0-x86_64-unknown-linux-musl.tar.gz",
     "4a5cc2f53e6f0f8c59092a6cc38291eb729d46a7dd95d3ae582008881b84931d"),
    ("cargo-nextest", "https://github.com/nextest-rs/nextest/releases/download/"
     "cargo-nextest-0.9.124/cargo-nextest-0.9.124-x86_64-unknown-linux-gnu.tar.gz",
     "cf3694155011e6e19a7306448b7984e5d0d781417a31478996a9018b7ec78e25"),
]
REQUIRED_TESTS = {
    "native24_unpublished_input_is_bounded_and_missing_authority_never_returns_a_model",
    "native24_research_cold_load_and_real_memory_revocation_destroy_the_resident",
    "native24_research_scope_payload_and_signed_selection_fail_closed",
    "native24_research_bootstrap_rejects_wrong_scope_and_workspace",
}


def sha(data):
    return hashlib.sha256(data).hexdigest()


"""Two fixed baseline lint rewrites only; never restore arbitrary changed paths."""
import os
from pathlib import Path
import re
import stat

# Filled from the independently recovered original V8 patch and fixed Git base.
KNOWN_PREEXISTING_LINTS = {
    "codex-rs/hepta-agentd/src/cell_split_owner_tests.rs": {
        "before_bytes": 27347,
        "before_sha256": "8e6a4ce07ceb2d487b0376d2c6fba91d70dea14a63715d4f6ace4126f3f6cb4c",
        "after_bytes": 27331,
        "after_sha256": "c04ad627bc6b1b6f2673a04ad6723433d4363b55ad1a1abbd8aca252e2e79451",
    },
    "codex-rs/hepta-agentd/src/cognitive_context.rs": {
        "before_bytes": 19049,
        "before_sha256": "b558d5aca7fad33cd1b7adaa97df23fd4df90efcb8a2f0ecb797216a0a3730e3",
        "after_bytes": 19041,
        "after_sha256": "a5ef3ac5d831945ac893dd10a40f8b1dfe3b4f1983ae1cd62c24f969fada7172",
    },
}


def fixed_diff_sections(data):
    if not data:
        return {}
    headers = list(re.finditer(rb"(?m)^diff --git a/([^\r\n]+) b/([^\r\n]+)\n", data))
    if not headers or headers[0].start() != 0:
        raise ValueError("unexpected full tracked diff encoding")
    sections = {}
    for index, match in enumerate(headers):
        if match.group(1) != match.group(2):
            raise ValueError("renamed paths are outside the known lint restoration")
        name = match.group(1).decode("utf-8", errors="strict")
        if name in sections or Path(name).is_absolute() or ".." in Path(name).parts:
            raise ValueError("ambiguous or escaped diff path")
        end = headers[index + 1].start() if index + 1 < len(headers) else len(data)
        sections[name] = data[match.start():end]
    return sections


def fixed_file_identity(value):
    return {"device": value.st_dev, "inode": value.st_ino, "bytes": value.st_size,
            "mode": stat.S_IMODE(value.st_mode), "uid": value.st_uid, "gid": value.st_gid,
            "links": value.st_nlink, "mtime_ns": value.st_mtime_ns, "ctime_ns": value.st_ctime_ns}


def read_fixed_lint_path(path):
    if path.resolve() != path:
        raise ValueError("known lint source has a symlink or escaped component")
    descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        before = os.fstat(descriptor)
        if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1 or before.st_size > 128 * 1024:
            raise ValueError("known lint source is not the bounded single-link regular file")
        with os.fdopen(os.dup(descriptor), "rb") as stream:
            body = stream.read(128 * 1024 + 1)
        after = os.fstat(descriptor)
        identity = fixed_file_identity(before)
        if identity != fixed_file_identity(after) or identity != fixed_file_identity(path.lstat()):
            raise ValueError("known lint source changed during the read")
        return body, identity
    finally:
        os.close(descriptor)


def restore_known_preexisting_lints(checkout, out, tested_diff, observed_diff,
                                   base_sources, reviewed_lint_patch, *,
                                   require_both, expected_modes, checkpoint):
    """Validate all paths and evidence before writing exactly the known changed files.

    The final caller must still compare the entire tracked diff with tested_diff.
    This protects an isolated task namespace; it is not a global cross-host lock.
    """
    if set(expected_modes) != set(KNOWN_PREEXISTING_LINTS) or any(
        not isinstance(value, int) or value < 0 or value > 0o777 or value & 0o111
        for value in expected_modes.values()
    ):
        raise ValueError("expected baseline permissions are not the exact observed non-executable modes")
    if sha(reviewed_lint_patch) != "a50c0a54a2cc9f2ed1573a0d878b37dd47b56683adedd34f07a7f8370c0d9d6b":
        raise ValueError("the separately reviewed original lint patch changed")
    expected_sections = fixed_diff_sections(reviewed_lint_patch)
    before_sections = fixed_diff_sections(tested_diff)
    after_sections = fixed_diff_sections(observed_diff)
    if set(expected_sections) != set(KNOWN_PREEXISTING_LINTS):
        raise ValueError("known lint patch membership changed")
    if set(before_sections) & set(KNOWN_PREEXISTING_LINTS):
        raise ValueError("these pre-existing files are part of the tested candidate changes")
    if any(after_sections.get(name) != value for name, value in before_sections.items()):
        raise ValueError("fix changed a tested candidate diff or mode")
    if set(after_sections) - set(before_sections) - set(KNOWN_PREEXISTING_LINTS):
        raise ValueError("fix changed an unapproved tracked path")
    plan = {"schema": "native24-exact-baseline-lint-restoration-v1", "success": False,
            "required_both_known_postimages": require_both, "expected_modes": dict(expected_modes),
            "files": [], "source_mutations": [],
            "global_atomic_lock_claimed": False,
            "tested_diff_sha256": sha(tested_diff), "observed_diff_sha256": sha(observed_diff),
            "reviewed_lint_patch_sha256": sha(reviewed_lint_patch)}
    prepared = []
    for name, pin in KNOWN_PREEXISTING_LINTS.items():
        base = base_sources[name]
        if len(base) != pin["before_bytes"] or sha(base) != pin["before_sha256"]:
            raise ValueError("fixed Git baseline differs for " + name)
        path = checkout / name
        body, identity = read_fixed_lint_path(path)
        if identity["mode"] != expected_modes[name]:
            raise ValueError("known lint path mode changed")
        changed = len(body) == pin["after_bytes"] and sha(body) == pin["after_sha256"]
        unchanged = body == base
        if not changed and (require_both or not unchanged):
            raise ValueError("known lint path is neither the admitted postimage nor an allowed unchanged file")
        expected_diff = expected_sections[name] if changed else None
        if after_sections.get(name) != expected_diff:
            raise ValueError("known full-file change and actual complete diff disagree")
        original_copy = out / "KNOWN_LINT_ORIGINAL_SOURCE" / name
        fixed_copy = out / "KNOWN_LINT_POST_FIX_SOURCE" / name
        original_copy.parent.mkdir(parents=True, exist_ok=True)
        fixed_copy.parent.mkdir(parents=True, exist_ok=True)
        original_copy.write_bytes(base)
        fixed_copy.write_bytes(body)
        row = {"path": name, "changed_by_fix": changed, "before_sha256": pin["before_sha256"],
               "post_fix_sha256": sha(body), "before_bytes": len(base), "post_fix_bytes": len(body),
               "before_restore_identity": identity}
        plan["files"].append(row)
        if changed:
            prepared.append((path, body, base, identity, row))
    (out / "KNOWN_LINT_REVIEWED.patch").write_bytes(reviewed_lint_patch)
    checkpoint(plan)
    for path, current, base, identity, row in prepared:
        # Recheck the exact observed inode and bytes immediately before replacing.
        body, observed = read_fixed_lint_path(path)
        if body != current or observed != identity:
            raise ValueError("known postimage changed after prevalidation")
        temporary = path.with_name(path.name + ".native24-reviewed-lint-restore.tmp")
        descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        with os.fdopen(descriptor, "wb") as stream:
            stream.write(base)
            stream.flush()
            os.fchmod(stream.fileno(), identity["mode"])
            os.fsync(stream.fileno())
            created = os.fstat(stream.fileno())
            if created.st_uid != identity["uid"] or created.st_gid != identity["gid"]:
                raise ValueError("replacement would change source ownership")
        body, observed = read_fixed_lint_path(path)
        if body != current or observed != identity:
            raise ValueError("known source changed before atomic replacement")
        os.replace(temporary, path)
        directory = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(directory)
        finally:
            os.close(directory)
        after, after_identity = read_fixed_lint_path(path)
        if after != base or any(after_identity[key] != identity[key] for key in ("mode", "uid", "gid", "links")):
            raise ValueError("restored baseline byte or metadata check failed")
        row["after_restore_identity"] = after_identity
        plan["source_mutations"].append({"path": row["path"], "from_sha256": sha(current),
                                         "to_sha256": sha(base), "bytes": len(base)})
        checkpoint(plan)
    plan["success"] = True
    checkpoint(plan)
    return plan


KNOWN_REVIEWED_LINT_PATCH = b'diff --git a/codex-rs/hepta-agentd/src/cell_split_owner_tests.rs b/codex-rs/hepta-agentd/src/cell_split_owner_tests.rs\nindex 1d367c6..1739e58 100644\n--- a/codex-rs/hepta-agentd/src/cell_split_owner_tests.rs\n+++ b/codex-rs/hepta-agentd/src/cell_split_owner_tests.rs\n@@ -598,7 +598,7 @@ fn split_binding_rejects_rebound_baseline_and_future_window() {\n     too_short.minimum_future_window_micros = 0;\n     assert_eq!(too_short.validate(), Err(CellSplitErrorV1::InvalidPlan));\n     let mut no_change_as_candidate = frozen.clone();\n-    no_change_as_candidate.no_change_baseline_id = frozen.selected_candidate_id.clone();\n+    no_change_as_candidate.no_change_baseline_id = frozen.selected_candidate_id;\n     assert_eq!(\n         no_change_as_candidate.validate(),\n         Err(CellSplitErrorV1::InvalidPlan)\n@@ -623,7 +623,7 @@ fn artifact_identity_is_independent_from_cell_and_candidate_ids() {\n     let mut stale_lineage = p.clone();\n     stale_lineage.predecessor_artifact_id = id("artifact:wrong-parent");\n     assert_ne!(p.binding_digest(), stale_lineage.binding_digest());\n-    let mut invalid_lineage = p.clone();\n+    let mut invalid_lineage = p;\n     invalid_lineage.child_artifact_id = invalid_lineage.predecessor_artifact_id.clone();\n     assert_eq!(\n         invalid_lineage.validate(),\ndiff --git a/codex-rs/hepta-agentd/src/cognitive_context.rs b/codex-rs/hepta-agentd/src/cognitive_context.rs\nindex 1d1042d..4fda3a2 100644\n--- a/codex-rs/hepta-agentd/src/cognitive_context.rs\n+++ b/codex-rs/hepta-agentd/src/cognitive_context.rs\n@@ -374,15 +374,14 @@ fn register_plan_lease(\n         .lock()\n         .map_err(|_| conflict("context plan lease registry lock poisoned"))?;\n     leases.retain(|_, value| value.expires_at > now);\n-    if leases.len() >= CONTEXT_PLAN_LEASE_CAPACITY {\n-        if let Some(oldest) = leases\n+    if leases.len() >= CONTEXT_PLAN_LEASE_CAPACITY\n+        && let Some(oldest) = leases\n             .iter()\n             .min_by_key(|(_, value)| value.expires_at)\n             .map(|(key, _)| key.clone())\n         {\n             leases.remove(&oldest);\n         }\n-    }\n     leases.insert(key, lease);\n     Ok(())\n }\n'


def save(path, value):
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n")
    temporary.replace(path)


def junit_observations(data):
    """Retain retry evidence without changing the repository's retry policy."""
    required = {}
    retries = []
    all_case_names = set()
    for case in ET.fromstring(data).iter():
        if case.tag.rsplit("}", 1)[-1] != "testcase":
            continue
        name = case.attrib.get("name", "")
        all_case_names.add(name)
        short = name.split("::")[-1]
        direct_tags = [child.tag.rsplit("}", 1)[-1] for child in case]
        retry_nodes = []
        for node in case.iter():
            tag = node.tag.rsplit("}", 1)[-1]
            retry_attributes = {}
            for key, value in node.attrib.items():
                if any(token in key.lower() for token in ("retry", "retries", "rerun", "flaky")):
                    if value not in ("0", "false", "False", ""):
                        retry_attributes[key] = value
                elif "attempt" in key.lower():
                    try:
                        if int(value) > 1:
                            retry_attributes[key] = value
                    except ValueError:
                        retry_attributes[key] = value
            if any(token in tag.lower() for token in ("retry", "retries", "rerun", "flaky")) or retry_attributes:
                retry_nodes.append({"tag": tag, "attributes": dict(node.attrib)})
        if retry_nodes:
            retries.append({"name": name, "nodes": retry_nodes})
        if short in REQUIRED_TESTS:
            if short in required:
                raise ValueError("duplicate required testcase in JUnit: " + short)
            required[short] = {"name": name, "children": direct_tags,
                "time": case.attrib.get("time"), "retry_nodes": retry_nodes,
                "passed": not any(tag in direct_tags for tag in ("failure", "error", "skipped"))}
    return required, retries, all_case_names


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--checkout", required=True)
    parser.add_argument("--work-dir", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--prepare-only", action="store_true")
    args = parser.parse_args()
    checkout = Path(args.checkout).resolve()
    work = Path(args.work_dir).resolve()
    out = Path(args.out).resolve()
    work.mkdir(parents=True, exist_ok=False)
    out.mkdir(parents=True, exist_ok=True)
    logs = out / "commands"
    logs.mkdir(exist_ok=False)
    cargo = checkout / "codex-rs"
    manifest_bytes = (checkout / PREFIX / "CI_INPUTS.json").read_bytes()
    manifest = json.loads(manifest_bytes)
    started = time.monotonic()
    record = {"schema": "hepta.native24-agentd.full-crate-ci.v2", "success": False,
              "prepare_only": args.prepare_only, "commands": [], "base_commit": BASE,
              "input_manifest_sha256": sha(manifest_bytes), "new_scientific_training_jobs": 0,
              "new_inverse_jobs": 0, "production_adoption": False,
              "original_test_started": False, "junit_reset_before_test": False,
              "authorization_scope": "synthetic research Memory and independent research selector only",
              "existing_suite_training_calls": "not instrumented; not a scientific training run",
              "new_native24_accounting": {"exact_native_upper_call_count": None,
                  "known_minimum_native_upper_calls": None,
                  "status": "not yet established; partial or retried numeric attempts are not instrumented"},
              "started_unix_ns": time.time_ns()}
    env = os.environ.copy()
    env.update({"RUSTUP_TOOLCHAIN": "1.96.0", "CARGO_BUILD_JOBS": "2",
                "CARGO_INCREMENTAL": "0", "CARGO_PROFILE_DEV_DEBUG": "0",
                "CARGO_PROFILE_TEST_DEBUG": "0", "CARGO_TERM_COLOR": "never",
                "CARGO_TARGET_DIR": str(work / "target"), "PYTHONDONTWRITEBYTECODE": "1"})
    record["build_environment"] = {key: env[key] for key in (
        "RUSTUP_TOOLCHAIN", "CARGO_BUILD_JOBS", "CARGO_INCREMENTAL",
        "CARGO_PROFILE_DEV_DEBUG", "CARGO_PROFILE_TEST_DEBUG", "CARGO_TERM_COLOR",
        "CARGO_TARGET_DIR")}

    def run(label, argv, cwd=checkout):
        entry = {"label": label, "argv": [str(x) for x in argv], "state": "running"}
        record["commands"].append(entry)
        if label == "original_just_test":
            record["original_test_started"] = True
        save(out / "CI_PARTIAL.json", record)
        before = time.monotonic()
        with (logs / (label + ".stdout")).open("wb") as stdout, \
             (logs / (label + ".stderr")).open("wb") as stderr:
            # The Actions step supervises the whole process tree. Do not kill
            # Rust PIDs or interrupt lock waits with an invented per-command gate.
            process = subprocess.run(entry["argv"], cwd=cwd, env=env,
                                     stdout=stdout, stderr=stderr, check=False)
        entry.update(state="finished", exit_code=process.returncode,
                     wall_seconds=time.monotonic() - before)
        for stream in ("stdout", "stderr"):
            data = (logs / (label + "." + stream)).read_bytes()
            entry[stream] = {"bytes": len(data), "sha256": sha(data)}
        save(out / "CI_PARTIAL.json", record)
        if process.returncode:
            raise RuntimeError(f"{label} exited {process.returncode}")
        return (logs / (label + ".stdout")).read_bytes()

    def verify(entries):
        for entry in entries:
            path = Path(entry["path"])
            if path.is_absolute() or ".." in path.parts:
                raise ValueError("source path escapes checkout")
            data = (checkout / path).read_bytes()
            if sha(data) != entry["sha256"] or len(data) != entry["bytes"]:
                raise ValueError("source hash mismatch: " + entry["path"])

    def freeze(label):
        members = []
        for entry in manifest["source_files"]:
            data = (checkout / entry["path"]).read_bytes()
            target = out / label / entry["path"]
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
            members.append({"path": entry["path"], "bytes": len(data), "sha256": sha(data)})
        result = {"schema": "native24-agentd-source-freeze-v1", "label": label,
                  "base_revision": BASE, "github_sha": env.get("GITHUB_SHA"), "members": members}
        save(out / (label + ".json"), result)
        return result

    try:
        if manifest["base_revision"] != BASE or manifest["branch"] != BRANCH:
            raise ValueError("pinned source context mismatch")
        verify(manifest["source_files"])
        verify(manifest["protected_files"])
        record["input_source_freeze"] = freeze("INPUT_SOURCE")
        if args.prepare_only:
            record.update(success=True, status="input hashes verified; no formatter, compiler or tests")
            return
        if env.get("GITHUB_ACTIONS") != "true" or env.get("GITHUB_EVENT_NAME") != "push":
            raise ValueError("requires the reviewed branch push workflow")
        if env.get("GITHUB_REF") != "refs/heads/" + BRANCH:
            raise ValueError("unexpected branch")
        head = run("git_head", ["git", "rev-parse", "HEAD"]).decode().strip()
        if head != env.get("GITHUB_SHA"):
            raise ValueError("platform commit mismatch")
        run("base_ancestor", ["git", "merge-base", "--is-ancestor", BASE, head])
        changed = set(run("published_paths", ["git", "diff", "--name-only", "--no-renames",
            BASE, head]).decode().splitlines())
        source_paths = {x["path"] for x in manifest["source_files"]}
        if not source_paths <= changed or not all(
            x in source_paths or x == WORKFLOW or x.startswith(PREFIX + "/") for x in changed
        ):
            raise ValueError("unreviewed published path")
        record["published_paths"] = sorted(changed)
        record["github"] = {key: env.get(key) for key in (
            "GITHUB_SHA", "GITHUB_REF", "GITHUB_RUN_ID", "GITHUB_RUN_ATTEMPT", "GITHUB_REPOSITORY")}
        run("clean_tree", ["git", "diff", "--exit-code"])
        run("clean_index", ["git", "diff", "--cached", "--exit-code"])
        toolbin = work / "tooling"
        toolbin.mkdir()
        env["PATH"] = str(toolbin) + os.pathsep + env["PATH"]
        record["tools"] = []
        for name, url, expected in TOOLS:
            package = work / (name + ".tar.gz")
            run("download_" + name, ["curl", "--fail", "--location", "--connect-timeout", "10",
                "--max-time", "60", "--output", package, url])
            if sha(package.read_bytes()) != expected:
                raise ValueError("tool archive mismatch: " + name)
            with tarfile.open(package, "r:gz") as archive:
                members = [m for m in archive.getmembers() if Path(m.name).name == name and m.isfile()]
                if len(members) != 1 or members[0].size >= 64 * 1024 * 1024:
                    raise ValueError("unexpected tool archive layout")
                data = archive.extractfile(members[0]).read()
            (toolbin / name).write_bytes(data)
            (toolbin / name).chmod(0o755)
            record["tools"].append({"name": name, "url": url,
                "archive_sha256": expected, "binary_sha256": sha(data)})
        run("rustup_install", ["rustup", "toolchain", "install", "1.96.0", "--profile", "minimal",
            "--component", "rustfmt", "--component", "clippy", "--component", "rust-src", "--no-self-update"])
        run("rustc_version", ["rustc", "-Vv"], cargo)
        run("just_version", ["just", "--version"], cargo)
        run("nextest_version", ["cargo", "nextest", "--version"], cargo)
        run("original_just_fmt", ["just", "fmt", "--base", BASE], cargo)
        verify(manifest["protected_files"])
        record["tested_source_freeze"] = freeze("POST_FORMAT_SOURCE")
        format_diff = run("format_diff", ["git", "diff", "--binary", "HEAD", "--"])
        (out / "FORMAT.patch").write_bytes(format_diff)
        formatting_paths = set(run("format_changed_paths", ["git", "diff", "--name-only", "HEAD", "--"]).decode().splitlines())
        if not formatting_paths <= source_paths:
            raise ValueError("formatter changed a file outside the reviewed source set")
        metadata = json.loads(run("workspace_metadata", ["cargo", "metadata", "--no-deps", "--format-version", "1", "--locked"], cargo))
        package = next(row for row in metadata["packages"] if row["name"] == "codex-cli")
        if Path(package["manifest_path"]).resolve() != (cargo / "cli/Cargo.toml").resolve():
            raise ValueError("required runtime executable has the wrong source package")
        target = next(row for row in package["targets"] if row["name"] == "codex" and row["kind"] == ["bin"])
        target_directory = Path(metadata["target_directory"]).resolve()
        if target_directory != work / "target":
            raise ValueError("runtime build escaped the retained task target directory")
        build_output = run("build_required_codex", ["cargo", "build", "--locked", "-p", "codex-cli",
            "--bin", "codex", "--message-format=json-render-diagnostics"], cargo)
        found = []
        for line in build_output.decode().splitlines():
            try:
                artifact = json.loads(line)
            except ValueError:
                continue
            if not isinstance(artifact, dict):
                continue
            if (artifact.get("reason") != "compiler-artifact" or artifact.get("package_id") != package["id"]
                    or artifact.get("target", {}).get("name") != "codex"):
                continue
            if (artifact["target"]["kind"] != target["kind"] or artifact["target"]["src_path"] != target["src_path"]
                    or artifact.get("profile", {}).get("test") is not False):
                raise ValueError("runtime compiler artifact has the wrong actual target")
            value = artifact.get("executable")
            if not isinstance(value, str) or not Path(value).is_absolute():
                raise ValueError("runtime compiler artifact has no absolute executable")
            executable = Path(value).resolve(strict=True)
            if executable != target_directory / "debug/codex" or not executable.is_file() or not os.access(executable, os.X_OK):
                raise ValueError("runtime executable is not the actual source-built expected target")
            data = executable.read_bytes()
            if data[:4] != b"\x7fELF":
                raise ValueError("source-built runtime executable is not a Linux ELF binary")
            binding = {"package": "codex-cli", "package_id": package["id"], "target": "codex",
                "source_path": target["src_path"], "path": str(executable),
                "target_directory": str(target_directory), "bytes": len(data), "sha256": sha(data), "elf_magic_checked": True}
            if found and found[0] != binding:
                raise ValueError("runtime compiler artifacts are ambiguous")
            found.append(binding)
        if not found:
            raise ValueError("Cargo did not emit the required codex runtime executable")
        record["required_runtime_binary"] = found[0]
        save(out / "RUNTIME_BINARY.json", found[0])
        env["CARGO_BIN_EXE_codex"] = env["HEPTA_COGNITIVE_TEST_CODEX_EXE"] = found[0]["path"]
        record["runtime_test_environment"] = {key: env[key] for key in ("CARGO_BIN_EXE_codex", "HEPTA_COGNITIVE_TEST_CODEX_EXE")}
        verify(manifest["protected_files"])
        if run("post_runtime_build_diff", ["git", "diff", "--binary", "HEAD", "--"]) != format_diff:
            raise ValueError("runtime prerequisite build changed tracked source or file modes")
        # Output display does not change selection, retry, timeout or group rules.
        junit_path = cargo / "target/nextest/local/junit.xml"
        if junit_path.exists():
            if junit_path.is_symlink() or not junit_path.is_file():
                raise ValueError("unexpected prior JUnit file type")
            old_junit = junit_path.read_bytes()
            (out / "prior-stale-junit-before-test.xml").write_bytes(old_junit)
            record["prior_junit_before_test_sha256"] = sha(old_junit)
            junit_path.unlink()
        record["junit_reset_before_test"] = True
        record["junit_store_policy"] = "pinned nextest workspace-relative default store; separate from Cargo compilation target"
        record["original_test_started_unix_ns"] = time.time_ns()
        run("original_just_test", ["just", "test", "-p", "codex-hepta-agentd", "--locked",
            "--success-output", "final"], cargo)
        record["original_test_finished_unix_ns"] = time.time_ns()
        if sha(Path(record["required_runtime_binary"]["path"]).read_bytes()) != record["required_runtime_binary"]["sha256"]:
            raise ValueError("source-built runtime executable changed during tests")
        verify(record["tested_source_freeze"]["members"])
        verify(manifest["protected_files"])
        if run("post_test_diff", ["git", "diff", "--binary", "HEAD", "--"]) != format_diff:
            raise ValueError("tests changed tracked source or file modes")
        candidates = [cargo / "target/nextest/local/junit.xml"]
        junit_paths = [path for path in candidates if path.is_file()]
        if not junit_paths:
            raise ValueError("successful nextest command has no original JUnit output")
        required = {}
        suite_retry_cases = []
        all_case_names = set()
        seen_junit_hashes = set()
        for index, path in enumerate(junit_paths):
            data = path.read_bytes()
            if not record["original_test_started_unix_ns"] <= path.stat().st_mtime_ns <= record["original_test_finished_unix_ns"]:
                raise ValueError("JUnit was not written during this original test command")
            xml = ET.fromstring(data)
            run_uuid = xml.attrib.get("uuid")
            original_logs = (logs / "original_just_test.stdout").read_text(errors="replace") + (logs / "original_just_test.stderr").read_text(errors="replace")
            run_ids = re.findall(r"Nextest run ID ([0-9a-f-]+) with nextest profile: local", original_logs)
            if not run_uuid or run_ids != [run_uuid]:
                raise ValueError("JUnit does not match the unique original nextest run")
            record["junit_uuid"] = run_uuid
            (out / f"junit-{index}.xml").write_bytes(data)
            if sha(data) in seen_junit_hashes:
                continue
            seen_junit_hashes.add(sha(data))
            observed_required, observed_retries, observed_names = junit_observations(data)
            if set(required) & set(observed_required):
                raise ValueError("different JUnit artifacts repeat a required test")
            required.update(observed_required)
            suite_retry_cases.extend(observed_retries)
            all_case_names.update(observed_names)
        record["required_tests"] = required
        record["suite_retry_cases"] = suite_retry_cases
        if set(required) != REQUIRED_TESTS:
            raise ValueError("missing new native24 integration cases in JUnit")
        if not all(case["passed"] for case in required.values()):
            raise ValueError("new research integration test did not pass")
        test_output = (logs / "original_just_test.stdout").read_text(errors="replace") + \
            (logs / "original_just_test.stderr").read_text(errors="replace")
        marker = "native24 research actor: one typed prediction returned five outputs"
        returns = test_output.count(marker)
        if returns < 1:
            raise ValueError("the passing positive test has no prediction-return log")
        retry_lines = [line for line in test_output.splitlines()
            if re.search(r"\b(?:RETRY|FLAKY|TRY\s+[1-9][0-9]*)\b", line)]
        required_retry_lines = [line for line in retry_lines
            if any(name in line for name in REQUIRED_TESTS)]
        unattributed_retry_lines = [line for line in retry_lines
            if not any(name and name in line for name in all_case_names)]
        required_retried = any(case["retry_nodes"] for case in required.values()) or bool(required_retry_lines)
        exact_count_known = not required_retried and not unattributed_retry_lines and returns == 1
        record["suite_retry_log_lines"] = retry_lines
        record["new_native24_accounting"] = {
            "prediction_return_log_occurrences": returns, "fixed_contexts_per_prediction": 5,
            "required_tests_retried": required_retried,
            "required_retry_log_lines": required_retry_lines,
            "unattributed_retry_log_lines": unattributed_retry_lines,
            "exact_native_upper_call_count": 10 if exact_count_known else None,
            "known_minimum_native_upper_calls": 10,
            "exact_count_condition": "all four new tests passed without retry evidence and exactly one return log",
            "direct_native_counter_instrumentation": False,
            "scope": "fixed-profile calls in the four new tests; complete final positive test proves at least ten",
            "retry_limit": "log output can be repeated; log occurrences are not multiplied into a call count; aborted partial numeric attempts are unknown",
            "duplicate_logged_returns_retained": returns != 1,
            "rejected_paths": "typed Replay, payload and selection errors asserted before numeric entry",
            "new_inverse_jobs": 0, "new_scientific_training_jobs": 0}
        # The two existing files are not part of this candidate. Freeze their
        # exact fixed-base bytes before fix; never accept an arbitrary before image.
        known_lint_bases = {}
        known_lint_modes = {}
        for index, (name, pin) in enumerate(KNOWN_PREEXISTING_LINTS.items()):
            if name in source_paths or any(row["path"] == name for row in manifest["protected_files"]):
                raise ValueError("known baseline lint scope overlaps reviewed or protected changes")
            body = run("known_lint_base_" + str(index),
                       ["git", "-c", "protocol.allow=never", "show", BASE + ":" + name])
            current, identity = read_fixed_lint_path(checkout / name)
            if len(body) != pin["before_bytes"] or sha(body) != pin["before_sha256"] or current != body or identity["mode"] & 0o111:
                raise ValueError("known pre-existing lint file differs before fix")
            known_lint_bases[name] = body
            known_lint_modes[name] = identity["mode"]
        original_junit_before_fix = junit_path.read_bytes()
        original_junit_identity = fixed_file_identity(junit_path.stat())
        run("original_just_fix", ["just", "fix", "-p", "codex-hepta-agentd", "--locked"], cargo)
        verify(manifest["protected_files"])
        record["post_fix_source_freeze"] = freeze("POST_FIX_SOURCE")
        post_fix_diff = run("post_fix_diff", ["git", "diff", "--binary", "HEAD", "--"])
        (out / "POST_FIX_VS_COMMIT.patch").write_bytes(post_fix_diff)
        post_fix_paths = set(run("post_fix_paths", ["git", "diff", "--name-only", "HEAD", "--"]).decode().splitlines())
        record["post_fix_non_candidate_paths"] = sorted(post_fix_paths - source_paths)
        for name in record["post_fix_non_candidate_paths"]:
            path = checkout / name
            if path.is_file():
                target = out / "ADDITIONAL_POST_FIX_SOURCE" / name
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(path, target)
        fix_changes = [after["path"] for before, after in zip(
            record["tested_source_freeze"]["members"], record["post_fix_source_freeze"]["members"]
        ) if before["sha256"] != after["sha256"]]
        record["fix_changed_reviewed_sources"] = fix_changes
        record["tests_rerun_after_fix"] = False
        record["raw_fix_diff_equal_to_tested_diff"] = post_fix_diff == format_diff
        if fix_changes:
            raise ValueError("fix changed reviewed candidate source; no baseline restoration attempted")

        def keep_restoration_observation(plan):
            record["known_baseline_lint_restoration"] = plan
            save(out / "KNOWN_BASELINE_LINT_RESTORATION.json", plan)
            save(out / "CI_PARTIAL.json", record)

        restore_known_preexisting_lints(checkout, out, format_diff, post_fix_diff,
            known_lint_bases, KNOWN_REVIEWED_LINT_PATCH,
            require_both=False, expected_modes=known_lint_modes, checkpoint=keep_restoration_observation)
        verify(record["tested_source_freeze"]["members"])
        verify(manifest["protected_files"])
        run("post_restoration_clean_index", ["git", "diff", "--cached", "--exit-code"])
        restored_diff = run("post_restoration_full_diff", ["git", "diff", "--binary", "HEAD", "--"])
        (out / "POST_RESTORATION_VS_COMMIT.patch").write_bytes(restored_diff)
        if restored_diff != format_diff:
            raise ValueError("complete tracked diff was not restored to the original tested freeze")
        if junit_path.read_bytes() != original_junit_before_fix or fixed_file_identity(junit_path.stat()) != original_junit_identity:
            raise ValueError("original JUnit changed during fix or exact baseline restoration")
        runtime = Path(record["required_runtime_binary"]["path"])
        if runtime.stat().st_size != record["required_runtime_binary"]["bytes"] or sha(runtime.read_bytes()) != record["required_runtime_binary"]["sha256"]:
            raise ValueError("original real runtime binary changed during fix or exact baseline restoration")
        record["success"] = True
        record["status"] = "original fmt/build/test and fix exited zero; exact known baseline restoration returned complete source to the tested freeze"
    except BaseException as error:
        record["error"] = type(error).__name__ + ": " + str(error)
    finally:
        # Even compiler/setup failure retains the actual available source and logs.
        try:
            freeze("FINAL_AVAILABLE_SOURCE")
            path = cargo / "target/nextest/local/junit.xml"
            if path.is_file():
                current_attempt = record["original_test_started"] and record["junit_reset_before_test"]
                name = "junit-observed-0.xml" if current_attempt else "prior-stale-junit-observed.xml"
                shutil.copyfile(path, out / name)
                record["final_junit_artifact"] = {"path": name, "sha256": sha(path.read_bytes()),
                    "attribution": "current attempt after explicit stale-output reset" if current_attempt else "prior/stale; not evidence of this attempt executing tests"}
            if not record["original_test_started"]:
                record["new_native24_accounting"] = {"exact_native_upper_call_count": 0,
                    "known_minimum_native_upper_calls": 0, "status": "original test command never started"}
        except BaseException as error:
            record["final_collection_error"] = type(error).__name__ + ": " + str(error)
        record["wall_seconds"] = time.monotonic() - started
        record["finished_unix_ns"] = time.time_ns()
        save(out / "CI_RESULT.json", record)
        print(json.dumps(record, indent=2, sort_keys=True))
    if not record["success"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
