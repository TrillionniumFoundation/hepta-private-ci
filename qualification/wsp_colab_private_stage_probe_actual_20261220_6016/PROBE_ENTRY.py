"""One infrastructure-only private-input probe; no model, solver or training."""
import hashlib
import json
import os
from pathlib import Path
import resource
import stat
import sys
import time

REQUEST_ID = "wsp601614-private-stage-probe-20261220-v1"
INPUT_NAME = "SYNTHETIC_PRIVATE_INPUT.bin"
INPUT_BYTES = 230
INPUT_SHA256 = "e03a3b2b10b97a9797bceb8187c55934892ee9f8e40db288c62bd40657a31fbb"
CPU0 = time.process_time()
WALL0 = time.monotonic()
PROFILE = {
    "name": "private-cpu-process-60-v1", "wall_seconds": 60,
    "cpu_soft_seconds": 45, "cpu_hard_seconds": 46,
    "address_space_bytes": 1 << 30, "file_bytes": 4 << 20,
    "nofile": 64, "core_bytes": 0, "nice": 15, "affinity_count": 1,
    "scope": "scientific-child-process", "cgroup_enforced": False,
    "aggregate_memory_or_CPU_quota_claimed": False,
}
COUNTS = {"private_payload_reads": 0, "payload_bytes_read": 0,
          "model_calls": 0, "gradient_updates": 0, "DP_calls": 0,
          "solver_calls": 0, "network_calls_from_entry": 0}


def require(value, code):
    if not value:
        raise RuntimeError(code)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def read_regular(path, limit, private=False):
    path = Path(path)
    require(path.is_absolute() and ".." not in path.parts, "absolute_path")
    require(all(not p.is_symlink() for p in (path, *path.parents)), "no_symlink")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as stream:
        before = os.fstat(stream.fileno())
        require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1, "regular_single_link")
        require(0 <= before.st_size <= limit, "bounded_size")
        if private:
            require(before.st_uid == os.geteuid() and not before.st_mode & 0o077,
                    "owner_private_input")
        raw = stream.read(limit + 1)
        after = os.fstat(stream.fileno())
    current = path.lstat()
    fields = ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns", "st_mode", "st_nlink")
    require(all(getattr(before, k) == getattr(after, k) == getattr(current, k)
                for k in fields), "read_identity_unchanged")
    require(len(raw) <= limit, "bounded_read")
    return raw


def budget():
    require(time.process_time() - CPU0 < 3, "probe_internal_cpu_3s")
    require(time.monotonic() - WALL0 < 10, "probe_internal_wall_10s")


def main():
    print(json.dumps({"request_id": REQUEST_ID, "probe_entry_started": True,
                      "model_work": False}, sort_keys=True), flush=True)
    root = Path(os.environ["HEPTA_PRIVATE_INPUT_ROOT"])
    attestation_path = Path(os.environ["HEPTA_PRIVATE_INPUT_ATTESTATION"])
    work = Path.cwd()
    require(root.is_absolute() and work.is_absolute(), "provider_absolute_paths")
    require(attestation_path == work / "hepta-input-attestation.json", "provider_attestation_path")
    require({p.name for p in root.iterdir()} == {INPUT_NAME}, "single_input_namespace")
    before_raw = read_regular(attestation_path, 65536)
    attestation = json.loads(before_raw)
    require(attestation["schema"] == "hepta-colab-private-input-attestation-v1", "attestation_schema")
    require(attestation["router_binding"]["task_id"] == REQUEST_ID, "same_task")
    require(attestation["input_root"] == str(root), "same_input_root")
    require(attestation["files"] == [{"name": INPUT_NAME, "bytes": INPUT_BYTES,
                                     "sha256": INPUT_SHA256}], "official_file_inventory")
    require(attestation["total_bytes"] == INPUT_BYTES, "official_total")
    require(attestation["all_file_bytes_verified_before_child"] is True and
            attestation["all_file_bytes_unchanged_after_child"] is None,
            "official_before_receipt_only")
    resource_raw = read_regular(work / "hepta-process-resources.json", 65536)
    observed = json.loads(resource_raw)
    require(observed["schema"] == "hepta-colab-private-process-resource-v1" and
            observed["profile"] == PROFILE and observed["cgroup_enforced"] is False,
            "unchanged_private_cpu_profile")
    require(observed["identity"] == {k: attestation[k] for k in
            ("job_id", "payload_sha256", "endpoint", "kernel_id", "session_id")},
            "same_provider_identity")
    limits = {"CPU": (resource.RLIMIT_CPU, (45, 46)),
              "AS": (resource.RLIMIT_AS, (1 << 30, 1 << 30)),
              "FSIZE": (resource.RLIMIT_FSIZE, (4 << 20, 4 << 20)),
              "NOFILE": (resource.RLIMIT_NOFILE, (64, 64)),
              "CORE": (resource.RLIMIT_CORE, (0, 0))}
    for name, (kind, maximum) in limits.items():
        actual = resource.getrlimit(kind)
        require(list(actual) == observed["actual_rlimits"][name] and
                all(type(v) is int and 0 <= v <= top for v, top in zip(actual, maximum)),
                "actual_profile_" + name)
    require(len(os.sched_getaffinity(0)) == 1 and os.nice(0) >= 15 and
            observed["affinity"] == sorted(os.sched_getaffinity(0)) and
            observed["nice"] == os.nice(0), "actual_affinity_nice")
    require(observed["pid"] == os.getpid(), "actual_new_child")
    code_raw = read_regular(Path(__file__).absolute(), 262144)
    require(digest(code_raw) == observed["code_sha256"], "provider_code_pin")
    for unused in range(2):
        budget()
        raw = read_regular(root / INPUT_NAME, INPUT_BYTES, private=True)
        COUNTS["private_payload_reads"] += 1
        COUNTS["payload_bytes_read"] += len(raw)
        require(len(raw) == INPUT_BYTES and digest(raw) == INPUT_SHA256, "synthetic_bytes")
    require(read_regular(attestation_path, 65536) == before_raw,
            "entry_did_not_modify_official_attestation")
    budget()
    return {"status": "ENTRY_PRIVATE_INPUT_BYTES_VERIFIED",
            "payload": {"name": INPUT_NAME, "bytes": INPUT_BYTES, "sha256": INPUT_SHA256},
            "source_sha256": digest(code_raw),
            "observed_pre_child_attestation_sha256": digest(before_raw),
            "observed_resource_attestation_sha256": digest(resource_raw),
            "provider_job_id": attestation["job_id"],
            "entry_profile_verified": True,
            "official_after_child_attestation_not_yet_available_inside_entry": True,
            "end_to_end_collection_qualification_not_claimed_by_entry": True}


if __name__ == "__main__":
    result = {"schema": "hepta.private-stage-nonmodel-probe.v1", "request_id": REQUEST_ID,
              "scope": "infrastructure_only_synthetic_bytes", "scientific_work": False}
    exit_code = 0
    try:
        result.update(main())
    except BaseException as exc:
        exit_code = 1
        result.update(status="FAILED", error_type=type(exc).__name__)
    result.update(counts=COUNTS, cpu_seconds=time.process_time() - CPU0,
                  wall_seconds=time.monotonic() - WALL0, exit_code=exit_code)
    encoded = (json.dumps(result, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()
    require(len(encoded) <= 8192, "bounded_probe_result")
    fd = os.open("PROBE_RESULT.json", os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "wb") as stream:
        stream.write(encoded)
        stream.flush()
        os.fsync(stream.fileno())
    print(json.dumps({"request_id": REQUEST_ID, "probe_entry_terminal": result["status"],
                      "result_sha256": digest(encoded), "exit_code": exit_code}, sort_keys=True), flush=True)
    sys.exit(exit_code)
