"""One bounded normal child, complete successful or failed original preservation."""
import time
ENTERED = time.monotonic()
import argparse
import json
import os
from pathlib import Path
import re
import shutil
import signal
import subprocess
import sys
import traceback
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from actor72_io import read, record, save, write, manifest, copy_members, preserve, write_all, error_row, identity
from a72_success import validate


def _hex(value, length):
    if type(value) is not str or re.fullmatch("[0-9a-f]{%d}" % length, value) is None:
        raise ValueError("Complete lowercase published identity")


def publication(raw, role, commit, source_sha, executor_sha, generation_sha):
    p = json.loads(raw)
    keys = {"schema", "commit", "tree", "source_manifest_sha256", "executor_manifest_sha256",
        "authorize_once", "source_full_readback_passed", "core_v2_source_mirror_verified",
        "new_target_release_contract_reviewed", "old_bank_tree_entries_unchanged",
        "normative_fees_not_measured_time", "generation_input_binding_sha256",
        "automatic_retry", "automatic_adoption", "new_compile_runs"}
    if type(p) is not dict or set(p) != keys:
        raise ValueError("Exact role-specific root publication fields")
    _hex(p["tree"], 40)
    if (p["schema"] != "ndu.actor72.hard-profile.publication.v2" or p["commit"] != commit
            or p["source_manifest_sha256"] != source_sha or p["executor_manifest_sha256"] != executor_sha
            or p["authorize_once"] != ("first_hard_generation_q1" if role == "generate" else "first_cache_consumer_q1")
            or p["generation_input_binding_sha256"] != generation_sha
            or any(p[k] is not True for k in ("source_full_readback_passed", "core_v2_source_mirror_verified",
                "new_target_release_contract_reviewed", "old_bank_tree_entries_unchanged", "normative_fees_not_measured_time"))
            or p["automatic_retry"] is not False or p["automatic_adoption"] is not False or p["new_compile_runs"] != 0):
        raise ValueError("Specific once-only source/fee/release authorization")
    return p


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--role", choices=("generate", "consume"), required=True)
    for name in ("source", "executor", "output", "publication"):
        parser.add_argument("--" + name, type=Path, required=True)
    for name in ("source-manifest", "executor-manifest", "published-commit", "publication-sha256"):
        parser.add_argument("--" + name, required=True)
    parser.add_argument("--generation-binding", type=Path)
    parser.add_argument("--generation-binding-sha256")
    args = parser.parse_args()
    source, executor, out = args.source, args.executor, args.output
    profile_root = source.parent
    errors = []; error = None; sf = ef = None; created = False; child = None
    process = receipt = checked = None; passed = False
    try:
        if (not all(p.is_absolute() for p in (source, executor, out, args.publication))
                or source.name != "source" or executor != profile_root / "execution"
                or out != profile_root / ("first_hard_generation_q1" if args.role == "generate" else "first_cache_consumer_q1")
                or any(p.is_symlink() for p in (source, executor, out, profile_root))):
            raise ValueError("Exact separate-role source/execution/new-output layout")
        os.umask(0o077); out.mkdir(parents=False, exist_ok=False); created = True
        _hex(args.published_commit, 40); _hex(args.source_manifest, 64)
        _hex(args.executor_manifest, 64); _hex(args.publication_sha256, 64)
        if args.role == "consume":
            if args.generation_binding != profile_root / "ROOT_GENERATION_SUCCESS_BINDING.json":
                raise ValueError("Frozen external post-normal input binding location")
            _hex(args.generation_binding_sha256, 64)
        elif args.generation_binding is not None or args.generation_binding_sha256 is not None:
            raise ValueError("Generation cannot consume a prior cache or target binding")
        sf = manifest(source, "SOURCE_MANIFEST.json", args.source_manifest)
        ef = manifest(executor, "EXECUTOR_MANIFEST.json", args.executor_manifest)
        plan = json.loads(read(executor / "PLAN.json", 1 << 20))
        protocol = json.loads(read(source / "PROTOCOL.json", 1 << 20))
        if (plan["schema"] != "ndu.actor72.hard-profile.execution.v2"
                or protocol["schema"] != "ndu.actor72.hard-profile.protocol.v2"
                or plan["source_manifest_sha256"] != args.source_manifest
                or plan["resources"] != protocol["resources"] or plan["profile_root"] != str(profile_root)
                or plan["science_entry"] != "runner/run_actor72.py"
                or plan["role_names"] != ["generate", "consume"]):
            raise ValueError("Original complete two-role execution contract")
        policy = protocol["resources"]
        pub_raw = read(args.publication, 262144)
        write(out / "PUBLICATION.original.json", pub_raw)
        if identity(pub_raw)["sha256"] != args.publication_sha256:
            raise ValueError("Actual publication original words")
        pub = publication(pub_raw, args.role, args.published_commit, args.source_manifest,
                          args.executor_manifest, args.generation_binding_sha256)
        generation_copy = None
        if args.role == "consume":
            raw = read(args.generation_binding, 65536)
            write(out / "GENERATION_BINDING.original.json", raw)
            if identity(raw)["sha256"] != args.generation_binding_sha256:
                raise ValueError("Actual approved completed-generation binding")
            generation_copy = out / "GENERATION_BINDING.original.json"
        disk = shutil.disk_usage(out)
        save(out / "OUTER_ADMISSION.json", {"role": args.role, "free_bytes": disk.free,
            "minimum_free_bytes": policy["minimum_free_disk_bytes"], "publication": pub,
            "scientific_child_started": False, "original_normal_job_id": os.environ.get("HEPTA_RUNTIME_JOB_ID")})
        if disk.free < policy["minimum_free_disk_bytes"]:
            raise ValueError("Original three-GiB disk admission; no automatic retry")
        lock = json.loads(read(source / "bindings" / "ENVIRONMENT_LOCK.json", 65536))
        python = lock["python"]["path"]
        if python != "/usr/bin/python3.14" or record(Path(python), 64 << 20) != {k: lock["python"][k] for k in ("bytes", "sha256")}:
            raise ValueError("Already-installed frozen ROG interpreter")
        frozen = copy_members(source, out / "source", sf, "SOURCE_MANIFEST.json")
        copy_members(executor, out / "execution", ef, "EXECUTOR_MANIFEST.json")
        command = [python, "-I", "-B", str(frozen / "runner/run_actor72.py"),
            "--role", args.role, "--source-manifest", args.source_manifest,
            "--executor-manifest", args.executor_manifest, "--published-commit", args.published_commit,
            "--profile-root", str(profile_root), "--output", str(out / "science")]
        if generation_copy is not None:
            command += ["--generation-binding", str(generation_copy),
                        "--generation-binding-sha256", args.generation_binding_sha256]
        env = os.environ.copy()
        for name in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
            env[name] = "1"
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        timeout = policy["generation_child_wait_seconds" if args.role == "generate" else "consumer_child_wait_seconds"]
        request = {"command": command, "cwd": str(out), "timeout_seconds": timeout,
            "environment": {k: env[k] for k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS",
                                               "NUMEXPR_NUM_THREADS", "PYTHONDONTWRITEBYTECODE")},
            "role": args.role, "automatic_retry": False, "one_child_only": True,
            "source_manifest_sha256": args.source_manifest, "publication": pub}
        save(out / "CHILD_REQUEST.original.json", request)
        start = time.monotonic(); timed_out = False
        with (out / "stdout.original").open("xb") as stdout, (out / "stderr.original").open("xb") as stderr:
            child = subprocess.Popen(command, cwd=out, env=env, stdout=stdout, stderr=stderr, start_new_session=True)
            save(out / "CHILD_START.original.json", {"pid": child.pid, "command": command})
            try: exit_code = child.wait(timeout=timeout)
            except subprocess.TimeoutExpired:
                timed_out = True; os.killpg(child.pid, signal.SIGKILL); exit_code = child.wait()
            finally:
                stdout.flush(); stderr.flush(); os.fsync(stdout.fileno()); os.fsync(stderr.fileno())
        process = {"exit_code": exit_code, "timed_out": timed_out, "wall_seconds": time.monotonic() - start,
            "stdout": record(out / "stdout.original"), "stderr": record(out / "stderr.original"),
            "actual_normal_complete_durable_exit0_separately_required": True}
        save(out / "CHILD_PROCESS.original.json", process)
        if exit_code != 0 or timed_out: raise RuntimeError("Actual child did not complete successfully")
        receipt = json.loads(read(out / "science.RECEIPT.json", 16 << 20))
        if (receipt.get("passed") is not True or receipt.get("role") != args.role or receipt.get("error") is not None
                or receipt.get("finalization_errors") != []
                or receipt["archive"].get("preservation_passed") is not True
                or receipt["archive"].get("full_member_sha_and_eof_crc_checked") is not True
                or receipt["archive"]["archive_record"] != record(out / "science.original.zip", policy["science_archive_cap_bytes"])):
            raise ValueError("Original completed scientific archive and failure-free finalization")
        checked = validate(out / "science", args.role, args.source_manifest, args.published_commit, sf)
        save(out / "SUCCESS_RETURN_BEFORE_ASSERT.json", checked)
        if checked.get("passed") is not True: raise ValueError("Independent actual saved-result gate")
        passed = True
    except BaseException as caught:
        error = {"type": type(caught).__name__, "message": str(caught), "traceback": traceback.format_exc()}
        if child is not None and child.poll() is None:
            try: os.killpg(child.pid, signal.SIGKILL); child.wait()
            except BaseException as e: error_row(errors, "stop_started_child", e)
        if created:
            try: save(out / "FAILURE.json", error)
            except BaseException as e: error_row(errors, "failure_retention", e)
        try: write_all(2, (error["traceback"] + "\n").encode())
        except BaseException as e: error_row(errors, "stderr", e)
    finally:
        if created:
            try:
                sa = manifest(source, "SOURCE_MANIFEST.json", args.source_manifest)
                ea = manifest(executor, "EXECUTOR_MANIFEST.json", args.executor_manifest)
                if sf is not None and sf != sa: raise ValueError("Published source changed")
                if ef is not None and ef != ea: raise ValueError("Published executor changed")
                save(out / "SOURCE_AFTER.json", {"science": sa, "executor": ea, "unchanged": sf == sa and ef == ea})
            except BaseException as e: error_row(errors, "source_after", e)
            try: save(out / "OUTER_RESULT.json", {"passed_before_archive": passed, "role": args.role,
                "error": error, "finalization_errors": list(errors), "child": process,
                "science_receipt": receipt, "success_validation": checked})
            except BaseException as e: error_row(errors, "outer_result", e)
            try: archive = preserve(out, out.with_name(out.name + ".original.zip"), 2 << 30)
            except BaseException as e:
                error_row(errors, "outer_archive", e); archive = {"preservation_passed": False, "within_fixed_cap": False}
            passed = passed and error is None and not errors and archive["preservation_passed"] and archive["within_fixed_cap"]
            final = {"passed": passed, "role": args.role, "archive": archive, "error": error,
                "finalization_errors": list(errors), "total_wall_seconds": time.monotonic() - ENTERED,
                "normal_actual_complete_durable_exit0_separately_required": True}
            try: save(out.with_name(out.name + ".OUTER_RECEIPT.json"), final)
            except BaseException as e: error_row(errors, "outer_receipt", e); passed = False
            try: write_all(1, (json.dumps(final, sort_keys=True) + "\n").encode())
            except BaseException as e: error_row(errors, "stdout", e); passed = False
    return 0 if passed and not errors else 1


if __name__ == "__main__": sys.exit(main())
