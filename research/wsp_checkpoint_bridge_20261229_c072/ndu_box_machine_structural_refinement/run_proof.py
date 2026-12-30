"""One bounded finite-rule check of frozen prior proof evidence; no solver."""
import argparse
import hashlib
import importlib
import importlib.abc
import importlib.util
import json
import os
from pathlib import Path
import platform
import resource
import signal
import stat
import sys
import time


def require(condition, message):
    if not condition:
        raise ValueError(message)


def identity(data):
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def read_exact(pin):
    path = Path(pin["path"])
    require(path.is_absolute() and path.resolve(strict=True) == path,
            "input must be an absolute nonsymlink path")
    require(stat.S_ISREG(path.lstat().st_mode), "regular input required")
    require(type(pin["bytes"]) is int and 0 < pin["bytes"] <= 16 * 1024 * 1024, "input byte cap")
    require(path.stat().st_size == pin["bytes"], "input length differs")
    data = path.read_bytes()
    require(identity(data) == {k: pin[k] for k in ("bytes", "sha256")}, "input SHA differs")
    return data


def verify_catalog(catalog):
    return {name: identity(read_exact(pin)) for name, pin in catalog.items()}


def write_json(path, value):
    data = (json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n").encode()
    require(len(data) <= 16 * 1024 * 1024, "output byte cap")
    with path.open("xb") as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())
    return identity(data)


class FixedLoader(importlib.abc.Loader):
    def __init__(self, pin, loaded):
        self.pin, self.loaded = pin, loaded

    def create_module(self, spec):
        return None

    def exec_module(self, module):
        data = read_exact(self.pin)
        self.loaded.append({"module": module.__name__, **identity(data)})
        exec(compile(data, self.pin["path"], "exec", dont_inherit=True), module.__dict__)


class FixedFinder(importlib.abc.MetaPathFinder):
    def __init__(self, modules, loaded):
        self.modules, self.loaded = modules, loaded

    def find_spec(self, fullname, path=None, target=None):
        if fullname in self.modules:
            pin = self.modules[fullname]
            return importlib.util.spec_from_file_location(
                fullname, pin["path"], loader=FixedLoader(pin, self.loaded))
        if fullname.split(".")[0] in {"z3", "torch", "numpy", "scipy", "safetensors", "hepta"}:
            raise ImportError("this finite-rule consumer forbids numerical/solver/producer imports")
        return None


def prior_evidence(protocol, catalog):
    load = lambda key: json.loads(read_exact(catalog[key]))
    old_result, validation = load("prior_result"), load("prior_validation")
    old_protocol = load("prior_protocol")
    require(catalog["prior_protocol"]["sha256"] == protocol["prior_protocol_sha256"], "prior protocol file SHA")
    require(old_result["protocol_sha256"] == protocol["prior_protocol_sha256"], "prior protocol identity")
    require(old_result["validation"] == validation and old_result["status"] == "NO_COMPLETED_PROOF",
            "prior UNKNOWN record must remain intact")
    require(old_result["all_pinned_inputs_unchanged"] and
            old_result["identities_before"] == old_result["identities_after"] and
            len(old_result["identities_before"]) == 87, "prior 87-input custody")
    require(validation["status"] == "UNKNOWN" and not validation["complete"]
            and not validation["ok"] and not validation["claims"], "prior result must not be relabeled")
    require(validation["subject"] == protocol["subject"], "fixed source/object/ELF subject")
    require(validation["checked_core_sha256"] == protocol["subject"]["core_sha256"], "checked canonical Core identity")
    require(not validation["numeric_input_domain_assumed"] and validation["unrestricted_argument_bits"] == 320,
            "unrestricted five-word original input domain")
    require(validation["model_counts"]["core_terminal_paths"] ==
            validation["model_counts"]["machine_terminal_paths"] == 17, "original 17+17 inventory")
    require(old_protocol["schema"] == protocol["prior_protocol_schema"], "prior protocol schema")
    obligations = validation["obligations"]
    require(len(obligations) == 5, "five original obligations")
    expected = ["sat", "unsat", "unsat", "unsat", "unknown"]
    for i, row in enumerate(obligations):
        require(row["result"] == expected[i] and row["name"] == protocol["obligation_names"][i],
                "original obligation state")
        q = read_exact(catalog[f"prior_query_{i}"])
        require(len(q) == row["query_bytes"] and hashlib.sha256(q).hexdigest() == row["query_sha256"],
                "original query bytes")
        require(load(f"prior_query_result_{i}") == row, "original individual result matches validation")
    require(obligations[-1]["reason_unknown"] == "out of memory", "retain original OOM reason")
    require(load("prior_terminal")["exit_code"] == 1, "prior execution exit remains one")
    for key, field in (("subject_core", "core_file_sha256"), ("subject_object", "object_sha256"),
                       ("subject_ELF", "final_image_sha256")):
        require(catalog[key]["sha256"] == protocol["subject"][field], "actual subject bytes bound")
    return {"original_solver_results_reused": obligations[:4],
            "original_fifth_result_retained": obligations[4],
            "original_assumptions": validation["assumptions"],
            "original_unproved_obligations": validation["unproved_obligations"],
            "models_regenerated": False, "original_checker_or_models_modified": False}


def configure():
    resource.setrlimit(resource.RLIMIT_AS, (512 * 1024 * 1024,) * 2)
    resource.setrlimit(resource.RLIMIT_CPU, (90, 95))
    resource.setrlimit(resource.RLIMIT_FSIZE, (16 * 1024 * 1024,) * 2)
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    if os.getpriority(os.PRIO_PROCESS, 0) < 10:
        os.nice(10 - os.getpriority(os.PRIO_PROCESS, 0))
    sys.dont_write_bytecode = True


def deadline(signum, frame):
    raise TimeoutError("fixed outer 180-second deadline")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--protocol-sha256", required=True)
    args = parser.parse_args()
    root = Path(__file__).resolve().parent
    protocol_bytes = (root / "PROTOCOL.json").read_bytes()
    require(hashlib.sha256(protocol_bytes).hexdigest() == args.protocol_sha256, "frozen protocol SHA")
    protocol = json.loads(protocol_bytes)
    require(protocol["schema"] == "hepta.ndu.recorded-query-finite-rules.protocol.v1", "protocol schema")
    fs = os.statvfs(root)
    require(fs.f_bavail * fs.f_frsize >= 128 * 1024 * 1024, "128 MiB output-space gate")
    output = root / "qualification"
    require(not output.exists(), "create-only result directory, no automatic replay")
    output.mkdir(mode=0o700)
    started, cpu = time.monotonic(), time.process_time()
    result = {"schema": "hepta.ndu.recorded-query-finite-rules.result.v1",
              "protocol_sha256": args.protocol_sha256, "status": "INCOMPLETE",
              "complete": False, "combined_refinement_complete_under_existing_models": False,
              "new_solver_queries": 0, "solver_imports": 0, "subject_native_calls": 0,
              "subject_recompiled_or_relinked": False, "model_or_training_calls": 0,
              "retries": 0, "forbidden_attempts": [], "exact_sources_loaded": [],
              "cgroup_OOM_counters_observed": False, "normalization": {"checks": []}}
    signal.signal(signal.SIGALRM, deadline)
    signal.alarm(180)
    progress = None
    try:
        configure()
        require(platform.python_version() == protocol["python_version"], "fixed Python version")
        require(not any(k.split(".")[0] in {"z3", "torch", "numpy", "scipy", "hepta"}
                        for k in sys.modules), "fresh stdlib-only proof process")
        catalog = protocol["input_files"]
        result["identities_before"] = verify_catalog(catalog)
        result["prior_context"] = prior_evidence(protocol, catalog)

        def audit(name, values):
            if name in {"subprocess.Popen", "os.system", "os.posix_spawn", "os.spawn", "os.exec",
                        "socket.connect", "socket.bind", "ctypes.dlopen", "mmap.__new__"}:
                result["forbidden_attempts"].append(name)
                raise RuntimeError("finite-rule job forbids: " + name)
            if name == "open":
                raw, mode, flags = values
                writing = isinstance(mode, str) and any(c in mode for c in "wax+")
                writing |= isinstance(flags, int) and bool(flags & (os.O_WRONLY | os.O_RDWR))
                if writing and isinstance(raw, (str, bytes, os.PathLike)):
                    require(Path(os.fsdecode(raw)).resolve().is_relative_to(output), "writes confined to results")

        sys.addaudithook(audit)
        modules = {name: catalog[key] for name, key in protocol["own_modules"].items()}
        require(not any(name in sys.modules for name in modules), "no prior own module imports")
        sys.meta_path.insert(0, FixedFinder(modules, result["exact_sources_loaded"]))
        progress = (output / "PROGRESS.jsonl").open("x", encoding="utf-8")

        def event(value):
            progress.write(json.dumps(value, sort_keys=True, allow_nan=False) + "\n")
            progress.flush()
            os.fsync(progress.fileno())

        consumer = importlib.import_module("prove_recorded")
        derivation = consumer.prove(read_exact(catalog["prior_query_4"]), result["normalization"], event)
        result["derivation"] = write_json(output / "DERIVATION.json", derivation)
        result["identities_after"] = verify_catalog(catalog)
        require(result["identities_after"] == result["identities_before"], "all frozen inputs unchanged")
        require((root / "PROTOCOL.json").read_bytes() == protocol_bytes, "protocol unchanged")
        require(not result["forbidden_attempts"] and result["normalization"]["complete"], "all gates")
        result.update(status="RECORDED_QUERY_FINITE_RULE_REFINEMENT_COMPLETE", complete=True,
                      combined_refinement_complete_under_existing_models=True)
    except BaseException as error:
        result.update(status="UNPROVED_OR_REJECTED", complete=False,
                      combined_refinement_complete_under_existing_models=False,
                      error={"type": type(error).__name__, "message": str(error)[:2048]})
        if "input_files" in protocol:
            try:
                result["identities_after"] = verify_catalog(protocol["input_files"])
            except BaseException as custody_error:
                result["post_identity_error"] = str(custody_error)[:1024]
    finally:
        signal.alarm(0)
        if progress is not None:
            progress.close()
        result.update(elapsed_wall_seconds=time.monotonic() - started,
                      elapsed_CPU_seconds=time.process_time() - cpu,
                      maximum_RSS_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                      address_space_limit=resource.getrlimit(resource.RLIMIT_AS),
                      CPU_limit=resource.getrlimit(resource.RLIMIT_CPU),
                      CPU_affinity=sorted(os.sched_getaffinity(0)), nice=os.getpriority(os.PRIO_PROCESS, 0),
                      python_version=platform.python_version())
        write_json(output / "RESULT.json", result)
        outputs = {p.name: identity(p.read_bytes()) for p in sorted(output.iterdir()) if p.is_file()}
        require(sum(x["bytes"] for x in outputs.values()) <= 32 * 1024 * 1024, "aggregate output cap")
        write_json(output / "OUTPUT_MANIFEST.json", {"schema": "hepta.fixed-output-identities.v1", "files": outputs})
        print(json.dumps({"status": result["status"], "complete": result["complete"],
                          "new_solver_queries": 0, "subject_native_calls": 0}, sort_keys=True))
    return 0 if result["complete"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
