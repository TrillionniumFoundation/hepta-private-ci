"""Research checker for the pinned Q32 Core and a fixed-layout final ELF."""

import argparse
import hashlib
import json
from pathlib import Path
import time
import z3

from binding import bind
from core_model import reference
from model_x64 import Executor


class Theory:
    def __init__(self, timeout_ms, argument_count, signs):
        self.z, self.ctx = z3, z3.Context()
        self.started = time.monotonic()
        self.deadline = self.started + timeout_ms / 1000
        self.memory = z3.Array("initial_external_memory", z3.BitVecSort(64, self.ctx), z3.BitVecSort(8, self.ctx))
        self.words = [z3.BitVec("argument_" + str(i), 64, ctx=self.ctx) for i in range(argument_count)]
        if signs is not None:
            self.words = [z3.Concat(z3.BitVecVal(int(sign), 1, ctx=self.ctx),
                                   z3.BitVec("argument_low_" + str(i), 63, ctx=self.ctx))
                          for i, sign in enumerate(signs)]

    def check_time(self):
        if time.monotonic() >= self.deadline:
            raise TimeoutError("total validation deadline exhausted")

    def bv(self, value):
        return z3.BitVecVal(value & ((1 << 64) - 1), 64, ctx=self.ctx)


def run(args, report):
    if z3.get_version_string() != "4.15.4":
        raise ValueError("requires z3-solver==4.15.4.0")
    core = (args.kernel_dir / "native/program.core.json").read_bytes()
    if hashlib.sha256(core).hexdigest() != "735b77d8b9fb143c9866c34520674eedab8b6e2f6fd17bc23ad8c9f4f77d976b":
        raise ValueError("Core differs from reviewed arithmetic model")
    image = args.image.read_bytes()
    binding = bind(image, args.export)
    report["binding"] = binding["binding"]
    t = Theory(args.timeout_ms, 2 if args.export == "q32_mul" else 6, args.input_signs)
    expected_abort, expected_value = reference(z3, args.export, t.words)
    machine = Executor(t, binding, t.words, None, acyclic_scalar_calls=True)
    outcomes = machine.run()
    report["model_counts"] = {"instructions": len(machine.code), "steps": machine.steps,
                               "terminal_paths": len(outcomes), "maximum_stack_bytes": -machine.minimum_stack_offset}
    false = z3.BoolVal(False, ctx=t.ctx)
    coverage = z3.Or(*[row["path"] for row in outcomes], false)
    abort = z3.Or(*[row["path"] for row in outcomes if row["kind"] == "abort"], false)
    value = t.bv(0)
    for row in outcomes:
        value = z3.If(row["path"], row["value"], value)
    image_base = machine.codebase - t.bv(0x1020)
    assumptions = [z3.UGE(machine.sp, 16384), z3.ULE(machine.sp, (1 << 64) - 16),
                   machine.sp & t.bv(15) == 8,
                   z3.UGE(machine.codebase, 0x1020), z3.ULE(machine.codebase, (1 << 64) - 65536),
                   z3.Or(z3.ULE(machine.sp + t.bv(8), image_base),
                         z3.UGE(machine.sp - t.bv(16384), image_base + t.bv(0x3000)))]
    obligations = [
        ("caller_contract_nonvacuous", z3.BoolVal(True, ctx=t.ctx), "sat"),
        ("native_memory_and_arithmetic_faults", z3.Or(*machine.faults, false), "unsat"),
        ("sysv_stack_alignment_and_preservation", z3.Or(*machine.abi_faults, false), "unsat"),
        ("all_inputs_reach_terminal_outcome", z3.Not(coverage), "unsat"),
        ("all_input_return_or_abort_refinement", z3.Or(abort != expected_abort,
            z3.And(z3.Not(abort), value != expected_value)), "unsat"),
    ]
    report["obligations"] = []
    for name, violation, expected in obligations:
        t.check_time()
        solver = z3.Solver(ctx=t.ctx)
        solver.set(timeout=max(1, int((t.deadline - time.monotonic()) * 1000)))
        solver.add(*assumptions, violation)
        query = solver.to_smt2().encode()
        if len(query) > 16 * 1024 * 1024:
            raise ValueError("query byte budget exceeded")
        (args.out / (name + ".smt2")).write_bytes(query)
        started = time.monotonic()
        result = str(solver.check())
        row = {"name": name, "expected": expected, "result": result,
               "query_sha256": hashlib.sha256(query).hexdigest(), "seconds": time.monotonic() - started}
        report["obligations"].append(row)
        if result == "sat" and expected == "unsat":
            model = solver.model()
            row["counterexample"] = {
                "abi_words": [model.eval(word, model_completion=True).as_long() for word in t.words],
                "initial_rsp": model.eval(machine.sp, model_completion=True).as_long(),
                "loaded_text_base": model.eval(machine.codebase, model_completion=True).as_long(),
                "return_address": model.eval(machine.return_address, model_completion=True).as_long(),
                "initial_registers": {str(reg): model.eval(value, model_completion=True).as_long()
                                      for reg, value in machine.initial.items()},
                "complete_model": str(model),
            }
        if result == "unknown":
            row["reason"] = solver.reason_unknown()
        if result != expected:
            raise ValueError(name + ": " + result)
    t.check_time()
    report["all_obligations_passed"] = True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--kernel-dir", required=True, type=Path)
    parser.add_argument("--image", required=True, type=Path)
    parser.add_argument("--export", required=True, choices=("q32_mul", "plasticity_delta"))
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--timeout-ms", type=int, default=60000)
    parser.add_argument("--input-signs", choices=("00", "01", "10", "11"))
    args = parser.parse_args()
    if not 100 <= args.timeout_ms <= 60000:
        raise SystemExit("timeout must be 100..60000 milliseconds")
    if args.input_signs is not None and args.export != "q32_mul":
        raise SystemExit("two-sign partition applies only to q32_mul")
    args.out.mkdir(exist_ok=False, parents=True)
    report = {"schema": "hepta.cell.q32.independent-refinement-research.v1",
              "export": args.export, "all_obligations_passed": False,
              "execution_authorized": False, "checker_soundness_formally_proved": False,
              "solver_version": z3.get_version_string(),
              "input_partition": {"fixed_sign_bits": args.input_signs,
                                  "remaining_input_bits": 126 if args.input_signs is not None else 64 * (2 if args.export == "q32_mul" else 6)},
              "partition_scope": "all inputs in the declared bit domain; four sign partitions are required for unqualified q32 coverage"}
    report["assumptions"] = [
        "A SysV AMD64 caller supplies a live, initialized, private writable stack with 16 KiB below RSP, correct alignment and a conforming return address.",
        "The fixed ELF layout is mapped by a conforming loader with the reviewed segment permissions, immediate abort binding and immutable code; the stack is disjoint from that image.",
        "The resolved libc abort is nonreturning; hostile interposition, concurrency, signals, page-map failure and hardware faults are outside this model.",
        "The independently encoded Core/x86/layout models, their reviewed mapping and Z3 are trusted implementations, not proof-kernel-verified ISA semantics.",
        "The native fault obligation checks modeled memory bounds and DIV exceptions; it does not establish valid operating-system mappings or absence of every hardware exception.",
        "Native traps are compared only as nonreturning abort, not as distinct HIA trap codes; the result grants no execution or adoption authority.",
    ]
    try:
        run(args, report)
    except Exception as exc:
        report["failure"] = {"type": type(exc).__name__, "message": str(exc)}
    report["checker_sources"] = {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                                 for p in Path(__file__).parent.glob("*.py")}
    (args.out / "RESULT.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report))
    raise SystemExit(0 if report["all_obligations_passed"] else 1)


if __name__ == "__main__":
    main()
