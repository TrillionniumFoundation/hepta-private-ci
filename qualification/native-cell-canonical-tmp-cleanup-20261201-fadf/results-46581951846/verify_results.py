"""Read back completed native TMP qualification artifacts without executing tests."""
from pathlib import Path
import argparse
import gzip
import hashlib
import json
import re
import subprocess
import zipfile

SUBJECT = "343cbf11238db2a320bbbe7f34df92bd3614bf98"
TREE = "ee7c94f5d564500bc80d6a2b6941c6611fbc2a13"
WRAPPER = "cf0ea0e8b8579acbdddc860be71c0ee2b4e132d7"
PREFIX = "native-cell-canonical-tmp/"
WRAPPER_PATH = "qualification/native-cell-canonical-tmp-20261201/"
PINNED = {
    "ubuntu": dict(artifact_id=15457035474, job_id=142421040128, bytes=91744,
                   sha256="943e000669a99d276745da7f7ab1b5f7275c23436f36f3bc65f994a0e8fdd0fe",
                   tests=814, path_bytes=16, runner="ubuntu-24.04"),
    "macos": dict(artifact_id=15456976256, job_id=142421040225, bytes=89679,
                  sha256="3d372131df82c6a6836a73eb853d2c3e7a2fd76b691dce1624178a59bf72bcb8",
                  tests=815, path_bytes=24, runner="macos-15"),
}

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def git_bytes(repo, ref, path):
    return subprocess.check_output(["git", "show", ref + ":" + path], cwd=repo)

def readback(directory, repo):
    observations = {}
    for platform, pin in PINNED.items():
        path = directory / (platform + "-46581951846.zip")
        raw = path.read_bytes()
        assert len(raw) == pin["bytes"] and sha(raw) == pin["sha256"]
        with zipfile.ZipFile(path) as archive:
            names = archive.namelist()
            assert len(names) == len(set(names)) == 22
            assert all(not n.startswith("/") and ".." not in Path(n).parts for n in names)
            def read(name):
                return archive.read(PREFIX + name)
            def document(name):
                return json.loads(read(name))
            manifest_raw = read("original/MANIFEST.json")
            manifest = json.loads(manifest_raw)
            assert len(manifest) == 14
            covered = {PREFIX + "original/" + name for name in manifest}
            original = {name for name in names if name.startswith(PREFIX + "original/")}
            assert covered | {PREFIX + "original/MANIFEST.json"} == original
            for name, expected in manifest.items():
                content = read("original/" + name)
                assert len(content) == expected["bytes"] and sha(content) == expected["sha256"]
            source = document("original/SOURCE.json")
            assert (source["commit"], source["tree"]) == (SUBJECT, TREE)
            assert len(source["files"]) == 360
            for name, expected in source["files"].items():
                assert sha(git_bytes(repo, SUBJECT, name)) == expected, name
            wrapper_sources = document("WRAPPER_SOURCE.json")
            assert set(wrapper_sources) == {"run.py", "short_tmp.py", "test_short_tmp.py"}
            for name, expected in wrapper_sources.items():
                content = read("WRAPPER_SOURCE/" + name)
                assert sha(content) == expected
                assert content == git_bytes(repo, WRAPPER, WRAPPER_PATH + name)
            temp = document("TEMP_RESULT.json")
            assert temp["subject"] == SUBJECT and temp["wrapper_source"] == WRAPPER
            assert temp["cleaned"] is True and temp["root_exists"] is False
            assert temp["original_exception"] is None and temp["cleanup_error"] is None
            assert temp["preservation_errors"] == []
            assert temp["retries"] == 0 and temp["test_threads"] == 2
            assert temp["temporary_root"]["mode"] == "0o700"
            assert temp["temporary_root"]["path_bytes"] == pin["path_bytes"]
            setup = document("TEMP_SETUP.json")
            for key, value in setup.items():
                assert temp[key] == value
            execution = document("original/EXECUTION.json")
            assert execution["status"] == "completed" and execution["original_exception"] is None
            assert execution["preservation_errors"] == []
            commands = execution["commands"]
            assert [c["name"] for c in commands] == ["combined-original-packages", "scoped-fix", "final-format", "diff-check"]
            assert all(c["exit_code"] == 0 for c in commands)
            assert commands[0]["argv"][-4:] == ["--test-threads", "2", "--retries", "0"]
            tooling = document("original/TOOLING_SOURCE.json")
            assert tooling["source_unchanged"] is True and tooling["tests_after_fix_or_format"] is False
            assert tooling["changed_paths"] == [] and tooling["files"] == {}
            assert document("original/CHANGED_PATHS.json") == []
            assert read("original/FINAL_DIFF.patch") == read("original/INDEX_DIFF.patch") == b""
            test_log = read("original/logs/combined-original-packages.log").decode()
            summaries = re.findall(r"Summary\s*\[\s*([\d.]+)s\]\s*(\d+) tests run: (\d+) passed, (\d+) skipped", test_log)
            assert len(summaries) == 1
            seconds, total, passed, skipped = summaries[0]
            assert (int(total), int(passed), int(skipped)) == (pin["tests"], pin["tests"], 6)
            controls = archive.read("canonical-tmp-controls.log").decode()
            assert len(re.findall(r"^test_.* \.\.\. ok$", controls, re.M)) == 8
            assert re.search(r"Ran 8 tests in ([\d.]+)s\s+OK\s*$", controls)
            job_log_path = directory / (platform + "-job-" + str(pin["job_id"]) + ".log.gz")
            job_raw = gzip.decompress(job_log_path.read_bytes())
            assert b"Process completed with exit code" not in job_raw
            observations[platform] = {
                **pin, "workflow_run": 46581951846,
                "artifact_zip": path.name, "members": len(names),
                "manifest_entries": len(manifest), "manifest_sha256": sha(manifest_raw),
                "manifest_verified": True, "source_files_verified_at_exact_commit": len(source["files"]),
                "source_commit": source["commit"], "source_tree": source["tree"],
                "wrapper_commit": WRAPPER, "wrapper_files_verified": wrapper_sources,
                "test_summary": {"passed": int(passed), "failed": 0, "existing_skipped": int(skipped),
                                 "test_body_wall_seconds": float(seconds)},
                "cleanup_controls": {"passed": 8, "failed": 0, "skipped": 0},
                "temporary_result": temp, "execution": execution, "tooling_source": tooling,
                "job_log": {"gzip": job_log_path.name, "bytes": len(job_raw), "sha256": sha(job_raw),
                            "gzip_bytes": job_log_path.stat().st_size, "gzip_sha256": sha(job_log_path.read_bytes())},
            }
    return {
        "schema": "hepta.native-cell.owned-tmp-cleanup-readback.v1",
        "readback_only": True, "no_test_or_model_execution_by_readback": True,
        "run": 46581951846, "source": SUBJECT, "wrapper_source": WRAPPER,
        "observations": observations,
        "scope": "All original tests in five packages on exact 343 source under explicit short canonical private test TMP. This does not qualify default long TMP production behavior, training efficacy, adoption, reward, or main integration.",
        "cost_scope": "Test command includes build and tests; test-body duration is nested. Scoped fix, format and complete wrapper durations are distinct nested scopes. Child CPU here is diagnostic, not billable ownership proof.",
        "previous_failure_preserved": {
            "run": 46568550714, "macos_job": 142373594280, "ubuntu_job": 142373594640,
            "status": "original package tests passed but final readonly-release cleanup failed; not relabeled success",
        },
    }

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--directory", type=Path, required=True)
    parser.add_argument("--repository", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = readback(args.directory, args.repository)
    args.output.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    print(json.dumps({"status": "verified", "platforms": {k: v["test_summary"] for k, v in result["observations"].items()}, "readback": str(args.output)}))
