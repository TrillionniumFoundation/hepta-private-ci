"""Create an isolated, fully pinned base tree and prepare the A02 fixture patch."""

import base64
import hashlib
import json
import os
import pathlib
import platform
import shutil
import stat
import subprocess
import sys
import time
import traceback
import zlib


ENCODED_INPUT = "__ENCODED_INPUT__"
EXPECTED_INPUT_SHA256 = "64ff5790ccc2db2b8fab4f1ea351e622a060f4ae4c66b0529da643587babc22b"
BASE = pathlib.Path(
    "/home/qian-qi/HeptaRuntimeTasks/ndu-portfolio-audit-20261208-456586"
)
ORIGINAL = BASE / "native-fixture-short-root-v1/repo"
WORK = BASE / "native-paired-minimal-fixture-v1"
REPO = WORK / "repo"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def blob(data):
    return hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()


def read_bytes(path, mode):
    if mode == "120000":
        assert path.is_symlink(), str(path)
        return os.fsencode(os.readlink(path))
    assert path.is_file() and not path.is_symlink(), str(path)
    return path.read_bytes()


def safe_relative(name):
    rel = pathlib.PurePosixPath(name)
    assert name and not rel.is_absolute() and ".." not in rel.parts, name
    return rel


def tree_hash(rows):
    root = {}
    for row in rows:
        path = safe_relative(row["path"])
        node = root
        for name in path.parts[:-1]:
            node = node.setdefault(name, {})
        assert path.name not in node
        node[path.name] = (row["mode"], row["sha"])

    def visit(node):
        entries = []
        for name, value in node.items():
            if isinstance(value, dict):
                entries.append((name + "/", "40000", name, visit(value)))
            else:
                mode, digest = value
                entries.append((name, mode, name, digest))
        data = b"".join(
            mode.encode() + b" " + name.encode() + b"\0" + bytes.fromhex(digest)
            for _, mode, name, digest in sorted(entries)
        )
        return hashlib.sha1(b"tree " + str(len(data)).encode() + b"\0" + data).hexdigest()

    return visit(root)


def snapshot():
    names = subprocess.run(
        ["git", "ls-files", "-c", "-o", "--exclude-standard", "-z"],
        cwd=REPO,
        check=True,
        capture_output=True,
    ).stdout.decode().split("\0")
    result = {}
    for name in sorted(set(names) - {""}):
        path = REPO / name
        data = os.fsencode(os.readlink(path)) if path.is_symlink() else path.read_bytes()
        result[name] = {"sha256": sha(data), "bytes": len(data)}
    return result


def run(label, argv, cwd, env, timeout=600):
    stdout_path = WORK / f"{label}.stdout.log"
    stderr_path = WORK / f"{label}.stderr.log"
    started = time.monotonic()
    with stdout_path.open("wb") as stdout, stderr_path.open("wb") as stderr:
        process = subprocess.run(
            argv, cwd=cwd, env=env, stdout=stdout, stderr=stderr, timeout=timeout
        )
    result = {
        "argv": argv,
        "cwd": str(cwd),
        "exit_code": process.returncode,
        "wall_seconds": time.monotonic() - started,
        "stdout": {"path": str(stdout_path), "sha256": sha(stdout_path.read_bytes())},
        "stderr": {"path": str(stderr_path), "sha256": sha(stderr_path.read_bytes())},
    }
    (WORK / f"{label}.json").write_text(json.dumps(result, indent=2) + "\n")
    return result


def main():
    WORK.mkdir(exist_ok=False)
    result = {
        "schema": "hepta.native-paired-minimal-fixture-preparation.v1",
        "new_neural_requests": 0,
        "native_tests_executed": 0,
        "original_repo_untouched": str(ORIGINAL),
        "work": str(WORK),
        "commands": [],
        "host": {"hostname": platform.node(), "platform": platform.platform()},
    }
    try:
        raw = zlib.decompress(base64.b64decode(ENCODED_INPUT, validate=True))
        assert sha(raw) == EXPECTED_INPUT_SHA256
        payload = json.loads(raw)
        (WORK / "PREPARATION_INPUT.json").write_bytes(raw)
        assert tree_hash(payload["base_manifest"]) == payload["base_tree"]
        result["base_commit"] = payload["base_commit"]
        result["base_tree"] = payload["base_tree"]
        result["base_files"] = len(payload["base_manifest"])
        result["disk_before"] = dict(zip(("total", "used", "free"), shutil.disk_usage(BASE)))
        result["prior_targets_observed"] = {
            str(path): path.exists()
            for path in (
                BASE / "native-fixture-short-root-v1/build-target",
                BASE / "native-fixture-short-root-v1/build-target-nodebug-v3",
            )
        }
        REPO.mkdir()
        for row in payload["base_manifest"]:
            rel = safe_relative(row["path"])
            if row["path"] in payload["base_local_materialized"]:
                data = base64.b64decode(payload["base_local_materialized"][row["path"]])
            else:
                data = read_bytes(ORIGINAL / rel, row["mode"])
            assert len(data) == row["size"] and blob(data) == row["sha"], row["path"]
            target = REPO / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            if row["mode"] == "120000":
                target.symlink_to(os.fsdecode(data))
            else:
                target.write_bytes(data)
                target.chmod(0o755 if row["mode"] == "100755" else 0o644)
        subprocess.run(["git", "init", "-q"], cwd=REPO, check=True)
        subprocess.run(["git", "add", "-f", "--all"], cwd=REPO, check=True)
        actual_tree = subprocess.run(
            ["git", "write-tree"], cwd=REPO, capture_output=True, text=True, check=True
        ).stdout.strip()
        assert actual_tree == payload["base_tree"], actual_tree
        subprocess.run(
            [
                "git", "-c", "user.name=Hepta Audit", "-c", "user.email=hepta-audit@localhost",
                "-c", "commit.gpgsign=false", "commit", "-qm",
                "Local isolated snapshot of verified upstream base tree",
            ],
            cwd=REPO, check=True,
        )
        result["base_git_tree_verified"] = True
        base_state = snapshot()
        expected_paths = {row["path"] for row in payload["base_manifest"]}
        assert set(base_state) == expected_paths
        for row in payload["candidate"]["files"]:
            target = REPO / safe_relative(row["path"])
            if row["base_sha256"] is None:
                assert not target.exists()
            else:
                assert sha(target.read_bytes()) == row["base_sha256"]
            data = base64.b64decode(payload["candidate_files"][row["path"]])
            assert sha(data) == row["candidate_sha256"] and len(data) == row["bytes"]
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
        applied_state = snapshot()
        allowed = {row["path"] for row in payload["candidate"]["files"]}
        assert {
            name for name in set(base_state) | set(applied_state)
            if base_state.get(name) != applied_state.get(name)
        } == allowed
        result["applied_files"] = {name: applied_state[name] for name in sorted(allowed)}
        env = dict(os.environ)
        env["PATH"] = (
            str(BASE / "candidate-full/format-tools-v3/bin")
            + ":/home/qian-qi/.cargo/bin:/home/qian-qi/.local/bin:" + env["PATH"]
        )
        env["UV_PROJECT_ENVIRONMENT"] = str(BASE / "candidate-full/format-env-v4")
        env["TMPDIR"] = str(WORK / "tmp")
        pathlib.Path(env["TMPDIR"]).mkdir(mode=0o700)
        env["CARGO_BUILD_JOBS"] = "2"
        result["tool_paths"] = {
            name: shutil.which(name, path=env["PATH"])
            for name in ("git", "cargo", "just", "bazel", "bazelisk", "uv")
        }
        result["commands"].append(run(
            "FMT", ["/home/qian-qi/.cargo/bin/just", "fmt"], REPO / "codex-rs", env
        ))
        assert result["commands"][-1]["exit_code"] == 0, "just fmt failed"
        formatted = snapshot()
        changes = [
            name for name in sorted(set(applied_state) | set(formatted))
            if applied_state.get(name) != formatted.get(name)
        ]
        result["format_changed_paths"] = changes
        assert set(changes) <= allowed, "formatter changed unrelated source"
        result["formatted_files"] = {name: formatted[name] for name in sorted(allowed)}
        result["commands"].append(run(
            "BAZEL_LOCK_UPDATE", ["/home/qian-qi/.cargo/bin/just", "bazel-lock-update"],
            REPO, env,
        ))
        after = snapshot()
        metadata_changes = [
            name for name in sorted(set(formatted) | set(after))
            if formatted.get(name) != after.get(name)
        ]
        result["metadata_changed_paths"] = metadata_changes
        result["metadata_changes_need_review"] = bool(metadata_changes)
        result["final_files"] = {
            name: after.get(name) for name in sorted(allowed | set(metadata_changes))
        }
        patch = subprocess.run(["git", "diff", "--binary"], cwd=REPO, capture_output=True, check=True).stdout
        (WORK / "WORKTREE.patch").write_bytes(patch)
        result["patch_sha256"] = sha(patch)
        assert result["commands"][-1]["exit_code"] == 0, "Bazel metadata gate failed"
        assert set(metadata_changes) <= {"MODULE.bazel.lock", "codex-rs/Cargo.lock"}, "unrelated metadata drift"
        result["status"] = "prepared_pending_metadata_review" if metadata_changes else "prepared"
    except BaseException as error:
        result.update(status="failed", error=repr(error), traceback=traceback.format_exc())
    result["disk_after"] = dict(zip(("total", "used", "free"), shutil.disk_usage(BASE)))
    output = WORK / "PREPARATION_RESULT.json"
    output.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({"receipt": str(output), "sha256": sha(output.read_bytes()), **result}), flush=True)
    return 0 if result["status"].startswith("prepared") else 1


if __name__ == "__main__":
    sys.exit(main())
