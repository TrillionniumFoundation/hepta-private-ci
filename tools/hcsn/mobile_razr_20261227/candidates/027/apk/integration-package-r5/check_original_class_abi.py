#!/usr/bin/env python3
"""Run original026 class ABI/accessor gates before native packaging is ready.

This entry verifies a completed, pinned Java r6 overlay and the original support
sources. It neither compiles Android code nor prepares, signs or installs an APK.
"""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import types

PACKAGER = (51687, "51a6187e08a06e5f51df0b53dcc7e2ea51c7294dcb14115a2bdadd8d71e32524")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("packager", "parent026-result", "toolchain", "legacy-builder018", "overlay-result", "out"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    entry = args.packager.resolve(strict=True)
    raw = entry.read_bytes()
    if (len(raw), hashlib.sha256(raw).hexdigest()) != PACKAGER:
        raise RuntimeError("exact reviewed baseline027 packager required")
    module = types.ModuleType("hepta027_original_class_gate_support")
    module.__file__ = str(entry)
    exec(compile(raw, str(entry), "exec"), module.__dict__)
    inputs = module.Inputs()
    run = None
    report = {"schema": "hepta.027-original-class-gate-build.v1", "passed": False,
              "scope": "ACTUAL_ORIGINAL026_CLASS_GATES_ONLY", "apk_built": False,
              "phone_operations": 0, "android_runtime_qualified": False,
              "old_llm_retirement_complete": False, "exemptions": []}
    try:
        entry_ref = module.file_id(entry)
        inputs.check(entry_ref, PACKAGER)
        own_ref = module.file_id(Path(__file__).resolve(strict=True))
        inputs.check(own_ref)
        parent_ref = module.file_id(args.parent026_result.resolve(strict=True))
        parent = module.parse(inputs.read(parent_ref, expected=module.PARENT_RECORD))
        module.need(parent.get("schema") == "hepta026.qualified-jar-unsigned-build.v1"
                    and parent.get("pass") is True, "actual passed original026 record required")
        inputs.check(parent["compiled_jar"], module.PARENT_JAR)
        tc_ref = module.file_id(args.toolchain.resolve(strict=True))
        tc_raw = inputs.read(tc_ref)
        module.need(module.sha(tc_raw) == module.TOOLCHAIN_SHA, "original P18 descriptor required")
        tc = module.parse(tc_raw)
        helper_ref = module.file_id(args.legacy_builder018.resolve(strict=True))
        module.need(helper_ref["sha256"] == module.SUPPORT018_SHA, "original strict ABI source required")
        inputs.check(helper_ref)
        for key in ("builder016", "synthetic_closure"):
            inputs.check(tc["support"][key])
        overlay_ref = module.file_id(args.overlay_result.resolve(strict=True))
        overlay = module.load_overlay({"overlay_result": overlay_ref}, parent, inputs)
        plan = {"kind": "classes", "reader": tc["support"]["builder016"],
                "closure": tc["support"]["synthetic_closure"], "helper018": helper_ref,
                "parent_jar": parent["compiled_jar"], "candidate_jar": module.file_id(overlay["jar_path"])}
        protected = {Path(row["resolved_path"]) for row in inputs.observed.values()}
        protected.update((entry.parent, Path(__file__).resolve(strict=True).parent,
                          overlay["root"], Path(parent["compiled_jar"]["path"]).resolve(strict=True).parent))
        run = module.Run(args.out, protected)
        plan_path = run.write("CLASS-GATE-PLAN.json", module.encoded(plan))
        delta_path = run.write("CLASS-DELTA.json", module.encoded(overlay["delta"]))
        gate_path = run.root / "CLASS-ABI-CLOSURE.json"
        report.update(builder=own_ref, packager=entry_ref, parent026_result=parent_ref,
                      toolchain=tc_ref, overlay_result=overlay_ref,
                      candidate_jar=plan["candidate_jar"], plan=module.file_id(plan_path),
                      class_delta=module.file_id(delta_path))
        run.command("actual-original-class-gates", [sys.executable, "-I", "-B", entry,
                    "gate", "--plan", plan_path, "--out", gate_path])
        result = module.parse(gate_path.read_bytes())
        module.need(result.get("passed") is True and result.get("exemptions") == [],
                    "original ABI / synthetic accessor closure failed")
        inputs.recheck()
        report.update(passed=True, original_inputs_unchanged=True, class_gate=module.file_id(gate_path))
    except Exception as exc:
        report.update(error_type=type(exc).__name__, error=str(exc))
    if run is not None:
        gate_path = run.root / "CLASS-ABI-CLOSURE.json"
        if gate_path.is_file():
            report["class_gate"] = module.file_id(gate_path)
        report["commands"] = run.commands
        report["observed_inputs"] = list(inputs.observed.values())
        run.write("RESULT.json", module.encoded(report))
    print(json.dumps({"passed": report["passed"], "output": str(args.out),
                      "error": report.get("error"), "apk_built": False, "phone_operations": 0}))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    sys.dont_write_bytecode = True
    raise SystemExit(main())
