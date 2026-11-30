"""One bounded original-world physical preflight, never a fresh confirmation."""
import hashlib
import importlib
import json
import os
from pathlib import Path
import sys
import time
import traceback


def main():
    start = time.monotonic(); source = Path(__file__).resolve().parent
    protocol_path, protocol_sha, config_path, output = sys.argv[1:]
    root = Path(output); root.mkdir(exist_ok=False)
    work, science_work, modules = {}, {}, {}; ctx = None; result = None; error = None
    def pin(raw): return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())
    def write(name, raw):
        if Path(name).name != name: raise ValueError("flat owned output")
        with (root / name).open("xb") as stream:
            stream.write(raw); stream.flush(); os.fsync(stream.fileno())
        if (root / name).read_bytes() != raw: raise IOError("complete output readback")
        fd = os.open(root, os.O_RDONLY | os.O_DIRECTORY)
        try: os.fsync(fd)
        finally: os.close(fd)
        return pin(raw)
    def record(name, obj):
        return write(name, (json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False)+"\n").encode())
    def budget():
        # Absolute process CPU includes imports and all setup, not only the body.
        if time.process_time() > 110 or time.monotonic()-start > 135:
            raise TimeoutError("fixed science110CPU/135wall; no automatic retry")
    try:
        raw = Path(protocol_path).read_bytes()
        if pin(raw)["sha256"] != protocol_sha: raise ValueError("complete protocol commitment")
        p = json.loads(raw)
        if p["status"] != "FROZEN_FOR_ONE_LOCAL_STUDY": raise ValueError("unfrozen preflight")
        if (not sys.dont_write_bytecode or sys.byteorder != "little" or os.sched_getaffinity(0) != {0}
                or any(os.environ.get(k) != "1" for k in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"))):
            raise ValueError("explicit original worker environment required")
        for name, expected in p["source_files"].items():
            path = source / name
            if path.is_symlink() or pin(path.read_bytes()) != expected: raise ValueError("complete source closure")
            work["source_files_authenticated"] = work.get("source_files_authenticated", 0) + 1
            work["source_bytes_authenticated"] = work.get("source_bytes_authenticated", 0) + expected["bytes"]
            budget()
        module_names = ("preflight_inputs", "data_contract", "value_graph", "exact_dag_certificate", "own_context",
            "fresh_io", "paired_retention", "paired_world", "world_journal", "frame_groups", "measure_world")
        if any(n in sys.modules for n in module_names): raise ValueError("fresh module namespace required")
        sys.path[:0] = [str(source), str(source / "reference")]
        for name in module_names:
            module = importlib.import_module(name); modules[name] = module
            expected_path = source / (("reference/" if name in p["reference_modules"] else "") + name + ".py")
            if Path(module.__file__).resolve() != expected_path.resolve(): raise ValueError("authenticated import origin")
        I, dc, vg, E, F = (modules[n] for n in ("preflight_inputs", "data_contract", "value_graph", "exact_dag_certificate", "fresh_io"))
        config = I.parsed(Path(config_path).read_bytes())
        raw_inputs, graph, row, seal, members = I.authenticate(config, p, work, budget)
        before = F.runtime_record(config["numeric_reader"], p["input_pins"]["numeric_reader"]["sha256"])
        comparable = lambda c: {k: v for k, v in c.items() if k != "mxcsr_hex"}
        record("NUMERIC_BEFORE.json", before)
        if comparable(before) != comparable(p["expected_numeric"]): raise ValueError("fixed original numeric capsule")
        import numpy as np
        base, H, heads, head_pins, radius = I.numerical_inputs(raw_inputs, graph, row, seal, members, p["world"], np, dc, work, budget)
        sources = {name: dict(item, path=str(source / item["path"])) for name, item in p["semantic_sources"].items()}
        ctx = modules["own_context"].load(sources)
        record("INPUT_AUTHENTICATION.json", dict(input_pins=p["input_pins"], cohort_seal=p["cohort_seal"],
            original_index=row, head_sha256=head_pins, exact_radius=radius, work=dict(work)))
        capacity = modules["measure_world"].measure(root, graph, H, base, heads, head_pins,
            p["world"]["state_cap"], p["world"]["domain"], ctx, vg, E, dc, science_work, budget, write)
        capacity_pin = record("CAPACITY.json", capacity)
        after = F.runtime_record(config["numeric_reader"], p["input_pins"]["numeric_reader"]["sha256"])
        record("NUMERIC_AFTER.json", after)
        if comparable(after) != comparable(before): raise ValueError("numeric environment changed")
        budget()
        result = dict(status="COMPLETE", capacity=capacity_pin, original_input_pins=p["input_pins"],
            cohort_seal=p["cohort_seal"], numeric_before=before, numeric_after=after,
            whole_owner_required=True, retained_groups_complete=False, fresh_authority=False)
    except BaseException as exc:
        error = exc; result = dict(status="FAILED", error=dict(type=type(exc).__name__, message=str(exc)[:1024]),
            automatic_retry=False, whole_owner_required=True, fresh_authority=False)
        write("TRACEBACK.txt", traceback.format_exc().encode())
    finally:
        result.update(schema="hepta-fit53-four-arm-seen-preflight-result-v1", protocol_sha256=protocol_sha,
            work=work, science_work=science_work,
            original_work=None if "value_graph" not in modules else dict(modules["value_graph"].WORK),
            original_arithmetic_audit=None if ctx is None else dict(ctx.arithmetic_audit),
            cost_before_final_receipt=dict(cpu_seconds=time.process_time(), wall_seconds=time.monotonic()-start),
            cost_scope="Current interpreter since startup; final receipt/exit and parent packaging require actual external owner cost.",
            production_adoption=False, fresh_entropy_calls=0)
        record("RESULT.json", result)
    if error is not None: raise error


if __name__ == "__main__":
    main()
