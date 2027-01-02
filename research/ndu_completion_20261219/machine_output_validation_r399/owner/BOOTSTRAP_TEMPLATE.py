"""Plain-text source capsule bootstrap; no Tensor import or model invocation."""
from pathlib import Path
import hashlib
import json
import os
import resource
import stat
import sys

MIB = 1024 * 1024
PROFILE = {"name":"private-cpu-process-600-as16g-v1","wall_seconds":600,
    "cpu_soft_seconds":550,"cpu_hard_seconds":560,"address_space_bytes":16 << 30,
    "file_bytes":4 << 20,"nofile":64,"core_bytes":0,"nice":15,"affinity_count":1,
    "scope":"scientific-child-process","cgroup_enforced":False,
    "aggregate_memory_or_CPU_quota_claimed":False}
RESOURCE = {"schema":"hepta-colab-resource-private-v1",
    "name":"private-ml-cpu600-as16g-art96m-v1",
    "limits":{"max_wall_seconds":600,"max_artifact_bytes":100663296,
              "max_output_bytes":8388608,"max_work_file_bytes":4194304},
    "sha256":"5262a4deef15c0351b85daf87ff8afea07fc8582ce7f865f4adcae45cf7bf625"}
LIMITS = {"cpu":[450,480],"as_bytes":4 << 30,"wall_seconds":500,
          "file_bytes":4 << 20,"nofile":64,"nice":15,"affinity_count":1}


def require(value, message):
    if not value:
        raise ValueError(message)


def pin(raw):
    return {"bytes":len(raw), "sha256":hashlib.sha256(raw).hexdigest()}


def snap(value):
    return {name:getattr(value, "st_" + name) for name in
            ("dev","ino","mode","uid","gid","nlink","size","mtime_ns","ctime_ns")}


def read(path, cap, private=True):
    p = Path(path)
    require(p.is_absolute() and not any(x.is_symlink() for x in (p, *p.parents)),
            "absolute nonsymlink bootstrap file")
    first = p.lstat()
    require(stat.S_ISREG(first.st_mode) and first.st_size <= cap
            and (not private or (first.st_uid == os.getuid() and first.st_nlink == 1
                                  and not stat.S_IMODE(first.st_mode) & 0o077)),
            "regular owned bootstrap input")
    fd, primary, chunks = os.open(p, os.O_RDONLY | os.O_NOFOLLOW), None, []
    try:
        require(snap(os.fstat(fd)) == snap(first), "bootstrap file changed before open")
        size = 0
        while True:
            value = os.read(fd, min(65536, cap + 1 - size))
            if not value:
                break
            size += len(value)
            chunks.append(value)
            require(size <= cap, "bootstrap file capacity")
        raw = b"".join(chunks)
        require(len(raw) == first.st_size and snap(os.fstat(fd)) == snap(first) == snap(p.lstat()),
                "complete bootstrap file identity")
        return raw, {"path":str(p),"pin":pin(raw),"metadata":snap(first)}
    except BaseException as error:
        primary = error
        raise
    finally:
        try:
            os.close(fd)
        except BaseException as error:
            if primary is None:
                raise
            primary.add_note("bootstrap close: " + type(error).__name__ + ": " + str(error))


def json_value(raw):
    def pairs(items):
        result = {}
        for key, value in items:
            require(key not in result, "duplicate bootstrap JSON field")
            result[key] = value
        return result
    return json.loads(raw, object_pairs_hook=pairs,
                      parse_constant=lambda x: require(False, "nonfinite bootstrap JSON"))


def put(path, raw, row):
    require(type(raw) is bytes and len(raw) <= MIB, "bounded bootstrap output")
    row.update(path=str(path), expected=pin(raw), bytes_written=0, status="STARTED")
    fd = parent = None
    primary = None
    try:
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        while row["bytes_written"] < len(raw):
            i = row["bytes_written"]
            n = os.write(fd, raw[i:i + 65536])
            if n <= 0:
                raise OSError("nonprogressing bootstrap write")
            row["bytes_written"] += n
        os.fsync(fd)
        parent = os.open(Path(path).parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        os.fsync(parent)
        actual, row["readback"] = read(path, MIB)
        require(actual == raw, "bootstrap complete source readback")
        row["status"] = "COMPLETE"
    except BaseException as error:
        primary = error
        row.update(status="FAILED", error_type=type(error).__name__, error=str(error))
        raise
    finally:
        for descriptor in (parent, fd):
            if descriptor is not None:
                try:
                    os.close(descriptor)
                except BaseException as error:
                    row.setdefault("close_errors", []).append({"type":type(error).__name__,"message":str(error)})
                    if primary is None:
                        primary = error
        if primary is not None:
            raise primary


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(",",":"), ensure_ascii=True,
                       allow_nan=False) + "\n").encode("ascii")


def bootstrap(config, sources):
    os.umask(0o077)
    work = Path.cwd().resolve()
    require(stat.S_IMODE(work.stat().st_mode) == 0o700 and work.stat().st_uid == os.getuid(),
            "private actual task work directory")
    actual_source = Path(__file__).resolve()
    source_raw, source_read = read(actual_source, 262144)
    interpreter = Path(sys.executable).resolve()
    _, interpreter_read = read(interpreter, 32 * MIB, False)
    originals = {"source":dict(source_read, private=True)}
    binding = {"schema":"hepta.machine-mix.input-binding.v1","originals":{},
               "source_pin":pin(source_raw),"input_files":{}}
    if os.environ.get("HEPTA_PRIVATE_INPUT_ROOT") is not None:
        require(len(sys.argv) == 1, "normal source has no extra invocation arguments")
        route, run_identity = "colab", config["colab_request_id"]
        require(actual_source == work.parent / "code.py", "normal submitted source location")
        paths = {"request":work.parent / "request.json",
                 "input_attestation":Path(os.environ["HEPTA_PRIVATE_INPUT_ATTESTATION"]),
                 "resource_attestation":work / "hepta-process-resources.json"}
        for name, path in paths.items():
            raw, observed = read(path, 65536, name != "request")
            originals[name] = dict(observed, private=name != "request")
            binding["originals"][name] = {"pin":pin(raw),"utf8":raw.decode("utf-8")}
        request, attested, resources = [json_value(binding["originals"][n]["utf8"]) for n in
                                      ("request","input_attestation","resource_attestation")]
        identity_keys = ("job_id","payload_sha256","endpoint","kernel_id","session_id")
        require(set(request) == set(identity_keys) | {"phase_capture","private_archive_transport",
                    "resource_contract","code_sha256","created_at"}, "exact normal ten-field request")
        require(request["code_sha256"] == pin(source_raw)["sha256"]
                and request["resource_contract"] == RESOURCE, "same submitted source/resource profile")
        normal_identity = {k:request[k] for k in identity_keys}
        require({k:attested[k] for k in identity_keys} == normal_identity
                and attested["schema"] == "hepta-colab-private-input-attestation-cpu600-v1"
                and attested["all_file_bytes_verified_before_child"] is True
                and attested["all_file_bytes_unchanged_after_child"] is None
                and attested["router_binding"]["task_id"] == run_identity,
                "same normal private-input binding before scientific child")
        input_root = Path(os.environ["HEPTA_PRIVATE_INPUT_ROOT"]).resolve()
        require(attested["input_root"] == str(input_root) and attested["total_bytes"] == 8156017
                and {x["name"]:{k:x[k] for k in ("bytes","sha256")} for x in attested["files"]} ==
                    config["inputs"], "complete normal private six-input inventory")
        require(resources["schema"] == "hepta-colab-private-process-resource-cpu600-v1"
                and resources["profile"] == PROFILE and resources["identity"] == normal_identity
                and resources["code_sha256"] == request["code_sha256"]
                and resources["pid"] == os.getpid() == os.getpgrp()
                and resources["source_imports_before_limits"] is False
                and resources["cgroup_enforced"] is False, "actual normal process resource receipt")
        for name, kind in (("CPU",resource.RLIMIT_CPU),("AS",resource.RLIMIT_AS),
                           ("FSIZE",resource.RLIMIT_FSIZE),("NOFILE",resource.RLIMIT_NOFILE),
                           ("CORE",resource.RLIMIT_CORE)):
            require(resources["actual_rlimits"][name] == list(resource.getrlimit(kind)),
                    "same inherited normal resource limits")
        require(resources["affinity"] == sorted(os.sched_getaffinity(0))
                and len(resources["affinity"]) == 1 and resources["nice"] == os.nice(0) >= 15,
                "same normal CPU affinity and nice")
        binding["normal_identity"] = normal_identity
    else:
        require(len(sys.argv) == 4 and sys.argv[1] == "--rog", "explicit independently frozen ROG route")
        route, run_identity = "rog", config["rog_request_id"]
        raw, observed = read(Path(sys.argv[2]), MIB)
        require(pin(raw)["sha256"] == sys.argv[3], "explicit ROG binding whole pin")
        native = json_value(raw)
        require(native["schema"] == "hepta.machine-mix.rog-binding.v1"
                and native["run_identity"] == run_identity and native["source"] == pin(source_raw)
                and native["inputs"] == config["inputs"] and native["limits"] == LIMITS
                and Path(native["output_root"]).resolve() == work
                and native["interpreter"]["path"] == str(interpreter)
                and native["interpreter"]["pin"] == interpreter_read["pin"]
                and native["interpreter"]["version"] == list(sys.version_info[:3]),
                "independent exact native request and runtime")
        input_root = Path(native["input_root"]).resolve()
        originals["native_binding"] = dict(observed, private=True)
        binding["originals"]["native_binding"] = {"pin":pin(raw),"utf8":raw.decode("utf-8")}
        require(set(native["runtime"]) == {"torch","numpy","pyvenv_cfg","provenance_receipt"},
                "complete original native runtime binding")
        import importlib.util
        for name, item in native["runtime"].items():
            private = name == "provenance_receipt"
            observed_raw, observed = read(Path(item["path"]), 4 * MIB, private)
            require(pin(observed_raw) == item["pin"], "same original native runtime source")
            originals["runtime:" + name] = dict(observed, private=private)
            if name in ("torch", "numpy"):
                specification = importlib.util.find_spec(name)
                require(specification is not None and specification.origin is not None and
                        Path(specification.origin).resolve() == Path(item["path"]),
                        "fresh package resolves to original pinned runtime initializer")
    require("torch" not in sys.modules and "numpy" not in sys.modules, "fresh package admission")
    require(sum(x["bytes"] for x in config["inputs"].values()) == 8156017
            and len(config["inputs"]) == 6, "fixed compact input capacity")
    for name, expected in config["inputs"].items():
        raw, observed = read(input_root / name, 4 * MIB)
        require(pin(raw) == expected, "exact compact task input")
        binding["input_files"][name] = observed
    space = os.statvfs(work)
    require(space.f_bavail * space.f_frsize >= 256 * MIB, "256 MiB free workspace admission")
    runtime_root = work / "machine_mix_source_v1"
    runtime_root.mkdir(mode=0o700, exist_ok=False)
    preparation = {"schema":"hepta.machine-mix.bootstrap.v1","status":"STARTED",
                   "route":route,"run_identity":run_identity,"files":{},
                   "source_observed":source_read,"interpreter_observed":interpreter_read,
                   "pid":os.getpid(),"pgid":os.getpgrp(),"free_bytes":space.f_bavail * space.f_frsize}
    try:
        pins = {}
        for name, text in sources.items():
            path = Path(name)
            require(not path.is_absolute() and ".." not in path.parts, "fixed source relative name")
            raw = text.encode("utf-8")
            require(pin(raw) == config["sources"][name], "exact embedded plaintext source")
            target = runtime_root / path
            target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            row = {}
            preparation["files"][name] = row
            put(target, raw, row)
            pins[name] = pin(raw)
        require(set(pins) == set(config["sources"]), "complete runtime source closure")
        put(work / "ORIGINAL_SOURCE.py", source_raw, {})
        put(work / "INPUT_BINDING.json", canonical(binding), {})
        preparation["status"] = "MATERIALIZED"
        put(work / "BOOTSTRAP.json", canonical(preparation), {})
        freeze = {"schema":"hepta.machine-mix.freeze.v1","run_identity":run_identity,
            "execution_route":route,"source_root":str(runtime_root),"output_root":str(work),
            "input_root":str(input_root),"inputs":config["inputs"],"sources":pins,
            "owner":"owner/MACHINE_MIX_WORKER.py","normal_originals":originals,
            "original_source":{"path":str(work / "ORIGINAL_SOURCE.py"),"pin":pin(source_raw)},
            "interpreter":{"path":str(interpreter),"pin":interpreter_read["pin"],"version":list(sys.version_info[:3])},
            "bootstrap":{"path":str(work / "BOOTSTRAP.json"),"pin":pin(canonical(preparation))},
            "binding":{"path":str(work / "INPUT_BINDING.json"),"pin":pin(canonical(binding))},
            "limits":LIMITS,"entry_pid":os.getpid(),"entry_pgid":os.getpgrp()}
        raw_freeze = canonical(freeze)
        put(work / "RUN_FREEZE.json", raw_freeze, {})
        environment = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", PYTHONNOUSERSITE="1",
            OMP_NUM_THREADS="1", MKL_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1",
            NUMEXPR_NUM_THREADS="1", CUDA_VISIBLE_DEVICES="")
        argv = [sys.executable, "-I", "-B", str(runtime_root / freeze["owner"]),
                str(work / "RUN_FREEZE.json"), str(len(raw_freeze)), pin(raw_freeze)["sha256"]]
        os.execve(sys.executable, argv, environment)
    except BaseException as error:
        preparation.update(status="FAILED", error_type=type(error).__name__, error=str(error))
        if not (work / "BOOTSTRAP.json").exists():
            try:
                put(work / "BOOTSTRAP.json", canonical(preparation), {})
            except BaseException as retaining:
                error.add_note("bootstrap retention: " + type(retaining).__name__ + ": " + str(retaining))
        raise
