"""One phase of the fixed root-law proposal; no outer inference_mode may disable its reverse graph."""
import argparse
import ctypes
import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path
import sys
import time
import traceback

BOOTSTRAP_BYTES = 3560
BOOTSTRAP_SHA = "246062992d310f8c30d344909de99c9d6244bca85f5e94c034d84d3f6e16227b"


def main():
    began, cpu = time.perf_counter_ns(), time.process_time_ns()
    parser = argparse.ArgumentParser()
    for name in ("root", "output", "receipt", "cache"):
        parser.add_argument("--" + name, type=Path, required=True)
    for name in ("freeze-sha256", "publication", "receipt-sha256"):
        parser.add_argument("--" + name, required=True)
    parser.add_argument("--phase", choices=("science",), required=True)
    parser.add_argument("--deadline", type=float, required=True)
    a = parser.parse_args()
    boot, gate, before, made, path_added = None, None, None, False, False
    output, result, library = None, None, None
    limits, plan, locations = None, None, None
    driver = dict(passed=False, science_called=False, first_error=None, errors=[], phases={})

    def checkpoint():
        if not math.isfinite(a.deadline) or time.monotonic() >= a.deadline:
            raise TimeoutError("absolute_child_cooperative_deadline")
        disk = os.statvfs(a.output)
        if disk.f_bavail * disk.f_frsize < (67108864 if limits is None else limits["keep_free_bytes"]):
            raise RuntimeError("keep_output_reserve")

    def phase(name, action):
        wall, clock = time.perf_counter_ns(), time.process_time_ns()
        try:
            checkpoint()
            value = action()
            checkpoint()
            return value
        finally:
            driver["phases"][name] = dict(wall_ns=time.perf_counter_ns() - wall,
                                         cpu_ns=time.process_time_ns() - clock)

    def failure():
        text = traceback.format_exc()
        driver["passed"] = False
        driver["errors"].append(text)
        if driver["first_error"] is None:
            driver["first_error"] = text

    try:
        if not a.output.is_absolute() or a.output.is_relative_to(a.root):
            raise ValueError("child_output_location")
        a.output.mkdir(exist_ok=False)
        made = True
        checkpoint()
        path = a.root / "execution/bootstrap.py"
        with path.open("rb") as stream:
            bootstrap_raw = stream.read(BOOTSTRAP_BYTES + 1)
        if len(bootstrap_raw) != BOOTSTRAP_BYTES or hashlib.sha256(bootstrap_raw).hexdigest() != BOOTSTRAP_SHA:
            raise ValueError("bootstrap_before_import")
        spec = importlib.util.spec_from_file_location("bootstrap", path)
        boot = importlib.util.module_from_spec(spec)
        sys.modules["bootstrap"] = boot
        spec.loader.exec_module(boot)
        boot.initialize_cache(a.cache)
        f, _ = phase("bootstrap_source_publication", lambda: boot.frozen(
            a.root, a.freeze_sha256, a.publication, a.receipt, a.receipt_sha256))
        for name in ("legacy_gate", "recovered_runtime", "runtime_extra", "contract", "upstream", "gate"):
            boot.load(name, a.root / "execution" / (name + ".py"))
        gate = sys.modules["gate"]
        plan, limits, locations = sys.modules["contract"].select(f, a.phase)
        boot.need(a.output == Path(locations["outer_output"]) / "science"
                  and a.cache == Path(locations["child_cache"]), "fixed_child_locations")
        disk = os.statvfs(a.output)
        boot.need(disk.f_bavail * disk.f_frsize >= limits["start_free_bytes"], "initial_output_reserve")
        before, bindings, _ = phase("identity_before", lambda: gate.snapshot(
            a.root, a.freeze_sha256, a.publication, a.receipt, a.receipt_sha256, a.cache, a.phase))
        boot.save(a.output / "START.json", dict(argv=sys.argv, deadline=a.deadline,
            publication=a.publication, freeze=before["source"]["files"]["SOURCE_FREEZE.json"]))
        boot.need("torch" not in sys.modules and "numpy" not in sys.modules, "first_science_import_gate")
        original_paths = list(sys.path)
        sys.path[:] = [str(a.root / "source"), str(a.root / "source/references"), *original_paths,
                       str(sys.modules["runtime_extra"].SITE)]
        path_added = True
        module = phase("scientific_import", lambda: __import__(sys.modules["contract"].ENTRY[a.phase]))
        evidence = phase("evidence_import", lambda: __import__("bridge_io"))
        np, torch = sys.modules["numpy"], sys.modules["torch"]
        site = sys.modules["runtime_extra"].SITE
        for name, value in (("numpy", np), ("torch", torch)):
            boot.need(Path(value.__file__).resolve(strict=True) == site / name / "__init__.py", "package_entry:" + name)
        for value, module_name in ((np.random.PCG64, "numpy.random._pcg64"),
                                   (np.random.SeedSequence, "numpy.random.bit_generator")):
            boot.need(value.__module__ == module_name and module_name in sys.modules
                and str(Path(sys.modules[module_name].__file__).resolve(strict=True)) in before["extra"]["files"],
                "rng_implementation_location")
        torch.set_num_threads(1)
        torch.set_num_interop_threads(1)
        boot.need(np.__version__ == "2.3.5" and torch.__version__ == "2.14.0+cpu"
                  and torch.get_num_threads() == torch.get_num_interop_threads() == 1, "fixed_numerical_environment")
        driver["numerical_environment"] = dict(numpy=np.__version__, torch=torch.__version__,
            intraop_threads=torch.get_num_threads(), interop_threads=torch.get_num_interop_threads())
        library = ctypes.CDLL(None)
        library.fegetround.argtypes, library.fegetround.restype = [], ctypes.c_int
        boot.need(library.fegetround() == 0, "round_to_nearest_before_science")
        boot.need(not torch.is_inference_mode_enabled() and torch.is_grad_enabled(), "reverse_graph_enabled_at_entry")
        evidence.TOTAL_BYTES = limits["output_limit_bytes"] - (32 << 20)
        evidence.FILE_BYTES = min(evidence.FILE_BYTES, evidence.TOTAL_BYTES)
        output = evidence.Output(a.output)

        def science():
            nonlocal result
            result = (module.execute(output, checkpoint) if a.phase == "qualification"
                      else module.execute(bindings, output, checkpoint, before))
            result.update(plan=plan, work_plan_validated=result["passed"] is True)
            return result

        driver["science_called"] = True
        phase("fixed_" + a.phase, science)
        driver["worker_failure"] = result["failure"]
        boot.need(result["passed"] is True and result["work_plan_validated"] is True
                  and library.fegetround() == 0, "worker_completed_with_rounding_mode")
        driver["proposal_acceptance"] = ({k: v["accepted_for_retained_training_domain"]
                                         for k, v in result["endpoint_summaries"].items()}
                                        if a.phase == "science" else {})
        driver["passed"] = True
    except BaseException:
        failure()
    finally:
        if output is not None:
            try:
                output.close()
                if result is not None:
                    output.json("RESULT.json", result)
                boot.need(not output.errors, "final_science_output_closed")
                driver["io_after_result"] = output.report()
            except BaseException:
                failure()
        try:
            if gate is None or before is None:
                raise RuntimeError("initial_gate_incomplete")
            after, _, _ = gate.snapshot(a.root, a.freeze_sha256, a.publication, a.receipt,
                                        a.receipt_sha256, a.cache, a.phase, science_loaded=path_added)
            driver["identity_after"] = after
            boot.need(before == after, "source_runtime_inputs_unchanged")
            driver["module_locations"] = gate.check_modules(a.root, a.phase, driver["passed"])
            if library is not None:
                boot.need(library.fegetround() == 0, "final_round_to_nearest")
            checkpoint()
        except BaseException:
            failure()
        driver.update(identity_before=before, publication=a.publication, phase=a.phase,
            before_final_artifacts_wall_ns=time.perf_counter_ns() - began,
            before_final_artifacts_cpu_ns=time.process_time_ns() - cpu,
            timing_scope="Entry through final identity; RESULT IO included, DRIVER_RESULT/MANIFEST and startup are measured by outer/H.")
        if made:
            if boot is not None:
                boot.save(a.output / "DRIVER_RESULT.json", driver)
                boot.save(a.output / "MANIFEST.json", boot.inventory(a.output))
            else:
                with (a.output / "FAILED_SETUP.json").open("x") as stream:
                    json.dump(driver, stream, sort_keys=True)
                    stream.flush()
                    os.fsync(stream.fileno())
        print(json.dumps(dict(passed=driver["passed"], science_called=driver["science_called"],
                              first_error=driver["first_error"])), flush=True)
    return 0 if driver["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
