"""Offline Linux scheduler and CPU-clock test. Does not start or impersonate Agentd."""
import ctypes
from hashlib import sha256
import json
import os
from pathlib import Path
import resource
import subprocess
import sys
from tempfile import TemporaryDirectory
import time

CARGO = """[package]
name = "owner_scheduler_probe"
version = "0.0.0"
edition = "2024"
[dependencies]
tokio = { version = "1", features = ["rt-multi-thread", "sync", "time", "net"] }
rustix = { version = "1", features = ["time"] }
[profile.test]
incremental = false
debug = 0
opt-level = 2
[workspace]
"""
RUNTIME = """fn owner_runtime(mode: &str) -> tokio::runtime::Runtime {
    let mut builder = match mode {
        "two" => {
            let mut pool = tokio::runtime::Builder::new_multi_thread();
            pool.worker_threads(2);
            pool
        }
        "current" => tokio::runtime::Builder::new_current_thread(),
        _ => panic!("unsupported sample runtime"),
    };
    builder.enable_all().build().unwrap()
}
"""
NANO = """#[cfg(target_os = "linux")]
fn runtime_ns() -> u64 {
    let t = rustix::time::clock_gettime(rustix::time::ClockId::ProcessCPUTime);
    u64::try_from(t.tv_sec).unwrap() * 1_000_000_000 + u64::try_from(t.tv_nsec).unwrap()
}
"""
SOURCE = RUNTIME + NANO + r"""
#[test]
fn exercise() {
    use std::io::Write;
    let policy = std::env::var("COMPONENT_RUNTIME_MODE").unwrap();
    let runtime = owner_runtime(&policy);
    runtime.block_on(async {
        let observed = tokio::runtime::Handle::current().runtime_flavor();
        assert!(match policy.as_str() {
            "two" => observed == tokio::runtime::RuntimeFlavor::MultiThread,
            "current" => observed == tokio::runtime::RuntimeFlavor::CurrentThread,
            _ => false,
        });
        let (send, mut recv) = tokio::sync::mpsc::channel::<(u64,tokio::sync::oneshot::Sender<u64>)>(2);
        let job = tokio::spawn(async move {
            let mut count = 0;
            while let Some((item, reply)) = recv.recv().await {
                let projected = tokio::task::spawn_blocking(move || item*3+1).await.unwrap();
                reply.send(projected).unwrap();
                count += 1;
            }
            count
        });
        let mut marks = Vec::new();
        for n in 0..39 {
            let (tx, rx) = tokio::sync::oneshot::channel();
            send.send((n,tx)).await.unwrap();
            assert_eq!(rx.await.unwrap(),n*3+1);
            let stamp = runtime_ns();
            marks.push(stamp.to_string());
            if matches!(n,18|23|32) {
                println!("CUT {n}");
                std::io::stdout().flush().unwrap();
                let mut line = String::new();
                std::io::stdin().read_line(&mut line).unwrap();
                assert_eq!(line,format!("NEXT {n}\n"),"UNEXPECTED_ACK");
            }
        }
        drop(send);
        assert_eq!(job.await.unwrap(),39);
        println!("POINTS {} {}",policy,marks.join(" "));
    });
}
"""
MODE = {"R":"two","T":"current"}
CUTS = (18,23,32)


def check(condition, why):
    if not condition:
        raise ValueError(why)


def process(pid):
    clock = ctypes.c_int()
    call = ctypes.CDLL(None).clock_getcpuclockid
    call.argtypes = (ctypes.c_int,ctypes.POINTER(ctypes.c_int))
    call.restype = ctypes.c_int
    check(call(pid,ctypes.byref(clock))==0,"clock access")
    return time.clock_gettime_ns(clock.value)


def charges():
    usage = resource.getrusage(resource.RUSAGE_CHILDREN)
    return int(round(1e6*(usage.ru_utime+usage.ru_stime))),time.process_time_ns()


def batch(exe, folder, env, arm, lanes):
    import signal
    p = []
    def expired(*args):
        raise TimeoutError("component handoff")
    signal.signal(signal.SIGALRM,expired)
    signal.alarm(90)
    begin = time.monotonic_ns()
    start_host,start_cpu = charges()
    try:
        for _ in range(lanes):
            p.append(subprocess.Popen([exe,"--exact","exercise","--nocapture"],
                     env=dict(env,COMPONENT_RUNTIME_MODE=MODE[arm]), cwd=folder,
                     stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE))
        phases = []
        for index in CUTS:
            for worker in p:
                for _ in range(12):
                    msg = worker.stdout.readline(4097)
                    check(0<len(msg)<4097,"framing")
                    if msg.startswith(b"CUT "):
                        check(msg==f"CUT {index}\n".encode(),"stage")
                        break
                else:
                    raise ValueError("missing stage")
            phases.append([process(worker.pid) for worker in p])
            for worker in p:
                worker.stdin.write(f"NEXT {index}\n".encode())
                worker.stdin.flush()
        observed = []
        for worker in p:
            out,err = worker.communicate(timeout=25)
            check(not err and worker.returncode==0 and b"1 passed; 0 failed" in out,"worker")
            [line] = [v for v in out.decode().splitlines() if v.startswith("POINTS ")]
            _,policy,*values = line.split()
            times = list(map(int,values))
            check(policy==MODE[arm] and times==sorted(times) and len(times)==39,"sequence")
            observed.append(times)
        complete,driver = charges()
        elapsed = time.monotonic_ns()-begin
        mismatches = sum(not (t[j]<=value<=t[j+1]) for j,values in zip(CUTS,phases,strict=True)
                         for t,value in zip(observed,values,strict=True))
        return dict(arm=arm, lanes=lanes, worker_us=complete-start_host,
                    driver_ns=driver-start_cpu, elapsed_ns=elapsed,
                    sum_cuts_ns=[sum(col) for col in phases],
                    sum_last_ns=sum(x[-1] for x in observed),
                    inconsistent_cut_count=mismatches)
    finally:
        signal.alarm(0)
        for job in p:
            if job.poll() is None:
                job.terminate()
            job.wait(timeout=5)


def execute():
    os.umask(0o077)
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    cpus = os.sched_getaffinity(0)
    os.sched_setaffinity(0,{1 if 1 in cpus else min(cpus)})
    with TemporaryDirectory(dir=".") as tmp:
        d = Path(tmp).resolve()
        (d/"src").mkdir()
        (d/"Cargo.toml").write_text(CARGO)
        (d/"src/lib.rs").write_text(SOURCE)
        env = {k:v for k,v in os.environ.items() if not k.startswith(
            ("CARGO_PROFILE_", "HEPTA_", "COMPONENT_", "RUSTC_WORKSPACE_WRAPPER",
             "RUSTC_WRAPPER","RUSTFLAGS","CARGO_ENCODED_RUSTFLAGS","RUST_TEST_"))}
        env.update(CARGO_NET_OFFLINE="true", CARGO_BUILD_JOBS="1", CARGO_TARGET_DIR=str(d/"obj"),
                   RAYON_NUM_THREADS="1", TMPDIR=str(d), RUST_TEST_THREADS="2",
                   RUSTUP_AUTO_INSTALL="0", RUSTUP_SKIP_UPDATE_CHECK="1")
        cmd = ["cargo","test","--lib","--no-run","--offline","-j1","--quiet","--message-format=json"]
        compiled = subprocess.run(cmd,cwd=d,env=env,stdin=subprocess.DEVNULL,
                                  capture_output=True,timeout=490,text=True)
        data = [json.loads(s) for s in compiled.stdout.splitlines()]
        if compiled.returncode:
            for line in data:
                if line.get("reason")=="compiler-message":
                    print(line["message"]["message"][:180],file=sys.stderr)
            raise RuntimeError("offline compile")
        [exe] = [Path(o["executable"]) for o in data if o.get("executable")]
        versions = {o["target"]["name"]:o["package_id"].split("#")[-1] for o in data
                    if o.get("target",{}).get("name") in ("tokio","rustix")}
        def sha(file):
            return sha256(file.read_bytes()).hexdigest()
        digest = sha(exe)
        for policy in ("bad","two","current"):
            proc = subprocess.run([exe,"--exact","exercise","--nocapture"],cwd=d,
                env=dict(env,COMPONENT_RUNTIME_MODE=policy),input=b"NEXT 999\n",
                capture_output=True,timeout=20)
            reason = b"unsupported sample runtime" if policy=="bad" else b"UNEXPECTED_ACK"
            check(proc.returncode!=0 and reason in proc.stderr, "negative test")
        pilots = [batch(exe,d,env,arm,2) for arm in "RT"]
        pairs = [batch(exe,d,env,arm,16) for arm in "RTTRTRRT"]
        check(digest==sha(exe),"binary drift")
        return dict(binary=digest, source=sha(d/"src/lib.rs"), manifest=sha(d/"Cargo.toml"),
                    lock=sha(d/"Cargo.lock"), versions=versions, agentd=False, qualification=False,
                    rejected=3, cpus=len(os.sched_getaffinity(0)), pilots=pilots, pairs=pairs)


if __name__=="__main__":
    print(json.dumps(execute(),sort_keys=True))
