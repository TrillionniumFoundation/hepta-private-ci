"""One standard-library attribution of an already certified original dual."""
import time
START_CPU, START_WALL = time.process_time(), time.monotonic()
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import signal
import sys
import traceback

CAP = 2 << 20


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def write(path, value):
    raw = json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()+b"\n"
    if len(raw) > 1 << 20:
        raise ValueError("bounded output")
    with Path(path).open("xb") as stream:
        stream.write(raw); stream.flush(); os.fsync(stream.fileno())
    return pin(raw)


def budget():
    if time.process_time()-START_CPU > 10 or time.monotonic()-START_WALL > 15:
        raise TimeoutError("one fixed arithmetic body budget")


def alarm(_signum, _frame):
    raise TimeoutError("fixed arithmetic wall alarm")


def main():
    protocol_path, protocol_sha, inputs_path, output_path = sys.argv[1:]
    out = Path(output_path); out.mkdir(mode=0o700, parents=False, exist_ok=False)
    state = {"schema": "hepta.fixed-dual-channel-attribution.actual.v1", "status": "FAILED",
             "stage": "SOURCE", "protocol_sha256": protocol_sha, "error": None,
             "aggregate": None, "old_identity_pass": False, "private_result": None,
             "work": {"model_forwards": 0, "DPs": 0, "solvers": 0,
                      "new_worlds": 0, "new_multiplier_directions": 0,
                      "matrix_reconstructions": 0, "attributions_attempted": 0}}
    progress, component = {}, None
    signal.signal(signal.SIGALRM, alarm); signal.setitimer(signal.ITIMER_REAL, 15)
    try:
        root = Path(protocol_path).resolve().parent
        raw = Path(protocol_path).read_bytes()
        if len(raw) > 65536 or hashlib.sha256(raw).hexdigest() != protocol_sha:
            raise ValueError("frozen protocol bytes")
        p = json.loads(raw)
        if p["status"] != "FROZEN_FOR_ONE_LOCAL_STUDY" or not sys.dont_write_bytecode:
            raise ValueError("frozen no-bytecode study")
        for name, expected in p["source_files"].items():
            path = root/name
            if path.is_symlink():
                raise ValueError("regular source file")
            with path.open("rb") as stream:
                body = stream.read(CAP+1)
            if len(body) > CAP or pin(body) != expected:
                raise ValueError("complete authenticated source")
        write(out/"SOURCE_AUTH.json", {"source_files": p["source_files"], "all_matched": True})
        modules = {}
        for name in ("channel_attribution", "read_inputs"):
            if name in sys.modules:
                raise ValueError("fresh curated module import")
            spec = importlib.util.spec_from_file_location(name, root/(name+".py"))
            module = importlib.util.module_from_spec(spec)
            sys.modules[name] = module; spec.loader.exec_module(module); modules[name] = module
        component, reader = modules["channel_attribution"], modules["read_inputs"]
        state["stage"] = "ORIGINAL_BYTES"
        locations = Path(inputs_path).read_bytes()
        if len(locations) > 65536:
            raise ValueError("bounded private input map")
        matrix, rhs, lam, identities, ray, necessary = reader.read(json.loads(locations), p)
        write(out/"INPUT_BINDINGS.json", {"input_files": p["input_files"], "binding": p["binding"],
              "matrix_arrays": p["matrix_arrays"], "vector_arrays": p["vector_arrays"],
              "original_positive_rows": p["positive_rows"]})
        budget(); state["stage"] = "EXACT_ATTRIBUTION"
        state["work"]["attributions_attempted"] = 1
        aggregate, private = component.attribute(matrix, rhs, lam, identities, budget, progress)
        # Preserve computed words even if the old exact identity is not recovered.
        state["private_result"] = write(out/"EXACT_G_AND_LAMBDA.private.json", private)
        component.same_old_certificate(aggregate, ray["alpha"], ray["beta"], ray["fixed_lower_bound"])
        if aggregate["positive_rows"] != 48 or aggregate["unique_decisions"] != 45:
            raise ValueError("original positive row/node census")
        lower = component.unpack(aggregate["dual_lower_bound"])
        radius_half = component.unpack(necessary["original"]["original_ball_objective_bound"])
        if lower <= radius_half:
            raise ValueError("original strict exclusion")
        state.update(aggregate=aggregate, old_identity_pass=True,
                     source_closure_authenticated=True,
                     original_source_numeric_premises_inherited=True,
                     current_numeric_dispatch_qualified=False,
                     individual_channel_causality_proven=False,
                     dual_direction_optimality_proven=False,
                     new_parameter_or_radius_search=False)
        if any(name == "numpy" or name.startswith("numpy.") for name in sys.modules):
            raise ValueError("unexpected numerical library")
        state["work"].update(attributions_completed=1, positive_rows=48,
                             exact_weighted_row_products=48*147, exact_rhs_products=48,
                             exact_squared_coordinates=147)
        budget(); state["status"] = "COMPLETE"; state["stage"] = "COMPLETE"
    except BaseException:
        state["status"] = "FAILED"; state["error"] = traceback.format_exc()
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
    if component is not None and progress:
        retained = dict(progress)
        retained["exact_g_partial"] = [component.pair(x) for x in progress["exact_g_partial"]]
        retained["alpha_partial"] = component.pair(progress["alpha_partial"])
        state["partial_math"] = write(out/"ARITHMETIC_PREFIX.private.json", retained)
    state["body_cost_excludes_final_write"] = {"cpu_seconds": time.process_time()-START_CPU,
        "wall_seconds": time.monotonic()-START_WALL, "initial_time_import_excluded": True}
    write(out/"RESULT.json", state)
    return 0 if state["status"] == "COMPLETE" else 1


if __name__ == "__main__":
    raise SystemExit(main())
