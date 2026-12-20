"""Normal private-CPU entry for one saved-only bridge run.
The installed private helper stages all nine declared files and limits this process.
No account allocation, SDK, network, subprocess, model or retry is invoked here.
"""
from pathlib import Path
import hashlib
import json
import os
import resource
import stat
import sys

TASK = "ndu-fixed677d-promise-saved-v2"
DRIVER = {"bytes":26460,"sha256":"74942a4a9e5386714f34914f51d22bd879926c0b322d5c1f2988414b47982f56","git_blob":"fabc2652645e64eb0e4a186f75703db0047f0b28"}
IMMUTABLE_COLAB_TEMPLATE_SHA256 = "2ea5e5365f30d6b65fb5254a2b079028867f640c322674f281028448216482b4"
IDENTITY_FIELDS = ("job_id", "payload_sha256", "endpoint", "kernel_id", "session_id")


def need(ok, reason):
    if not ok:
        raise ValueError(reason)


def pairs(rows):
    result = {}
    for key, value in rows:
        need(key not in result, "duplicate_key")
        result[key] = value
    return result


def parse(raw):
    return json.loads(raw, object_pairs_hook=pairs,
                      parse_constant=lambda x: (_ for _ in ()).throw(ValueError(x)))


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)+"\n").encode()


def read(path, cap):
    need(path.is_absolute() and path.resolve() == path and not path.is_symlink(), "physical_input")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as handle:
        before = os.fstat(handle.fileno())
        need(stat.S_ISREG(before.st_mode) and before.st_size <= cap, "bounded_regular_input")
        body = handle.read(cap+1)
        after = os.fstat(handle.fileno())
    fields = ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns", "st_mode")
    need(len(body) <= cap and all(getattr(before,k) == getattr(after,k) == getattr(path.lstat(),k)
                                 for k in fields), "unchanged_read")
    return body


def main():
    need(sys.implementation.name == "cpython" and sys.version_info[:3] == (3,13,18),
         "declared_actual_colab_CPython_3_13_18_only")
    root = Path(os.environ["HEPTA_PRIVATE_INPUT_ROOT"])
    att_path = Path(os.environ["HEPTA_PRIVATE_INPUT_ATTESTATION"])
    need(root.is_absolute() and root.resolve() == root and root.is_dir(), "normal_private_root")
    att = parse(read(att_path, 65536))
    limits = parse(read(Path.cwd()/"hepta-process-resources.json", 32768))
    need(att["schema"] == "hepta-colab-private-input-attestation-v1"
         and att["router_binding"]["task_id"] == TASK and att["input_root"] == str(root)
         and att["all_file_bytes_verified_before_child"] is True
         and att["all_file_bytes_unchanged_after_child"] is None, "normal_input_admission")
    need(limits["schema"] == "hepta-colab-private-process-resource-v1"
         and limits["pid"] == os.getpid() and limits["cgroup_enforced"] is False
         and limits["profile"]["name"] == "private-cpu-process-60-v1"
         and limits["source_imports_before_limits"] is False
         and all(limits["identity"][k] == att[k] for k in IDENTITY_FIELDS)
         and limits["code_sha256"] == digest(read(Path(__file__).resolve(), 65536)),
         "same_normal_child_and_source")
    for name, kind, maximum in (
        ("CPU", resource.RLIMIT_CPU, (45,46)), ("AS", resource.RLIMIT_AS, (1<<30,1<<30)),
        ("FSIZE", resource.RLIMIT_FSIZE, (4<<20,4<<20)), ("NOFILE", resource.RLIMIT_NOFILE, (64,64)),
        ("CORE", resource.RLIMIT_CORE, (0,0))):
        actual = list(resource.getrlimit(kind))
        need(actual == limits["actual_rlimits"][name] and all(0 <= a <= b for a,b in zip(actual,maximum)),
             "actual_process_limits")
    need(len(os.sched_getaffinity(0)) == 1 and os.getpriority(os.PRIO_PROCESS,0) >= 15,
         "actual_affinity_and_nice")
    input_raw = read(root/"INPUT.json", 65536)
    spec = parse(input_raw)
    need(spec["transport_mode"] == "single_xz" and spec["runtime_profile"] == "colab_cpython31318"
         and type(spec["bundle_pin"]) is dict,
         "fully_bound_private_application_archive")
    normalized = dict(spec)
    normalized["bundle_pin"] = None
    need(digest(canonical(normalized)) == IMMUTABLE_COLAB_TEMPLATE_SHA256,
         "all_scientific_inputs_and_limits_unchanged")
    expected = {"promise_saved_driver.py": DRIVER, "INPUT.json": {
        "bytes":len(input_raw), "sha256":digest(input_raw)}}
    expected.update({row["path"]:row for row in spec["modules"].values()})
    expected["originals.zip.xz"] = spec["bundle_pin"]["xz"]
    need(len(expected) == 9 and {p.name for p in root.iterdir()} == set(expected)
         and len(att["files"]) == 9 and {p["name"] for p in att["files"]} == set(expected),
         "exact_nine_declared_private_files")
    declared = {row["name"]:row for row in att["files"]}
    total = 0
    for name, pin in expected.items():
        body = read(root/name, 4 << 20)
        need(len(body) == pin["bytes"] == declared[name]["bytes"]
             and digest(body) == pin["sha256"] == declared[name]["sha256"],
             "declared_and_application_identity")
        total += len(body)
    need(total == att["total_bytes"] <= 8 << 20, "existing_private_total_cap")
    driver = read(root/"promise_saved_driver.py", 65536)
    sys.argv = [str(root/"promise_saved_driver.py"), DRIVER["sha256"], digest(input_raw),
                str(root/"originals.zip.xz"), str(Path.cwd()/"promise_bridge_output"),
                "SAVED_ONLY_NO_MODEL"]
    namespace = {"__name__":"__main__", "__file__":str(root/"promise_saved_driver.py")}
    exec(compile(driver, str(root/"promise_saved_driver.py"), "exec"), namespace)


if __name__ == "__main__":
    main()
