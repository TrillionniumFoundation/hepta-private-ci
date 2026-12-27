"""Freeze text only; never import an oracle/case builder or load a native image."""
import sys
sys.dont_write_bytecode = True
import argparse
import ast
import hashlib
import json
from pathlib import Path
import time
import traceback
from custody import require, write_bytes, write_json

EXPECTED = (
    "ABI_V1.json", "ARITHMETIC_BOUNDS_ZH.md", "CASE_PLAN.json", "PROTOCOL.json",
    "README_ZH.md", "REFERENCE_PINS.json", "build_hia.py", "build_reader.py", "cases.py",
    "check_retained.py", "custody.py", "emitter.py", "fraction_oracle.py",
    "freeze_source.py", "generate_eligibility.py", "generate_update.py",
    "learn_a1_reader_numeric.rs", "native_child.py", "qualify.py", "signed_oracle.py", "wire.py",
)

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", required=True, type=Path)
    arguments = parser.parse_args()
    require(sys.flags.optimize == 0, "no optimized Python")
    source = Path(__file__).resolve().parent
    output = arguments.output_dir.resolve()
    require(output != source and source not in output.parents, "external create-only freeze directory")
    output.mkdir(parents=True, exist_ok=False)
    report = {"schema": "hepta.learn.a1.text-freeze.v1", "status": "FAIL",
              "compiler_invocations": 0, "native_application_calls": 0, "reader_forwards": 0,
              "oracle_executions": 0, "public_data_reads": 0}
    try:
        require({p.name for p in source.iterdir()} == set(EXPECTED), "exact pre-render source inventory")
        before = {name: hashlib.sha256((source / name).read_bytes()).hexdigest() for name in EXPECTED}
        parsed = {}
        for name in EXPECTED:
            if name.endswith(".py"):
                parsed[name] = ast.parse((source / name).read_text(), filename=name)
            elif name.endswith(".json"):
                json.loads((source / name).read_bytes())

        literals = {}
        for node in parsed["cases.py"].body:
            if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
                if node.targets[0].id in ("ELIGIBILITY_IDS", "UPDATE_IDS"):
                    literals[node.targets[0].id] = list(ast.literal_eval(node.value))
        plan = json.loads((source / "CASE_PLAN.json").read_bytes())
        require(literals["ELIGIBILITY_IDS"] == plan["eligibility_ids"]
                and literals["UPDATE_IDS"] == plan["update_ids"], "AST literal case-name inventory")
        require(plan["expected_counts"]["native_total"] == len(plan["ordered_native_calls"]) == 106,
                "declared call count")
        require([item["ordinal"] for item in plan["ordered_native_calls"]] == list(range(1, 107)),
                "declared exact ordinal sequence")
        import generate_eligibility
        import generate_update
        from emitter import render_module
        generated, metadata = {}, {}
        for role, module, generator in (
            ("eligibility", "learn_eligibility_a1_v1", generate_eligibility),
            ("update", "learn_update_a1_v1", generate_update),
        ):
            functions = generator.functions()
            raw = render_module(functions, module).encode()
            assignments = sum(f.instruction_count for f in functions)
            blocks = sum(f.block_count for f in functions)
            require(assignments + blocks <= 8192, "conservative B3 assignment+terminator ceiling")
            require(max(f.next for f in functions) <= 2048, "B3 SSA ceiling")
            generated[role + ".hepta"] = raw
            metadata[role] = {
                "module": module, "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
                "functions": len(functions), "blocks": blocks,
                "assigned_instructions": assignments,
                "assigned_instructions_plus_one_terminator_per_block": assignments + blocks,
                "maximum_ssa_names_per_function": max(f.next for f in functions),
                "semantic_assembler_or_B3_executed": False,
            }
        after = {name: hashlib.sha256((source / name).read_bytes()).hexdigest() for name in EXPECTED}
        require(before == after, "source changed during text generation")
        for name, raw in generated.items():
            write_bytes(source / name, raw)
        files = []
        for name in sorted((*EXPECTED, *generated)):
            raw = (source / name).read_bytes()
            files.append({"path": name, "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()})
        manifest = {
            "schema": "hepta.learn.a1.source-manifest.v1",
            "status": "SOURCE_FROZEN_NOT_COMPILED_OR_QUALIFIED",
            "client_design_date": "2026-12-23", "recorded_unix_ns": time.time_ns(),
            "files": files, "file_count": len(files), "text_generation": metadata,
            "compiler_invocations": 0, "native_application_calls": 0,
            "reader_forwards": 0, "oracle_executions": 0, "public_data_reads": 0,
            "root_execution_go_required": True,
        }
        write_json(output / "SOURCE_MANIFEST_V1.json", manifest)
        report.update(status="TEXT_FROZEN_ONLY", generated=metadata,
                      source_manifest_sha256=hashlib.sha256((output / "SOURCE_MANIFEST_V1.json").read_bytes()).hexdigest(),
                      source_file_count=len(files), source_total_bytes=sum(f["bytes"] for f in files))
    except BaseException:
        report["error"] = traceback.format_exc()
        raise
    finally:
        write_json(output / "TEXT_FREEZE_RESULT.json", report)
        print(json.dumps(report, sort_keys=True, allow_nan=False))

if __name__ == "__main__":
    main()
