"""Read-only normal Colab environment observation; no provider/model imports."""
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import platform
import resource
import stat
import sys
import time

LOCK = {
  "model_imports": False,
  "packages": {
    "anyio": "4.10.0",
    "av": "19.1.0",
    "certifi": "2025.11.12",
    "click": "8.4.2",
    "einops": "0.8.2",
    "filelock": "3.20.3",
    "fsspec": "2025.9.0",
    "h11": "0.16.0",
    "hf-xet": "1.5.2",
    "httpcore": "1.0.9",
    "httpx": "0.28.1",
    "huggingface-hub": "1.31.0",
    "idna": "3.11",
    "jinja2": "3.1.6",
    "markdown-it-py": "4.0.0",
    "markupsafe": "3.0.3",
    "mdurl": "0.1.2",
    "mpmath": "1.3.0",
    "networkx": "3.5",
    "numpy": "2.4.6",
    "packaging": "25.0",
    "pillow": "13.0.0",
    "pip": "24.0",
    "pygments": "2.19.2",
    "pyyaml": "6.0.3",
    "regex": "2025.10.23",
    "rich": "14.2.0",
    "safetensors": "0.8.0",
    "setuptools": "80.9.0",
    "shellingham": "1.5.4",
    "sniffio": "1.3.1",
    "sympy": "1.14.0",
    "tokenizers": "0.23.1",
    "torch": "2.14.1+cpu",
    "torchvision": "0.29.2+cpu",
    "tqdm": "4.67.1",
    "transformers": "5.19.0",
    "typer": "0.16.0",
    "typing-extensions": "4.15.0"
  },
  "python": "3.12.3",
  "python_executable": "/home/qian-qi/HeptaRuntimeTasks/ndu-embeddinggemma2-cpu-20261218-v6/venv/bin/python",
  "schema": "hepta.encoder.environment-lock.v1",
  "transformers_commit": "c4c4605f961877852b89b97478536bb3a26b6fd1",
  "transformers_sources": {
    "__init__.py": {
      "bytes": 42112,
      "git": "49fb16f2b49313c6a11e1795ec14718e7b6707ae",
      "sha256": "af7867325306501e495acaca93c1c4d603849cca6614ed23510bb17c2da63ac6"
    },
    "audio_utils.py": {
      "bytes": 66954,
      "git": "4f4cfdd6e41f151e1e0c9a122c79b6d33a310558",
      "sha256": "eaf95e79c399cadaaa951b5984803bf1931c08e78ee112cbe5f7750306d474d4"
    },
    "models/auto/feature_extraction_auto.py": {
      "bytes": 19517,
      "git": "4634829adcbcae6d2c988020ec55e9644d746e2c",
      "sha256": "2f404179e039e490e15aa0026ac43d0217bbc4c3ca2bf443943bc0f1b17508ff"
    },
    "models/embedding_gemma2/modeling_embedding_gemma2.py": {
      "bytes": 43805,
      "git": "0a3a1b0ddfd79b8945a803484f438647774e7c9a",
      "sha256": "132d8714852fa8f0c376af797229e7b48fe94e0cf6cae6f6640681e934062923"
    },
    "models/embedding_gemma2/processing_embedding_gemma2.py": {
      "bytes": 20321,
      "git": "bb8e30a10de574acd6f34f4fdd7b95f9d4f84866",
      "sha256": "6bc770072c6c1df02c3cde4f79c65720c84e1d7f76ca4092baa0dbd217151b52"
    },
    "models/embedding_gemma2/video_processing_embedding_gemma2.py": {
      "bytes": 15288,
      "git": "edd2c4011842e683ca8a1eab86bb7f3d40fd7f46",
      "sha256": "77e0866c0fbcc61476a4601ad6cddceb90f70cb4cb6aae3b7aed7f0ea56ac864"
    },
    "models/gemma4/feature_extraction_gemma4.py": {
      "bytes": 13988,
      "git": "e1259fea2cc92e6052491ef376717c34ef3792ce",
      "sha256": "40545340a144aad4d74c6cedb4eae5daa4efd54ae432649583e19b5d756c02c7"
    },
    "processing_utils.py": {
      "bytes": 121199,
      "git": "56bc8bb06fbc3b9f8bdd5508bae9e09e647e5268",
      "sha256": "a6289fc280765c492fc9cc4fbbe84a062e596a062f9b2bce6bf43eae680d6010"
    },
    "video_processing_utils.py": {
      "bytes": 33580,
      "git": "578cad3a0c2803892b7e3813805098ba96cb1e4d",
      "sha256": "7d51b751f7813250f277e29dc4cb3659d9e44f1068c754a7795ec62246f8b82a"
    },
    "video_utils.py": {
      "bytes": 36199,
      "git": "c35a534eb47f4f9eb68a656b98900f8a609b6e30",
      "sha256": "b45526df20f3cf6cc9080a67136b52984a69b9d3280e2d14f1a0013137662fa4"
    }
  }
}
TASK = "ndu-encoder-colab-environment-v1"
START_CPU, START_WALL = time.process_time(), time.monotonic()
BUDGET = {"cpu_seconds": 32, "wall_seconds": 42}
EXPECTED = {"CPU": (resource.RLIMIT_CPU, (45, 46)),
            "AS": (resource.RLIMIT_AS, (1 << 30, 1 << 30)),
            "FSIZE": (resource.RLIMIT_FSIZE, (4 << 20, 4 << 20)),
            "NOFILE": (resource.RLIMIT_NOFILE, (64, 64)),
            "CORE": (resource.RLIMIT_CORE, (0, 0))}


def need(ok, message):
    if not ok:
        raise ValueError(message)


def check():
    need(time.process_time() - START_CPU <= BUDGET["cpu_seconds"]
         and time.monotonic() - START_WALL <= BUDGET["wall_seconds"],
         "bounded environment observation")


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
            "git_blob": hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()}


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode() + b"\n"


def primitive_domain(value):
    if value is None or type(value) is bool:
        return True
    if type(value) is int:
        return 0 <= value <= (1 << 53) - 1
    if type(value) is str:
        return value.isascii()
    if type(value) is list:
        return all(primitive_domain(item) for item in value)
    if type(value) is dict:
        return all(type(key) is str and key.isascii() and primitive_domain(item)
                   for key, item in value.items())
    return False


def stable(raw_path, maximum, owner=False):
    check()
    path = Path(raw_path)
    need(path.is_absolute() and ".." not in path.parts, "absolute observation input")
    for part in (path, *path.parents):
        need(not part.is_symlink(), "no symlink observation input")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as stream:
        before = os.fstat(stream.fileno())
        need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
             and 0 <= before.st_size <= maximum, "bounded regular observation input")
        if owner:
            need(before.st_uid == os.geteuid() and not before.st_mode & 0o077,
                 "owned private observation input")
        raw = stream.read(maximum + 1)
        after = os.fstat(stream.fileno())
    fields = ("st_dev", "st_ino", "st_mode", "st_nlink", "st_uid",
              "st_size", "st_mtime_ns", "st_ctime_ns")
    last = path.lstat()
    need(len(raw) == before.st_size <= maximum
         and all(getattr(before, key) == getattr(after, key) == getattr(last, key)
                 for key in fields), "whole stable observation read")
    check()
    return raw


def bounded_proc(path):
    try:
        with open(path, "rb") as stream:
            raw = stream.read(65537)
        need(len(raw) <= 65536, "bounded operating-system observation")
        return raw.decode("ascii")
    except (OSError, UnicodeError) as exc:
        return {"unavailable": type(exc).__name__}


def observe():
    root = Path(os.environ["HEPTA_PRIVATE_INPUT_ROOT"])
    att_path = Path(os.environ["HEPTA_PRIVATE_INPUT_ATTESTATION"])
    need(root.is_absolute() and att_path.is_absolute()
         and att_path.name == "hepta-input-attestation.json", "normal private paths")
    work = att_path.parent
    request_raw = stable(root / "ENVIRONMENT_REQUEST.json", 8192, owner=True)
    request = json.loads(request_raw)
    need(set(request) == {"schema", "task_id", "account", "source_sha256"}
         and request["schema"] == "hepta.encoder.environment-observation-request.v1"
         and request["task_id"] == TASK and request["account"] == "qiqian",
         "fixed normal single-account observation request")
    need({path.name for path in root.iterdir()} == {"ENVIRONMENT_REQUEST.json"},
         "only declared tiny private input")
    att_raw = stable(att_path, 65536, owner=True)
    res_path = work / "hepta-process-resources.json"
    res_raw = stable(res_path, 65536)
    self_path = Path(__file__).resolve(strict=True)
    self_raw = stable(self_path, 262144)
    att, res = json.loads(att_raw), json.loads(res_raw)
    need(att["schema"] == "hepta-colab-private-input-attestation-v1"
         and att["input_root"] == str(root) and att["router_binding"]["task_id"] == TASK
         and att["all_file_bytes_verified_before_child"] is True
         and att["all_file_bytes_unchanged_after_child"] is None
         and att["files"] == [{"name": "ENVIRONMENT_REQUEST.json",
                              "bytes": len(request_raw),
                              "sha256": pin(request_raw)["sha256"]}]
         and att["total_bytes"] == len(request_raw), "actual old private60 before-child binding")
    identity = {key: att[key] for key in
                ("job_id", "payload_sha256", "endpoint", "kernel_id", "session_id")}
    need(res["schema"] == "hepta-colab-private-process-resource-v1"
         and res["identity"] == identity and res["pid"] == os.getpid()
         and res["code_sha256"] == pin(self_raw)["sha256"] == request["source_sha256"]
         and res["profile"]["name"] == "private-cpu-process-60-v1"
         and res["source_imports_before_limits"] is False,
         "same actual scientific child and source")
    limits = {}
    for name, (kind, bound) in EXPECTED.items():
        actual = tuple(resource.getrlimit(kind))
        need(actual == bound and res["actual_rlimits"][name] == list(actual),
             "actual fixed observation limit")
        limits[name] = list(actual)
    need(len(os.sched_getaffinity(0)) == 1 and os.nice(0) >= 15
         and res["affinity"] == sorted(os.sched_getaffinity(0))
         and res["nice"] == os.nice(0), "actual old private60 CPU control")
    observed, absent = {}, []
    for name in LOCK["packages"]:
        check()
        try:
            observed[name] = importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            observed[name] = None
            absent.append(name)
    mismatches = [{"package": name, "expected": version, "observed": observed[name]}
                  for name, version in LOCK["packages"].items()
                  if observed[name] != version]
    source_rows = []
    try:
        dist = importlib.metadata.distribution("transformers")
    except importlib.metadata.PackageNotFoundError:
        dist = None
    for rel, expected in LOCK["transformers_sources"].items():
        check()
        row = {"relative": rel, "expected": expected, "observed": None, "matches": False}
        if dist is not None:
            try:
                path = Path(dist.locate_file("transformers/" + rel)).resolve(strict=True)
                raw = stable(path, 1 << 20)
                row.update(path=str(path), observed=pin(raw))
                row["matches"] = (len(raw) == expected["bytes"]
                                  and pin(raw)["sha256"] == expected["sha256"]
                                  and pin(raw)["git_blob"] == expected["git"])
            except (OSError, ValueError) as exc:
                row["observation_error"] = type(exc).__name__
        source_rows.append(row)
    exe = Path(os.path.realpath(sys.executable))
    try:
        exe_pin = pin(stable(exe, 32 << 20))
    except (OSError, ValueError) as exc:
        exe_pin = {"unavailable": type(exc).__name__}
    mem = bounded_proc("/proc/meminfo")
    selected_mem = {}
    if type(mem) is str:
        for line in mem.splitlines():
            key, sep, value = line.partition(":")
            if sep and key in ("MemTotal", "MemAvailable", "SwapTotal", "SwapFree"):
                fields = value.split()
                if len(fields) == 2 and fields[0].isdigit() and fields[1] == "kB":
                    selected_mem[key + "_bytes"] = int(fields[0]) * 1024
    vfs = os.statvfs(work)
    memory = {
        "proc_meminfo": selected_mem if type(mem) is str else mem,
        "cgroup_v2_memory_max": bounded_proc("/sys/fs/cgroup/memory.max"),
        "cgroup_v2_memory_current": bounded_proc("/sys/fs/cgroup/memory.current"),
        "cgroup_v1_memory_limit": bounded_proc("/sys/fs/cgroup/memory/memory.limit_in_bytes"),
        "scope": "observed values only; not an allocation or aggregate-enforcement guarantee",
    }
    output = {
        "schema": "hepta.encoder.environment-observation-result.v1",
        "observation_completed": True, "actual_normal_identity": identity,
        "request": pin(request_raw), "source": pin(self_raw),
        "input_attestation_before": pin(att_raw), "process_resources": pin(res_raw),
        "before_child_attestation_JS_canonical_primitive_domain": primitive_domain(att),
        "python": sys.version.split()[0], "full_python": sys.version,
        "executable": sys.executable, "resolved_executable": str(exe), "executable_identity": exe_pin,
        "platform": {"system": platform.system(), "machine": platform.machine(),
                     "byteorder": sys.byteorder},
        "actual_package_versions": observed, "missing_packages": absent,
        "package_mismatches": mismatches, "transformers_source_observations": source_rows,
        "historical_environment_version_and_sources_match":
            sys.version.split()[0] == LOCK["python"] and not mismatches
            and all(row["matches"] for row in source_rows),
        "observed_memory": memory,
        "work_available_bytes": vfs.f_bavail * vfs.f_frsize,
        "actual_limits": limits, "affinity": sorted(os.sched_getaffinity(0)), "nice": os.nice(0),
        "foundation_forward_calls": 0, "foundation_VJP_calls": 0,
        "probe_imported_model_or_torch": False, "model_assets_read": 0,
        "provider_or_torch_modules_already_in_sys_modules":
            sorted(name for name in sys.modules if name.split(".", 1)[0] in
                   ("torch", "torchvision", "transformers")),
        "network_calls": 0, "installation_attempts": 0,
        "private600_registered_or_ready": False,
        "new_science_started": False,
        "cpu_seconds": time.process_time() - START_CPU,
        "wall_seconds": time.monotonic() - START_WALL,
    }
    for path, old in ((root / "ENVIRONMENT_REQUEST.json", request_raw),
                      (att_path, att_raw), (res_path, res_raw), (self_path, self_raw)):
        need(stable(path, max(len(old), 1)) == old, "whole observation postimage")
    check()
    raw = canonical(output)
    need(len(raw) <= 65536, "bounded complete observation output")
    path = work / "ENCODER_ENVIRONMENT.json"
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "wb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    need(stable(path, 65536, owner=True) == raw, "complete output readback")
    check()
    print(json.dumps({"schema": output["schema"], "observation_completed": True,
                      "report": pin(raw),
                      "historical_environment_version_and_sources_match":
                          output["historical_environment_version_and_sources_match"]},
                     sort_keys=True, separators=(",", ":")), flush=True)
    check()


if __name__ == "__main__":
    observe()
