"""Run once in a prepared and preflighted copy of the archive-only pair."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import time

D = Path.cwd()
P = D / "records"
N = "cell::archive::tests::partial_physical_reservation_keeps_complete_pending_root_across_restart"
FLAGS = [N, "--exact", "--nocapture", "--test-threads=1"]
BUILD = ["cargo", "test", "--offline", "--locked", "-j", "1", "-p", "trnm-data-availability", "--lib", "--no-run"]
PLAN = "c1f4d94c425d7f4ef8d90609a036ace1fbb481666a76c951e78a98ffee597f0e"
PATCH = "a84cdeb2c8bfd046fd16f030c15c941f4ceaa69d67dc970bd1313273127f80d3"
BASE = "538f5baf08762f5d5a1ca34b44334ee6a2001b1b"


def need(test, message):
    if not test:
        raise ValueError(message)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load(name):
    return json.loads((P / name).read_bytes())


def record(file, data):
    with file.open("x") as f:
        f.write(data if isinstance(data, str) else json.dumps(data, indent=2, sort_keys=True) + "\n")


def available(minimum=25):
    n = shutil.disk_usage(D).free
    need(n > minimum * 2**30, "space")
    return n


def cmd(path, *args):
    return subprocess.check_output(args, cwd=path).decode()


def volume(path):
    return " ".join(cmd(D, "findmnt", "-no", "FSTYPE,MAJ:MIN", "--target", path).split())


def configure(tag):
    target = D / ("target-" + tag)
    os.environ.update(CARGO_TARGET_DIR=str(target), TMPDIR=str(D / "tmp"))
    return D / tag, target


def compile_arm(tag, tree):
    src, target = configure(tag)
    need(not target.exists(), "fresh target")
    need(cmd(src, "git", "write-tree", "--missing-ok").strip() == tree, "tree")
    for mode in ["--dev", "--staged"]:
        need(json.loads(cmd(src, "bash", "scripts/project-preflight.sh", mode))["result"] == "PASS", mode)
    least = available(28)
    target.mkdir()
    log = P / f"compile-{tag}.log"
    print("compiling", tag, least, flush=True)
    with log.open("xb") as out:
        job = subprocess.Popen(BUILD, cwd=src / "trillionnium", stdout=out, stderr=subprocess.STDOUT,
                               stdin=subprocess.DEVNULL, start_new_session=True, preexec_fn=lambda: os.nice(6))
        while job.poll() is None:
            least = min(least, shutil.disk_usage(D).free)
            if least < 25 * 2**30:
                os.killpg(job.pid, signal.SIGTERM)
                job.wait(timeout=30)
                break
            try:
                job.wait(timeout=1)
            except subprocess.TimeoutExpired:
                pass
    record(log.with_suffix(".json"), dict(argv=BUILD, nice_increment=6, sha256=sha(log),
                                          rc=job.returncode, least_recorded_free=least))
    print("compiled", tag, job.returncode, least, log.read_text()[-350:], flush=True)
    need(job.returncode == 0, "compile")
    matches = [q for q in (target / "debug/deps").glob("trnm_data_availability-*")
               if q.is_file() and os.access(q, os.X_OK)]
    need(len(matches) == 1 and not matches[0].is_symlink(), "binary")
    exe = matches[0]
    need(str(exe) in log.read_text(), "cargo provenance")
    digest = sha(exe)
    record(P / f"binary-{tag}.json", dict(name=exe.name, bytes=exe.stat().st_size, sha256=digest, tree=tree))
    for label, opts in [("list", [N, "--exact", "--list"]), ("ignored", [N, "--exact", "--list", "--ignored"])]:
        output = cmd(src / "trillionnium", str(exe), *opts)
        record(P / f"{label}-{tag}.log", output)
        need((N + ": test" in output) == (label == "list"), "selection")
    return exe, digest


def run():
    os.umask(0o077)
    os.environ.update(GIT_OPTIONAL_LOCKS="0", GIT_ALLOW_PROTOCOL="", GIT_NO_LAZY_FETCH="1",
                      RUSTUP_TOOLCHAIN="1.95.0", CARGO_HOME=str(D / "cargo"), CARGO_NET_OFFLINE="true",
                      CARGO_INCREMENTAL="0", CARGO_BUILD_JOBS="1")
    for key in ["RUSTFLAGS", "CARGO_ENCODED_RUSTFLAGS", "RUSTC_WRAPPER", "RUSTC_WORKSPACE_WRAPPER",
                "RUST_TEST_THREADS", "RUST_BACKTRACE", "CARGO_PROFILE_TEST_DEBUG", "CARGO_PROFILE_DEV_DEBUG"]:
        os.environ.pop(key, None)
    need(sha(P / "plan.json") == PLAN, "fixed plan")
    plan = load("plan.json")
    trees = load("trees.json")
    need(plan["order"] == "AB" and plan["argv_after_exe"] == FLAGS, "flags")
    need(trees["A"]["tree"] == "72ab85be42c0ee43aa84f9e8b46c40af39ade146" and trees["B"]["tree"] == "78b5c679247911ea042939ed0abb3b51d7c950fa" and trees["A"]["case_sha256"] == trees["B"]["case_sha256"], "case")
    need(volume(D / "tmp") == plan["volume"] == "ext4 8:2", "volume")
    need(not any(P.glob("read-*.log")), "no reruns")
    binary = {tag: compile_arm(tag, trees[tag]["tree"]) for tag in "AB"}
    need(binary["A"][1] != binary["B"][1], "distinct binaries")
    trials = []
    for n, tag in enumerate(plan["order"]):
        src, _ = configure(tag)
        exe, digest = binary[tag]
        log = P / f"read-{n}-{tag}.log"
        tmp = D / "tmp" / f"call-{n}-{tag}"
        tmp.mkdir()
        fs = volume(tmp)
        need(fs == plan["volume"], "volume")
        os.environ["TMPDIR"] = str(tmp)
        os.environ["TRNM_TRACE_ARCHIVE96"] = "1"
        row = dict(index=n, arm=tag, tree=trees[tag]["tree"], exe_sha256=digest, argv=[exe.name, *FLAGS],
                   tmpdir=str(tmp.relative_to(D)), filesystem=fs, TRNM_TRACE_ARCHIVE96="1", started_utc_ns=time.time_ns(), before_free=available())
        record(log.with_suffix(".start"), row)
        with log.open("xb") as out:
            job = subprocess.Popen([str(exe), *FLAGS], cwd=src / "trillionnium", stdout=out,
                                   stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL)
            rc = job.wait()
        row.update(finished_utc_ns=time.time_ns(), pid=job.pid, after_free=shutil.disk_usage(D).free, rc=rc,
                   nbytes=log.stat().st_size, sha256=sha(log), name=log.name)
        record(log.with_suffix(".json"), row)
        print("result", n, tag, rc, log.read_text()[-640:], flush=True)
        trials.append(row)
    for tag, (exe, digest) in binary.items():
        need(sha(exe) == digest, "unchanged binary " + tag)
    record(P / "complete.json", dict(order=plan["order"], results=trials, rechecked=True))
    print("complete", [r["rc"] for r in trials], flush=True)


if __name__ == "__main__":
    run()
