"""Qualify exact supplied bytes under an isolated, explicitly new research profile.

All outcomes, failed obligations, SMT queries and mutations are retained. The
original u128 inputs are never rebuilt. Small generic fixtures are separately
labeled; an emitter supplies their bytes but is not used by semantic validation.
"""

import hashlib
import json
import os
from pathlib import Path
import platform
import sys
import time
import traceback

ROOT = Path(os.environ["CE99_SHIFT_RESEARCH_ROOT"])
sys.path.insert(0, str(ROOT / "candidate-r1"))
from hepta import hia_safe_core as checker
from hepta import hia_safe_core_x64 as machine
from hepta.hia_program_native import emit_program_machine, compile_program_machine
from hepta.hia_safe_core_elf import _ELF
from test_checked_shifts import shift_document


def digest(data):
    return hashlib.sha256(data).hexdigest()


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n")


def replace_text(object_bytes, final_bytes, old_text, new_text):
    if len(old_text) != len(new_text):
        raise ValueError("mutation must preserve complete text length")
    obj = _ELF(object_bytes, 1)
    linked = _ELF(final_bytes, 3)
    source_section = obj.section(".text", 1)
    final_section = linked.section(".text", 1)
    if final_section["data"] != old_text or len(source_section["data"]) != len(old_text):
        raise ValueError("actual ELF text sections differ from bound text")
    changed = [i for i, (left, right) in enumerate(zip(old_text, new_text)) if left != right]
    if not changed:
        raise ValueError("negative fixture has no mutation")
    # Linked CALL fields differ from relocatable source text. Mutate only the
    # reviewed instruction bytes, requiring identical old bytes on both sides.
    import struct
    relocations = obj.section(".rela.text", 4)["data"]
    call_fields = set()
    for at in range(0, len(relocations), 24):
        offset, info, addend = struct.unpack_from("<QQq", relocations, at)
        call_fields.update(range(offset, offset + 4))
    if set(changed) & call_fields:
        raise ValueError("mutation overlaps relocated CALL fields")
    modified = [bytearray(object_bytes), bytearray(final_bytes)]
    offsets = [source_section["offset"], final_section["offset"]]
    for target, offset in zip(modified, offsets):
        for i in changed:
            if target[offset + i] != old_text[i]:
                raise ValueError("mutated instruction bytes differ between object and final")
            target[offset + i] = new_text[i]
    return bytes(modified[0]), bytes(modified[1]), offsets


def main():
    unit = json.loads((ROOT / "UNIT_RUN_v1.json").read_text())
    if unit["exit_code"] != 0:
        raise ValueError("independent source/machine unit qualification failed")
    out = ROOT / "proof-v2"
    out.mkdir(exist_ok=False)
    candidate = json.loads((ROOT / "candidate-r1/CANDIDATE_IDENTITY.json").read_text())
    installed = Path(candidate["installed_package"])
    rows = []
    manifest = {"schema": "ce99.hia.checked-shifts.independent-artifact-qualification.v1",
                "profile_version": checker.RESEARCH_VERSION,
                "production_installation_modified": False, "native_programs_executed": False,
                "original_u128_recompiled": False,
                "python": platform.python_version(), "platform": platform.platform(),
                "driver_sha256": digest(Path(__file__).read_bytes()),
                "source_identity": checker._checker_source_identity(),
                "solver_identity": checker._solver_identity(__import__("z3")),
                "old_unsupported_evidence_overwritten": False,
                "previous_attempt": {"path": "proof-v1", "monolithic_u128_result": "unknown_timeout",
                    "driver_mutation_failure": "linked CALL relocation bytes prevented whole-text search"},
                "cases": rows}
    write_json(out / "RESULTS.partial.json", manifest)

    def attempt(name, document_raw, object_bytes, final_bytes, expected, *, profile=None, mutation=None, strategy=None):
        folder = out / name
        folder.mkdir()
        (folder / "program.core.json").write_bytes(document_raw)
        (folder / "program.o").write_bytes(object_bytes)
        (folder / "program.so").write_bytes(final_bytes)
        checked = checker.verify_program(document_raw)
        start = time.perf_counter()
        row = {"name": name, "expected": expected,
               "profile_version": checker.RESEARCH_VERSION if profile is None else profile,
               "input_core_sha256": digest(document_raw), "normalized_core_sha256": checked.sha256,
               "object_sha256": digest(object_bytes), "final_sha256": digest(final_bytes),
               "timeout_ms": 60000, "producer_reemission_used_for_proof": False,
               "mutation": mutation, "final_refinement_strategy": strategy}
        try:
            report = checker.validate_safe_core_artifact(checked, object_bytes, final_bytes,
                profile_version=row["profile_version"], timeout_ms=60000, query_directory=folder / "queries",
                final_refinement_strategy=strategy)
            row.update(actual=report["status"], validation=report)
        except Exception as exc:
            report = getattr(exc, "validation", None)
            row.update(actual=report["status"] if report is not None else "rejected",
                       exception_type=type(exc).__name__, exception=str(exc),
                       counterexample=getattr(exc, "counterexample", None), validation=report)
            (folder / "exception.txt").write_text(traceback.format_exc())
        row["elapsed_seconds"] = time.perf_counter() - start
        row["expected_outcome_observed"] = row["actual"] == expected
        if name == "original_u128_old_profile":
            row["expected_outcome_observed"] &= "operation lies outside Safe Core: int.shr.checked" in row.get("exception", "")
        write_json(folder / "RESULT.json", row)
        rows.append(row)
        write_json(out / "RESULTS.partial.json", manifest)
        print(json.dumps({k: row[k] for k in ("name", "actual", "expected", "expected_outcome_observed", "elapsed_seconds")}), flush=True)
        return row

    subjects = ROOT / "original_subjects"
    raw128, obj128, final128 = [(subjects / ("u128" + suffix)).read_bytes()
                              for suffix in (".core.json", ".o", ".so")]
    raw64, obj64, final64 = [(subjects / ("u64" + suffix)).read_bytes()
                           for suffix in (".core.json", ".o", ".so")]
    expected_inputs = json.loads((subjects / "INPUT_IDENTITIES.json").read_text())
    for entry in expected_inputs["artifacts"]:
        if digest((subjects / entry["name"]).read_bytes()) != entry["sha256"]:
            raise ValueError("original subject no longer matches exported evidence")
    # Do not rerun the successful old-profile gate/u64 proof. Bind their retained evidence.
    prior = {}
    for name, status in (("original_u128_old_profile", "rejected"), ("original_u64_regression", "smt_validated")):
        path = ROOT / "proof-v1" / name / "RESULT.json"
        data = path.read_bytes()
        record = json.loads(data)
        if record["actual"] != status or not record["expected_outcome_observed"]:
            raise ValueError("prior baseline qualification differs")
        prior[name] = {"sha256": digest(data), "status": status}
    manifest["prior_qualifications"] = prior
    attempt("original_u128_research_profile", raw128, obj128, final128, "smt_validated",
            strategy=checker.TERMINAL_PARTITION_STRATEGY)

    # Bind actual original ELF, mutate both supplied object and final image, and
    # retain the changed bytes. This tests semantics, not a trivial hash mismatch.
    binding = checker.bind_final_artifact(obj128, final128, "consume_edit_budget_u128")
    decoded = machine.decode(binding["text"], checked_shift_forms=True)
    pc = next(pc for pc, op in decoded.items() if op.op == "shr_cl")
    new_text = bytearray(binding["text"])
    before = bytes(new_text[pc:pc + 3])
    if before != bytes.fromhex("48 d3 e8"):
        raise ValueError("unexpected original first right-shift encoding")
    new_text[pc + 2] = 0xe0
    bad_obj, bad_final, offsets = replace_text(obj128, final128, binding["text"], bytes(new_text))
    attempt("original_u128_wrong_shift_direction", raw128, bad_obj, bad_final, "refuted",
            mutation={"text_pc": pc, "before_hex": before.hex(), "after_hex": "48d3e0",
                      "object_final_text_offsets": offsets, "core_unchanged": True},
            strategy=checker.TERMINAL_PARTITION_STRATEGY)

    for direction in ("shl", "shr"):
        generated = out / ("generated_" + direction)
        generated.mkdir()
        document = shift_document("int." + direction + ".checked")
        raw = json.dumps(document, sort_keys=True, separators=(",", ":")).encode()
        checked = checker.verify_program(raw)
        image = emit_program_machine(checked)
        commands = []
        build = compile_program_machine(image, program=checked, output=generated / "fixture.so",
            linker="/usr/bin/x86_64-linux-gnu-ld.bfd", command_log=commands,
            parent_death_guard=True, timeout_seconds=30)
        write_json(generated / "BUILD.json", build)
        write_json(generated / "LINK_COMMANDS.json", commands)
        (generated / "fixture.core.json").write_bytes(raw)
        (generated / "fixture.o").write_bytes(image.object_bytes)
        final = (generated / "fixture.so").read_bytes()
        attempt("generic_" + direction, raw, image.object_bytes, final, "smt_validated")
        binding = checker.bind_final_artifact(image.object_bytes, final, "checked_shift")
        decoded = machine.decode(binding["text"], checked_shift_forms=True)
        guards = [(pc, op) for pc, op in decoded.items() if op.op == "jcc" and op.args[0] == 3]
        if len(guards) != 1 or guards[0][1].size != 6:
            raise ValueError("generic shift count guard inventory differs")
        pc, instruction = guards[0]
        mutated = bytearray(binding["text"])
        before = bytes(mutated[pc:pc + instruction.size])
        mutated[pc:pc + instruction.size] = b"\x90" * instruction.size
        bad_obj, bad_final, offsets = replace_text(image.object_bytes, final, binding["text"], bytes(mutated))
        attempt("generic_" + direction + "_missing_count_guard", raw, bad_obj, bad_final, "refuted",
                mutation={"text_pc": pc, "before_hex": before.hex(),
                          "after_hex": (b"\x90" * instruction.size).hex(),
                          "object_final_text_offsets": offsets, "core_unchanged": True})

    current = {p.name: digest(p.read_bytes()) for p in installed.glob("*.py")}
    manifest["installed_source_unchanged"] = current == candidate["installed_sha256"]
    manifest["candidate_checker_unchanged"] = checker._checker_source_identity() == manifest["source_identity"]
    manifest["all_expected_outcomes_observed"] = all(r["expected_outcome_observed"] for r in rows)
    manifest["complete"] = True
    write_json(out / "RESULTS.json", manifest)
    print(json.dumps({k: manifest[k] for k in ("complete", "installed_source_unchanged", "candidate_checker_unchanged", "all_expected_outcomes_observed")}), flush=True)
    return 0 if (manifest["all_expected_outcomes_observed"] and manifest["installed_source_unchanged"]
                 and manifest["candidate_checker_unchanged"]) else 1


if __name__ == "__main__":
    raise SystemExit(main())
