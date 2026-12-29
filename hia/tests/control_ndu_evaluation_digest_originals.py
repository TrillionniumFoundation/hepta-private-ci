"""Whole original planner/private helper, real types and admitted original SHA-256."""
import hashlib
import json
import os
from pathlib import Path
import struct
import subprocess
import sys
import tomllib
import traceback

from control_ndu_evaluation_digest_cases import LENGTH_VALUES, write_corpus

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
REVISION = "0da1f70e8f3e00b2dcd152c6ebb2c492c9e2f869"
TREE = "cf59c02c3ac289985625e60c7964acf247a2562a"
MANIFEST_SHA = "3a4b1e378a6c4f5407b8876b5a1a455e6e9d1c05f3e7cd21400339a9b5860681"
LOCK_SHA = "fdd8a153087ebb0ee3d8f6d8d4a9e7d4a27148c5a94cf4ba314e56823a6443e9"
FIXTURE_REL = "hia/tests/fixtures/control_ndu_evaluation_digest"
APPEND = b'\n#[path = "ndu_evaluation_oracle_bridge.rs"]\npub mod ndu_evaluation_oracle_bridge;\n'
CUSTODY_ENV = "HIA_PROMPT_LOCAL_SHADOW_SHA2_CUSTODY"

def _git(repo, kind, spelling):
    env = dict(os.environ, GIT_OPTIONAL_LOCKS="0", GIT_NO_LAZY_FETCH="1",
               GIT_NO_REPLACE_OBJECTS="1")
    row = subprocess.run(["git", "--no-replace-objects", "-C", str(repo),
                          "cat-file", kind, spelling], env=env,
                         capture_output=True, timeout=60)
    if row.returncode:
        raise ValueError(f"original Git object unavailable: {kind} {spelling}")
    return row.stdout

def _digest(raw):
    return hashlib.sha256(raw).hexdigest()

def _frozen(repo, fixture_repo, work, report, checked_row, track):
    fixture = fixture_repo / FIXTURE_REL
    path = fixture / "manifest.json"
    if track(report, path)["sha256"] != MANIFEST_SHA:
        raise ValueError("original ndu-evaluation authority differs")
    manifest = json.loads(path.read_bytes())
    assert manifest["schema"] == "codex.hia.control-ndu-evaluation-digest-original.v1"
    assert (manifest["revision"], manifest["tree"], manifest["original_usize_bits"]) == (REVISION, TREE, 64)
    assert manifest["whole_owner_migrated"] is False
    assert len(manifest["files"]) == 58 and len(manifest["types_source_paths"]) == 50
    commit = checked_row(fixture_repo, manifest["original_commit"], report).read_bytes()
    assert commit == _git(repo, "commit", REVISION)
    assert hashlib.sha1(b"commit " + str(len(commit)).encode() + b"\0" + commit).hexdigest() == REVISION
    assert commit.splitlines()[0] == ("tree " + TREE).encode()
    files = {}
    for source_path, row in manifest["files"].items():
        raw = checked_row(fixture_repo, row, report).read_bytes()
        assert row["source_path"] == source_path
        assert raw == _git(repo, "blob", REVISION + ":" + source_path)
        oid = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
        assert oid == row["source_git_blob"]
        files[source_path] = raw
    planner = files["codex-rs/hepta-control-plane/src/planner.rs"]
    assert set(manifest["blocks"]) == {"digest_ndu_evaluation", "push_ids", "push_id", "push_len", "push_optional_id", "push_digest", "push_u64"}
    assert set(manifest["type_blocks"]) == {"NduPlanEvaluationV1", "PlanningEvaluationDispositionV1", "PlanningEvaluationDispositionV1_tag"}
    for row in [*manifest["blocks"].values(), *manifest["type_blocks"].values()]:
        raw = checked_row(fixture_repo, row, report).read_bytes()
        assert raw == planner[row["byte_start"]:row["byte_end"]]
    original = work / "original-source"
    original.mkdir()
    targets = {"planner.rs": planner + APPEND}
    for path in manifest["types_source_paths"]:
        relative = Path(path).relative_to("codex-rs/hepta-types/src")
        targets["types/src/" + relative.as_posix()] = files[path]
    for name, target in (("driver_main.rs.txt", "main.rs"),
                         ("driver_bridge.rs.txt", "ndu_evaluation_oracle_bridge.rs")):
        source = fixture / name
        track(report, source)
        targets[target] = source.read_bytes()
    materialized = []
    for relative, raw in targets.items():
        destination = original / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(raw)
        assert destination.read_bytes() == raw
        materialized.append(track(report, destination))
    assert (original / "planner.rs").read_bytes()[:-len(APPEND)] == planner
    lock = files["codex-rs/Cargo.lock"]
    assert _digest(lock) == LOCK_SHA
    packages = {(row["name"], row["version"]): row
                for row in tomllib.loads(lock.decode())["package"]}
    assert manifest["sha2_complete_original_package_rows"] == [
        packages[(row["name"], row["version"])]
        for row in manifest["sha2_complete_original_package_rows"]
    ]
    report["original_source_authority"] = manifest
    report["original_materialized_inputs"] = materialized
    report["original_materialization"] = {
        "whole_planner_original_prefix_unchanged": True,
        "complete_types_source_tree_unchanged": True,
        "appended_planner_module": "ndu_evaluation_oracle_bridge",
        "digest_entry": "super::digest_ndu_evaluation(evaluation)",
        "length_projection_entry": "super::push_len(&mut bytes, value)",
        "original_type_feature_mode": "default; no hia-native; not cfg(test)",
        "length_projection_is_not_huge_object_execution": True,
    }
    return original, lock, manifest

def _record_sizes(path):
    data = path.read_bytes()
    sizes = []
    cursor = 0
    while cursor < len(data):
        assert cursor + 8 <= len(data), "truncated original output header"
        count = struct.unpack_from("<Q", data, cursor)[0]
        cursor += 8
        assert count <= len(data) - cursor, "truncated original output"
        sizes.append(count)
        cursor += count
    assert cursor == len(data)
    return sizes

def run_originals(work, rustc, report, *, repo=None, fixture_repo=None):
    """Create fresh artifacts; return actual corpus and checked Rust digest stream."""
    repo = (Path(repo) if repo is not None else ROOT).resolve(strict=True)
    fixture_repo = (Path(fixture_repo) if fixture_repo is not None else ROOT).resolve(strict=True)
    work = Path(work).resolve()
    assert not work.exists() and not work.is_relative_to(repo)
    if not os.environ.get(CUSTODY_ENV):
        raise ValueError("explicit reviewed SHA-256 custody is required; no Cargo fallback")
    work.mkdir(parents=True)
    report.setdefault("inputs", {})
    report["original_ndu_evaluation_passed"] = False
    report["original_rust_execution_timeout_seconds"] = 60
    report["original_rust_compile_timeout_seconds"] = 300
    report["original_ndu_evaluation_skips"] = 0
    report["original_ndu_evaluation_retries"] = 0
    sys.path.insert(0, str(repo / "hia/tests"))
    from prompt_portfolio_selection_repo import checked_row, command, compiler, track
    from prompt_local_shadow_encoding_dependencies import prepare_sha2
    from intuition_request_admission_oracle import original_toolchain_snapshot
    from test_network_host_abi import recheck_inputs
    failure = None
    current_rustc = None
    before = None
    expected = None
    input_path = None
    try:
        for name in ("prompt_portfolio_selection_repo.py",
                     "prompt_portfolio_selection_compile_originals.py",
                     "prompt_local_shadow_encoding_dependencies.py",
                     "prompt_local_shadow_encoding_dependency_custody.py",
                     "intuition_request_admission_dependencies.py",
                     "intuition_request_admission_oracle.py",
                     "test_network_host_abi.py"):
            track(report, repo / "hia/tests" / name)
        track(report, Path(__file__))
        track(report, HERE / "control_ndu_evaluation_digest_cases.py")
        current_rustc, env = compiler(rustc, work, report)
        host = "x86_64-unknown-linux-gnu"
        before = original_toolchain_snapshot(current_rustc, host, report, record_inputs=True)
        path = work / "original-toolchain-before.json"
        path.write_text(json.dumps(before, indent=2) + "\n")
        report["original_toolchain"] = {"before": track(report, path), "unchanged": False}
        original, lock, manifest = _frozen(repo, fixture_repo, work, report, checked_row, track)
        dep_fixture = work / "dependency-authority"
        dep_fixture.mkdir()
        lock_path = dep_fixture / "original_Cargo.lock"
        lock_path.write_bytes(lock)
        lock_row = track(report, lock_path)
        sha2, deps = prepare_sha2(
            work, current_rustc, host, dep_fixture,
            {"original_cargo_lock": lock_row, "sha2_packages": manifest["sha2_packages"]},
            report, original_lock_sha256=LOCK_SHA)
        assert report["new_cargo_commands"] == 0
        assert report["sha2_dependency_mode"] == "verified-custody"
        corpus = write_corpus(work / "corpus")
        input_path = Path(corpus["evaluation_input"])
        length_path = Path(corpus["length_projection_input"])
        track(report, input_path)
        track(report, length_path)
        report["ndu_evaluation_corpus"] = corpus
        builds = work / "original-build"
        builds.mkdir()
        profiles = {}
        outputs = {}
        lengths = {}
        for name, opt, checks in (("checked", "0", "yes"), ("optimized", "2", "no")):
            types = builds / ("libtypes-" + name + ".rlib")
            binary = builds / ("ndu-evaluation-" + name)
            common = [current_rustc, "--edition=2024", "-C", "opt-level=" + opt,
                      "-C", "overflow-checks=" + checks, "-L", "dependency=" + str(deps)]
            command(common + ["--crate-name", "codex_hepta_types", "--crate-type", "rlib",
                              original / "types/src/lib.rs", "--extern", "sha2=" + str(sha2),
                              "-o", types],
                    work, "original-types-" + name, report, env, 300)
            command(common + ["--crate-name", "control_ndu_evaluation_original",
                              original / "main.rs", "--extern", "codex_hepta_types=" + str(types),
                              "-o", binary],
                    work, "original-driver-" + name, report, env, 300)
            outputs[name] = command([binary, "evaluation"], work, "original-evaluation-" + name,
                                    report, env, 60, stdin=input_path)
            lengths[name] = command([binary, "length-prefix"], work, "original-length-" + name,
                                    report, env, 60, stdin=length_path)
            assert _record_sizes(outputs[name]) == [32] * corpus["case_count"]
            assert _record_sizes(lengths[name]) == [4] * len(LENGTH_VALUES)
            profiles[name] = {
                "binary": track(report, binary), "types": track(report, types),
                "opt_level": opt, "overflow_checks": checks, "passed": True,
                "actual_digest_stream": track(report, outputs[name]),
                "actual_length_projection": track(report, lengths[name]),
            }
        assert outputs["checked"].read_bytes() == outputs["optimized"].read_bytes()
        assert lengths["checked"].read_bytes() == lengths["optimized"].read_bytes()
        expected = outputs["checked"]
        report["original_profiles"] = profiles
        report["original_profiles_equal"] = True
        report["original_case_count"] = corpus["case_count"]
        report["original_ndu_evaluation_passed"] = True
        report["python_expected_digest_used"] = False
        report["whole_product_qualified"] = False
    except BaseException as error:
        failure = error
        report["original_ndu_evaluation_passed"] = False
        report["original_ndu_evaluation_failure"] = {
            "type": type(error).__name__, "error": str(error), "traceback": traceback.format_exc()}
    finally:
        if before is not None:
            try:
                after = original_toolchain_snapshot(current_rustc, "x86_64-unknown-linux-gnu",
                                                    report, record_inputs=False)
                path = work / "original-toolchain-after.json"
                path.write_text(json.dumps(after, indent=2) + "\n")
                report["original_toolchain"].update(after=track(report, path), unchanged=before == after)
                assert before == after, "original toolchain changed"
            except BaseException as error:
                report["original_ndu_evaluation_passed"] = False
                report["original_toolchain_recheck_error"] = str(error)
                failure = failure or error
        try:
            assert recheck_inputs(report) is True
        except BaseException as error:
            report["original_ndu_evaluation_passed"] = False
            report["original_inputs_recheck_error"] = str(error)
            failure = failure or error
        (work / "original-ndu-evaluation-report.json").write_text(
            json.dumps(report, indent=2, sort_keys=True) + "\n")
    if failure is not None:
        raise failure
    return input_path, expected
