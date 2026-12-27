"""Symbolic-only negative controls. Mutant ELF bytes are never executed."""
import argparse
import hashlib
import json
from pathlib import Path
import signal
import time
import z3
from binding import bind, ENTRIES, TEXT_BEGIN
from compose_plasticity import ComposedExecutor, public_caller_conditions
from core_model import q32_mul
from model_x64 import Executor, decode
from qualify import Theory


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def write(path, result):
    path.write_text(json.dumps(result, sort_keys=True, indent=2) + "\n")


def query(output, name, assertions, context, expected, observed=None):
    solver = z3.Solver(ctx=context)
    solver.add(*assertions)
    raw = solver.to_smt2().encode()
    (output / (name + ".smt2")).write_bytes(raw)
    solver.set(timeout=5000)
    start = time.perf_counter()
    answer = str(solver.check())
    row = {"name": name, "expected": expected, "result": answer, "as_expected": answer == expected,
           "query_sha256": digest(raw), "seconds": time.perf_counter() - start, "timeout_ms": 5000}
    if answer == "sat":
        model = solver.model()
        row["complete_model"] = model.sexpr()
        if observed:
            row["observed"] = {key: str(model.eval(value, model_completion=True)) for key, value in observed.items()}
    elif answer == "unknown":
        row["reason"] = solver.reason_unknown()
    write(output / (name + ".json"), row)
    return row


def scalar_case(image, output, name, expected):
    t = Theory(60000, 2, None)
    t.words = [t.bv(1 << 32), t.bv(1 << 32)]
    machine = Executor(t, bind(image, "q32_mul"), t.words, None, acyclic_scalar_calls=True)
    outcomes = machine.run()
    false = z3.BoolVal(False, ctx=t.ctx)
    abort = z3.Or(*[r["path"] for r in outcomes if r["kind"] == "abort"], false)
    coverage = z3.Or(*[r["path"] for r in outcomes], false)
    value = t.bv(0)
    for row in outcomes:
        if row["kind"] == "return":
            value = z3.If(row["path"], row["value"], value)
    reference_abort, reference_value = q32_mul(z3, *t.words)
    actual_normal_counterexample = z3.And(coverage, z3.Not(abort), z3.Not(reference_abort), value != reference_value,
                                         z3.Not(z3.Or(*machine.faults, false)), z3.Not(z3.Or(*machine.abi_faults, false)))
    row = query(output, name, [*public_caller_conditions(machine), actual_normal_counterexample], t.ctx, expected,
                {"native_return": value, "core_return": reference_value, "native_abort": abort,
                 "initial_rsp": machine.sp, "loaded_text_base": machine.codebase})
    row.update(image_sha256=digest(image), input_words=[1 << 32, 1 << 32], native_execution_performed=False)
    write(output / (name + ".json"), row)
    return row


def run(root, args, report):
    original = (root / "program.so").read_bytes()
    if digest(original) != "89f1f72ae942c163dc481579fb56ccaf75512ae69a81641d7c512f514d27f099":
        raise ValueError("fixed original image")
    if digest((root / "compose_plasticity.py").read_bytes()) != "60304d2ace48c4a8eb72e12ebc3576998d5030382182f5ab25ed05df0054b669":
        raise ValueError("composition model identity")
    binding = bind(original, "q32_mul")
    code = decode(binding["text"])
    candidates = [(pc, ins) for pc, ins in code.items() if ENTRIES["q32_mul"] <= pc < ENTRIES["plasticity_delta"]
                  and ins.op == "load" and ins.args == (0, 5, -8)]
    if len(candidates) != 1 or candidates[0][1].size != 7:
        raise ValueError("q32 final load fixture")
    instruction_pc, instruction = candidates[0]
    offset = TEXT_BEGIN + instruction_pc
    patched = bytearray(original)
    patched[offset:offset + 7] = b"\x48\x31\xc0" + b"\x90" * 4
    patched = bytes(patched)
    (args.out / "q32_zero_return.mutant.so").write_bytes(patched)
    report["mutations"] = [{"name": "zero public q32 return register", "file_offset": offset,
                             "before_hex": original[offset:offset + 7].hex(), "after_hex": patched[offset:offset + 7].hex(),
                             "image_sha256": digest(patched), "native_execution_performed": False}]
    report["checks"] = [scalar_case(original, args.out, "original_has_no_counterexample_at_fixed_case", "unsat"),
                        scalar_case(patched, args.out, "zero_return_mutant_has_concrete_counterexample", "sat")]

    pointer_pc = 0x1BC0 - TEXT_BEGIN
    instruction = code[pointer_pc]
    if instruction.op != "lea" or instruction.args != (7, 5, -232) or instruction.size != 7:
        raise ValueError("first fn0 input pointer fixture")
    bad_pointer = bytearray(original)
    patch_offset = TEXT_BEGIN + pointer_pc + 3
    bad_pointer[patch_offset:patch_offset + 4] = (-224).to_bytes(4, "little", signed=True)
    bad_pointer = bytes(bad_pointer)
    if bad_pointer[TEXT_BEGIN:0x1B31] != original[TEXT_BEGIN:0x1B31]:
        raise ValueError("negative control altered the proved callee")
    (args.out / "plasticity_bad_input_pointer.mutant.so").write_bytes(bad_pointer)
    report["mutations"].append({"name": "first fn0 input pointer shifted by one word", "file_offset": patch_offset,
                                 "before_hex": original[patch_offset:patch_offset + 4].hex(),
                                 "after_hex": bad_pointer[patch_offset:patch_offset + 4].hex(),
                                 "image_sha256": digest(bad_pointer), "native_execution_performed": False,
                                 "scope": "Component precondition check; the whole-image qualifier also rejects the unpinned image."})
    lemma_path = root / "internal_fn0_lemma_v1/INTERNAL_FN0_LEMMA.json"
    if digest(lemma_path.read_bytes()) != "fa54491b981662368fa502b951beeee08b69e0ee47ef17692bf8859e14012568":
        raise ValueError("fixed internal lemma receipt")
    lemma = json.loads(lemma_path.read_text())
    t = Theory(60000, 6, None)
    machine = ComposedExecutor(t, bind(bad_pointer, "plasticity_delta"), t.words, None,
                               acyclic_scalar_calls=True, callee_lemma=lemma)
    machine.run()
    if not machine.summary_obligations:
        raise ValueError("mutant never reached the tested call site")
    ordinal, path, premise = machine.summary_obligations[0]
    row = query(args.out, "wrong_pointer_precondition_counterexample", [*public_caller_conditions(machine), path, z3.Not(premise)],
                t.ctx, "sat", {"initial_rsp": machine.sp, "loaded_text_base": machine.codebase})
    row["call_ordinal"] = ordinal
    report["checks"].append(row)
    report["all_controls_as_expected"] = all(c["as_expected"] for c in report["checks"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=False)
    report = {"schema": "hepta.q32.symbolic-negative-controls.v1", "source_sha256": digest(Path(__file__).read_bytes()),
              "native_execution_performed": False, "all_controls_as_expected": False,
              "scope": "One concrete scalar counterexample and one actual-byte pointer-precondition counterexample; tests do not replace universal proofs."}
    signal.alarm(40)
    try:
        run(Path(__file__).resolve().parent, args, report)
    except Exception as exc:
        report["failure"] = {"type": type(exc).__name__, "message": str(exc)}
    signal.alarm(0)
    write(args.out / "RESULT.json", report)
    print(json.dumps({k: report.get(k) for k in ["all_controls_as_expected", "native_execution_performed", "failure", "checks"]}), flush=True)
    raise SystemExit(0 if report["all_controls_as_expected"] else 2)


if __name__ == "__main__":
    main()
