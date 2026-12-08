"""Apply only the approved two-file v5 delta in this task's isolated checkout."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import time
import traceback

BASE = Path("/home/qian-qi/HeptaRuntimeTasks/ndu-portfolio-audit-20261208-456586")
WORK = BASE / "native-paired-minimal-fixture-v1"
REPO = WORK / "repo"
OUT = WORK / "dwarf-compression-v5-format"
V4_FORMAT_SHA = "ecd03d1c8f89c78584a3d56536a86c6217d440fb2346553cfec967e74572303b"
EXPECTED_NEW = {
    "codex-rs/hepta-supervisor/build.rs": "7fca0c04d790ded0333db1f323e755e1e1edc17889eb3b65825b36f69e022937",
    "codex-rs/hepta-supervisor/BUILD.bazel": "e9e55d7a1e840d8121ecf2da4009848a29fb2f172570ef21b9f0d0adbadb6e7a",
}

def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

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

def main(payload):
    OUT.mkdir(exist_ok=False)
    result = {
        "schema": "hepta.native-fixture-compression-format.v5", "status": "failed",
        "new_neural_requests": 0, "new_native_test_bodies": 0, "commands": [],
        "approved_two_file_delta_sha256": "651d89dcf015e2423ccdd44efa5553c275b56340fb55f200f2a21ee974da7c86",
        "root_review_sha256": "13b04a6752019138ef4f005b100ee7871ee4a8277b93c6f36dac975ac8a4a434",
    }
    before = None
    try:
        assert set(payload) == set(EXPECTED_NEW)
        original = WORK / "dwarf-compression-v4-format/RESULTS.json"
        assert sha(original) == V4_FORMAT_SHA
        prior = json.loads(original.read_bytes())
        assert prior["status"] == "passed" and len(prior["files"]) == 7
        for name, row in prior["files"].items():
            assert sha(REPO / name) == row["sha256"]
            target = OUT / "original-v4" / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes((REPO / name).read_bytes())
        result["prior_source_files"] = prior["files"]
        before = snapshot()
        (OUT / "SOURCE_BEFORE.json").write_text(json.dumps(before, indent=2) + "\n")
        for name, value in payload.items():
            raw = value.encode()
            assert hashlib.sha256(raw).hexdigest() == EXPECTED_NEW[name]
            (REPO / name).write_bytes(raw)
            target = OUT / "candidate-before-fmt" / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(raw)
        env = dict(os.environ)
        env["PATH"] = str(WORK / "preparation-v2/bin") + ":" + str(BASE / "candidate-full/format-tools-v3/bin") + ":/home/qian-qi/.cargo/bin:" + env["PATH"]
        env["UV_PROJECT_ENVIRONMENT"] = str(BASE / "candidate-full/format-env-v4")
        env["DOTSLASH_CACHE_DIR"] = str(WORK / "preparation-v2/dotslash-cache")
        env["TMPDIR"] = str(OUT / "tmp")
        Path(env["TMPDIR"]).mkdir(mode=0o700)
        argv = ["/home/qian-qi/.cargo/bin/just", "fmt"]
        begin = time.monotonic()
        with (OUT / "FMT.stdout.log").open("wb") as stdout, (OUT / "FMT.stderr.log").open("wb") as stderr:
            process = subprocess.run(argv, cwd=REPO / "codex-rs", env=env, stdout=stdout, stderr=stderr, timeout=300)
        result["commands"].append({
            "argv": argv, "cwd": str(REPO / "codex-rs"), "exit_code": process.returncode,
            "wall_seconds": time.monotonic() - begin,
            "stdout_sha256": sha(OUT / "FMT.stdout.log"), "stderr_sha256": sha(OUT / "FMT.stderr.log"),
        })
        assert process.returncode == 0
        after = snapshot()
        changed = [name for name in sorted(set(before) | set(after)) if before.get(name) != after.get(name)]
        result["changed_files"] = changed
        assert set(changed) == set(EXPECTED_NEW), "Unexpected source/metadata drift"
        result["files"] = {}
        for name in prior["files"]:
            p = REPO / name
            target = OUT / "formatted" / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(p.read_bytes())
            result["files"][name] = {"bytes": p.stat().st_size, "sha256": sha(p)}
        result["candidate_format_changes"] = [
            name for name in EXPECTED_NEW if sha(REPO / name) != EXPECTED_NEW[name]
        ]
        for name in prior["files"]:
            if name not in EXPECTED_NEW:
                assert sha(REPO / name) == prior["files"][name]["sha256"]
        result["cargo_lock_sha256"] = sha(REPO / "codex-rs/Cargo.lock")
        assert result["cargo_lock_sha256"] == before["codex-rs/Cargo.lock"]
        result["status"] = "passed"
    except BaseException as error:
        result.update(error=repr(error), traceback=traceback.format_exc())
    destination = OUT / "RESULTS.json"
    destination.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({"status": result["status"], "receipt": str(destination),
                      "sha256": sha(destination), "error": result.get("error"),
                      "files": result.get("files"), "format_changes": result.get("candidate_format_changes")}), flush=True)
    return 0 if result["status"] == "passed" else 1

