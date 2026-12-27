"""Build a new exact borrowed-byte artifact through pinned public direct HIA APIs.

This creates an object and shared library, but never loads or invokes either.
It neither installs a compiler nor changes the shared/default HIA selection.
"""

import argparse
import json
import os
from pathlib import Path
import platform
import sys
import time
import traceback

from identity import digest, file_record, require, snapshot, source_snapshot, write_json


def resource_gate(program, image):
    document = program.as_dict()
    frames = dict(image.function_frames)
    require(set(frames) == {f"f{i}" for i in range(7)}, "seven exact native function frames")
    require(all(0 < size <= 65536 for size in frames.values()), "per-helper native frame limit")
    graph, operations = {}, {}
    for function in document["functions"]:
        name = function["name"]
        graph[name] = sorted({op["attrs"]["function"] for block in function["blocks"]
                              for op in block["ops"] if op["op"] == "call"})
        operations[name] = sum(len(block["ops"]) for block in function["blocks"])
        allowed = {"const", "int.add.checked", "int.sub.checked", "int.mul.checked", "int.cast",
                   "compare.eq", "compare.le", "compare.ge", "compare.lt", "compare.gt",
                   "bool.and", "bool.or", "call", "buffer.len", "buffer.load.u64.le", "buffer.store.u64.le"}
        require(all(op["op"] in allowed for block in function["blocks"] for op in block["ops"]),
                "fixed nonallocating Core opcode inventory")
        blocks = {block["id"]: block for block in function["blocks"]}
        # Generated CFGs have no loops; future depth is explicit in the call graph.
        def visit_block(block, active):
            require(block not in active, "acyclic fixed Core CFG")
            term = blocks[block]["term"]
            if term["op"] == "jump":
                targets = [term["target"]]
            elif term["op"] == "branch":
                targets = [term["then"]["target"], term["else"]["target"]]
            else:
                targets = []
            for target in targets:
                visit_block(target, active | {block})
        visit_block(function["entry"], set())

    def stack(name, active):
        require(name not in active and name in frames, "closed acyclic helper graph")
        children = [stack(child, active | {name}) for child in graph[name]]
        child = max(children, default=(0, []), key=lambda value: value[0])
        return frames[name] + 16 + child[0], [name] + child[1]

    core_bytes, path = stack("f0", set())
    # Six pointer/length words + result produce the pinned 64-byte wrapper frame.
    total = 64 + 16 + core_bytes
    require(total <= 65536, "successful native wrapper + helper path exceeds 64 KiB")
    require(tuple(image.exports) == ("f0", "f1", "f2", "f3"), "exact existing export inventory")
    return {"status": "PASS", "function_frames": frames, "call_graph": graph,
            "core_operation_definitions": operations, "maximum_stack_path": path,
            "successful_core_and_wrapper_stack_bytes_upper_bound": total,
            "per_frame_limit": 65536, "whole_success_path_limit": 65536,
            "excludes": ["dynamic loader and ctypes", "trap abort implementation", "host Python stack"],
            "logical_history_moment_bytes": 784, "logical_bytes_are_native_frame": False}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True)
    parser.add_argument("--repo-root", required=True)
    parser.add_argument("--compiler-root", required=True)
    parser.add_argument("--manifest-sha", required=True)
    args = parser.parse_args()
    output = Path(args.output).resolve()
    output.mkdir(parents=True, exist_ok=False)
    here = Path(__file__).resolve().parent
    started, cpu = time.monotonic_ns(), time.process_time_ns()
    result = {"status": "FAIL", "native_calls": 0, "vm_calls": 0, "D": 0, "E": 0,
              "training": 0, "automatic_retry": False, "default_installation_changed": False,
              "source_manifest_sha256": args.manifest_sha}
    commands = []
    try:
        require(__debug__, "build rejects Python optimization")
        selected = {key: value for key, value in os.environ.items() if key.startswith("HEPTA_HIA_") and value}
        require(not selected, "preselected HEPTA_HIA_* owner; preserve selection and stop")
        protocol = json.loads((here / "PROTOCOL.json").read_bytes())
        pins = json.loads((here / "REFERENCE_PINS.json").read_bytes())
        before = {"sources": source_snapshot(here, args.manifest_sha),
                  "references": snapshot(args.repo_root, pins["project_files"]),
                  "compiler": snapshot(args.compiler_root, pins["compiler_files"])}
        write_json(output / "PROTOCOL_AT_START.json", protocol)
        write_json(output / "SOURCE_IDENTITIES_AT_START.json", before)
        write_json(output / "BUILD_INPUT.json", {"arguments": vars(args), "python": sys.version,
                   "platform": platform.platform(), "compiler_ref": pins["compiler_ref"],
                   "compiler_repository": pins["compiler_repository"], "environment_selection": selected,
                   "source_manifest_sha256": args.manifest_sha})
        from hepta import hia_agent_assembly, hia_program_native
        root = Path(args.compiler_root).resolve()
        for module in (hia_agent_assembly, hia_program_native):
            require(Path(module.__file__).resolve() == root / "hepta" / (module.__name__.split(".")[-1] + ".py"),
                    "imported compiler is not the pinned task-owned source")
        source = (here / "cell_moment_horizon_dyadic.hepta").read_bytes()
        program = hia_agent_assembly.assemble_program(source)
        (output / "VERIFIED_CORE.json").write_bytes(program.canonical_bytes)
        image = hia_program_native.emit_program_machine(program, foreign_buffer_exports=(("f0", 512),))
        require(image.profile == protocol["build"]["profile"], "unexpected native ABI profile")
        gate = resource_gate(program, image)
        write_json(output / "RESOURCE_GATE.json", gate)
        object_path, library_path = output / "cell_moment_horizon_dyadic.o", output / "libcell_moment_horizon_dyadic.so"
        object_path.write_bytes(image.object_bytes)
        write_json(output / "EMITTED_IMAGE.json", {"object": file_record(object_path), "exports": image.exports,
                   "core_sha256": image.core_sha256, "machine_text_sha256": digest(image.text_bytes),
                   "implementation_sha256": image.implementation_sha256, "function_frames": image.function_frames,
                   "foreign_buffer_exports": image.foreign_buffer_exports, "profile": image.profile})
        linked = hia_program_native.compile_program_machine(image, program=program, output=library_path,
                    kind="shared", linker="ld", command_log=commands, parent_death_guard=True, timeout_seconds=300)
        require(linked["claims"]["direct_machine_code"] and not linked["claims"]["self_hosted"]
                and not linked["claims"]["fallback_used"], "declared direct route changed")
        after = {"sources": source_snapshot(here, args.manifest_sha),
                 "references": snapshot(args.repo_root, pins["project_files"]),
                 "compiler": snapshot(args.compiler_root, pins["compiler_files"])}
        require(before == after, "build changed a frozen source/reference/compiler identity")
        write_json(output / "SOURCE_IDENTITIES_AT_END.json", after)
        result.update(status="BUILD_PASS_NOT_EXECUTED", library=file_record(library_path),
                      object=file_record(object_path), link_result=linked, resource_gate=gate,
                      compiler_repository=pins["compiler_repository"], compiler_ref=pins["compiler_ref"],
                      core_sha256=program.sha256, explicit_emit_calls=1,
                      linkage_reverification_emit_calls=1, scientific_native_calls=0)
    except BaseException as error:
        result.update(error_type=type(error).__name__, error=str(error))
        (output / "ERROR.txt").write_text(traceback.format_exc())
    result.update(wall_ns=time.monotonic_ns() - started, parent_cpu_ns=time.process_time_ns() - cpu)
    write_json(output / "LINK_COMMAND.json", commands)
    write_json(output / "BUILD_RESULT.json", result)
    print(json.dumps(result, sort_keys=True), flush=True)
    return 0 if result["status"] == "BUILD_PASS_NOT_EXECUTED" else 1


if __name__ == "__main__":
    raise SystemExit(main())
