"""Run the repository's Bazel lock recipe and query only the new fixture targets."""

import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import time
import traceback


BASE = Path("/home/qian-qi/HeptaRuntimeTasks/ndu-portfolio-audit-20261208-456586")
WORK = BASE / "native-paired-minimal-fixture-v1"
REPO = WORK / "repo"
OUTPUT = WORK / "bazel-metadata-v1"
BAZEL = WORK / "bazel-official-range-tail-v4/bin/bazel"
BAZEL_SHA = "c44a93f25398c68f904fa1d19b61d321de6c0d2f09dca375d7bc0dc9b9428403"


def sha(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        while block := stream.read(1024 * 1024):
            digest.update(block)
    return digest.hexdigest()


def snapshot():
    names = subprocess.run(
        ["git", "ls-files", "-c", "-o", "--exclude-standard", "-z"],
        cwd=REPO, capture_output=True, check=True,
    ).stdout.decode().split("\0")
    return {
        name: sha(REPO / name)
        for name in sorted(set(names))
        if name and (REPO / name).is_file() and not (REPO / name).is_symlink()
    }


def command(name, argv, env, timeout):
    started = time.monotonic()
    with (OUTPUT / f"{name}.stdout.log").open("wb") as out, (OUTPUT / f"{name}.stderr.log").open("wb") as err:
        process = subprocess.run(argv, cwd=REPO, env=env, stdout=out, stderr=err, timeout=timeout)
    return {
        "name": name, "argv": argv, "cwd": str(REPO), "exit_code": process.returncode,
        "wall_seconds": time.monotonic() - started,
        "stdout_sha256": sha(OUTPUT / f"{name}.stdout.log"),
        "stderr_sha256": sha(OUTPUT / f"{name}.stderr.log"),
    }


def main():
    OUTPUT.mkdir(exist_ok=False)
    result = {
        "schema": "hepta.native-paired-fixture-bazel-metadata.v1",
        "status": "failed", "commands": [], "new_neural_requests": 0,
        "native_test_bodies_executed": 0, "rust_compilation_requested": False,
        "started_unix": time.time(), "bazel_sha256": BAZEL_SHA,
    }
    before = None
    try:
        assert sha(BAZEL) == BAZEL_SHA
        format_path = WORK / "response-serialize-v2-format/RESULTS.json"
        assert sha(format_path) == "8cb9926095667cca53008269563ac662246c8ec5a679c2840e90b1e665136344"
        sources = json.loads(format_path.read_bytes())["files"]
        for name, row in sources.items():
            assert sha(REPO / name) == row["sha256"]
        before = snapshot()
        (OUTPUT / "SOURCE_BEFORE.json").write_text(json.dumps(before, indent=2) + "\n")
        for name in ("MODULE.bazel", "MODULE.bazel.lock", "codex-rs/Cargo.lock"):
            destination = OUTPUT / "before" / name
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(REPO / name, destination)
        (OUTPUT / "bin").mkdir()
        wrapper = OUTPUT / "bin/bazel"
        wrapper.write_text(
            "#!/usr/bin/python3\nimport os,sys\n"
            + "os.execv(" + repr(str(BAZEL)) + ", [" + repr(str(BAZEL))
            + ", '--batch', " + repr("--output_user_root=" + str(WORK / "bazel-state-v1"))
            + ", '--host_jvm_args=-Xmx1g', *sys.argv[1:]])\n"
        )
        wrapper.chmod(0o700)
        env = dict(os.environ)
        env["PATH"] = str(wrapper.parent) + ":/home/qian-qi/.cargo/bin:" + env["PATH"]
        env["TMPDIR"] = str(OUTPUT / "tmp")
        Path(env["TMPDIR"]).mkdir(mode=0o700)
        result["startup_wrapper_sha256"] = sha(wrapper)
        group = [line.split(":", 2)[2] for line in Path("/proc/self/cgroup").read_text().splitlines() if line.startswith("0::")]
        assert len(group) == 1
        cgroup = Path("/sys/fs/cgroup") / group[0].lstrip("/")
        result["cgroup"] = {name: (cgroup / name).read_text().strip() for name in ("cpu.max", "memory.max")}
        assert result["cgroup"] == {"cpu.max": "100000 100000", "memory.max": "4294967296"}
        result["nice"] = os.getpriority(os.PRIO_PROCESS, 0)
        row = command("LOCK_UPDATE", ["/home/qian-qi/.cargo/bin/just", "bazel-lock-update"], env, 1200)
        result["commands"].append(row)
        assert row["exit_code"] == 0, "Original Bazel lock recipe failed; logs retained"
        query = "set(//codex-rs/hepta-supervisor:hepta-supervisor-paired-fixture //codex-rs/hepta-supervisor:hepta-supervisor-paired_process_product-test)"
        row = command("TARGET_QUERY", [str(wrapper), "query", "--output=build", query], env, 300)
        result["commands"].append(row)
        assert row["exit_code"] == 0, "New fixture/runfile target query failed; logs retained"
        output = (OUTPUT / "TARGET_QUERY.stdout.log").read_text()
        assert "hepta-supervisor-paired-fixture" in output and "CARGO_BIN_EXE_hepta-supervisor-paired-fixture" in output
        result["status"] = "metadata_recipe_and_new_targets_passed_pending_lock_diff_review"
    except BaseException as error:
        result.update(error=repr(error), traceback=traceback.format_exc())
    if before is not None:
        after = snapshot()
        result["changed_files"] = [name for name in sorted(set(before) | set(after)) if before.get(name) != after.get(name)]
        result["after_changed_sha256"] = {name: after.get(name) for name in result["changed_files"]}
        (OUTPUT / "SOURCE_AFTER.json").write_text(json.dumps(after, indent=2) + "\n")
        diff = subprocess.run(["git", "diff", "--", "MODULE.bazel.lock"], cwd=REPO, capture_output=True, check=True).stdout
        (OUTPUT / "MODULE_LOCK_DIFF.patch").write_bytes(diff)
        result["unrelated_change_paths"] = [name for name in result["changed_files"] if name != "MODULE.bazel.lock"]
        if result["unrelated_change_paths"]:
            result["status"] = "failed_unrelated_metadata_changes_retained_for_review"
    result["finished_unix"] = time.time()
    result["files"] = {str(path.relative_to(OUTPUT)): {"bytes": path.stat().st_size, "sha256": sha(path)} for path in sorted(OUTPUT.rglob("*")) if path.is_file()}
    destination = OUTPUT / "RESULTS.json"
    destination.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({"receipt": str(destination), "sha256": sha(destination), "status": result["status"], "error": result.get("error"), "changed_files": result.get("changed_files")}), flush=True)
    return 0 if result["status"] == "metadata_recipe_and_new_targets_passed_pending_lock_diff_review" else 1


if __name__ == "__main__":
    raise SystemExit(main())
