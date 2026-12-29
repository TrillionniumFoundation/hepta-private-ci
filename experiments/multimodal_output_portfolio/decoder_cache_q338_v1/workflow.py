"""One same-process qualification after complete source/runtime admission."""
import importlib
import importlib.util
import os
from pathlib import Path
import platform
import runpy
import signal
import sys
import time

from workflow_io import OwnerIO, canonical, metadata, strict_json


def source_identity(io, root, cfg, target):
    raw, row = io.read(root / "SOURCE_FREEZE.json", 131072, cfg["source_freeze"])
    target.append(row)
    freeze = strict_json(raw)
    if (freeze["schema"] != "ndu.decoder-cache.source-freeze.v1"
            or freeze["profile"] != cfg["profile"]):
        raise ValueError("source freeze profile")
    paths = []
    for expected in freeze["files"]:
        name = Path(expected["path"])
        if name.is_absolute() or ".." in name.parts or str(name) in paths:
            raise ValueError("source path domain")
        paths.append(str(name))
        target.append(io.read(root / name, 131072, expected)[1])
    if paths != cfg["source_paths"]:
        raise ValueError("exact source file domain")
    for name in cfg["absent_initializers"]:
        if (root / "source" / name).exists():
            raise ValueError("unexpected namespace initializer")
    return freeze


def runtime_identity(io, cfg, target):
    expected = cfg["runtime"]["environment_report"]
    raw, row = io.read(Path(expected["path"]), 20000, expected)
    target.append(row)
    value = strict_json(raw)
    if (value["status"] != "complete"
            or value["profile"]["python_executable"] != cfg["python"]
            or value["profile"]["module_files"] != cfg["runtime"]["runtime_files"]
            or sys.executable != cfg["python"] or platform.python_version() != "3.12.3"):
        raise ValueError("qualified runtime binding")
    for expected in cfg["runtime"]["runtime_files"]:
        target.append(io.read(expected["path"], 32 * 1024**2, expected, collect=False)[1])
    executable = Path(sys.executable)
    target.append({"path": str(executable), "metadata_after": metadata(executable.lstat()),
                   "link_text": os.readlink(executable) if executable.is_symlink() else None})
    target.append(io.read(executable.resolve(strict=True), 32 * 1024**2,
                          single_link=False, collect=False)[1])


def loaded_origins(namespace, root, require_numpy=False):
    if Path(namespace["__file__"]).resolve() != root / "source/qualify.py":
        raise ValueError("qualifier loaded origin")
    pairs = {
        "cache": "cache.py", "support": "support.py",
        "experiments.multimodal_output_portfolio.initial_state_hcsn_20261228.model":
            "experiments/multimodal_output_portfolio/initial_state_hcsn_20261228/model.py",
        "tools.hcsn.direct_stem_20261227.upstream.model":
            "tools/hcsn/direct_stem_20261227/upstream/model.py",
        "tools.hcsn.direct_stem_20261227.upstream.config":
            "tools/hcsn/direct_stem_20261227/upstream/config.py",
    }
    result = []
    for name, relative in pairs.items():
        module = sys.modules.get(name)
        if module is None or Path(module.__file__).resolve() != root / "source" / relative:
            raise ValueError("loaded module origin:" + name)
        result.append({"module": name, "path": str(Path(module.__file__).resolve())})
    if namespace["support"].START != namespace["START"]:
        raise ValueError("deadline origin")
    packages = Path("/home/qian-qi/ndu-hcsn-graph-env-282018-r330-v1/.venv/lib/python3.12/site-packages")
    runtime = {"torch": "torch/__init__.py", "torch._C": "torch/_C.cpython-312-x86_64-linux-gnu.so",
               "numpy": "numpy/__init__.py",
               "numpy._core._multiarray_umath": "numpy/_core/_multiarray_umath.cpython-312-x86_64-linux-gnu.so"}
    for name, relative in runtime.items():
        module = sys.modules.get(name)
        if module is None and name.startswith("numpy") and not require_numpy:
            result.append({"module": name, "loaded": False})
            continue
        if module is None or Path(module.__file__).resolve() != packages / relative:
            raise ValueError("loaded runtime origin:" + name)
        result.append({"module": name, "path": str(Path(module.__file__).resolve()), "loaded": True})
    return result


def verify_result(result, cfg):
    if (result["schema"] != "ndu.original-decoder-cache.qualifier.v1"
            or result["complete"] is not True or result["first_error"] is not None
            or result["cleanup_errors"] or result["updates"] != 0
            or result["tolerances"] != {"atol": 2e-12, "rtol": 2e-11}
            or result["limits"] != cfg["profile"]["limits"]):
        raise ValueError("qualifier semantic status")
    for name, expected in cfg["profile"]["exact_counts"].items():
        if result["counts"][name] != expected:
            raise ValueError("exact qualifier work:" + name)
    for name, expected in cfg["profile"]["limits"].items():
        if not 0 <= result["counts"][name] <= expected:
            raise ValueError("qualifier work cap:" + name)
    if (result["counts"]["tensor_hash_bytes"] != 72494496
            or result["counts"]["comparison_cells"] != 4001854):
        raise ValueError("complete tensor comparison work")
    initial_order = [(seed, variant) for seed in (2801, 2802) for variant in ("original", "cached")]
    if [(row["seed"], row["implementation"]) for row in result["initializations"]] != initial_order:
        raise ValueError("four fixed initializations")
    initial_by_seed = {}
    for row in result["initializations"]:
        pins = row["pins"]
        if len(pins) != 29 or sum(x["bytes"] for x in pins.values()) != 1008944:
            raise ValueError("initial parameter coverage")
        if row["seed"] in initial_by_seed and initial_by_seed[row["seed"]] != pins:
            raise ValueError("paired parameter contents")
        initial_by_seed[row["seed"]] = pins
    expected_cases = [(seed, arm) for seed in (2801, 2802) for arm in ("ndu", "rn", "fixed_mu")]
    if [(row["seed"], row["arm"]) for row in result["cases"]] != expected_cases:
        raise ValueError("complete fixed pair domain")
    checked = list(result["checks"])
    for case in result["cases"]:
        if not case["complete"] or [p["implementation"] for p in case["passes"]] != ["original", "cached"]:
            raise ValueError("paired pass domain")
        if len(case["checks"]) != 35:
            raise ValueError("all parameter/input comparison records")
        checked.extend(case["checks"])
        expected_none = ["actor.bias", "actor.weight"] if case["arm"] == "fixed_mu" else []
        for row in case["passes"]:
            counts = (118, 12909608, 521000) if row["implementation"] == "original" else (58, 4062248, 152360)
            if (row["stage"] != "complete" or row["cleanup_errors"]
                    or row["none_gradients"] != expected_none
                    or (len(row["linear_calls"]), row["actual_weight_macs"], row["actual_bias_adds"]) != counts):
                raise ValueError("complete original pass work/support")
            checked.extend(row["checks"])
    if len(checked) != 307 or any(row["pass"] is not True for row in checked):
        raise ValueError("307 complete numerical/domain checks")
    return {"cases": 6, "checks": len(checked), "updates": 0,
            "all_parameter_coordinates_compared": True,
            "stored_gradient_coordinates": False}


def sync_directory(path, io):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    primary = None
    try:
        os.fsync(fd)
    except BaseException as error:
        primary = error
        raise
    finally:
        try:
            os.close(fd)
        except BaseException as error:
            io.fail("directory_close", error, cleanup=True)
            if primary is None:
                raise


def main(cfg):
    root = Path(cfg["root"])
    report = {"schema": "ndu.decoder-cache.same-process-outer.v1", "complete": False,
              "phase": "admission", "first_error": None, "cleanup_errors": [],
              "source_before": [], "source_after": [], "runtime_before": [], "runtime_after": [],
              "reads": [], "writes": [], "module_load_attempts": 0, "main_invocation_attempts": 0,
              "main_returned": False, "automatic_retries": 0, "child_processes": 0,
              "model_forwards_in_wrapper": 0, "model_backwards_in_wrapper": 0,
              "timer_fired": False, "candidate_result": None, "candidate_counts_observed": None,
              "source_deployment": cfg["source_freeze"], "runtime_binding_scope": "listed components only"}
    io = OwnerIO(root, report)
    namespace, result, returncode = None, None, None
    old_argv, old_handler, armed = list(sys.argv), None, False

    def accept_inner_error():
        if namespace is not None:
            inner = namespace.get("OUT", {})
            if inner.get("first_error") is not None and report["first_error"] is None:
                report["first_error"] = {"phase": "qualifier", **inner["first_error"]}

    def alarm(_number, _frame):
        report["timer_fired"] = True
        raise TimeoutError("single scientific entry wall deadline 120 seconds")

    try:
        if root.resolve(strict=True) != root or root.lstat().st_uid != os.getuid():
            raise ValueError("owned absolute workflow root")
        freeze = source_identity(io, root, cfg, report["source_before"])
        runtime_identity(io, cfg, report["runtime_before"])
        if any(os.environ.get(key) != value for key, value in cfg["environment"].items()):
            raise ValueError("frozen environment variables")
        if sys.byteorder != "little":
            raise ValueError("little-endian CPU profile")
        if any(name in sys.modules for name in ("torch", "support", "cache")):
            raise ValueError("scientific modules preloaded before qualified entry")
        if signal.getitimer(signal.ITIMER_REAL) != (0.0, 0.0):
            raise ValueError("preexisting process timer")
        io.json("ENTRY_INTENT.json", {"source_freeze": cfg["source_freeze"],
            "source": report["source_before"], "runtime": report["runtime_before"],
            "profile": cfg["profile"], "planned_model_initializations": 4,
            "planned_forwards": 12, "planned_backwards": 12, "updates": 0,
            "module_load_attempts_before_dispatch": 0, "same_process": True}, maximum=131072)
        report["phase"] = "single_qualifier_entry"
        sys.path.insert(0, str(root / "source"))
        source_directory = str(root / "source")
        report["source_import_cache_before"] = {
            "path": source_directory,
            "cached": source_directory in sys.path_importer_cache,
            "cached_none": sys.path_importer_cache.get(source_directory) is None,
        }
        importlib.invalidate_caches()
        support_spec = importlib.util.find_spec("support")
        if support_spec is None or Path(support_spec.origin).resolve() != root / "source/support.py":
            raise ValueError("newly deployed support module origin")
        report["source_import_origin_after_invalidation"] = str(Path(support_spec.origin).resolve())
        sys.argv = [str(root / "source/qualify.py"), str(root / "result")]
        old_handler = signal.signal(signal.SIGALRM, alarm)
        signal.setitimer(signal.ITIMER_REAL, 120)
        armed = True
        report["module_load_attempts"] = 1
        namespace = runpy.run_path(str(root / "source/qualify.py"), run_name="__frozen_cache_qualifier__")
        report["loaded_module_origins"] = loaded_origins(namespace, root)
        if namespace["LIMITS"] != cfg["profile"]["limits"]:
            raise ValueError("actual qualifier limits")
        report["main_invocation_attempts"] = 1
        returncode = namespace["main"]()
        report["main_returned"] = True
        report["main_returncode"] = returncode
        report["loaded_module_origins_after_main"] = loaded_origins(namespace, root, require_numpy=True)
        accept_inner_error()
    except BaseException as error:
        accept_inner_error()
        io.fail(report["phase"], error)
    finally:
        if armed:
            try:
                signal.setitimer(signal.ITIMER_REAL, 0)
            except BaseException as error:
                io.fail("cancel_self_timer", error, cleanup=True)
        if old_handler is not None:
            try:
                signal.signal(signal.SIGALRM, old_handler)
            except BaseException as error:
                io.fail("restore_self_timer_handler", error, cleanup=True)
        sys.argv = old_argv
        if namespace is not None:
            report["candidate_counts_observed"] = dict(namespace["COUNTS"])
            report["candidate_first_error"] = namespace["OUT"].get("first_error")
            report["candidate_cleanup_errors"] = namespace["OUT"].get("cleanup_errors", [])
        try:
            report["phase"] = "final_source_runtime_identity"
            if report["source_before"]:
                source_identity(io, root, cfg, report["source_after"])
                runtime_identity(io, cfg, report["runtime_after"])
                if report["source_after"] != report["source_before"] or report["runtime_after"] != report["runtime_before"]:
                    raise ValueError("source or runtime changed")
        except BaseException as error:
            io.fail(report["phase"], error)
        try:
            report["phase"] = "result_capture"
            path = root / "result/RESULT.json"
            if path.exists():
                raw, report["candidate_result"] = io.read(path, 2 * 1024**2)
                result = strict_json(raw)
                if namespace is not None and result != namespace["OUT"]:
                    raise ValueError("saved result differs from original qualifier memory")
                report["candidate_validation"] = verify_result(result, cfg)
                if report["candidate_counts_observed"] != result["counts"]:
                    raise ValueError("observed counter/result join")
                sync_directory(root / "result", io)
            elif report["main_invocation_attempts"]:
                raise ValueError("original RESULT.json missing")
        except BaseException as error:
            io.fail(report["phase"], error)
        if report["first_error"] is not None or report["cleanup_errors"]:
            if namespace is not None:
                try:
                    report["failure_prefix"] = io.json("QUALIFIER_MEMORY_PREFIX.json", namespace["OUT"],
                                                        maximum=2 * 1024**2, failure=True)
                except BaseException as error:
                    io.fail("save_qualifier_prefix", error, cleanup=True)
        try:
            files = []
            for relative in ("result/RESULT.json", "QUALIFIER_MEMORY_PREFIX.json", "ENTRY_INTENT.json"):
                path = root / relative
                if path.exists():
                    identity = io.read(path, 2 * 1024**2, collect=False)[1]
                    files.append({"relative_path": relative, **identity})
            report["artifact_index"] = io.json("ARTIFACT_INDEX.json", {
                "schema": "ndu.decoder-cache.physical-index.v1", "files": files,
                "total_bytes": sum(row["bytes"] for row in files),
                "first_error": report["first_error"]}, maximum=131072, failure=True)
        except BaseException as error:
            io.fail("artifact_index", error, cleanup=True)
        report["complete"] = bool(report["main_returned"] and type(returncode) is int and returncode == 0
            and result is not None and result.get("complete") is True
            and report["first_error"] is None and not report["cleanup_errors"]
            and report.get("artifact_index") is not None and not report["timer_fired"])
        report["phase"] = "complete" if report["complete"] else "failed_or_incomplete"
        report["read_bytes_before_final"] = io.read_bytes
        report["wrapper_write_bytes_before_final"] = io.write_bytes
        report["elapsed_seconds"] = time.monotonic() - io.started
        final = None
        try:
            final = io.json("OUTER_RESULT.json", report, maximum=1024**2, failure=True)
            _, identity = io.read(root / "OUTER_RESULT.json", 1024**2, final)
            final = identity
            sync_directory(root, io)
        except BaseException as error:
            report["complete"] = False
            io.fail("outer_receipt_write_readback", error)
        print(canonical({"schema": report["schema"], "complete": report["complete"],
            "first_error": report["first_error"], "cleanup_errors": report["cleanup_errors"],
            "module_load_attempts": report["module_load_attempts"],
            "main_invocation_attempts": report["main_invocation_attempts"],
            "main_returncode": returncode, "candidate_counts": report["candidate_counts_observed"],
            "candidate_result": report["candidate_result"], "outer_result": final}).decode("ascii"),
            end="", flush=True)
    return 0 if report["complete"] else 1
