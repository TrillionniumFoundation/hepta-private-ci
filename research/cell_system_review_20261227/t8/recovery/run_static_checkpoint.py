"""New primary recovery checkpoint, never an old ROG execution replacement."""
import hashlib
import json
from pathlib import Path
import resource
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parent
SOURCE = ROOT / "source"
T8 = SOURCE / "t8"
CHECKPOINT = ROOT / "checkpoint-primary-v1"
PREFIX = "research/cell_system_review_20261227/"
CORE = {"PROTOCOL.json", "METHOD.md", "guard_curvature.py", "guard_session.py",
        "rules.py", "run_online_guard.py", "preflight.py", "run_bounded.py",
        "build_cloud_bundle.py", "cloud_template.py.in"}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def save(path, value):
    with path.open("x") as out:
        json.dump(value, out, sort_keys=True, indent=2)
        out.write("\n")


def main():
    started_wall, started_cpu = time.perf_counter(), time.process_time()
    original_bytes = (ROOT / "ORIGINAL_PUBLICATION_MANIFEST.json").read_bytes()
    if sha(original_bytes) != "95d69fb5bdeec13de3f50b9d7c98b8e3dc6b4a066fc92422605aca89140230ba":
        raise ValueError("Preserved original manifest differs")
    original = json.loads(original_bytes)
    inputs = [row for row in original["files"]
              if row["repo_path"].startswith(PREFIX + "t8/")
              and row["repo_path"][len(PREFIX + "t8/"):] in CORE]
    inputs += original["unchanged_repo_dependencies"]
    if len(inputs) != 20:
        raise ValueError("Expected exact10 core and10 dependencies")
    checked = []
    for row in inputs:
        path = SOURCE / row["repo_path"][len(PREFIX):]
        data = path.read_bytes()
        blob = hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()
        if len(data) != row["bytes"] or sha(data) != row["sha256"] or blob != row["git_blob_sha1"]:
            raise ValueError("Original source identity differs: " + str(path))
        checked.append({"repo_path": row["repo_path"], "local_path": str(path),
                        "bytes": len(data), "sha256": sha(data), "git_blob_sha1": blob})
    CHECKPOINT.mkdir(exist_ok=False)
    output = CHECKPOINT / "PREFLIGHT_RESULT_RECOVERY_1.json"
    command = [sys.executable, "-B", str(T8 / "preflight.py"), "--output", str(output)]
    plan = {"schema": "hepta.cell.T8.primary-recovery-static-plan.v1",
            "checkpoint_id": "t8-primary-recovery-static-20261227-v1",
            "scope": "New fixed rational algebra and source AST execution on exact original20 files.",
            "not_the_original_ROG_execution": True,
            "original_ROG_preflight_result_available": False,
            "old_execution_times_reused": False,
            "original_publication_manifest_sha256": sha(original_bytes),
            "command": command, "inputs": checked,
            "budget": {"child_cpu_seconds": 30, "child_wall_seconds": 60},
            "python": sys.version, "host_started_unix": time.time(),
            "new_study_worlds": 0, "fit_calls": 0, "native_calls": 0}
    save(CHECKPOINT / "STATIC_PLAN.json", plan)
    before = resource.getrusage(resource.RUSAGE_CHILDREN)
    child_start = time.perf_counter()
    timeout = False
    with (CHECKPOINT / "static.stdout").open("xb") as out, (CHECKPOINT / "static.stderr").open("xb") as err:
        try:
            completed = subprocess.run(command, stdout=out, stderr=err, timeout=60, check=False)
            exit_code = completed.returncode
        except subprocess.TimeoutExpired:
            timeout, exit_code = True, None
    child_wall = time.perf_counter() - child_start
    after = resource.getrusage(resource.RUSAGE_CHILDREN)
    changed = [row["repo_path"] for row in checked if sha(Path(row["local_path"]).read_bytes()) != row["sha256"]]
    record = {"schema": "hepta.cell.T8.primary-recovery-static-execution.v1",
              "checkpoint_id": plan["checkpoint_id"], "not_the_original_ROG_execution": True,
              "plan_sha256": sha((CHECKPOINT / "STATIC_PLAN.json").read_bytes()),
              "exit_code": exit_code, "timeout": timeout, "changed_sources": changed,
              "child_cpu_seconds": after.ru_utime + after.ru_stime - before.ru_utime - before.ru_stime,
              "child_launch_wait_wall_seconds": child_wall,
              "supervisor_cpu_until_report_seconds": time.process_time() - started_cpu,
              "outer_wall_until_report_seconds": time.perf_counter() - started_wall,
              "result_exists": output.is_file(),
              "result_sha256": sha(output.read_bytes()) if output.is_file() else None,
              "new_study_worlds": 0, "fit_calls": 0, "native_calls": 0}
    save(CHECKPOINT / "STATIC_EXECUTION.json", record)
    print(json.dumps(record, sort_keys=True))
    return 0 if exit_code == 0 and not timeout and not changed and output.is_file() else 1


if __name__ == "__main__":
    raise SystemExit(main())

