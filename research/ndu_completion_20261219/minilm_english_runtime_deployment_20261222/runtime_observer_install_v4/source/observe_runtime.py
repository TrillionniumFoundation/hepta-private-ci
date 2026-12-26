"""Fixed MiniLM runtime observation support; no inference or dependency installation."""
from hashlib import sha256
from pathlib import Path
import json
import os
import stat
import sys
import time
import types
import byte_inputs as io
import rescore_runtime as base

ROOT, SOURCE = io.ROOT, io.SOURCE
OUTPUT = ROOT / "run_v1"
NEED = io.require
QUALIFICATION_ROOT = Path("/home/qian-qi/.cache/ndu-mm384-282018-v2")
SYSTEM_ROOTS = (Path("/usr/lib"), Path("/usr/bin"))
VERSIONS = {"numpy": "2.3.5", "onnxruntime": "1.24.1", "tokenizers": "0.22.1"}
LIMITS = {"host_seconds":300,"work_seconds":240,"final_seconds":280,"child_seconds":180,"memory_max_bytes":4294967296,"cpu_quota_percent":100,"parent_read_bytes":3221225472,"child_read_bytes":268435456,"each_loaded_epoch_read_bytes":2147483648,"each_bootstrap_read_bytes":8388608,"parent_write_bytes":134217728,"child_write_bytes":67108864,"evidence_bytes":67108864,"new_root_disk_bytes":268435456,"free_reserve_bytes":2147483648,"child_stdout_bytes":65536,"child_stderr_bytes":4194304,"owner_attempts":1,"encoder_constructor_attempts":1,"forward_calls":0,"retries":0,"parent_read_calls":131072,"child_read_calls":16384,"each_loaded_epoch_read_calls":16384,"each_bootstrap_opens":36}
PYTHON_PIN = {"bytes": 7477160,
              "sha256": "52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41"}
FAILED_H = {"job_id": "1a2b2eb629b-d253-30850", "request_digest": "82374d3ac38bc0140ec1a5478b0156c2411592cd359c80899f850ca83124ce4e", "exit_code": 1, "complete": True, "durable": True, "terminal": True, "stdout_eof": True, "stderr_eof": True}
FAILED_PUBLICATION = "5d5b9f710dfe17ce27ea3bdb44dd91080b530950"
FAILED_ROOT_REVIEW = {"name": "ROOT_REVIEW.json", "blob": "0316cca17a2c515aaa32ccf9d128d045df3605ae", "bytes": 43631, "sha256": "a2a7f95c4729ea76334ab90459a13cafb686f9c998373343882d0b8f2ed92b0c", "path": "research/ndu_completion_20261219/minilm_english_runtime_deployment_20261222/staged_acquire_install_ranges_v1/actual_acquire_v1/ROOT_REVIEW.json", "ref": "5d5b9f710dfe17ce27ea3bdb44dd91080b530950"}

REDIRECT_OBSERVER_PIN = {"bytes": 11853, "sha256": "5f557f0b90823550536d0dfa924bc806e42f2793114bb708e831e3c1ee986f15"}
CONFIRMED_MODEL_REDIRECT_HOST = "us.aws.cdn.hf.co"
REDIRECT_H = {"job_id": "1a2b3207848-d253-3115d", "request_digest": "541d33a0d62a38a129042800d659910e4ff6c2dee5fe4a545c7c83ef4170d9bd", "exit_code": 0, "complete": True, "durable": True, "terminal": True, "stdout_eof": True, "stderr_eof": True}
REDIRECT_PUBLICATION = "abc6801e88af4717a32e305a45afd9e8b93d56ea"
