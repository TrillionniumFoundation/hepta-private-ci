"""One metadata-only preparation; never import a scientific module or decode arrays."""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import sys
import time
import traceback

BOOTSTRAP_SHA = "3cf7d8f7274d82dfca4f69e2346f440683173e3fb0623f9cf5c31087d7f8be74"
LIMITS = dict(child_cooperative_seconds=900, owner_wait_seconds=960, leader_wait_seconds=5,
              adopted_wait_seconds=5, outer_supervisor_seconds=1020, prelaunch_seconds=30,
              final_return_seconds=1010, memory_limit_bytes=2147483648, cpu_percent=200,
              start_free_bytes=2147483648, keep_free_bytes=67108864, output_limit_bytes=1073741824)


def main():
    began, cpu = time.perf_counter_ns(), time.process_time_ns()
    parser = argparse.ArgumentParser()
    for name in ("root", "plan", "output", "cache"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--plan-sha256", required=True)
    a = parser.parse_args()
    record = dict(passed=False, scientific_imports=0, arrays_decoded=0, model_calls=0, errors=[])
    boot, made, expected, extra = None, False, None, None
    try:
        if not a.output.is_absolute() or a.output.is_relative_to(a.root):
            raise ValueError("metadata_output_location")
        a.output.mkdir(exist_ok=False)
        made = True
        raw = a.plan.read_bytes()
        if hashlib.sha256(raw).hexdigest() != a.plan_sha256:
            raise ValueError("source_plan_hash")
        plan = json.loads(raw)
        path = a.root / "execution/bootstrap.py"
        if hashlib.sha256(path.read_bytes()).hexdigest() != BOOTSTRAP_SHA:
            raise ValueError("bootstrap_before_import")
        spec = importlib.util.spec_from_file_location("bootstrap", path)
        boot = importlib.util.module_from_spec(spec)
        sys.modules["bootstrap"] = boot
        spec.loader.exec_module(boot)
        boot.initialize_cache(a.cache)
        boot.need(plan["schema"] == "hepta.rowwise-qplus-bridge.source-plan.v1"
                  and plan["locations"]["frozen_root"] == str(a.root)
                  and plan["locations"]["metadata_output"] == str(a.output)
                  and plan["locations"]["metadata_cache"] == str(a.cache), "fixed_metadata_locations")
        expected = boot.inventory(a.root)
        boot.need(expected == plan["files"] and "execution/RUNTIME_EXTRA.json" not in expected
                  and "SOURCE_FREEZE.json" not in expected, "unexecuted_exact_source_plan")
        for name in ("legacy_gate", "eval_evidence", "runtime_extra", "bridge_upstream", "bridge_gate"):
            boot.load(name, a.root / "execution" / (name + ".py"))
        gate, runtime = sys.modules["bridge_gate"], sys.modules["runtime_extra"]
        old_runtime = json.loads((a.root / "execution/RUNTIME.json").read_bytes())
        record["retained_runtime_before"] = gate.runtime_check(old_runtime)
        extra = dict(schema="hepta.selected-qplus-path.runtime-extra.v1", startup_sys_path=list(sys.path),
                     files=runtime.collect_files())
        bindings = json.loads((a.root / "source/INPUT_BINDINGS.json").read_bytes())
        record["upstream_before"] = gate.upstream(a.root, bindings)
        literal_plan = gate.literal_plan(a.root)
        boot.need(literal_plan == plan["plan"] and plan["limits"] == LIMITS, "fixed_metadata_plans")
        record["retained_runtime_after"] = gate.runtime_check(old_runtime)
        record["upstream_after"] = gate.upstream(a.root, bindings)
        boot.need(record["retained_runtime_after"] == record["retained_runtime_before"]
                  and record["upstream_after"] == record["upstream_before"]
                  and runtime.collect_files() == extra["files"] and boot.inventory(a.root) == expected,
                  "preparation_all_inputs_unchanged")
        boot.need(not any(a.cache.iterdir()) and "torch" not in sys.modules and "numpy" not in sys.modules,
                  "metadata_only_no_scientific_import")
        boot.save(a.root / "execution/RUNTIME_EXTRA.json", extra)
        files = boot.inventory(a.root)
        boot.need(files == expected | {"execution/RUNTIME_EXTRA.json": boot.identity(a.root / "execution/RUNTIME_EXTRA.json")},
                  "source_unchanged_at_freeze")
        frozen = dict(schema="hepta.rowwise-qplus-bridge.freeze.v1", files=files,
                      locations=plan["locations"], plan=literal_plan, limits=LIMITS)
        boot.save(a.root / "SOURCE_FREEZE.json", frozen)
        record.update(passed=True, source_freeze=boot.identity(a.root / "SOURCE_FREEZE.json"),
                      runtime_extra=boot.identity(a.root / "execution/RUNTIME_EXTRA.json"),
                      source_members=len(files), extra_runtime_members=len(extra["files"]))
    except BaseException:
        record["errors"].append(traceback.format_exc())
    finally:
        record.update(wall_before_seal_ns=time.perf_counter_ns() - began, cpu_before_seal_ns=time.process_time_ns() - cpu)
        if made:
            if boot is not None:
                boot.save(a.output / "RESULT.json", record)
                boot.save(a.output / "MANIFEST.json", boot.inventory(a.output))
            else:
                with (a.output / "FAILED_SETUP.json").open("x") as stream:
                    json.dump(record, stream, sort_keys=True)
                    stream.flush()
                    os.fsync(stream.fileno())
        print(json.dumps({k: record.get(k) for k in ("passed", "source_freeze", "source_members", "errors")}), flush=True)
    return 0 if record["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
