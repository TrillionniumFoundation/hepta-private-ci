"""Offline Linux, isolated libtest startup probe. Never opens an Agentd store."""
import hashlib
import json
import os
from pathlib import Path
import resource
import subprocess
import tempfile
from time import monotonic_ns, process_time_ns

CARGO = """[package]
name = "synchronous_check"
version = "0.0.0"
edition = "2024"
[dependencies]
tokio = { version = "1", features = ["fs", "io-util", "net", "process", "rt-multi-thread", "signal", "time", "macros"] }
[profile.test]
incremental = false
debug = 0
opt-level = 1
[workspace]
"""
SOURCE = r"""
#[cfg(test)]
mod trial {
    fn inspect_child() -> bool {
        let Some(root) = std::env::var_os("PROBE_DIR") else { return false };
        for i in 0..14_u8 {
            let bytes = std::fs::read(std::path::Path::new(&root).join(i.to_string())).unwrap();
            assert!(bytes.len() == 4096 && bytes.iter().all(|x| *x == i), "READER_CHANGED");
        }
        let stat = std::fs::read_to_string("/proc/self/stat").unwrap();
        let mut p = stat.rsplit_once(") ").unwrap().1.split_ascii_whitespace().skip(11);
        let [u,s]: [u64;2] = std::array::from_fn(|_| p.next().unwrap().parse().unwrap());
        println!("PROBE {u} {s}");
        true
    }
    async fn owner() {
        // This guard ensures the ordinary branch still owns a multi-thread runtime.
        assert_eq!(tokio::runtime::Handle::current().runtime_flavor(),
                   tokio::runtime::RuntimeFlavor::MultiThread);
        assert_eq!(tokio::spawn(async {42}).await.unwrap(), 42);
    }
    #[tokio::test(flavor = "multi_thread", worker_threads = 2)]
    async fn reference() {
        if !inspect_child() { owner().await; }
    }
    #[test]
    fn trial() {
        if !inspect_child() {
            tokio::runtime::Builder::new_multi_thread()
                .worker_threads(2).enable_all().build().unwrap().block_on(owner());
        }
    }
}
"""


def checked(cond, reason):
    if not cond:
        raise ValueError(reason)


def child_cpu():
    item = resource.getrusage(resource.RUSAGE_CHILDREN)
    return (item.ru_utime + item.ru_stime) * 1e6


def run():
    os.umask(0o077)
    available = os.sched_getaffinity(0)
    os.sched_setaffinity(0, {1 if 1 in available else min(available)})
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    with tempfile.TemporaryDirectory(dir=".") as temp:
        work = Path(temp).resolve()
        (work / "src").mkdir()
        (work / "Cargo.toml").write_text(CARGO)
        (work / "src/lib.rs").write_text(SOURCE)
        env = dict(os.environ, CARGO_NET_OFFLINE="true", CARGO_BUILD_JOBS="1",
                   CARGO_TARGET_DIR=str(work / "target"), TMPDIR=str(work),
                   RUST_TEST_THREADS="2", RAYON_NUM_THREADS="1")
        for key in list(env):
            if key.startswith(("HEPTA_", "CARGO_PROFILE_", "RUSTC_WRAPPER", "RUSTFLAGS",
                               "CARGO_ENCODED_RUSTFLAGS", "RUSTC_WORKSPACE_WRAPPER", "PROBE_DIR")):
                del env[key]
        result = subprocess.run(["cargo", "test", "--lib", "--no-run", "--offline",
                                 "--quiet", "-j1", "--message-format=json"],
                                cwd=work, env=env, stdin=subprocess.DEVNULL,
                                capture_output=True, text=True, timeout=420)
        if result.returncode:
            for line in result.stdout.splitlines():
                v = json.loads(line)
                if v.get("reason") == "compiler-message":
                    print(v["message"]["message"])
            raise RuntimeError(result.stderr[:500])
        metadata = [json.loads(line) for line in result.stdout.splitlines()]
        [exe] = [q["executable"] for q in metadata if q.get("executable")]
        [tokio] = [q["package_id"].split("#")[-1] for q in metadata
                   if q.get("target", {}).get("name") == "tokio"]
        objects = work / "files"
        objects.mkdir()
        for i in range(14):
            (objects / str(i)).write_bytes(bytes([i]) * 4096)
        def call(arm, reader=True, negative=False):
            name = "trial::" + {"R": "reference", "T": "trial"}[arm]
            p = subprocess.run([exe, "--exact", name, "--nocapture"],
                               cwd=work, env=dict(env, PROBE_DIR=str(objects)) if reader else env,
                               capture_output=True, stdin=subprocess.DEVNULL, text=True, timeout=15)
            if negative:
                checked(p.returncode != 0 and "READER_CHANGED" in p.stderr, "change accepted")
                return
            checked(p.returncode == 0 and "1 passed; 0 failed" in p.stdout, "reader exit")
            marks = [v for v in p.stdout.splitlines() if v.startswith("PROBE ")]
            checked(len(marks) == int(reader), "mode")
            if reader:
                return sum(map(int, marks[0].split()[1:]))
        def batch(arm, n):
            t0, c0, s0 = monotonic_ns(), child_cpu(), process_time_ns()
            ticks = [call(arm) for _ in range(n)]
            return dict(arm=arm, lane_reads=n, elapsed_ns=monotonic_ns()-t0,
                        child_us=round(child_cpu()-c0), driver_ns=process_time_ns()-s0,
                        usersys_ticks=sum(ticks), zero_tick_children=ticks.count(0))
        for arm in "RT":
            call(arm, reader=False)
        pilots = [batch(a, 2) for a in "RT"]
        pairs = [batch(a, 16) for a in "RTTRTRRT"]
        (objects / "13").write_bytes(b"changed")
        for arm in "RT":
            call(arm, negative=True)
        print(json.dumps(dict(binary=hashlib.sha256(Path(exe).read_bytes()).hexdigest(),
                              source=hashlib.sha256(SOURCE.encode()).hexdigest(),
                              manifest=hashlib.sha256(CARGO.encode()).hexdigest(),
                              lock=hashlib.sha256((work / "Cargo.lock").read_bytes()).hexdigest(),
                              tokio=tokio, pilots=pilots, pairs=pairs, hz=os.sysconf("SC_CLK_TCK"),
                              changed_file_rejected=2, owner_runtime_checks=2, serial=True,
                              agentd=False, qualification=False), sort_keys=True))


if __name__ == "__main__":
    run()
