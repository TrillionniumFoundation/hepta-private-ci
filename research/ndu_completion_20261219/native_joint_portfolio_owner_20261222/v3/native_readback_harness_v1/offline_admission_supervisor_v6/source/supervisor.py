"""Authorized exclusive cache copy or one offline metadata+lock stage; no builds/tests."""
import fcntl
import hashlib
import json
import os
from pathlib import Path
import resource
import sys
import traceback
from bounded_process import Guard, HARD_BYTES, command, identity, write_json
from isolate import restrict_to
from owned_copy import checked, copy_cache, copy_harness
sys.dont_write_bytecode = True


def require(condition, code):
    if not condition:
        raise ValueError(code)


def load(path, pin=None):
    if pin is not None:
        checked(path, pin)
    with path.open("rb") as handle:
        data = handle.read(2097153)
    require(len(data) <= 2097152, "JSON_READ_CAP")
    return json.loads(data)


def frozen_inputs(config):
    original = Path(config["harness_root"])
    manifest = load(original/"SOURCE_MANIFEST.json", config["harness_manifest"])
    for pin in manifest["files"]:
        checked(original/pin["path"], pin)
    prepared = load(original/"prepared_v1/PREPARED.json", config["prepared"])
    require(prepared["native_checkout"] == config["native_checkout"]
            and prepared["native_commit"] == config["native_commit"]
            and prepared["native_lock_sha256"] == config["native_lock_sha256"], "PREPARED_BINDING")
    for pin in prepared["files"]:
        checked(original/"prepared_v1"/pin["path"], pin)
    acquisition = load(original/config["acquisition_result"]["path"], config["acquisition_result"])
    require(acquisition["failure"] is None and acquisition["acquired_clean_pinned_checkout"] is True,
            "ACQUISITION_FAILED")
    receipts = load(original/config["actual_receipts"]["path"], config["actual_receipts"])
    for key in ("acquire", "prepare"):
        item = receipts[key]
        require(item["status"]["exit_code"] == 0 and item["status"]["output_complete"] is True
                and item["status"]["output_durable"] is True
                and item["status"]["terminal_publication_confirmed"] is True
                and item["logs"]["stdout"]["eof"] is True and item["logs"]["stderr"]["eof"] is True,
                "ACTUAL_PREPARATION_RECEIPT_REQUIRED")
    for name in ("cargo", "rustc"):
        checked(Path(config[name]["path"]), config[name])
    return manifest, prepared


def native_snapshot(config):
    native, original = Path(config["native_checkout"]), Path(config["harness_root"])
    bindings = load(original/"SOURCE_BINDINGS.json")
    result = []
    for pin in bindings["native_files"]:
        path = native/pin["path"]
        data = path.read_bytes()
        require(hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()
                == pin["git_blob"], "NATIVE_GIT_BLOB_CHANGED")
        info = path.stat()
        result.append(dict(path=pin["path"], sha256=hashlib.sha256(data).hexdigest(),
                           bytes=len(data), mode=info.st_mode, mtime_ns=info.st_mtime_ns))
    lock = identity(native/"codex-rs/Cargo.lock")
    require(lock["sha256"] == config["native_lock_sha256"], "NATIVE_LOCK_CHANGED")
    return dict(files=result, lock=lock)


def owned_sources(root, config, manifest, prepared):
    work = root/"harness"
    checked(work/"SOURCE_MANIFEST.json", config["harness_manifest"])
    checked(work/"prepared_v1/PREPARED.json", config["prepared"])
    for pin in manifest["files"]:
        checked(work/pin["path"], pin)
    for pin in prepared["files"]:
        if pin["path"] not in ("core/Cargo.lock", "state_id/Cargo.lock"):
            checked(work/"prepared_v1"/pin["path"], pin)


def environment(config, root, stage):
    toolbin = str(Path(config["cargo"]["path"]).parent)
    return dict(CARGO_HOME=str(root/"cargo_home"), CARGO_TARGET_DIR=str(root/(stage+"_target")),
        CARGO_NET_OFFLINE="true", RUSTC=config["rustc"]["path"], RUSTUP_TOOLCHAIN="1.96.0",
        RUSTC_WRAPPER="", RUSTC_WORKSPACE_WRAPPER="", RUSTFLAGS="", CARGO_ENCODED_RUSTFLAGS="",
        PATH=toolbin+":/usr/bin:/bin", TMPDIR=str(root/"tmp"), TMP=str(root/"tmp"), TEMP=str(root/"tmp"),
        GIT_OPTIONAL_LOCKS="0", GIT_NO_LAZY_FETCH="1", GIT_TERMINAL_PROMPT="0",
        PYTHONDONTWRITEBYTECODE="1")


def main():
    require(len(sys.argv) == 2 and sys.argv[1] in ("prepare_owned", "core_metadata", "state_id_metadata"),
            "FIXED_STAGE_REQUIRED")
    stage = sys.argv[1]
    base = Path(__file__).resolve().parent.parent
    config = load(base/"CONFIG.json")
    require(str(base) == config["supervisor_root"], "FIXED_ROOT_REQUIRED")
    root = base/"execution_v1"
    guard = Guard(root, config["phase_budgets"][stage]["program_seconds"])
    manifest_data = (base/"SOURCE_MANIFEST.json").read_bytes()
    source_sha = hashlib.sha256(manifest_data).hexdigest()
    auth = load(base/("AUTHORIZATION_"+stage+".json"))
    require(auth["schema"] == "hepta.native-offline-admission.authorization.v1"
            and auth["parent_authorized"] is True and auth["stage"] == stage
            and auth["source_manifest_sha256"] == source_sha and auth["published_source_commits"],
            "PUBLISHED_ROOT_STAGE_AUTHORIZATION_REQUIRED")
    for pin in json.loads(manifest_data)["files"]:
        checked(base/pin["path"], pin)
    if stage == "prepare_owned":
        root.mkdir(mode=0o700, exist_ok=False)
    require(root.is_dir() and not root.is_symlink(), "OWNED_ROOT_REQUIRED")
    logdir = root/"stages"/stage
    logdir.mkdir(parents=True, exist_ok=False)
    records, evidence, failure = [], {}, None
    descriptor = None
    try:
        descriptor = os.open(root/"OWNER.lock", os.O_RDWR | os.O_CREAT, 0o600)
        fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
        write_json(logdir/"RESERVATION.json", dict(stage=stage, authorization=auth,
            source_manifest_sha256=source_sha, budgets=config["phase_budgets"][stage]))
        evidence["isolation"] = restrict_to(root)
        _, hard = resource.getrlimit(resource.RLIMIT_FSIZE)
        limit = HARD_BYTES if hard == resource.RLIM_INFINITY else min(HARD_BYTES, hard)
        resource.setrlimit(resource.RLIMIT_FSIZE, (limit, limit))
        (root/"tmp").mkdir(exist_ok=True)
        source_manifest, prepared = frozen_inputs(config)
        before = evidence["native_before"] = native_snapshot(config)
        if stage == "prepare_owned":
            evidence["harness_copy"] = copy_harness(config, source_manifest, prepared, root, guard)
            evidence["cache_copy"] = copy_cache(config, root, guard)
        else:
            previous = load(root/"stages/prepare_owned/RESULT.json")
            require(previous["succeeded"] is True and previous["source_manifest_sha256"] == source_sha,
                    "OWNED_PREPARATION_NOT_COMPLETE")
            if stage == "state_id_metadata":
                require(load(root/"stages/core_metadata/RESULT.json")["succeeded"] is True, "CORE_FIRST")
            owned_sources(root, config, source_manifest, prepared)
            target_stage = "core" if stage == "core_metadata" else "state_id"
            work = root/"harness"
            crate = work/"prepared_v1"/target_stage
            current_lock = identity(crate/"Cargo.lock")
            require(current_lock["sha256"] == config["native_lock_sha256"]
                    and not (crate/"LOCK_ADMISSION.json").exists(), "FRESH_EXTERNAL_LOCK_REQUIRED")
            other_stage = "state_id" if target_stage == "core" else "core"
            other_before = identity(work/"prepared_v1"/other_stage/"Cargo.lock")
            overrides = environment(config, root, target_stage)
            def run(name, argv, cwd, seconds):
                result = command(logdir, name, argv, cwd, overrides, seconds, guard)
                records.append(result)
                require(result["succeeded"], "ACTUAL_COMMAND_FAILED:" + name)
                return result
            native = Path(config["native_checkout"])
            git = ["/usr/bin/git", "--no-optional-locks", "-c", "core.fsmonitor=false", "-C", str(native)]
            run("git_head_before", git+["rev-parse", "HEAD"], root, 3)
            require((logdir/"git_head_before.stdout").read_text().strip() == config["native_commit"], "HEAD_CHANGED")
            run("git_status_before", git+["status", "--porcelain=v1", "--untracked-files=no"], root, 5)
            require((logdir/"git_status_before.stdout").read_bytes() == b"", "NATIVE_NOT_CLEAN")
            run("cargo_metadata", [config["cargo"]["path"], "metadata", "--offline", "--format-version=1",
                "--manifest-path", str(crate/"Cargo.toml")], work/"prepared_v1",
                config["phase_budgets"][stage]["metadata_seconds"])
            metadata = json.loads((logdir/"cargo_metadata.stdout").read_bytes())
            require(metadata["version"] == 1 and metadata["workspace_root"] == str(crate)
                    and metadata["target_directory"] == str(root/(target_stage+"_target")), "METADATA_SCOPE")
            evidence["metadata_summary"] = dict(package_count=len(metadata["packages"]),
                workspace_root=metadata["workspace_root"], target_directory=metadata["target_directory"],
                resolve_nodes=len(metadata["resolve"]["nodes"]))
            run("verify_lock", ["/usr/bin/python3", "-B", str(work/"verify_lock.py"), target_stage],
                work/"prepared_v1", config["phase_budgets"][stage]["lock_seconds"])
            admission = load(crate/"LOCK_ADMISSION.json")
            require(admission["locked_dependencies_match_native"] is True
                    and admission["native_lock_sha256"] == config["native_lock_sha256"]
                    and admission["external_lock_sha256"] == identity(crate/"Cargo.lock")["sha256"]
                    and admission["external_manifest_sha256"] == identity(crate/"Cargo.toml")["sha256"],
                    "LOCK_ADMISSION_BINDING")
            evidence["lock_admission"] = identity(crate/"LOCK_ADMISSION.json")
            require(other_before == identity(work/"prepared_v1"/other_stage/"Cargo.lock"), "OTHER_LOCK_CHANGED")
            run("git_head_after", git+["rev-parse", "HEAD"], root, 3)
            require((logdir/"git_head_after.stdout").read_text().strip() == config["native_commit"], "HEAD_CHANGED")
            run("git_status_after", git+["status", "--porcelain=v1", "--untracked-files=no"], root, 5)
            require((logdir/"git_status_after.stdout").read_bytes() == b"", "NATIVE_CHANGED")
            owned_sources(root, config, source_manifest, prepared)
        evidence["native_after"] = native_snapshot(config)
        require(before == evidence["native_after"], "NATIVE_CRITICAL_SOURCE_CHANGED")
        evidence["final_storage_before_report"] = guard.scan()
        require(evidence["final_storage_before_report"]["bytes"] < HARD_BYTES, "FINAL_STORAGE_ADMISSION")
    except Exception as error:
        failure = dict(type=type(error).__name__, message=str(error), traceback=traceback.format_exc())
    finally:
        if descriptor is not None:
            os.close(descriptor)
    report = dict(schema="hepta.native-offline-admission.phase-result.v1", stage=stage,
        source_manifest_sha256=source_sha, succeeded=failure is None, failure=failure,
        actual_commands=records, evidence=evidence, usage=guard.snapshot(), original_rust_tests=0,
        cargo_builds=0, native_harness_runs=0, dependency_installs=0, outer_h_terminal_receipt_required=True)
    item = write_json(logdir/"RESULT.json", report)
    print(json.dumps(dict(result=item, stage=stage, succeeded=report["succeeded"]), sort_keys=True))
    return 0 if report["succeeded"] else 1


if __name__ == "__main__":
    sys.exit(main())
