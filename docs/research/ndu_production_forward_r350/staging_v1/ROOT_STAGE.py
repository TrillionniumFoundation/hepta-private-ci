"""Create an isolated scoped Rust qualification tree; do not run Rust gates."""
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import shutil
import stat
import subprocess
import sys
import traceback

raw = sys.stdin.buffer.read(524289)
if len(raw) > 524288:
    raise ValueError("bounded staging payload")
payload = json.loads(raw)
plan = payload["plan"]
root = Path(plan["new_root"])
repo = Path(plan["new_repo"])
seed = Path(plan["seed_repo_read_only"])
if str(root) != "/home/qian-qi/ndu-production-forward-main0994-282018-v1":
    raise ValueError("fixed task root required")
report = {"schema": "hepta.production.scoped-stage.actual.v1", "complete": False,
          "commands": [], "files": [], "first_error": None, "late_errors": [],
          "scientific_entries": 0, "rust_gates": 0}
primary = None
owned_root = False


def identity(data):
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest(),
            "git_blob": hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()}


def regular_bytes(path):
    before = path.lstat()
    if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1:
        raise ValueError("regular non-hardlinked file required: " + str(path))
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    with os.fdopen(fd, "rb") as handle:
        opened = os.fstat(handle.fileno())
        if (before.st_dev, before.st_ino) != (opened.st_dev, opened.st_ino):
            raise ValueError("file changed before descriptor open")
        data = handle.read()
        after = os.fstat(handle.fileno())
    if (opened.st_size, opened.st_mtime_ns, opened.st_ctime_ns) != (after.st_size, after.st_mtime_ns, after.st_ctime_ns):
        raise ValueError("file changed during read")
    return data


def command(argv, expected=None, extra_env=None):
    env = dict(os.environ)
    env.update(plan["env"])
    if extra_env:
        env.update(extra_env)
    proc = subprocess.Popen(argv, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env)
    out, err = proc.communicate()
    item = {"argv": argv, "returncode": proc.returncode,
            "stdout": out.decode("utf-8"), "stderr": err.decode("utf-8")}
    report["commands"].append(item)
    if proc.returncode:
        raise RuntimeError("stage command failed: " + repr(argv))
    if expected is not None and item["stdout"] != expected:
        raise ValueError("stage command exact output mismatch: " + repr(argv))
    return item["stdout"]


def parents_regular(path):
    relative = path.relative_to(root)
    current = root
    for part in relative.parts[:-1]:
        current = current / part
        if not current.exists():
            current.mkdir(mode=0o755)
        if not stat.S_ISDIR(current.lstat().st_mode):
            raise ValueError("non-directory or linked parent: " + str(current))


try:
    if os.path.lexists(root):
        raise FileExistsError("create-only task root already exists")
    if not stat.S_ISDIR(root.parent.lstat().st_mode):
        raise ValueError("task parent must be a real directory")
    report["free_bytes_before"] = shutil.disk_usage(root.parent).free
    if report["free_bytes_before"] < 4 * 1024**3:
        raise ValueError("at least 4 GiB free required for isolated source and target")
    command(["git", "-C", str(seed), "rev-parse", "--verify", "HEAD"], plan["seed_head"] + "\n")
    root.mkdir(mode=0o700)
    owned_root = True
    with (root / "STAGING_PAYLOAD.original.json").open("xb") as out:
        out.write(raw)
        out.flush()
        os.fsync(out.fileno())
    command(["git", "clone", "--local", "--no-hardlinks", "--no-checkout", str(seed), str(repo)],
            extra_env={"GIT_ALLOW_PROTOCOL": "file"})
    if (repo / ".git/objects/info/alternates").exists():
        raise ValueError("borrowed Git object store rejected")
    for base, dirs, names in os.walk(repo / ".git/objects", followlinks=False):
        for name in dirs + names:
            info = (Path(base) / name).lstat()
            if stat.S_ISLNK(info.st_mode) or (stat.S_ISREG(info.st_mode) and info.st_nlink != 1):
                raise ValueError("Git objects must be independent copies")
    command(["git", "-C", str(repo), "checkout", "--detach", plan["seed_head"]])
    command(["git", "-C", str(repo), "rev-parse", "HEAD^{tree}"],
            "f9228a49562cb5f416a31c9fb60585fe0d22af07\n")
    seen = set()
    for item in payload["files"]:
        relative = PurePosixPath(item["path"])
        if relative.is_absolute() or ".." in relative.parts or str(relative) != item["path"] or item["path"] in seen:
            raise ValueError("invalid or duplicate scoped path")
        seen.add(item["path"])
        data = item["content"].encode("utf-8")
        if identity(data) != item["after"] or item["mode"] != "100644":
            raise ValueError("after source identity")
        target = repo.joinpath(*relative.parts)
        parents_regular(target)
        if item["before"] is None:
            if os.path.lexists(target):
                raise ValueError("expected absent new source")
            observed_before = None
        else:
            observed_before = identity(regular_bytes(target))
            if observed_before != item["before"]:
                raise ValueError("exact before mismatch: " + item["path"])
        temporary = target.with_name(target.name + ".ndu-stage-new")
        fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o644)
        with os.fdopen(fd, "wb") as out:
            out.write(data)
            out.flush()
            os.fsync(out.fileno())
        os.chmod(temporary, 0o644)
        if item["before"] is not None and identity(regular_bytes(target)) != observed_before:
            raise ValueError("before lease changed")
        if item["before"] is None and os.path.lexists(target):
            raise ValueError("new destination appeared")
        os.replace(temporary, target)
        actual = identity(regular_bytes(target))
        if actual != item["after"]:
            raise ValueError("whole after readback")
        report["files"].append({"path": item["path"], "before": observed_before, "after": actual})
    if len(seen) != 13:
        raise ValueError("exact thirteen-file staging menu")
    command(["git", "-C", str(repo), "add", "--force", "--all", "--",
             "codex-rs", ".cargo", ".gitignore", "AGENTS.md", "justfile", "scripts"])
    tree = command(["git", "-C", str(repo), "write-tree"], plan["expected_scoped_index_tree"] + "\n").strip()
    codex = command(["git", "-C", str(repo), "rev-parse", tree + ":codex-rs"],
                    plan["expected_codex_after"] + "\n").strip()
    changed = command(["git", "-C", str(repo), "diff", "--cached", "--name-only", "-z"])
    if sorted(changed.rstrip("\0").split("\0")) != sorted(seen):
        raise ValueError("complete changed path set")
    command(["git", "-C", str(repo), "diff", "--name-only", "-z"], "")
    report["contracts"] = []
    for item in payload["contracts"]:
        data = regular_bytes(repo / item["path"])
        actual = identity(data)
        if actual["bytes"] != item["bytes"] or actual["sha256"] != item["sha256"]:
            raise ValueError("normal runner contract changed")
        report["contracts"].append({"path": item["path"], **actual})
    command(["git", "-C", str(seed), "rev-parse", "--verify", "HEAD"], plan["seed_head"] + "\n")
    report.update(complete=True, git_HEAD=plan["seed_head"], scoped_index_tree=tree,
                  whole_codex_tree=codex, source_equivalent_branch_head="2ac049222255c8dae42539d47faa805053a2d722",
                  full_main_worktree=False, old_repo_and_target_written=False,
                  new_target=plan["new_target"], new_target_exists=Path(plan["new_target"]).exists(),
                  free_bytes_after=shutil.disk_usage(root).free)
except BaseException as error:
    primary = (error, error.__traceback__)
    report["first_error"] = {"type": type(error).__name__, "message": str(error),
                             "traceback": traceback.format_exc()}
try:
    if owned_root:
        with (root / "STAGING_RESULT.original.json").open("x", encoding="utf-8") as out:
            json.dump(report, out, sort_keys=True)
            out.write("\n")
            out.flush()
            os.fsync(out.fileno())
except BaseException as error:
    report["late_errors"].append({"type": type(error).__name__, "message": str(error)})
    if primary is None:
        primary = (error, error.__traceback__)
    report["complete"] = False
print(json.dumps(report, sort_keys=True), flush=True)
if primary is not None:
    raise primary[0].with_traceback(primary[1])
