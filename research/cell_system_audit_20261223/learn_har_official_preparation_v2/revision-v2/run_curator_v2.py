#!/usr/bin/env python3
"""Execute only the unchanged six-source curator after an archive-specific GO."""
from __future__ import annotations
import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import subprocess
import sys
import time
import traceback

ROOT = Path("/home/qian-qi/hepta-cell-fcf2-har-download-plan-20261223-v1")
EVIDENCE = ROOT / "curator-attempt-v2"
OUTPUT = EVIDENCE / "prepared"
SOURCE_MANIFEST = "818e71113ea0dc4b4a500e7534e6301d198e050e98c7c450031a0ca9fa2b6a88"
DESIGN_FREEZE = "54cfc72d3147ff3532396f8dbdaba47f00dc0e34684e3490c967fcf7032d20bd"
Q = 16777216

def require(value, message):
    if not value:
        raise RuntimeError(message)

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def cgroup_observation():
    lines = Path("/proc/self/cgroup").read_text().splitlines()
    entries = [line.split(":", 2)[2] for line in lines if line.startswith("0::")]
    require(len(entries) == 1 and entries[0].startswith("/") and ".." not in Path(entries[0]).parts,
            "one cgroup v2 path")
    base = Path("/sys/fs/cgroup") / entries[0].lstrip("/")
    cpu = (base / "cpu.max").read_text().strip().split()
    memory = (base / "memory.max").read_text().strip()
    require(len(cpu) == 2 and all(x.isdecimal() for x in cpu) and int(cpu[0]) > 0
            and int(cpu[1]) > 0 and int(cpu[0]) <= int(cpu[1]), "at most one CPU quota")
    require(memory.isdecimal() and 0 < int(memory) <= 2147483648, "2 GiB memory ceiling")
    require(os.getpriority(os.PRIO_PROCESS, 0) >= 15, "nice at least 15")
    return {"path": entries[0], "cpu_max": cpu, "memory_max": memory,
            "nice": os.getpriority(os.PRIO_PROCESS, 0), "affinity": sorted(os.sched_getaffinity(0)),
            "affinity_is_not_CPU_quota": True}

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--execution-go", type=Path, required=True)
    parser.add_argument("--execution-go-sha256", required=True)
    args = parser.parse_args()
    require(sys.flags.isolated == 1 and sys.flags.optimize == 0, "isolated nonoptimized Python")
    require(args.execution_go.resolve() == ROOT / "ROOT_CURATOR_GO_V2.json", "fixed root GO")
    require(sha(args.execution_go) == args.execution_go_sha256, "GO byte identity")
    go = json.loads(args.execution_go.read_bytes())
    expected = {
        "schema": "hepta.learn.har-curator.go.v1", "status": "GO",
        "public_data_reads_authorized": True, "model_calls": 0,
        "source_manifest_sha256": SOURCE_MANIFEST, "design_freeze_sha256": DESIGN_FREEZE,
        "output": str(OUTPUT), "outer_wall_seconds": 600, "child_timeout_seconds": 540,
        "maximum_cpu_quota_percent": 100, "memory_max_bytes": 2147483648,
        "maximum_output_bytes": 134217728, "automatic_retry": False,
        "training_runs": 0, "native_calls": 0, "reader_forwards": 0,
        "normalizer_fit": "T1 only; one immutable shared normalizer for all seven arms/eight seeds",
        "E_evaluation_authorized": False,
    }
    for name, value in expected.items():
        require(type(go.get(name)) is type(value) and go[name] == value, "GO field " + name)
    require(go["container"] in ("direct", "nested"), "declared container")
    require(isinstance(go["archive_sha256"], str) and len(go["archive_sha256"]) == 64
            and all(c in "0123456789abcdef" for c in go["archive_sha256"]), "actual archive digest required")
    require(sha(Path(__file__)) == go["curator_runner_sha256"], "runner identity")
    helper_path = ROOT / "revision-v2/download_har_v2.py"
    require(sha(helper_path) == go["downloader_sha256"], "guard helper identity before import")
    sys.path.insert(0, str(ROOT / "revision-v2"))
    import download_har_v2 as common
    common.guard_originals()
    overrides = sorted(k for k in os.environ if k in ("LD_PRELOAD", "LD_LIBRARY_PATH"))
    require(not overrides, "no unreviewed loader override")
    original_download = ROOT / "download-attempt-v2"
    result_path = original_download / "DOWNLOAD_RESULT.json"
    require(common.identity(result_path)["sha256"] == go["download_result_sha256"], "original download result")
    downloaded = json.loads(result_path.read_bytes())
    require(downloaded["schema"] == "hepta.learn.har-download.result.v2"
            and downloaded["status"] == "ARCHIVE_PINNED_NO_CURATOR_NO_MODEL"
            and downloaded["official_archive_request_attempts"] == 1
            and downloaded["member_payload_reads"] == 0 and downloaded["dataset_rows_interpreted"] == 0,
            "one original complete download with no earlier curator")
    archive = original_download / "SOURCE.zip"
    require(downloaded["archive"]["path"] == str(archive)
            and downloaded["archive"]["sha256"] == go["archive_sha256"]
            and downloaded["container"] == go["container"], "same archive/container, no replacement")
    require(common.identity(archive) == {k: downloaded["archive"][k] for k in ("bytes", "sha256", "git_blob")},
            "actual archive unchanged")
    os.umask(0o077)
    EVIDENCE.mkdir(mode=0o700, parents=False, exist_ok=False)
    common.sync_dir(ROOT)
    started, cpu = time.monotonic_ns(), time.process_time_ns()
    child_before = resource.getrusage(resource.RUSAGE_CHILDREN)
    report = {"schema": "hepta.learn.har-curator-wrapper.v2", "status": "FAIL",
              "source_manifest_sha256": SOURCE_MANIFEST, "design_freeze_sha256": DESIGN_FREEZE,
              "archive_sha256": go["archive_sha256"], "archive_container": go["container"],
              "curator_invocation_attempts": 0, "reader_forwards": 0, "native_calls": 0,
              "model_calls": 0, "training_runs": 0, "automatic_retry": False,
              "E_evaluation_authorized": False, "normalizer_is_one_shared_T1_only_artifact": True}
    failure = None
    try:
        observed = cgroup_observation()
        common.put_json(EVIDENCE / "BEGIN.json", {"argv": sys.argv, "go": go,
                        "python": sys.version, "resources": observed,
                        "loader_override_key_names": overrides,
                        "same_uid_trust_boundary": "no security isolation claim from directory names"})
        source = ROOT / "curator-original/source/prepare_har.py"
        manifest = ROOT / "curator-original/SOURCE_MANIFEST_V1.json"
        argv = [str(Path(sys.executable).resolve()), "-I", "-B", str(source),
                "--source-manifest", str(manifest), "--execution-go", str(args.execution_go),
                "--archive", str(archive), "--output", str(OUTPUT)]
        common.put_json(EVIDENCE / "CURATOR.BEGIN.json", {
            "argv": argv, "cwd": str(EVIDENCE), "timeout_seconds": 540,
            "source_sha256": common.identity(source)["sha256"], "automatic_retry": False})
        command = {"returncode": None, "timed_out": False}
        before_command = time.monotonic_ns()
        with (EVIDENCE / "CURATOR.stdout").open("xb") as out, (EVIDENCE / "CURATOR.stderr").open("xb") as err:
            out.flush(); os.fsync(out.fileno())
            err.flush(); os.fsync(err.fileno())
            common.sync_dir(EVIDENCE)
            report["curator_invocation_attempts"] = 1
            try:
                completed = subprocess.run(argv, cwd=EVIDENCE, stdout=out, stderr=err,
                                           timeout=540, check=False)
                command["returncode"] = completed.returncode
            except subprocess.TimeoutExpired:
                command["timed_out"] = True
                raise
            finally:
                out.flush(); os.fsync(out.fileno())
                err.flush(); os.fsync(err.fileno())
                command["wall_ns"] = time.monotonic_ns() - before_command
                command["stdout"] = common.identity(EVIDENCE / "CURATOR.stdout")
                command["stderr"] = common.identity(EVIDENCE / "CURATOR.stderr")
                common.put_json(EVIDENCE / "CURATOR.COMMAND.json", command)
        require(command["returncode"] == 0, "original curator command failed")
        original_result_path = OUTPUT / "CURATOR_RESULT.json"
        original = json.loads(original_result_path.read_bytes())
        require(original["status"] == "DATA_PREPARED_NO_MODEL_EXECUTION", "original curator result")
        require(original["source_manifest_sha256"] == SOURCE_MANIFEST
                and original["archive_sha256"] == go["archive_sha256"], "original result binding")
        require(all(original[k] == 0 for k in ("model_calls", "training_runs", "native_calls", "reader_forwards")),
                "data-only original result")
        require(all(original["role_counts"][role] == 256 for role in ("T1", "T2", "G2"))
                and original["E_open"] is False, "training split count and E access rule")
        normalizer_path = OUTPUT / "public/NORMALIZER.json"
        normalizer_identity = common.identity(normalizer_path)
        normalizer = json.loads(normalizer_path.read_bytes())
        require(normalizer["fit_role"] == "T1" and normalizer["fit_samples_per_channel"] == 32768
                and len(normalizer["fit_record_ids"]) == 256 and normalizer["Q"] == Q
                and normalizer["rows"] == 16 and normalizer["width"] == 12
                and normalizer["archive_sha256"] == go["archive_sha256"], "shared T1 normalizer")
        require(normalizer_identity["sha256"] == original["normalizer"]["sha256"], "normalizer identity")
        public = json.loads((OUTPUT / "PUBLIC_MANIFEST.json").read_bytes())
        require(public["E_open"] is False and public["held_out_labels_in_public_inputs"] is False
                and all(name.startswith(("train/", "validation/")) for name in public["files"]),
                "public input role projection")
        logical_bytes = sum(p.stat().st_size for p in OUTPUT.rglob("*") if p.is_file())
        require(logical_bytes <= 134217728, "final logical output bound")
        common.guard_originals()
        require(common.identity(archive)["sha256"] == go["archive_sha256"], "source archive drift")
        report.update(status="DATA_PREPARED_NO_MODEL_EXECUTION",
                      original_result={"path": str(original_result_path), **common.identity(original_result_path)},
                      normalizer={"path": str(normalizer_path), **normalizer_identity},
                      role_counts=original["role_counts"], output_bytes=logical_bytes,
                      access_rule="curator prepared E; no learner/evaluator E access in this operation",
                      no_source_or_selection_rule_changed=True)
    except BaseException:
        failure = traceback.format_exc()
        report["error"] = failure
        report["partial_curator_result_exists"] = (OUTPUT / "CURATOR_RESULT.json").is_file()
        report["no_result_means_read_progress_unknown_not_zero"] = True
    finally:
        child = resource.getrusage(resource.RUSAGE_CHILDREN)
        report["wall_ns"] = time.monotonic_ns() - started
        report["own_cpu_ns"] = time.process_time_ns() - cpu
        report["child_cpu_seconds_inclusive"] = child.ru_utime + child.ru_stime - child_before.ru_utime - child_before.ru_stime
        report["self_peak_rss_bytes"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024
        report["largest_individual_child_peak_rss_bytes"] = child.ru_maxrss * 1024
        report["RSS_is_not_simultaneous_total"] = True
        common.put_json(EVIDENCE / "WRAPPER_RESULT.json", report)
        print(json.dumps({"status": report["status"], "curator_invocation_attempts": report["curator_invocation_attempts"],
                          "model_calls": 0, "training_runs": 0}, sort_keys=True))
    if failure is not None:
        raise RuntimeError("Curator failed; retain original partial output; no automatic retry or sample replacement")

if __name__ == "__main__":
    main()
