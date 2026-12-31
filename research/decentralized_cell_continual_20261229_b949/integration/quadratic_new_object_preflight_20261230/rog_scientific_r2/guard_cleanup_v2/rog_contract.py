"""Exact new ROG identity; frozen scientific source and data remain unchanged."""
OBJECT = "b949-quadratic-independent-rog-20261230-r2"
ORIGINAL_SOURCE_OBJECT = "b949-quadratic-frozen-four-seed-20261230-v1"
TASK_ROOT = "/home/qian-qi/hepta-decentralized-b949-20261229/quadratic-independent-rog-20261230-r2"
STAGING = TASK_ROOT + "/staging-guard-v2"
OUTPUT = TASK_ROOT + "/output"
AUDIT = TASK_ROOT + "/guard"
ENV_ROOT = "/home/qian-qi/hepta-decentralized-b949-20261229/quadratic-isolated-cpu-env-20261230-r2"
VENV = ENV_ROOT + "/venv"
INTERPRETER = {"path": VENV + "/bin/python", "bytes": 7477160,
               "sha256": "52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41"}
ENV_MANIFEST = {"path": ENV_ROOT + "/receipts/ENVIRONMENT_FILES.json", "bytes": 3324810,
                "sha256": "c1c71247ebfc5bd8741efc2d846af4be21bf61f3387d491d984628bd1c3b4fd1"}
SOURCE_NAMES = ("rog_runtime_guard.py", "rog_process_guard.py", "rog_runtime_common.py",
                "rog_science_child.py", "rog_guard_control_fixture.py", "rog_contract.py", "cloud_entry.py")
FROZEN_ENTRY = {"bytes": 5235, "sha256": "9249d347012d2a13a6cea0a94344ed1ecdc1836331ef8c11da87d27ca63cf88a"}
INPUTS = [
    {
        "name": "original_whitelist.tar.gz",
        "bytes": 1098016,
        "sha256": "50bf6b6b8ef7161bf80dae32786bd80b0b2b6d4fe31f75cca3551f4f43ed8b24"
    },
    {
        "name": "quadratic_executor.tar.gz",
        "bytes": 35463,
        "sha256": "0ab552a2c3216c8aef1c2fb9cb81543e6ab71400ee0dd61a4d83a4e80346b534"
    }
]
RESOURCES = {
    "wall_seconds": 600,
    "internal_work_deadline_seconds": 570,
    "cpu_quota_percent": 200,
    "memory_max_bytes": 17179869184,
    "cpu_soft_seconds": 550,
    "cpu_hard_seconds": 560,
    "address_space_bytes": 17179869184,
    "file_bytes": 4194304,
    "nofile": 64,
    "core_bytes": 0,
    "nice": 15,
    "affinity": [
        0,
        1
    ],
    "torch_threads": 2,
    "torch_interop_threads": 1,
    "blas_threads": 2,
    "max_process_rss_bytes": 1073741824,
    "max_numeric_bytes": 134217728,
    "max_working_files_bytes": 134217728,
    "max_final_artifact_bytes": 33554432
}
SEEDS = [2941, 2942, 2943, 2944]
ARTIFACT_NAMES = [
    "quadratic_BOOTSTRAP.json",
    "quadratic_QUALIFICATION.json",
    "quadratic_PREFLIGHT.json",
    "quadratic_RESULTS.json",
    "quadratic_PROGRESS.json",
    "quadratic_SUPERVISOR.json",
    "quadratic_ARTIFACTS.json",
    "quadratic_qualification.stdout.txt",
    "quadratic_qualification.stderr.txt",
    "quadratic_worker.stdout.txt",
    "quadratic_worker.stderr.txt",
    "quadratic_2941_STATUS.json",
    "quadratic_2941_moments.npz",
    "quadratic_2941_readout.npz",
    "quadratic_2941_validation.npz",
    "quadratic_2942_STATUS.json",
    "quadratic_2942_moments.npz",
    "quadratic_2942_readout.npz",
    "quadratic_2942_validation.npz",
    "quadratic_2943_STATUS.json",
    "quadratic_2943_moments.npz",
    "quadratic_2943_readout.npz",
    "quadratic_2943_validation.npz",
    "quadratic_2944_STATUS.json",
    "quadratic_2944_moments.npz",
    "quadratic_2944_readout.npz",
    "quadratic_2944_validation.npz"
]

