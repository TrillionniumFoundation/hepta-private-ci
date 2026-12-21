"""ROOT exact resource admission before the fixed synthetic functional runner."""
import hashlib, json, os, resource, stat, sys, time
from pathlib import Path
SPEC = json.loads("{\"schema\":\"ROOT-anchored-functional-carrier.v1\",\"task_root\":\"/home/qian-qi/HeptaRuntimeTasks/ndu-anchored-feedback-functional-v1\",\"unit\":\"hepta-anchored-feedback-functional-v1.service\",\"input\":{\"name\":\"FUNCTIONAL_INPUT.json\",\"bytes\":2080,\"sha256\":\"11f08da14f88e28cbf2719f196661c6bae70133ba7bd1216b90551a8ab327d5b\",\"git_blob\":\"c853e5d0197e195d5bd2cc214ebf410e65c9498a\"},\"staged_files\":[{\"name\":\"anchored_feedback.py\",\"bytes\":5060,\"sha256\":\"310cb6d7df7d0d56b3f41e5531b2e113c4a684394d7a1dc704bcbea43c6c4ade\",\"git_blob\":\"da83ea30476329cf4bb751005b7e6295ee08c425\"},{\"name\":\"test_anchored_feedback.py\",\"bytes\":10129,\"sha256\":\"573e4d8589c1a999dba0751e314c0aa4c66a8d93516bf58362d861717149673f\",\"git_blob\":\"772ff7b10c30a37dfdcab285afa2d0421d446490\"},{\"name\":\"run_functional.py\",\"bytes\":9420,\"sha256\":\"7379427106b8246331c0e3c08a6fadb03ac60aaa95adf021898c0e73376df74c\",\"git_blob\":\"8b9e48118c574dfedc4cd0860336d3ccc77b659b\"},{\"name\":\"FUNCTIONAL_INPUT.json\",\"bytes\":2080,\"sha256\":\"11f08da14f88e28cbf2719f196661c6bae70133ba7bd1216b90551a8ab327d5b\",\"git_blob\":\"c853e5d0197e195d5bd2cc214ebf410e65c9498a\"}],\"python\":\"/home/qian-qi/HeptaRuntimeTasks/ndu-embeddinggemma2-cpu-20261218-v6/venv/bin/python\",\"runner\":\"/home/qian-qi/HeptaRuntimeTasks/ndu-anchored-feedback-functional-v1/inputs/run_functional.py\",\"argv\":[\"--input\",\"/home/qian-qi/HeptaRuntimeTasks/ndu-anchored-feedback-functional-v1/inputs/FUNCTIONAL_INPUT.json\",\"--input-sha256\",\"11f08da14f88e28cbf2719f196661c6bae70133ba7bd1216b90551a8ab327d5b\"],\"memory_max\":1073741824,\"memory_swap_max\":0,\"cpu_max\":\"100000 100000\",\"affinity\":[0],\"nice\":15,\"rlimit_cpu\":[12,13],\"scientific_calls_before_exec\":0}")
def need(ok, why):
    if not ok:
        raise ValueError(why)
def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
            "git_blob": hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()}
def read_small(path, cap):
    with open(path, "rb") as stream:
        raw = stream.read(cap+1)
    need(len(raw) <= cap, "bounded resource read")
    return raw.decode("ascii")
def main():
    os.umask(0o077)
    root = Path(SPEC["task_root"])
    need(root.is_absolute() and root.resolve() == root and root.is_dir(), "exact staged root")
    need(not (root/"ROOT_CARRIER_ADMISSION.json").exists(), "carrier admission must be new")
    resource.setrlimit(resource.RLIMIT_CPU, tuple(SPEC["rlimit_cpu"]))
    raw_cgroup = read_small("/proc/self/cgroup", 16384)
    lines = [line[3:] for line in raw_cgroup.splitlines() if line.startswith("0::")]
    need(len(lines) == 1, "one unified cgroup v2 membership")
    rel = lines[0]
    need(rel.startswith("/") and ".." not in Path(rel).parts, "canonical cgroup membership")
    need(Path(rel).name == SPEC["unit"], "dedicated expected systemd unit")
    cg = Path("/sys/fs/cgroup"+rel)
    observed = {name: read_small(cg/name, 16384).strip()
                for name in ("memory.max", "memory.swap.max", "cpu.max", "cpu.stat")}
    need(observed["memory.max"] == str(SPEC["memory_max"]), "actual MemoryMax")
    need(observed["memory.swap.max"] == str(SPEC["memory_swap_max"]), "actual MemorySwapMax")
    need(" ".join(observed["cpu.max"].split()) == SPEC["cpu_max"], "actual single CPU quota and period")
    affinity = sorted(os.sched_getaffinity(0))
    priority = os.getpriority(os.PRIO_PROCESS, 0)
    need(affinity == SPEC["affinity"] and priority == SPEC["nice"], "actual CPU0 and nice15")
    need(list(resource.getrlimit(resource.RLIMIT_CPU)) == SPEC["rlimit_cpu"], "actual process CPU limit")
    checked = []
    for row in SPEC["staged_files"]:
        path = root/"inputs"/row["name"]
        st = path.lstat()
        need(stat.S_ISREG(st.st_mode) and st.st_nlink == 1 and not path.is_symlink(),
             "ordinary singly linked staged input")
        need(path.resolve().parent == root/"inputs", "staged parent unchanged")
        need(st.st_size == row["bytes"] and st.st_size <= 65536, "fixed staged length")
        raw = path.read_bytes()
        need(pin(raw) == {key: row[key] for key in ("bytes","sha256","git_blob")}, "full staged bytes unchanged")
        checked.append({"name": row["name"], **pin(raw)})
    need(Path(SPEC["python"]).is_file(), "existing pinned interpreter")
    (root/"tmp").mkdir(mode=0o700, exist_ok=False)
    record = {"schema": "ROOT-anchored-functional-carrier-admission.v1", "normal": True,
              "cgroup_membership": rel, "kernel_observed": observed,
              "cpu_affinity": affinity, "nice": priority,
              "RLIMIT_CPU": list(resource.getrlimit(resource.RLIMIT_CPU)),
              "source_files_full_verified_before_exec": checked,
              "runner": SPEC["runner"], "python": SPEC["python"], "input": SPEC["input"],
              "wall_monotonic_at_admission": time.monotonic(),
              "cpu_seconds_before_exec": time.process_time(),
              "RuntimeMaxSec_requested_not_measured_here": 30,
              "Torch_or_model_import_before_exec": False,
              "scientific_calls_before_exec": 0}
    raw = (json.dumps(record, sort_keys=True, separators=(",",":"))+"\n").encode()
    fd = os.open(root/"ROOT_CARRIER_ADMISSION.json", os.O_WRONLY|os.O_CREAT|os.O_EXCL, 0o600)
    with os.fdopen(fd, "wb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    dfd = os.open(root, os.O_RDONLY|os.O_DIRECTORY)
    try:
        os.fsync(dfd)
    finally:
        os.close(dfd)
    print(json.dumps({"carrier_admission": pin(raw), "normal": True}, sort_keys=True), flush=True)
    os.execv(SPEC["python"], [SPEC["python"], "-I", "-B", "-u", SPEC["runner"], *SPEC["argv"]])
try:
    main()
except Exception as error:
    print(json.dumps({"schema":"ROOT-anchored-functional-carrier-failure.v1",
                      "normal":False,"error_type":type(error).__name__,"reason":str(error),
                      "no_automatic_retry":True},sort_keys=True),file=sys.stderr,flush=True)
    raise
