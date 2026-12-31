"""Owned phase limits and explicit offline path guard; no model work on import."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import runpy
import sys
import time
import traceback

PROFILES = {
    "fetch": {"cpu_soft_seconds":20, "cpu_hard_seconds":25, "wall_seconds":60,
              "address_space_bytes":512 << 20, "file_bytes":32 << 20},
    "science": {"cpu_soft_seconds":450, "cpu_hard_seconds":460, "wall_seconds":480,
                "address_space_bytes":8 << 30, "file_bytes":32 << 20}}


def require(value, message):
    if not value:
        raise ValueError(message)


def identity(raw):
    return {"bytes":len(raw), "sha256":hashlib.sha256(raw).hexdigest()}


def parse(raw):
    def pairs(items):
        out = {}
        for key, value in items:
            require(key not in out, "BOOTSTRAP_DUPLICATE_JSON_KEY")
            out[key] = value
        return out
    return json.loads(raw, object_pairs_hook=pairs,
                      parse_constant=lambda value: require(False, "BOOTSTRAP_NONFINITE_JSON"))


def read(path, cap, record):
    io = record["io"]
    io["read_attempted"] += 1
    with Path(path).open("rb") as stream:
        raw = stream.read(cap+1)
    io["read_returned"] += 1
    io["bytes_returned"] += len(raw)
    require(len(raw) <= cap, "BOOTSTRAP_READ_CAP")
    return raw


def emit(path, record):
    raw = (json.dumps(record, sort_keys=True, indent=2, allow_nan=False)+"\n").encode()
    require(len(raw) <= 65536, "BOOTSTRAP_JSON_CAP")
    with Path(path).open("xb") as stream:
        require(stream.write(raw) == len(raw), "BOOTSTRAP_SHORT_WRITE")
        stream.flush()
    return identity(raw)


def lower(kind, soft, hard):
    before_soft, before_hard = resource.getrlimit(kind)
    cap = lambda old, new: new if old == resource.RLIM_INFINITY else min(old, new)
    hard = cap(before_hard, hard)
    resource.setrlimit(kind, (min(cap(before_soft, soft), hard), hard))
    return list(resource.getrlimit(kind))


def main(args):
    started, cpu = time.monotonic(), time.process_time()
    source, cache, out = (Path(x).resolve() for x in (args.source,args.cache,args.out))
    record = {"schema":"pft.kl-phase-bootstrap.v1", "phase":args.phase,
        "status":"entered", "entry_exit_code":None, "entry_exception":None,
        "source_before":None, "source_after":None, "errors":[], "receipt_errors":[],
        "io":{"read_attempted":0,"read_returned":0,"bytes_returned":0},
        "io_scope":"bootstrap explicit reads only, excludes runpy and imported-library I/O",
        "guard_counts":None, "phase_wall_enforcement":"separate parent wait4 supervisor"}
    code, guard_installed, own_pin = 1, False, None
    try:
        require(all(p.is_dir() and not p.is_symlink() for p in (source,cache,out)),
                "BOOTSTRAP_DIRECTORIES")
        require(source.parent == cache.parent == out.parent and len({source,cache,out}) == 3,
                "BOOTSTRAP_TASK_LAYOUT")
        os.umask(0o077)
        p = PROFILES[args.phase]
        limits = {"CPU":lower(resource.RLIMIT_CPU,p["cpu_soft_seconds"],p["cpu_hard_seconds"]),
            "AS":lower(resource.RLIMIT_AS,p["address_space_bytes"],p["address_space_bytes"]),
            "FSIZE":lower(resource.RLIMIT_FSIZE,p["file_bytes"],p["file_bytes"]),
            "CORE":lower(resource.RLIMIT_CORE,0,0), "NOFILE":lower(resource.RLIMIT_NOFILE,128,128)}
        os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
        if os.nice(0) < 15:
            os.nice(15-os.nice(0))
        require(len(os.sched_getaffinity(0)) == 1 and os.nice(0) >= 15,
                "BOOTSTRAP_AFFINITY_OR_NICE")
        record["limits"] = {"profile":p, "actual_rlimits":limits,
            "affinity":sorted(os.sched_getaffinity(0)), "nice":os.nice(0),
            "address_space_is_not_rss_quota":True, "cgroup_enforced":False,
            "applied_before_scientific_imports":True}
        emit(out/"PROCESS_LIMITS.json",record["limits"])
        freeze_raw = read(source/"SOURCE_FREEZE.json",65536,record)
        require(identity(freeze_raw)["sha256"] == args.freeze_sha256, "BOOTSTRAP_FREEZE_SHA")
        freeze = parse(freeze_raw)
        require(freeze["schema"] == "pft.pythia-kl-source-freeze.v1", "BOOTSTRAP_FREEZE_SCHEMA")
        own_pin = freeze["files"]["phase_bootstrap.py"]
        record["source_before"] = identity(read(Path(__file__),65536,record))
        require(Path(__file__).resolve() == source/"phase_bootstrap.py" and
                record["source_before"] == own_pin, "BOOTSTRAP_EXECUTING_SOURCE")
        protocol_raw = read(source/"EXECUTION_PROTOCOL.json",65536,record)
        require(identity(protocol_raw) == freeze["files"]["EXECUTION_PROTOCOL.json"],
                "BOOTSTRAP_EXECUTION_PROTOCOL_SHA")
        require(parse(protocol_raw)["phase_resources"][args.phase] == p,
                "BOOTSTRAP_RESOURCE_DECLARATION")
        entry = "public_asset_fetch.py" if args.phase == "fetch" else "science/run_kl_comparison.py"
        require(identity(read(source/entry,65536,record)) == freeze["files"][entry],
                "BOOTSTRAP_ENTRY_SOURCE")
        if args.phase == "fetch":
            sys.argv = [str(source/entry),"--source",str(source),"--cache",str(cache),"--out",str(out)]
        else:
            hf = out/"empty_hf_cache"
            hf.mkdir(mode=0o700,exist_ok=False)
            os.environ.update(HF_HOME=str(hf),HF_HUB_CACHE=str(hf/"hub"),HF_HUB_OFFLINE="1",
                TRANSFORMERS_OFFLINE="1",HF_HUB_DISABLE_TELEMETRY="1",CUDA_VISIBLE_DEVICES="")
            for key in ("OMP_NUM_THREADS","MKL_NUM_THREADS","OPENBLAS_NUM_THREADS","NUMEXPR_NUM_THREADS",
                        "VECLIB_MAXIMUM_THREADS","BLIS_NUM_THREADS","RAYON_NUM_THREADS"):
                os.environ[key] = "1"
            os.environ["TOKENIZERS_PARALLELISM"] = "false"
            counts = {"network_attempts":0,"subprocess_attempts":0,"unexpected_weight_open_attempts":0,
                      "input_write_attempts":0,"allowed_checkpoint_open_events":0,"allowed_capsule_open_events":0}
            record["guard_counts"] = counts
            expected_model, expected_capsule = cache/"model.safetensors", source/"data/CAPSULE_DATA.bin"
            def audit(event, values):
                if event in ("socket.connect","socket.connect_ex","socket.getaddrinfo","socket.bind"):
                    counts["network_attempts"] += 1
                    raise RuntimeError("OFFLINE_SCIENCE_NETWORK_FORBIDDEN")
                if event in ("subprocess.Popen","os.system","os.posix_spawn","os.posix_spawnp") or event.startswith("os.exec"):
                    counts["subprocess_attempts"] += 1
                    raise RuntimeError("OFFLINE_SCIENCE_SUBPROCESS_FORBIDDEN")
                if event == "open" and values and isinstance(values[0],(str,bytes)):
                    path = Path(os.fsdecode(values[0]))
                    if path.suffix.lower() in (".safetensors",".bin",".pt",".pth"):
                        resolved = path.resolve()
                        if resolved not in (expected_model,expected_capsule):
                            counts["unexpected_weight_open_attempts"] += 1
                            raise RuntimeError("OFFLINE_SCIENCE_UNEXPECTED_WEIGHT_PATH")
                        mode = values[1] if len(values)>1 else None
                        flags = values[2] if len(values)>2 and type(values[2]) is int else 0
                        writing = isinstance(mode,str) and any(x in mode for x in ("w","a","+","x"))
                        if writing or flags & (os.O_WRONLY|os.O_RDWR|os.O_CREAT|os.O_TRUNC|os.O_APPEND):
                            counts["input_write_attempts"] += 1
                            raise RuntimeError("OFFLINE_SCIENCE_BOUND_INPUT_WRITE")
                        key = "allowed_checkpoint_open_events" if resolved == expected_model else "allowed_capsule_open_events"
                        counts[key] += 1
            sys.addaudithook(audit)
            guard_installed = True
            sys.path.insert(0,str(source/"science"))
            sys.argv = [str(source/entry),"--source",str(source),"--cache",str(cache),
                        "--out",str(out/"science"),"--freeze-sha256",args.freeze_sha256]
        record["status"] = "entry_started"
        try:
            runpy.run_path(str(source/entry),run_name="__main__")
            code = 0
        except SystemExit as error:
            code = error.code if type(error.code) is int else 1 if error.code else 0
        record["entry_exit_code"] = code
        record["status"] = "entry_completed" if code == 0 else "entry_failed"
    except BaseException as error:
        code = 1
        record["status"] = "bootstrap_failed"
        record["entry_exception"] = {"type":type(error).__name__,"detail":"owned phase stderr"}
        record["errors"].append({"type":type(error).__name__,
            "code":str(error) if isinstance(error,ValueError) and str(error).startswith("BOOTSTRAP_") else None})
        traceback.print_exc()
    finally:
        if own_pin is not None:
            try:
                record["source_after"] = identity(read(Path(__file__),65536,record))
                require(record["source_after"] == own_pin, "BOOTSTRAP_SOURCE_AFTER")
            except BaseException as error:
                code = 1
                record["status"] = "bootstrap_failed"
                record["errors"].append({"type":type(error).__name__,"code":"BOOTSTRAP_SOURCE_AFTER_FAILED"})
        record["guard_installed"] = guard_installed
        record["cost_before_receipt"] = {"wall_seconds":time.monotonic()-started,
            "cpu_seconds":time.process_time()-cpu,"peak_rss_kib":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            "scope":"nested in complete phase child; not additive to parent wait4"}
        if args.phase == "science":
            guard = {"schema":"pft.kl-offline-guard.v1","installed":guard_installed,
                "observed_counts":record["guard_counts"],"entry_exit_code":record["entry_exit_code"],
                "entry_exception":record["entry_exception"],"source_before":record["source_before"],
                "source_after":record["source_after"],"pretrained_network_api_invocations_by_reviewed_source":0,
                "tokenizer_calls":"actual counts only in science result, never inferred from this guard",
                "scope":"Python audit events supplement fixed reviewed source; not native-library or OS isolation"}
            try:
                emit(out/"OFFLINE_GUARD.json",guard)
            except BaseException as error:
                code = 1
                record["receipt_errors"].append({"file":"OFFLINE_GUARD.json","type":type(error).__name__})
        record["bootstrap_exit_code"] = code
        try:
            emit(out/"BOOTSTRAP_RESULT.json",record)
        except BaseException as error:
            code = 1
            record["receipt_errors"].append({"file":"BOOTSTRAP_RESULT.json","type":type(error).__name__})
            print(json.dumps({"bootstrap_receipt_fallback":record},sort_keys=True,allow_nan=False),flush=True)
    return code


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--phase",choices=("fetch","science"),required=True)
    for name in ("source","cache","out","freeze-sha256"):
        parser.add_argument("--"+name,required=True)
    raise SystemExit(main(parser.parse_args()))
