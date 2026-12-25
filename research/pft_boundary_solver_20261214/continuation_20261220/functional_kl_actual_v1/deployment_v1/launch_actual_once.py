"""Admit exactly the frozen actual study under its registered ROG environment."""
from pathlib import Path
import datetime
import hashlib
import importlib.metadata
import json
import os
import platform
import sys

PYTHON = "/home/qian-qi/HeptaRuntimeTasks/pft-aa90530a-runtime-recovery-v1/venv/bin/python"
ROOT = Path("/home/qian-qi/HeptaRuntimeTasks/pft-functional-kl-actual-v1-aa90530a")
SOURCE = ROOT / "actual_source_v1/repo/research/pft_boundary_solver_20261214/continuation_20261220/functional_kl_actual_v1"
MODEL = Path("/home/qian-qi/HeptaRuntimeTasks/pft-aa90530a-runtime-recovery-v1/model/pythia-14m")
OUTPUT = ROOT / "actual_runs_v1"
SOURCE_COMMIT = "d7fb3b6e42feeb627d45b7c5c96c590ca4bcd1d6"
FREEZE_SHA256 = "1fea64d51244f2b31b201062e8f78bc0e63fabb7b2e8893f97d065b4899c6eb2"
EXPECTED_PACKAGES = {"numpy":"2.3.5","scipy":"1.17.0","torch":"2.10.0+cpu",
                     "transformers":"4.57.3","threadpoolctl":"3.6.0"}

def digest(path):
    if path.is_symlink() or not path.is_file():
        raise ValueError("bound regular file missing or symlinked: " + str(path))
    return hashlib.sha256(path.read_bytes()).hexdigest()

if sys.executable != PYTHON or sys.prefix != str(Path(PYTHON).parent.parent):
    raise ValueError("registered absolute virtualenv executable/prefix differs")
if sys.prefix == sys.base_prefix or platform.python_version() != "3.12.3":
    raise ValueError("registered isolated Python 3.12.3 required")
packages = {name:importlib.metadata.version(name) for name in EXPECTED_PACKAGES}
if packages != EXPECTED_PACKAGES:
    raise ValueError("registered package versions differ")
freeze_path = SOURCE / "SOURCE_FREEZE.json"
if digest(freeze_path) != FREEZE_SHA256:
    raise ValueError("published source freeze differs")
freeze = json.loads(freeze_path.read_text())
for section,base in (("files",SOURCE),("input_files",SOURCE),("model",MODEL)):
    for relative,sha in freeze[section].items():
        if digest(base/relative) != sha:
            raise ValueError("bound source/input/model bytes differ: " + section + "/" + relative)
protocol = json.loads((SOURCE/"PROTOCOL.json").read_text())
for name,value in protocol["environment_overrides"].items():
    if os.environ.get(name) != value:
        raise ValueError("registered environment differs: " + name)
for path in (OUTPUT, Path(str(OUTPUT)+".run_claim.json"),
             Path(str(OUTPUT)+".execution_receipt.json"),
             Path(str(OUTPUT)+".stdout.log"), Path(str(OUTPUT)+".stderr.log")):
    if path.exists() or path.is_symlink():
        raise ValueError("prior execution identity exists; no replay: " + str(path))

relative = next(line.split(":",2)[2] for line in Path("/proc/self/cgroup").read_text().splitlines()
                if line.startswith("0::"))
cgroup = Path("/sys/fs/cgroup") / relative.lstrip("/")
resource = {"cpu_max":(cgroup/"cpu.max").read_text().strip(),
            "memory_max":(cgroup/"memory.max").read_text().strip(),
            "nice":os.getpriority(os.PRIO_PROCESS,0)}
if resource != {"cpu_max":"200000 100000","memory_max":"2147483648","nice":15}:
    raise ValueError("registered CPU/memory/nice admission differs")

argv = [PYTHON,"-u","-B",str(SOURCE/"execute_registered_actual.py"),
        "--model",str(MODEL),"--output",str(OUTPUT),
        "--source-commit",SOURCE_COMMIT,"--expected-freeze-sha256",FREEZE_SHA256]
receipt = {"schema":"pft.functional-kl-actual.launch-admission.v1",
           "source_commit":SOURCE_COMMIT,"source_freeze_sha256":FREEZE_SHA256,
           "wrapper_sha256":digest(Path(__file__).resolve()),"argv":argv,
           "sys_executable":sys.executable,"sys_prefix":sys.prefix,
           "python":platform.python_version(),"packages":packages,
           "resource_observation":resource,
           "environment":protocol["environment_overrides"],
           "bound_source_count":len(freeze["files"]),
           "bound_input_count":len(freeze["input_files"]),
           "bound_model_count":len(freeze["model"]),
           "npz_member_reads_before_launch":0,"model_loads_before_launch":0,
           "automatic_retries":0,"started_utc":datetime.datetime.now(datetime.timezone.utc).isoformat()}
with (ROOT/"ACTUAL_LAUNCH_ADMISSION_v1.json").open("x") as stream:
    json.dump(receipt,stream,indent=2);stream.write("\n");stream.flush();os.fsync(stream.fileno())
os.execv(PYTHON,argv)

