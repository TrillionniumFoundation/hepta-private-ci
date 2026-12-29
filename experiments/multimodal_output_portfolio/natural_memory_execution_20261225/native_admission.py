"""Read the real CPU600 input/resource attestations; never alter native limits."""
import hashlib
import json
import os
from pathlib import Path
import re
import resource
from execution_binding import MAX_FILE, MAX_FILES, MAX_INPUT, PROFILE, identity

PROCESS_PROFILE = {"address_space_bytes": 16 << 30, "affinity_count": 1,
    "aggregate_memory_or_CPU_quota_claimed": False, "cgroup_enforced": False,
    "core_bytes": 0, "cpu_hard_seconds": 560, "cpu_soft_seconds": 550,
    "file_bytes": 4 << 20, "name": "private-cpu-process-600-as16g-v1", "nice": 15,
    "nofile": 64, "scope": "scientific-child-process", "wall_seconds": 600}


def unique_json(raw):
    def object_pairs(pairs):
        found = {}
        for key, value in pairs:
            if key in found:
                raise ValueError("Duplicate descriptor key")
            found[key] = value
        return found
    return json.loads(raw, object_pairs_hook=object_pairs,
                      parse_constant=lambda _: (_ for _ in ()).throw(ValueError("Nonfinite JSON")))


def read(path, cap):
    path = Path(path)
    if path.is_symlink() or not path.is_file() or not 0 < path.stat().st_size <= cap:
        raise ValueError("Regular bounded native original required")
    return path.read_bytes()


def usage():
    names = ("CPU", "AS", "FSIZE", "NOFILE", "CORE")
    return {"rlimits": {name: list(resource.getrlimit(getattr(resource, "RLIMIT_"+name))) for name in names},
            "affinity": sorted(os.sched_getaffinity(0)), "nice": os.getpriority(os.PRIO_PROCESS, 0)}


def admit(config, entry_path):
    root = Path.cwd().resolve()
    input_root = Path(os.environ.get("HEPTA_PRIVATE_INPUT_ROOT", ""))
    proof_path = Path(os.environ.get("HEPTA_PRIVATE_INPUT_ATTESTATION", ""))
    if (config["profile"] != PROFILE or not input_root.is_absolute() or input_root.is_symlink()
            or proof_path != root/"hepta-input-attestation.json"):
        raise ValueError("The actual native private-input environment is required")
    proof_raw = read(proof_path, 65536)
    proof = unique_json(proof_raw)
    binding = proof["router_binding"]
    if (proof["schema"] != "hepta-colab-private-input-attestation-cpu600-v1"
            or proof["manifest_sha256"] != config["private_manifest_sha256"]
            or set(binding) != {"task_id", "intent_sha256", "account_identity_sha256"}
            or binding["task_id"] != config["request_id"]
            or any(not re.fullmatch("[0-9a-f]{64}", binding[k]) for k in ("intent_sha256", "account_identity_sha256"))
            or proof["all_file_bytes_verified_before_child"] is not True
            or proof["all_file_bytes_unchanged_after_child"] is not None
            or proof["input_root"] != str(input_root)):
        raise ValueError("Native before-child input and request identities differ")
    if any(set(row) != {"name", "bytes", "sha256"} for row in proof["files"]):
        raise ValueError("Exact native input descriptor fields required")
    files = {row["name"]: {key: row[key] for key in ("bytes", "sha256")} for row in proof["files"]}
    if (not 1 <= len(files) <= MAX_FILES or len(files) != len(proof["files"])
            or files != config["inputs"] or set(p.name for p in input_root.iterdir()) != set(files)
            or any(Path(name).name != name or name in (".", "..") for name in files)
            or any(type(row["bytes"]) is not int or not 0 < row["bytes"] <= MAX_FILE for row in files.values())
            or type(proof["total_bytes"]) is not int
            or sum(row["bytes"] for row in files.values()) != proof["total_bytes"]
            or proof["total_bytes"] > MAX_INPUT):
        raise ValueError("Exact genuine private input declaration exceeds the bounded protocol")
    native_raw = read(root/"hepta-process-resources.json", 65536)
    native = unique_json(native_raw)
    observed = usage()
    claim = {key: proof[key] for key in ("job_id", "payload_sha256", "endpoint", "kernel_id", "session_id")}
    if (native["schema"] != "hepta-colab-private-process-resource-cpu600-v1"
            or native["profile"] != PROCESS_PROFILE or native["identity"] != claim
            or native["code_sha256"] != identity(read(entry_path, 256 << 10))["sha256"]
            or native["cgroup_enforced"] is not False or native["actual_rlimits"] != observed["rlimits"]
            or native["affinity"] != observed["affinity"] or native["nice"] != observed["nice"]
            or len(observed["affinity"]) != 1 or observed["nice"] < 15):
        raise ValueError("Actual native resource identity differs from the current child")
    maxima = {"CPU": (550, 560), "AS": (16 << 30, 16 << 30), "FSIZE": (MAX_FILE, MAX_FILE),
              "NOFILE": (64, 64), "CORE": (0, 0)}
    for name, bound in maxima.items():
        values = observed["rlimits"][name]
        if len(values) != 2 or any(type(v) is not int or not 0 <= v <= cap for v, cap in zip(values, bound)):
            raise ValueError("Actual native resource limits exceed the fixed maxima")
    disk = os.statvfs(root)
    if disk.f_bavail*disk.f_frsize < 512 << 20:
        raise ValueError("Insufficient space for complete input, originals and journal copies")
    receipt = {"admitted": True, "request_id": config["request_id"], "profile": PROFILE,
        "input_attestation_original_utf8": proof_raw.decode("utf-8"),
        "resource_attestation_original_utf8": native_raw.decode("utf-8"),
        "observed_resources": observed, "entry_code_sha256": native["code_sha256"],
        "private_inputs_decoded_by_admission": False, "private_input_bytes": proof["total_bytes"],
        "native_before_input_attestation_sha256": hashlib.sha256(proof_raw).hexdigest(),
        "native_resource_attestation_sha256": hashlib.sha256(native_raw).hexdigest()}
    raw = (json.dumps(receipt, indent=2, sort_keys=True, allow_nan=False)+"\n").encode()
    return {**receipt, "receipt_sha256": identity(raw)["sha256"]}, input_root
