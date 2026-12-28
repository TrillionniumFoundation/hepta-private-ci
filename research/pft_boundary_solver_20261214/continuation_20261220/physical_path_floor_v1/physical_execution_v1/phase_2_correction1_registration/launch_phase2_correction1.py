"""One explicitly registered correction of an import-before-controller launch failure.
This wrapper does not change frozen scientific sources, inputs, options or gates.
It never relaunches owners and never overwrites the failed operator attempt.
"""
from pathlib import Path
import hashlib
import importlib.metadata
import json
import os
import sys
import time

PYTHON = "/home/qian-qi/HeptaRuntimeTasks/pft-aa90530a-runtime-recovery-v1/venv/bin/python"
ROOT = Path("/home/qian-qi/HeptaRuntimeTasks/pft-aa90530a-physical-floor-v1")
SOURCE = Path("/home/qian-qi/HeptaRuntimeTasks/pft-aa90530a-physical-floor-v1/repo/research/pft_boundary_solver_20261214/continuation_20261220/physical_path_floor_v1")
MODEL = "/home/qian-qi/HeptaRuntimeTasks/pft-aa90530a-runtime-recovery-v1/model/pythia-14m"
EXPECTED_FILES = json.loads("{\"/home/qian-qi/HeptaRuntimeTasks/pft-aa90530a-physical-floor-v1/prepared_v1/owner_0/INPUT.json\":\"d7eb0d32c6510c38f164802e896af9e6a56816c0678427c1dd4fca2c8126ff94\",\"/home/qian-qi/HeptaRuntimeTasks/pft-aa90530a-physical-floor-v1/prepared_v1/owner_0/phase_1_request.json\":\"404f81762d72ab4269cadcc11bc39ce0f6debebf3f9771c0d9384d7fb255a431\",\"/home/qian-qi/HeptaRuntimeTasks/pft-aa90530a-physical-floor-v1/prepared_v1/owner_0/phase_1_result.json\":\"98f0d80e176b4146559cef751071af6977ebfda7d238b52a7f6e85ec12bbe04a\",\"/home/qian-qi/HeptaRuntimeTasks/pft-aa90530a-physical-floor-v1/prepared_v1/owner_0/phase_2_request.json\":\"cc5337c90acbb503def9f5e95afe9617b8ed91bd9a56a94bc93b44d480fea4fb\",\"/home/qian-qi/HeptaRuntimeTasks/pft-aa90530a-physical-floor-v1/prepared_v1/owner_0/phase_2_result.json\":\"d7c0a2595c464e405b45779e628ff53aed30a9fef20bbb3fe9fca765c0771bc4\",\"/home/qian-qi/HeptaRuntimeTasks/pft-aa90530a-physical-floor-v1/prepared_v1/owner_0/phase_2_residual.json\":\"245e07fca5b9e6988b599a9ebe35bd29b592c7ec75ab0300a7fdf6711b1af123\",\"/home/qian-qi/HeptaRuntimeTasks/pft-aa90530a-physical-floor-v1/prepared_v1/owner_1/INPUT.json\":\"aa98c5a15c59b4609df115907417603d27326ed623fbb778bc4fef4f26cd0574\",\"/home/qian-qi/HeptaRuntimeTasks/pft-aa90530a-physical-floor-v1/prepared_v1/owner_1/phase_1_request.json\":\"d5f71baf1c2cadc397ef8c3c8e34809e4a42284ba6ee8b049b73821efcc92d1b\",\"/home/qian-qi/HeptaRuntimeTasks/pft-aa90530a-physical-floor-v1/prepared_v1/owner_1/phase_1_result.json\":\"f4719d91ba8d1bdd842009b25858ac22480d46047c24055dee6c367a6e395894\",\"/home/qian-qi/HeptaRuntimeTasks/pft-aa90530a-physical-floor-v1/prepared_v1/owner_1/phase_2_request.json\":\"c55a659fb3341023a969ce08d3c400974b7abb6ed90fe04945345e82424fe0a7\",\"/home/qian-qi/HeptaRuntimeTasks/pft-aa90530a-physical-floor-v1/prepared_v1/owner_1/phase_2_result.json\":\"e7b71cbf328084774a8af768372d8e9ae1555c4debac33cc34ebfce9f7f5236b\",\"/home/qian-qi/HeptaRuntimeTasks/pft-aa90530a-physical-floor-v1/prepared_v1/owner_1/phase_2_residual.json\":\"ef1f1abfe77848ced2ab0015d23eb60f4b8892efa6a7ab704b6ea75ddf85eddf\",\"/home/qian-qi/HeptaRuntimeTasks/pft-aa90530a-physical-floor-v1/repo/research/pft_boundary_solver_20261214/continuation_20261220/physical_path_floor_v1/SOURCE_FREEZE.json\":\"2b8a4f34406dc8dd622189da1a4d12ab8ba9e66031739a8c63b7c90729b413bc\",\"/home/qian-qi/HeptaRuntimeTasks/pft-aa90530a-physical-floor-v1/repo/research/pft_boundary_solver_20261214/continuation_20261220/physical_path_floor_v1/run_local_stage.py\":\"f8e139c85cc21074f991c29d24f30b801c4c24ee2a608144c44bb572e1b5f392\",\"/home/qian-qi/HeptaRuntimeTasks/pft-aa90530a-physical-floor-v1/repo/research/pft_boundary_solver_20261214/continuation_20261220/physical_path_floor_v1/coordinator.py\":\"4a78e958a050956e889c0913c895e08f6d8c7ab5cf3bab5d883bf5cff5daa052\",\"/home/qian-qi/HeptaRuntimeTasks/pft-aa90530a-physical-floor-v1/prepared_v1/RUN_MANIFEST.json\":\"7e8ab14685844515f63c0f1037822397043933ef0e71a8c0df1e59fc398fb15a\",\"/home/qian-qi/HeptaRuntimeTasks/pft-aa90530a-physical-floor-v1/prepared_v1/PROBLEM_IDENTITY.json\":\"ea8db2f2d162e3175cca4c40e62428c1968deb529b8643c91687084ad5092a5c\",\"/home/qian-qi/HeptaRuntimeTasks/pft-aa90530a-physical-floor-v1/prepared_v1/COORDINATOR_INPUTS.npz\":\"728399eb1bdd0ebf8546680a73c4fdebdd8bde00cfa3b89501b3ff76849484f5\",\"/home/qian-qi/HeptaRuntimeTasks/pft-aa90530a-physical-floor-v1/prepared_v1/DISPATCH_REGISTRATION.json\":\"1f0f82eab9fc14b4b9a8ec1274ff26a8a404e353ef5d03731b3e3df5924fd531\",\"/home/qian-qi/HeptaRuntimeTasks/pft-aa90530a-physical-floor-v1/prepared_v1/PHASE1_CONTROLLER.json\":\"af658f38c019cd28f71de00a47ed48eaa5743e76018e59d54dae1088454a2a56\",\"/home/qian-qi/HeptaRuntimeTasks/pft-aa90530a-physical-floor-v1/prepared_v1/PROJECTION.json\":\"1aff9923f71f36a270d52e318e86c6950bb37f0559e4b56e1b01641aa2b5f4a2\",\"/home/qian-qi/HeptaRuntimeTasks/pft-aa90530a-physical-floor-v1/prepared_v1/phase_1_transport.json\":\"cd411673f1e0f1438072bbb6493de3f0583586036755d413609ba2c24fad4741\",\"/home/qian-qi/HeptaRuntimeTasks/pft-aa90530a-physical-floor-v1/prepared_v1/PROJECTION.npz\":\"277a524162a1fc978e55101a4a78d3133511ac9a502208c64d4e370a89e0b18b\",\"/home/qian-qi/HeptaRuntimeTasks/pft-aa90530a-physical-floor-v1/prepared_v1/phase_2_transport.json\":\"c1bac965e19683816ccaa63952df2eb3546482e0335657c3e221e07ae08c7aa9\",\"/home/qian-qi/HeptaRuntimeTasks/pft-aa90530a-physical-floor-v1/PHASE2_COORDINATOR_EXEC_STARTED.json\":\"38a2250b4f5ee402cbc7bd955b144951315b3b574b371dabe31ec66f4b0536b3\",\"/home/qian-qi/HeptaRuntimeTasks/pft-aa90530a-physical-floor-v1/PHASE2_COORDINATOR.stdout.log\":\"e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855\",\"/home/qian-qi/HeptaRuntimeTasks/pft-aa90530a-physical-floor-v1/PHASE2_COORDINATOR.stderr.log\":\"ddb794ad47e9961378225f1cde98b4135e7da60f26d189e4e21ebb9a617b54d8\"}")
MUST_BE_ABSENT = ["PHASE2_CONTROLLER_STARTED.json","PHASE2_CONTROLLER.json","PULLBACK.json","PULLBACK.npz","owner_0/phase_3_request.json","owner_1/phase_3_request.json","PHASE3_CONTROLLER_STARTED.json","PHYSICAL_PROPOSAL.npz"]
EXPECTED_PACKAGES = {"numpy": "2.3.5", "scipy": "1.17.0", "torch": "2.10.0+cpu",
                     "transformers": "4.57.3", "threadpoolctl": "3.6.0"}
SOURCE_COMMIT = "4e434a54af16801763835e65979decbad6fe69e0"
FAILED_JOB_ID = "1a296cf78f1-d253-2375"

def fail(message):
    raise RuntimeError(message)

if sys.executable != PYTHON or sys.prefix != str(Path(PYTHON).parent.parent):
    fail("absolute registered virtualenv interpreter/prefix mismatch")
if sys.prefix == sys.base_prefix:
    fail("virtualenv is not active")
packages = {name: importlib.metadata.version(name) for name in EXPECTED_PACKAGES}
if packages != EXPECTED_PACKAGES:
    fail("registered package identities differ")
observed = {}
for filename, expected in EXPECTED_FILES.items():
    path = Path(filename)
    if path.is_symlink() or not path.is_file():
        fail("bound file not a regular non-symlink: " + filename)
    observed[filename] = hashlib.sha256(path.read_bytes()).hexdigest()
    if observed[filename] != expected:
        fail("immutable prior evidence changed: " + filename)
for name in MUST_BE_ABSENT:
    path = ROOT / "prepared_v1" / name
    if path.exists() or path.is_symlink():
        fail("science or later-stage output already exists; no replay: " + name)

relative = next(line.split(":", 2)[2] for line in Path("/proc/self/cgroup").read_text().splitlines()
                if line.startswith("0::"))
cgroup = Path("/sys/fs/cgroup") / relative.lstrip("/")
resources = {"cpu_max": (cgroup / "cpu.max").read_text().strip(),
             "memory_max": (cgroup / "memory.max").read_text().strip(),
             "nice": os.getpriority(os.PRIO_PROCESS, 0)}
if resources != {"cpu_max": "100000 100000", "memory_max": "1073741824", "nice": 15}:
    fail("registered coordinator resource admission differs")
environment = {name: os.environ.get(name) for name in (
    "OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS", "MALLOC_ARENA_MAX")}
if any(value != "2" for value in environment.values()):
    fail("registered coordinator environment differs")

argv = [PYTHON, "-u", "-B", str(SOURCE / "run_local_stage.py"), "phase2",
        "--model", MODEL, "--output", str(ROOT / "prepared_v1"),
        "--source-commit", SOURCE_COMMIT]
record = {
    "schema": "pft.physical-path-floor.phase2-correction-exec-start.v1",
    "correction_id": "phase2-interpreter-correction1",
    "argv": argv, "actual_sys_executable": sys.executable,
    "actual_sys_prefix": sys.prefix, "packages": packages,
    "source_commit": SOURCE_COMMIT,
    "source_freeze_sha256": "2b8a4f34406dc8dd622189da1a4d12ab8ba9e66031739a8c63b7c90729b413bc",
    "run_manifest_sha256": "7e8ab14685844515f63c0f1037822397043933ef0e71a8c0df1e59fc398fb15a",
    "failed_operator_job_id": FAILED_JOB_ID,
    "operator_launch_failures": 1, "corrected_launches": 1,
    "phase2_total_operator_launches": 2,
    "scientific_coordinator_executions_before_correction": 0,
    "prior_owner_scientific_jobs": 4, "owners_relaunched": 0,
    "verified_prior_file_sha256": observed,
    "required_scientific_outputs_absent": MUST_BE_ABSENT,
    "resource_observation": resources, "environment": environment,
    "outer_timeout_seconds": 1200, "automatic_retries": 0,
    "wrapper_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
    "exec_unix_seconds": time.time(), "pid_before_exec": os.getpid()
}
with (ROOT / "PHASE2_CORRECTION1_EXEC_STARTED.json").open("x") as stream:
    json.dump(record, stream, indent=2)
    stream.write("\n")
    stream.flush()
    os.fsync(stream.fileno())
out = os.open(ROOT / "PHASE2_CORRECTION1.stdout.log",
              os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
err = os.open(ROOT / "PHASE2_CORRECTION1.stderr.log",
              os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
os.dup2(out, 1)
os.dup2(err, 2)
os.close(out)
os.close(err)
os.execv(PYTHON, argv)
