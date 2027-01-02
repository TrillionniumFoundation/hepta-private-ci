"""One exact hosted-direct compile; no VM or native invocation."""
import sys

import hashlib
import json
from pathlib import Path
import sys

_root = Path(sys.argv[1])
with (_root / "PROTOCOL_R1.private.json").open("rb") as _stream:
    _raw = _stream.read((4 << 20) + 1)
if len(_raw) > 4 << 20 or hashlib.sha256(_raw).hexdigest() != sys.argv[2]:
    raise ValueError("pinned protocol before helper import")
_meta = json.loads(_raw)
_helper = (_root / "source/stage_runtime.py").read_bytes()
_pin = _meta["files"]["source/stage_runtime.py"]
if len(_helper) != _pin["bytes"] or hashlib.sha256(_helper).hexdigest() != _pin["sha256"]:
    raise ValueError("pinned stage helper before import")
sys.path.insert(0, str(_root / "source"))

import stage_runtime as S

SCALAR_EXPORTS = ('add64', 'gm_history_valid', 'gm_sum_valid', 'gm_term', 'gp_div_normal', 'mish_log32_shrjam_r46_v1', 'mul64', 'multiply_high', 'pack64', 'shrjam')
ELF_EXPORTS = ('add64', 'f0', 'gm_history_valid', 'gm_sum_valid', 'gm_term', 'gp_div_normal', 'mish_log32_shrjam_r46_v1', 'mul64', 'multiply_high', 'pack64', 'shrjam')
BORROWED_EXPORTS = (('f0', 21073),)
EXPECTED_CALLS = {'assemble_program': 1, 'build_program_machine': 0, 'emit_program_machine': 2, 'compile_program_machine': 1, 'verify_program': 6}

COUNTS = {}


def main():
    assembly, program_module, native, runner = S.bootstrap("compile")
    C, root, protocol, output = S.C, S.ROOT, S.P, S.OUT / "raw"
    C.need(protocol["reference_acceptance"]["accepted"] is True,
           "reference output reviewed under its own original identity")
    from case_io import read_reference
    read_reference(root, protocol)
    C.need(protocol["compile_contract"] == {
        "scalar_exports": list(SCALAR_EXPORTS), "ELF_exports": list(ELF_EXPORTS),
        "borrowed_exports": [list(pair) for pair in BORROWED_EXPORTS],
        "parent_death_guard": True, "API_sequence": "verify_emit_guarded_compile"} and
        protocol["compile_call_counts"] == EXPECTED_CALLS,
        "exact R4 official API and complete scalar/borrowed export contract")
    wanted = EXPECTED_CALLS
    functions = {assembly.assemble_program.__code__: "assemble_program",
                 program_module.verify_program.__code__: "verify_program",
                 native.build_program_machine.__code__: "build_program_machine",
                 native.emit_program_machine.__code__: "emit_program_machine",
                 native.compile_program_machine.__code__: "compile_program_machine"}
    COUNTS.update({name + suffix: 0 for name in wanted
                   for suffix in ("_entered", "_return_event")})
    COUNTS.update(VM_function_entries=0, native_loader_entries=0)
    def profile(frame, event, arg):
        module = frame.f_globals.get("__name__", "")
        if event == "call" and module == "hepta.hia_program_runtime":
            COUNTS["VM_function_entries"] += 1
            raise ValueError("VM forbidden")
        if event == "call" and frame.f_code.co_name == "_sealed_native_functions":
            COUNTS["native_loader_entries"] += 1
            raise ValueError("native loading forbidden during compile")
        if frame.f_code in functions and event in ("call", "return"):
            suffix = "_entered" if event == "call" else "_return_event"
            COUNTS[functions[frame.f_code] + suffix] += 1
            if event == "call" and COUNTS[functions[frame.f_code] + suffix] > wanted[functions[frame.f_code]]:
                raise ValueError("official function cap before body")
    commands = []
    C.need(C.file_pin(protocol["linker"]["path"], 64 << 20) ==
           {k: protocol["linker"][k] for k in ("bytes", "sha256")}, "exact original linker")
    sys.setprofile(profile)
    try:
        source = C.read_regular(root / "prototype/gaussian_prior_migration_words_r0.hepta")
        program = assembly.assemble_program(source)
        document = program.as_dict()
        graph = {"functions": len(document["functions"]),
                 "blocks": sum(len(f["blocks"]) for f in document["functions"]),
                 "ops_and_terminators": sum(len(b["ops"]) + 1
                                            for f in document["functions"] for b in f["blocks"])}
        C.need(graph == {"functions": 27, "blocks": 170, "ops_and_terminators": 1234},
               "self-source counts plus one terminator per block")
        C.need(program.structured_bytes is None and "exports" not in document and
               tuple(sorted(program.scalar_entrypoints)) == SCALAR_EXPORTS,
               "exact original ten implicit scalar entrypoints")
        C.write_new(output / "CANONICAL_CORE.json", program.canonical_bytes)
        C.save(output / "CORE_REPORT.json", program.report())
        artifact = output / "PRIOR_MIGRATION.so"
        checked = program_module.verify_program(program)
        image = native.emit_program_machine(checked, foreign_buffer_exports=BORROWED_EXPORTS)
        C.need(image.exports == ELF_EXPORTS and
               image.foreign_buffer_exports == BORROWED_EXPORTS and
               image.core_sha256 == program.sha256,
               "complete original scalar plus sole borrowed object exports")
        receipt = native.compile_program_machine(
            image, program=checked, output=artifact, kind="shared",
            linker=protocol["linker"]["path"], command_log=commands,
            parent_death_guard=True)
        C.need(receipt["exports"] == list(ELF_EXPORTS) and
               receipt["foreign_buffer_exports"] == [list(pair) for pair in BORROWED_EXPORTS] and
               receipt["binary_inventory"]["dynamic_exports"] == list(ELF_EXPORTS) and
               receipt["binary_inventory"]["source_exports_rechecked"] is True and
               receipt["parent_death_guarded_linker"] is True,
               "actual exact shared ELF exports and guarded official link")
        C.save(output / "BUILD_RECEIPT.private.json", receipt)
    finally:
        sys.setprofile(None)
        C.save(output / "COMPILER_CALLS.json", COUNTS)
        C.save(output / "LINK_COMMANDS.private.json", commands)
    for name, count in wanted.items():
        C.need(COUNTS[name + "_entered"] == COUNTS[name + "_return_event"] == count,
               "actual official call count: " + name)
    C.need(COUNTS["VM_function_entries"] == COUNTS["native_loader_entries"] == 0 and
           "hepta.hia_program_runtime" not in sys.modules, "VM/native remain zero")
    C.need(C.file_pin(artifact, 8 << 20)["sha256"] == receipt["artifact_sha256"],
           "entire original ELF and build receipt")
    C.need(len(commands) == 2 and all(x["status"] == "completed" and x["returncode"] == 0
           and x["stdout_complete"] and x["stderr_complete"]
           and x["process_guard"]["profile"] == "linux-pdeathsig-sigkill-exec-v1"
           for x in commands), "official two link commands and original lifecycle")
    C.need(receipt["toolchain"]["mode"] == "gnu-ld" and
           receipt["toolchain"]["path"] == protocol["linker"]["path"] and
           receipt["toolchain"]["sha256"] == protocol["linker"]["sha256"] and
           C.file_pin(artifact) == {"bytes": receipt["artifact_bytes"],
                                   "sha256": receipt["artifact_sha256"]},
           "same frozen toolchain and full ELF identity")
    S.finish({"graph": graph, "compiler_calls": COUNTS, "artifact": C.file_pin(artifact),
              "canonical_core": C.file_pin(output / "CANONICAL_CORE.json"),
              "native_calls": 0, "formal_B3": False, "hosted_direct_only": True,
              "scalar_exports": list(SCALAR_EXPORTS), "ELF_exports": list(ELF_EXPORTS),
              "borrowed_exports": [list(pair) for pair in BORROWED_EXPORTS],
              "official_API_sequence": "verify_emit_guarded_compile",
              "parent_death_guarded_linker": receipt["parent_death_guarded_linker"]})


if __name__ == "__main__":
    try:
        main()
    except BaseException as error:
        sys.setprofile(None)
        S.fail(error)
        raise SystemExit(1)
