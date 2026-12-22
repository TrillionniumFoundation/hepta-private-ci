"""ROOT-owned metadata admission and one original H science process."""
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
os.umask(0o077)
ROOTS = {
    "/home/qian-qi/HeptaRuntimeTasks/ndu-terminal-common-theta-family-v1": ("warm", 1270),
    "/home/qian-qi/HeptaRuntimeTasks/ndu-terminal-common-theta-family-cold-v1": ("cold", 470)}
SOURCE = (36914, "1ba7eb6d194f7dda8b81bb7234ab5c4f4e6d960c3e68cd89ee0f4dc5836b0a22")
EXE = "/home/qian-qi/HeptaRuntimeTasks/ndu-embeddinggemma2-cpu-20261218-v6/venv/bin/python"
def need(value, reason):
    if not value:
        raise ValueError(reason)
def read(path, size, digest):
    path = Path(path)
    need(path.is_absolute() and path.resolve() == path and 0 <= size <= 8 << 20,
         "canonical bounded input")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as stream:
        before = os.fstat(stream.fileno())
        need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and before.st_size == size,
             "complete ordinary file")
        raw = stream.read(size+1)
        after = os.fstat(stream.fileno())
    stamp = lambda x: (x.st_dev, x.st_ino, x.st_size, x.st_mtime_ns, x.st_ctime_ns)
    need(stamp(before) == stamp(after) and len(raw) == size
         and hashlib.sha256(raw).hexdigest() == digest, "unchanged complete pin")
    return raw
need(len(sys.argv) == 5, "root, input size, full digest, fresh contract nonce")
root_name, input_size, input_sha, nonce = sys.argv[1:]
need(root_name in ROOTS and input_size.isdecimal()
     and re.fullmatch("[0-9a-f]{64}", input_sha)
     and re.fullmatch("[0-9a-f]{32}", nonce), "closed ROOT-bound request")
root = Path(root_name)
phase, service = ROOTS[root_name]
source, inputs = root/"source"/"run_common_theta.py", root/"INPUT.json"
read(source, *SOURCE)
cfg = json.loads(read(inputs, int(input_size), input_sha))
need(cfg["schema"] == "terminal-common-theta-three-arm-execution.v1" and cfg["phase"] == phase
     and cfg["task_root"] == root_name and cfg["output_root"] == str(root/"actual_one")
     and cfg["cpu_affinity"] == [5] and cfg["budget"]["service_seconds"] == service
     and cfg["budget"]["memory_bytes"] == 2147483648
     and cfg["python"]["path"] == EXE, "same frozen concrete contract")
need(all(not (root/name).exists() for name in ("actual_one", "ROOT_BOOTSTRAP.json", "tmp")),
     "new unstarted task; never replay original science")
for name, pin in cfg["sources"].items():
    need(Path(pin["path"]) == root/"source"/name, "closed current source path")
    read(pin["path"], pin["bytes"], pin["sha256"])
read(Path(EXE).resolve(strict=True), cfg["python"]["bytes"], cfg["python"]["sha256"])
private_tmp=root/"tmp"
private_tmp.mkdir(mode=0o700,exist_ok=False)
tmp_stat=private_tmp.lstat()
need(stat.S_ISDIR(tmp_stat.st_mode) and stat.S_IMODE(tmp_stat.st_mode)==0o700
     and tmp_stat.st_uid==os.geteuid() and private_tmp.resolve()==private_tmp,
     "fresh owner-controlled task TMPDIR")
os.environ["TMPDIR"]=str(private_tmp)
import tempfile
tempfile.tempdir=None
need(Path(tempfile.gettempdir())==private_tmp, "private TMPDIR before any subprocess or science import")
entries = [line[3:] for line in Path("/proc/self/cgroup").read_text().splitlines()
           if line.startswith("0::")]
need(len(entries) == 1, "one original H cgroup")
cgroup = Path("/sys/fs/cgroup")/entries[0].lstrip("/")
unit = cgroup.name
need(re.fullmatch("hepta-runtime-job-[0-9a-f]+-[0-9a-f]+-[0-9a-f]+[.]service", unit)
     and 5 in os.sched_getaffinity(0), "own new native unit and fixed CPU available")
need((cgroup/"memory.max").read_text().strip() == "2147483648"
     and (cgroup/"cpu.max").read_text().strip() == "100000 100000",
     "request-applied finite resource envelope")
change = subprocess.run(
    ["/usr/bin/systemctl", "--user", "set-property", "--runtime", unit, "MemorySwapMax=0"],
    stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=15)
need(len(change.stdout) <= 4096 and len(change.stderr) <= 4096, "finite carrier output")
if change.returncode:
    print(json.dumps(dict(carrier_setup_failure=True, returncode=change.returncode,
                          stdout=change.stdout.decode(), stderr=change.stderr.decode())), flush=True)
    raise SystemExit(1)
os.sched_setaffinity(0, {5})
limits = {name: (cgroup/name).read_text().strip()
          for name in ("memory.max", "memory.swap.max", "cpu.max")}
need(limits == {"memory.max": "2147483648", "memory.swap.max": "0", "cpu.max": "100000 100000"}
     and os.sched_getaffinity(0) == {5} and os.getpriority(os.PRIO_PROCESS, 0) == 15,
     "actual whole-unit admission")
for key in ("ATEN_CPU_CAPABILITY", "DNNL_DEFAULT_FPMATH_MODE", "MKL_CBWR",
            "MKL_DEBUG_CPU_TYPE", "ONEDNN_DEFAULT_FPMATH_MODE", "LD_LIBRARY_PATH",
            "LD_PRELOAD", "PYTHONPATH", "PYTHONHOME"):
    os.environ.pop(key, None)
os.environ.update(TMPDIR=str(root/"tmp"), PATH=str(Path(EXE).parent)+":/usr/bin:/bin",
                  PYTHONNOUSERSITE="1", PYTHONDONTWRITEBYTECODE="1", OMP_NUM_THREADS="1",
                  MKL_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", NUMEXPR_NUM_THREADS="1",
                  VECLIB_MAXIMUM_THREADS="1")
record = dict(schema="root-terminal-common-theta-bootstrap.v1", phase=phase,
              input_sha256=input_sha, source_sha256=SOURCE[1], own_unit=unit, limits=limits,
              affinity=[5], nice=15, bootstrap_systemctl_calls=1,
              changes_only_own_new_H_unit=True, H_supervisor_timeout_seconds=service,
              systemd_RuntimeMaxSec_set=False, new_contract_nonce=nonce,
              prior_jobs_replayed=False, scientific_child_processes_maximum=int(phase=="warm"),
              scientific_parent_child_same_H_cgroup=True, whole_unit_CPU_charged_by_science=True,
              old_units_modified=False,private_tmp=str(private_tmp),private_tmp_owner=tmp_stat.st_uid,
              private_tmp_mode="0700",private_tmp_verified_before_subprocess=True,
              global_tmp_modified=False)
with (root/"ROOT_BOOTSTRAP.json").open("x") as stream:
    json.dump(record, stream, sort_keys=True)
    stream.flush()
    os.fsync(stream.fileno())
print(json.dumps(record, sort_keys=True), flush=True)
os.chdir(root)
os.execv(EXE, [EXE, "-I", "-B", "-u", str(source), "--input", str(inputs),
              "--input-sha256", input_sha])
