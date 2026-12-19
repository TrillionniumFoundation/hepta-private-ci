"""One bounded real-Git checkout and real just fmt; no install or retry."""
import time
START = time.monotonic()
import argparse, hashlib, json, os
from pathlib import Path
import platform, re, resource, shutil, stat, sys, types

BASE = "c48dc9df0021443679094df8d0fbedfa1fdf134e"
URL = "https://github.com/TrillionniumFoundation/hepta-private-ci"
BUNDLE_SHA = "66b966a2b18bfef52f039ec67653160169726fefd33ec372a958c35f10cad378"
PHASE_SHA = "20baba3f3f348a419fc113b807783d2afa8e0548584d8139b6d3b52800144d71"
FORMAT_PATHS = {"AGENTS.md", "justfile", "scripts/format.py",
                "scripts/just-shell.py", "codex-rs/rust-toolchain.toml"}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
            "git_blob": hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()}


def read(path, expected=None, cap=2 << 20):
    before = path.lstat()
    require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
            and before.st_size <= cap, "ordinary bounded source required")
    raw = path.read_bytes()
    after = path.lstat()
    fields = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
    require(fields(before) == fields(after) and len(raw) == before.st_size, "source changed during read")
    if expected:
        require(identity(raw) == {k: expected[k] for k in ("bytes", "sha256", "git_blob")},
                "source identity mismatch: " + str(path))
    return raw


def save(path, value):
    raw = (json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n").encode()
    require(len(raw) <= 512 << 10, "receipt size")
    path.write_bytes(raw)


def owned(path):
    """Conservative superset of the frozen formatter's language ownership."""
    name = Path(path).name
    config = name in {"pyproject.toml", "ruff.toml", ".ruff.toml",
                      "rustfmt.toml", ".rustfmt.toml"}
    return (path == "justfile" or path.endswith(".rs") or config
            or name in {"BUILD", "WORKSPACE", "MODULE.bazel"}
            or name.startswith(("BUILD.", "WORKSPACE."))
            or name.endswith((".BUILD.bazel", ".MODULE.bazel", ".bzl", ".sky"))
            or ".bzl." in name or ".sky." in name
            or (path.startswith(("scripts/", ".github/", "sdk/python/"))
                and path.endswith((".py", ".pyi"))))


def main():
    p = argparse.ArgumentParser()
    for name in ("contract", "bundle", "phase", "out", "source-sha256"):
        p.add_argument("--" + name, required=True)
    a = p.parse_args()
    inputs = {k: Path(getattr(a, k)).resolve(strict=True) for k in ("contract", "bundle", "phase")}
    inputs["runner"] = Path(__file__).resolve(strict=True)
    out = Path(a.out).resolve()
    require(not out.exists() and all(not v.is_relative_to(out) for v in inputs.values()), "new disjoint output")
    out.mkdir()
    logs = out / "logs"
    logs.mkdir()
    report = {"schema": "hepta.policy90.real-git-format-receipt.v1", "passed": False,
              "format_base": BASE, "commands": [], "automatic_retries": 0,
              "actual_just_fmt_invoked": False, "experiments_python_owned_by_formatter": False,
              "limits": {"phase_deadline_seconds": 110, "total_seconds": 120,
                         "command_seconds": 60, "cleanup_seconds": 2,
                         "per_regular_log_bytes": 262144, "diff_log_bytes": 2097152,
                         "observed_directory_bytes": 268435456, "per_file_fsize_bytes": 67108864},
              "hard_total_disk_limit_claimed": False, "hard_memory_limit_verified_here": False}
    try:
        require(os.name == "posix" and platform.python_version() == "3.12.3"
                and sys.flags.isolated and sys.dont_write_bytecode and not sys.flags.optimize, "pinned isolated Python")
        raws = {k: read(v) for k, v in inputs.items()}
        require(identity(raws["runner"])["sha256"] == a.source_sha256
                and identity(raws["bundle"])["sha256"] == BUNDLE_SHA
                and identity(raws["phase"])["sha256"] == PHASE_SHA, "frozen runner/bundle/phase")
        for k, raw in raws.items():
            (out / (k + ".original")).write_bytes(raw)
        cfg, bundle = json.loads(raws["contract"]), json.loads(raws["bundle"])
        require(cfg["schema"] == "hepta.policy90.real-git-format-run.v1"
                and re.fullmatch("[0-9a-f]{40}", cfg["source_commit"]), "bound source commit")
        require(isinstance(cfg["branch"], str) and cfg["branch"]
                and not cfg["branch"].startswith("-"), "bound source branch")
        files = bundle["files"]
        require(len(files) == 5 and {f["path"] for f in files} == FORMAT_PATHS, "five format sources")
        for f in files:
            require(identity(f["content"].encode()) == {k: f[k] for k in ("bytes", "sha256", "git_blob")}, "bundle identity")
        targets = cfg["changed_code_files"]
        require(1 <= len(targets) <= 16 and len({f["path"] for f in targets}) == len(targets), "changed-code pins")
        for f in targets:
            require(re.fullmatch(r"experiments/[A-Za-z0-9_./-]+\.py", f["path"])
                    and ".." not in Path(f["path"]).parts and not owned(f["path"]), "unowned Python code path")
        require(any(identity(raws["runner"]) == {k: f[k] for k in ("bytes", "sha256", "git_blob")}
                    for f in targets), "runner must be pinned in the tested source commit")
        tools = {name: shutil.which(name) for name in ("git", "just", "python3", "sh")}
        require(all(tools.values()) and Path(tools["just"]).resolve() == Path(cfg["just_path"]).resolve(strict=True)
                and Path(tools["git"]).resolve() == Path(cfg["git_path"]).resolve(strict=True), "preflight tool paths")
        report.update(source_commit=cfg["source_commit"], tools=tools, python=platform.python_version(),
                      contract_identity=identity(raws["contract"]), source_pins=[{k: f[k] for k in ("path", "bytes", "sha256", "git_blob")} for f in files + targets])
        conflicts = ("GIT_DIR", "GIT_WORK_TREE", "GIT_COMMON_DIR", "GIT_INDEX_FILE", "GIT_OBJECT_DIRECTORY",
                     "GIT_ALTERNATE_OBJECT_DIRECTORIES", "GIT_SHALLOW_FILE", "GIT_NAMESPACE",
                     "GIT_REPLACE_REF_BASE", "GIT_CONFIG_COUNT", "GIT_CONFIG_PARAMETERS")
        require(not any(os.environ.get(k) for k in conflicts), "inherited Git override; no repair")
        groups = [v[3:] for v in Path("/proc/self/cgroup").read_text().splitlines() if v.startswith("0::/")]
        require(sys.platform == "linux" and len(groups) == 1 and ".." not in Path(groups[0]).parts, "cgroup v2")
        cg = Path("/sys/fs/cgroup") / groups[0].lstrip("/")
        memory, cpu = (cg / "memory.max").read_text().strip(), (cg / "cpu.max").read_text().split()
        require(memory.isdecimal() and 0 < int(memory) <= 1073741824, "MemoryMax at most 1 GiB")
        require(len(cpu) == 2 and cpu[0].isdecimal() and 0 < int(cpu[0]) <= int(cpu[1]), "CPUQuota at most 100 percent")
        report.update(hard_memory_limit_verified_here=True, cgroup={"memory_max_bytes": int(memory), "cpu_max": cpu})
        require(shutil.disk_usage(out).free >= 512 << 20, "512 MiB free space preflight")
        soft, hard = resource.getrlimit(resource.RLIMIT_FSIZE)
        cap = 64 << 20
        resource.setrlimit(resource.RLIMIT_FSIZE, (cap if soft < 0 else min(soft, cap), cap if hard < 0 else min(hard, cap)))
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        os.nice(max(0, 15 - os.nice(0)))
        phase = types.ModuleType("policy90_frozen_phase")
        phase.__file__ = str(out / "phase.original")
        exec(compile(raws["phase"], phase.__file__, "exec", dont_inherit=True), phase.__dict__)
        environment = dict(os.environ, GIT_TERMINAL_PROMPT="0", PYTHONDONTWRITEBYTECODE="1")
        repo = out / "checkout"

        def command(argv, cwd, log_cap=256 << 10):
            require(time.monotonic() < START + 110, "shared phase deadline")
            index = len(report["commands"])
            paths = {n: logs / (str(index).zfill(2) + "." + n) for n in ("stdout", "stderr")}
            os.chdir(cwd)
            row = phase.run_phase(argv, environment=environment, logs=paths,
                                  deadline=min(START + 110, time.monotonic() + 60), cap=log_cap)
            row["cwd"] = str(cwd)
            report["commands"].append(row)
            if argv[:2] == [tools["just"], "fmt"]:
                report["actual_just_fmt_invoked"] = "pid" in row
            save(logs / (str(index).zfill(2) + ".json"), row)
            require(row["complete"] and row["group_absent"], "command/group/deadline failure")
            total = sum(q.stat().st_size for q in out.rglob("*") if q.is_file())
            require(total <= 256 << 20, "observed checkout/artifact envelope")
            return paths["stdout"].read_bytes()

        def git(*args, cwd=None, cap=256 << 10):
            return command([tools["git"], "--no-pager", "-c", "gc.auto=0",
                            "-c", "maintenance.auto=false", *args], cwd or repo, cap)

        require(command([tools["just"], "--version"], out).decode().strip() == "just 1.51.0", "just version")
        require(command([tools["python3"], "--version"], out).decode().strip() == "Python 3.12.3", "recipe Python version")
        git("clone", "--filter=blob:none", "--depth=128", "--no-tags", "--no-checkout",
            "--single-branch", "--branch", cfg["branch"], "--", URL, str(repo), cwd=out)
        paths = sorted(FORMAT_PATHS | {f["path"] for f in targets})
        git("sparse-checkout", "set", "--no-cone", "--", *["/" + q for q in paths])
        git("checkout", "--detach", cfg["source_commit"])
        require(git("rev-parse", "HEAD").decode().strip() == cfg["source_commit"], "exact checkout")
        git("merge-base", "--is-ancestor", BASE, "HEAD")
        report["base_distance"] = int(git("rev-list", "--count", BASE + "..HEAD"))
        changed = git("diff", "--name-only", "--diff-filter=ACDMRT", "--no-renames",
                      "-z", BASE, "HEAD", "--", cap=2 << 20).decode().split("\0")
        changed = [v for v in changed if v]
        report["changed_paths_count"] = len(changed)
        report["formatter_owned_changed_paths"] = [v for v in changed if owned(v)]
        require(not report["formatter_owned_changed_paths"], "owned changes require a complete formatter checkout")
        require(all(f["path"] in changed for f in targets), "code pins are not new changes at this commit")
        for f in files + targets:
            read(repo / f["path"], f)
        require(not git("status", "--porcelain=v1", "--untracked-files=all"), "clean checkout before fmt")
        command([tools["just"], "fmt", "--base", BASE], repo / "codex-rs")
        git("diff", "--exit-code", "--")
        require(not git("status", "--porcelain=v1", "--untracked-files=all"), "clean checkout after fmt")
        for f in files + targets:
            read(repo / f["path"], f)
        report["passed"] = time.monotonic() <= START + 120
    except BaseException as error:
        report["failure"] = {"type": type(error).__name__, "message": str(error)[:2000]}
    report["elapsed_before_publication"] = time.monotonic() - START
    save(out / "format_receipt.json", report)
    print(json.dumps({"passed": report["passed"], "source_commit": report.get("source_commit"),
                      "actual_just_fmt_invoked": report["actual_just_fmt_invoked"]}), flush=True)
    if time.monotonic() > START + 120:
        report.update(passed=False, late_failure="final receipt/stdout exceeded total deadline")
        save(out / "format_receipt.json", report)
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
