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

BOOTSTRAP_BYTES = 3560
BOOTSTRAP_SHA = "246062992d310f8c30d344909de99c9d6244bca85f5e94c034d84d3f6e16227b"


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
        with path.open("rb") as stream:
            bootstrap_raw = stream.read(BOOTSTRAP_BYTES + 1)
        if len(bootstrap_raw) != BOOTSTRAP_BYTES or hashlib.sha256(bootstrap_raw).hexdigest() != BOOTSTRAP_SHA:
            raise ValueError("bootstrap_before_import")
        spec = importlib.util.spec_from_file_location("bootstrap", path)
        boot = importlib.util.module_from_spec(spec)
        sys.modules["bootstrap"] = boot
        spec.loader.exec_module(boot)
        boot.initialize_cache(a.cache)
        boot.need(plan["schema"] == "hepta.root-law-bias.source-plan.v1"
                  and plan["locations"]["frozen_root"] == str(a.root)
                  and plan["locations"]["metadata_output"] == str(a.output)
                  and plan["locations"]["metadata_cache"] == str(a.cache), "fixed_metadata_locations")
        expected = boot.inventory(a.root)
        boot.need(expected == plan["files"] and "execution/RUNTIME_EXTRA.json" not in expected
                  and "SOURCE_FREEZE.json" not in expected, "unexecuted_exact_source_plan")
        for name in ("legacy_gate", "recovered_runtime", "runtime_extra", "contract", "upstream", "gate"):
            boot.load(name, a.root / "execution" / (name + ".py"))
        gate, runtime, contract = sys.modules["gate"], sys.modules["runtime_extra"], sys.modules["contract"]
        old_runtime = json.loads((a.root / "execution/RUNTIME.json").read_bytes())
        record["retained_runtime_before"] = gate.runtime_check(old_runtime)
        extra = dict(schema="hepta.selected-qplus-path.runtime-extra.v1", startup_sys_path=list(sys.path),
                     files=runtime.collect_files())
        bindings = json.loads((a.root / "SOURCE_BINDINGS.json").read_bytes())
        record["upstream_before"] = gate.upstream(a.root, bindings, "science")
        literal_plan = contract.plans(a.root)
        limits = {phase: contract.limits(phase, value) for phase, value in literal_plan.items()}
        boot.need(literal_plan == plan["plan"] and plan["limits"] == limits, "fixed_metadata_plans")
        for phase in contract.ENTRY:
            contract.select(plan, phase)
        record["retained_runtime_after"] = gate.runtime_check(old_runtime)
        record["upstream_after"] = gate.upstream(a.root, bindings, "science")
        boot.need(record["retained_runtime_after"] == record["retained_runtime_before"]
                  and record["upstream_after"] == record["upstream_before"]
                  and runtime.collect_files() == extra["files"] and boot.inventory(a.root) == expected,
                  "preparation_all_inputs_unchanged")
        boot.need(not any(a.cache.iterdir()) and "torch" not in sys.modules and "numpy" not in sys.modules,
                  "metadata_only_no_scientific_import")
        boot.need(len(json.dumps(extra, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")) + 1 <= 262144,
                  "bounded_runtime_extra_before_write")
        boot.save(a.root / "execution/RUNTIME_EXTRA.json", extra)
        files = boot.inventory(a.root)
        boot.need(files == expected | {"execution/RUNTIME_EXTRA.json": boot.identity(a.root / "execution/RUNTIME_EXTRA.json")},
                  "source_unchanged_at_freeze")
        frozen = dict(schema="hepta.root-law-bias.freeze.v1", files=files,
                      locations=plan["locations"], plan=literal_plan, limits=limits)
        boot.need(len(json.dumps(frozen, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")) + 1 <= 65536,
                  "bounded_source_freeze_before_write")
        boot.save(a.root / "SOURCE_FREEZE.json", frozen)
        final_files = boot.inventory(a.root)
        boot.need(len(final_files) == plan["expected_post_metadata_files"] == 110
                  and sum(v["bytes"] for v in final_files.values()) <= 8 << 20,
                  "complete_post_metadata_110_files_and_8MiB")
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
                final_metadata = boot.inventory(a.output)
                boot.need(len(final_metadata) == 2 and sum(v["bytes"] for v in final_metadata.values()) <= 4 << 20,
                          "complete_metadata_output_cap_after_final_artifacts")
            else:
                with (a.output / "FAILED_SETUP.json").open("x") as stream:
                    json.dump(record, stream, sort_keys=True)
                    stream.flush()
                    os.fsync(stream.fileno())
        print(json.dumps({k: record.get(k) for k in ("passed", "source_freeze", "source_members", "errors")}), flush=True)
    return 0 if record["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
