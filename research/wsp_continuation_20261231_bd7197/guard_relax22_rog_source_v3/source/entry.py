"""Root-local metadata/science entry. Task imports occur only in the admitted worker."""
import argparse
import hashlib
import os
from pathlib import Path
import resource
import signal
import sys
import threading
import time
import traceback
import types

def load_control(package, expected):
    path = Path(package)/"source/control.py"
    fd = os.open(path, os.O_RDONLY|os.O_NOFOLLOW)
    try:
        raw = b""
        while True:
            block = os.read(fd, 65536)
            if not block: break
            raw += block
            if len(raw) > 65536: raise ValueError("CONTROL_SOURCE_CAP")
    finally:
        os.close(fd)
    if hashlib.sha256(raw).hexdigest() != expected: raise ValueError("CONTROL_PIN")
    module = types.ModuleType("guard_relax22_control")
    module.__file__ = str(path); sys.modules[module.__name__] = module
    exec(compile(raw, str(path), "exec"), module.__dict__)
    return module

def module(C, package, freeze, name, relative):
    raw = C.read(package/relative, freeze["files"][relative])
    target = types.ModuleType(name); target.__file__ = str(package/relative)
    sys.modules[name] = target
    exec(compile(raw, target.__file__, "exec"), target.__dict__)
    return target

def metadata(C, package, freeze_raw, freeze):
    started = time.monotonic()
    def stop(signum, frame):
        os._exit(124 if signum == signal.SIGALRM else 152)
    signal.signal(signal.SIGALRM, stop); signal.signal(signal.SIGXCPU, stop)
    signal.setitimer(signal.ITIMER_REAL, 20)
    for key, values in ((resource.RLIMIT_CPU,(10,12)),
                        (resource.RLIMIT_AS,(256<<20,256<<20)),
                        (resource.RLIMIT_FSIZE,(4<<20,4<<20))):
        current = resource.getrlimit(key)
        C.need(all(v == resource.RLIM_INFINITY or v >= n for v,n in zip(current,values)),
               "METADATA_INHERITED_LIMIT")
        resource.setrlimit(key, values)
    resource.setrlimit(resource.RLIMIT_CORE, (0,0))
    out = package/"metadata_once"
    C.need(not out.exists(), "METADATA_ONCE_NAMESPACE")
    out.mkdir(mode=0o700); C.fsync_dir(package)
    C.create(out/"INTENT.json", C.json_bytes({"schema":"hepta.guard-relax22.metadata-intent.v2",
        "execution_id":C.KEY, "source_freeze":C.digest(freeze_raw),
        "target_imports":0, "target_function_calls":0, "automatic_retry":False}))
    try:
        source_before = C.source_check(package, freeze)
        runtime = module(C, package, freeze, "guard_relax22_runtime_probe", "source/runtime_probe.py")
        before = runtime.observations(C, package)
        C.create(out/"RUNTIME_BEFORE.private.json", C.json_bytes(before))
        C.need(not before["unfrozen_file_origins"] and not before["unfrozen_dynamic_modules"],
               "METADATA_OBSERVED_RUNTIME_QUALIFIABLE")
        after = runtime.observations(C, package)
        C.create(out/"RUNTIME_AFTER.private.json", C.json_bytes(after))
        difference = {k:{"before":before[k],"after":after[k]} for k in before if before[k] != after[k]}
        C.create(out/"RUNTIME_DIFF.private.json", C.json_bytes(difference))
        source_after = C.source_check(package, freeze, verify=False)
        C.create(out/"SOURCE_AFTER.private.json", C.json_bytes(source_after))
        C.need(before == after and source_before == source_after
               and not any(n == "guard_relax22pkg" or n.startswith("guard_relax22pkg.") for n in sys.modules),
               "METADATA_STABLE_NO_TASK_IMPORT")
        expected = {"schema":"hepta.guard-relax22.runtime-expected.v2", "qualified_by_root":False,
                    "stable_identity":before["stable_identity"],
                    "observed_file_manifest":before["observed_file_manifest"],
                    "full_runtime_image_identity_claimed":False}
        C.create(out/"RUNTIME_EXPECTED.template.json", C.json_bytes(expected))
        result = {"schema":"hepta.guard-relax22.metadata-result.v2", "execution_id":C.KEY,
                  "metadata_pass":True, "source_freeze":C.digest(freeze_raw),
                  "source_files":source_before, "runtime":before,
                  "runtime_expected_template":C.digest(C.read(out/"RUNTIME_EXPECTED.template.json")),
                  "target_imports":0, "target_functions":0, "science_executed":False,
                  "scientific_execution_admitted":False, "elapsed_before_result":time.monotonic()-started}
        C.create(out/"RESULT.private.json", C.json_bytes(result))
        inventory = C.tree_inventory(out, byte_limit=4<<20, file_limit=16)
        C.create(out/"MANIFEST.private.json", C.json_bytes(inventory))
        C.tree_inventory(out, byte_limit=4<<20, file_limit=16)
        C.fsync_dir(out)
        C.need(time.monotonic()-started < 18, "METADATA_SUCCESS_TIME")
        print(C.json_bytes({"metadata_pass":True, "execution_id":C.KEY,
                           "result":C.digest(C.read(out/"RESULT.private.json")),
                           "elapsed_after_fsync":time.monotonic()-started,
                           "external_terminal_required":True}).decode("ascii"),end="",flush=True)
        signal.setitimer(signal.ITIMER_REAL, 0)
        return 0
    except Exception as error:
        C.create(out/"FAILURE.json", C.json_bytes({"type":type(error).__name__,
            "message":str(error)[:4096], "traceback":traceback.format_exc()[-16384:],
            "durable_prefix_preserved":True, "automatic_retry":False}))
        C.fsync_dir(out)
        return 1

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--mode", choices=("metadata","science"), required=True)
    p.add_argument("--package", required=True)
    p.add_argument("--control-sha", required=True)
    p.add_argument("--freeze-sha", required=True)
    p.add_argument("--config-sha")
    args = p.parse_args()
    C = load_control(args.package, args.control_sha)
    package = C.safe_path(args.package)
    C.need(threading.active_count() == 1, "ENTRY_ONE_THREAD")
    freeze_raw = C.read(package/"SOURCE_FREEZE.json")
    C.need(hashlib.sha256(freeze_raw).hexdigest() == args.freeze_sha, "ENTRY_FREEZE_PIN")
    freeze = C.loads(freeze_raw)
    C.read(__file__, freeze["files"]["source/entry.py"])
    if args.mode == "metadata":
        C.need(args.config_sha is None, "METADATA_NO_SCIENCE_CONFIG")
        return metadata(C, package, freeze_raw, freeze)
    C.need(type(args.config_sha) is str and len(args.config_sha) == 64, "ROOT_BOUND_CONFIG_SHA")
    owner = module(C, package, freeze, "guard_relax22_owner", "source/run_owner.py")
    return owner.run(C, package, args.config_sha)

if __name__ == "__main__":
    raise SystemExit(main())
