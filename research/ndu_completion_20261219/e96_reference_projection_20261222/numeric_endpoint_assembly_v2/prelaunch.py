"""Metadata-only absent-output and immutable-input check immediately before one authorized phase."""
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
    began = time.perf_counter_ns()
    parser = argparse.ArgumentParser()
    for name in ("root", "output", "receipt", "cache"):
        parser.add_argument("--" + name, type=Path, required=True)
    for name in ("freeze-sha256", "publication", "receipt-sha256"):
        parser.add_argument("--" + name, required=True)
    parser.add_argument("--phase", choices=("science",), required=True)
    a = parser.parse_args()
    boot, made = None, False
    result = dict(passed=False, phase=a.phase, scientific_imports=0, model_calls=0, errors=[])
    try:
        if not a.output.is_absolute() or a.output.is_relative_to(a.root):
            raise ValueError("prelaunch_output_location")
        a.output.mkdir(exist_ok=False)
        made = True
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
        f, _ = boot.frozen(a.root, a.freeze_sha256, a.publication, a.receipt, a.receipt_sha256)
        for name in ("legacy_gate", "recovered_runtime", "runtime_extra", "contract", "upstream", "gate"):
            boot.load(name, a.root / "execution" / (name + ".py"))
        gate, contract = sys.modules["gate"], sys.modules["contract"]
        plan, limits, locations = contract.select(f, a.phase)
        boot.need(str(a.cache) == f["locations"][a.phase + "_prelaunch_cache"]
                  and str(a.output) == f["locations"][a.phase + "_prelaunch_output"], "fixed_prelaunch_locations")
        before, _, _ = gate.snapshot(a.root, a.freeze_sha256, a.publication, a.receipt,
                                     a.receipt_sha256, a.cache, a.phase)
        observed = {}
        for name, value in locations.items():
            path = Path(value)
            boot.need(not path.exists() and not path.is_symlink()
                      and path.parent.resolve(strict=True) == path.parent, "absent_phase_location:" + name)
            observed[name] = dict(path=value, exists=False, symlink=False)
        disk = os.statvfs(a.output.parent)
        free = disk.f_bavail * disk.f_frsize
        boot.need(free >= limits["start_free_bytes"], "initial_free_space")
        after, _, _ = gate.snapshot(a.root, a.freeze_sha256, a.publication, a.receipt,
                                    a.receipt_sha256, a.cache, a.phase)
        boot.need(before == after and "torch" not in sys.modules and "numpy" not in sys.modules,
                  "prelaunch_metadata_only_unchanged")
        result.update(passed=True, identity_before=before, identity_after=after,
                      absent_locations=observed, available_bytes=free, required_bytes=limits["start_free_bytes"])
    except BaseException:
        result["errors"].append(traceback.format_exc())
    finally:
        result["wall_before_artifacts_ns"] = time.perf_counter_ns() - began
        if made:
            if boot is not None:
                boot.save(a.output / "RESULT.json", result)
                boot.save(a.output / "MANIFEST.json", boot.inventory(a.output))
            else:
                with (a.output / "FAILED_SETUP.json").open("x") as stream:
                    json.dump(result, stream, sort_keys=True)
                    stream.flush()
                    os.fsync(stream.fileno())
        print(json.dumps(dict(passed=result["passed"], errors=result["errors"])), flush=True)
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
