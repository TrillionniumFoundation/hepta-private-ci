"""All-six-word refinement through a separately proved internal pointer ABI."""
import argparse
import hashlib
import json
from pathlib import Path
import signal
import time
from types import SimpleNamespace
import z3
from binding import bind
from certify_fn0 import certify
from core_model import q32_mul, reference
from model_x64_composed import Executor
from prepare_fn0 import caller_conditions
from prepare_partition import variables
from qualify import Theory

EXTRA_SOURCES = {
    "certify_fn0.py": "7fd2c6fc02c223fd786ee23ecb60effefea256f8c601526bd391fc672b823110",
    "prepare_fn0.py": "8376a13d8992e8c417493f721610d7e17f226ad11ec588aa4c705363fa09da4b",
    "model_x64_composed.py": "5f7f599ab634a167b306b8059a3bee317fd9e4a000df50b2beb10a8583aa1d01",
}


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write(path, value):
    path.write_text(json.dumps(value, sort_keys=True, indent=2) + "\n")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def check(output, name, assertions, context, expected="unsat", timeout_ms=5000):
    solver = z3.Then(z3.With(z3.Tactic("simplify", ctx=context), bv_sort_ac=True),
                     z3.Tactic("smt", ctx=context)).solver()
    solver.add(*assertions)
    raw = solver.to_smt2().encode()
    require(len(raw) <= 16 * 1024**2, "query byte budget")
    (output / (name + ".smt2")).write_bytes(raw)
    solver.set(timeout=timeout_ms)
    started = time.perf_counter()
    result = str(solver.check())
    row = {"name": name, "expected": expected, "result": result, "passed": result == expected,
           "query_sha256": hashlib.sha256(raw).hexdigest(), "query_bytes": len(raw),
           "seconds": time.perf_counter() - started, "timeout_ms": timeout_ms,
           "strategy": "simplify(bv_sort_ac=True); smt"}
    if result == "unknown":
        row["reason"] = solver.reason_unknown()
    elif result == "sat" and expected == "unsat":
        row["complete_model"] = solver.model().sexpr()
    write(output / (name + ".json"), row)
    return row


def public_caller_conditions(machine):
    t, sp = machine.t, machine.sp
    image_base = machine.codebase - t.bv(0x1020)
    return [z3.UGE(sp, 16384), z3.ULE(sp, (1 << 64) - 16), sp & t.bv(15) == 8,
            z3.UGE(machine.codebase, 0x1020), z3.ULE(machine.codebase, (1 << 64) - 65536),
            z3.Or(z3.ULE(sp + t.bv(8), image_base), z3.UGE(sp - t.bv(16384), image_base + t.bv(0x3000)))]


class ComposedExecutor(Executor):
    def __init__(self, *args, callee_lemma, **kwargs):
        super().__init__(*args, **kwargs)
        self.callee_lemma = callee_lemma
        word = z3.BitVecSort(64, self.ctx)
        self.q_abort = z3.Function("proved_fn0_abort", word, word, z3.BoolSort(self.ctx))
        self.q_value = z3.Function("proved_fn0_value", word, word, word)
        self.summary_obligations = []
        self.summary_faults = []
        self.summary_trace = []
        self.combined_stack_minimum = 0

    def summarize_call(self, state, target, nextpc):
        if target != 0:
            return False
        require(state.pc in (0x1BCE - 0x1020, 0x1C0B - 0x1020, 0x1C48 - 0x1020), "unexpected fn0 call site")
        require(nextpc in self.code, "continuation not a decoded instruction")
        ordinal = len(self.summary_trace)
        require(ordinal < 3, "unexpected repeated fn0 summary")
        z, t = self.z, self.t
        entry_sp = state.registers[4]
        entry_offset = self.offset(entry_sp)
        require(entry_offset is not None, "callee stack is not a fixed caller displacement")
        assumptions = caller_conditions(SimpleNamespace(t=t, sp=entry_sp, codebase=self.codebase))
        assumptions.extend([
            state.registers[7] == entry_sp + t.bv(48),
            state.registers[6] == entry_sp + t.bv(40),
            z.UGE(entry_sp - t.bv(4096), self.sp - t.bv(16384)),
            z.ULE(entry_sp + t.bv(64), self.sp + t.bv(8)),
        ])
        premise_path = state.path
        premise = z.And(*assumptions)
        self.summary_obligations.append((ordinal, premise_path, premise))
        self.summary_faults.append(z.And(premise_path, z.Not(premise)))
        state.path = z.simplify(z.And(premise_path, premise))
        left = self.memory(state, entry_sp + t.bv(48), 8)
        right = self.memory(state, entry_sp + t.bv(56), 8)
        trap, value = self.q_abort(left, right), self.q_value(left, right)
        abort_path = z.simplify(z.And(state.path, trap))
        # Abort is nonreturning. Its private stack contents are not observed by
        # the caller; its external-memory frame is supplied by the fn0 lemma.
        self.outcomes.append(dict(kind="abort", path=abort_path, value=t.bv(0), memory=state.memory,
                                  state=state.fork(state.pc, abort_path), summarized_callee=True))
        state.path = z.simplify(z.And(state.path, z.Not(trap)))
        depth = self.callee_lemma["private_havoc_bytes"]
        low, high = entry_offset - depth, entry_offset
        self.combined_stack_minimum = min(self.combined_stack_minimum, low)
        # Every callee-private byte may have changed. Invalidate overlapping
        # word caches before replacing bytes with fresh independent values.
        for start in list(state.stack_words):
            if low < start + 8 and start < high:
                del state.stack_words[start]
        for offset in range(low, high):
            state.stack[offset] = z.BitVec("fn0_call_" + str(ordinal) + "_private_byte_" + str(offset), 8, ctx=self.ctx)
        self.memory(state, entry_sp + t.bv(40), 8, value)
        for register in (0, 1, 2, 6, 7, 8, 9, 10, 11):
            state.registers[register] = z.BitVec("fn0_call_" + str(ordinal) + "_clobber_r" + str(register), 64, ctx=self.ctx)
        state.flags = {flag: z.Bool("fn0_call_" + str(ordinal) + "_clobber_" + flag, ctx=self.ctx)
                       for flag in ("zf", "cf", "sl")}
        state.registers[4] = z.simplify(entry_sp + t.bv(8))
        self.summary_trace.append({"ordinal": ordinal, "call_text_offset": state.pc, "continuation_text_offset": nextpc,
                                   "callee_entry_rsp_offset": entry_offset, "input_rsp_offsets": [48, 56], "output_rsp_offset": 40,
                                   "private_havoc_interval_relative_to_public_rsp": [low, high],
                                   "caller_saved_gprs_havoced": [0, 1, 2, 6, 7, 8, 9, 10, 11],
                                   "flags_havoced": ["zf", "cf", "sl"],
                                   "callee_saved_gprs_preserved": [3, 5, 12, 13, 14, 15],
                                   "input_expressions": [left.sexpr(), right.sexpr()]})
        return True


def abstract_reference(machine, words):
    e, m, eta, scale, lo, hi = words
    first = machine.q_value(e, m)
    second = machine.q_value(first, eta)
    third = machine.q_value(second, scale)
    trap = z3.Or(machine.q_abort(e, m), machine.q_abort(first, eta), machine.q_abort(second, scale), lo > hi)
    result = z3.If(third < lo, lo, z3.If(third > hi, hi, third))
    return trap, result


def prove(root, args, report):
    for name, expected in EXTRA_SOURCES.items():
        require(sha(root / name) == expected, "composition source: " + name)
    callee_dir = args.out / "callee_checked"
    callee_dir.mkdir()
    callee = certify(root, callee_dir)
    write(callee_dir / "INTERNAL_FN0_LEMMA.json", callee)
    require(callee["lemma_established"] and not callee["public_wrapper_used_as_callee_lemma"], "missing actual internal lemma")
    report["callee_lemma_sha256"] = sha(callee_dir / "INTERNAL_FN0_LEMMA.json")
    report["callee_source_bindings"] = callee["sources"]
    binding = bind((root / "program.so").read_bytes(), "plasticity_delta")
    require(binding["binding"]["image_sha256"] == callee["sources"]["program.so"], "callee/caller image mismatch")
    report["binding"] = binding["binding"]
    t = Theory(60000, 6, None)
    machine = ComposedExecutor(t, binding, t.words, None, acyclic_scalar_calls=True, callee_lemma=callee)
    outcomes = machine.run()
    require(len(machine.summary_trace) == 3, "three original fn0 calls were not all covered")
    assumptions = public_caller_conditions(machine)
    false = z3.BoolVal(False, ctx=t.ctx)
    coverage = z3.Or(*[o["path"] for o in outcomes], false)
    abort = z3.Or(*[o["path"] for o in outcomes if o["kind"] == "abort"], false)
    value = t.bv(0)
    for outcome in outcomes:
        if outcome["kind"] == "return":
            value = z3.If(outcome["path"], outcome["value"], value)
    report["summary_trace"] = machine.summary_trace
    report["model_counts"] = {"instructions": len(machine.code), "parent_steps": machine.steps,
                              "terminal_paths": len(outcomes), "summarized_calls": len(machine.summary_trace),
                              "parent_stack_bytes": -machine.minimum_stack_offset,
                              "composed_stack_bytes": -min(machine.minimum_stack_offset, machine.combined_stack_minimum)}
    report["obligations"] = []

    def obligation(name, assertions, expected="unsat", timeout_ms=5000):
        row = check(args.out, name, assertions, t.ctx, expected, timeout_ms)
        report["obligations"].append(row)
        write(args.out / "RESULT.json", report)
        require(row["passed"], "unproved composition obligation: " + name)

    obligation("unchanged_public_caller_contract_nonvacuous", assumptions, "sat")
    for ordinal, path, premise in machine.summary_obligations:
        obligation("call_" + str(ordinal) + "_reachable", [*assumptions, path], "sat")
        obligation("call_" + str(ordinal) + "_all_internal_preconditions", [*assumptions, path, z3.Not(premise)])
    obligation("native_parent_and_summary_memory_faults", [*assumptions, z3.Or(*machine.faults, *machine.summary_faults, false)])
    obligation("native_parent_sysv_alignment_and_preservation", [*assumptions, z3.Or(*machine.abi_faults, false)])
    obligation("all_six_word_inputs_reach_terminal_outcome", [*assumptions, z3.Not(coverage)])
    obligation("external_memory_frame", [*assumptions, z3.Or(*[z3.And(o["path"], o["memory"] != t.memory) for o in outcomes], false)])
    expected_abort, expected_value = abstract_reference(machine, t.words)
    violation = z3.Or(abort != expected_abort, z3.And(z3.Not(abort), value != expected_value))
    report["numerical_violation_variables"] = variables(violation)
    obligation("parametric_all_function_return_or_abort_refinement", [*assumptions, violation])

    # Instantiate the arbitrary callee functions with the independently proved
    # Core semantics. This binds the parametric theorem to the actual frozen
    # plasticity_delta reference instead of assuming the composition matches.
    word = z3.BitVecSort(64, t.ctx)
    generic_left, generic_right = z3.Var(0, word), z3.Var(1, word)
    concrete_trap, concrete_value = q32_mul(z3, generic_left, generic_right)
    substitutions = ((machine.q_abort, concrete_trap), (machine.q_value, concrete_value))
    instantiated_abort = z3.substitute_funs(expected_abort, *substitutions)
    instantiated_value = z3.substitute_funs(expected_value, *substitutions)
    actual_abort, actual_value = reference(z3, "plasticity_delta", t.words)
    obligation("core_definition_instantiation_bridge", [z3.Or(instantiated_abort != actual_abort, instantiated_value != actual_value)], timeout_ms=10000)
    report["all_inputs_refinement_passed"] = True
    report["full_six_words_unrestricted"] = True
    report["composition_scope"] = "All 384 input bits plus arbitrary modeled initial state; parent/wrapper byte execution with three proved fn0 pointer-ABI summaries and conservative private-stack/register/flag havoc."


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=False)
    report = {"schema": "hepta.plasticity-delta.compositional-final-elf-refinement.v1",
              "source_sha256": sha(Path(__file__)), "extra_source_sha256": EXTRA_SOURCES,
              "input_words": 6, "input_bits": 384, "all_inputs_refinement_passed": False,
              "execution_authorized": False, "checker_soundness_formally_proved": False,
              "solver_version": z3.get_version_string(),
              "external_contract": ["Exactly the v2 public caller address constraints: initialized valid private 16 KiB stack, SysV ABI, fixed immutable mapped ELF and nonreturning abort.",
                                    "External-memory frame observations stop at the abort handoff; effects inside libc abort are outside the machine model.",
                                    "Every stronger internal pointer/stack precondition is proved at each original call site; none is imposed on the six numerical inputs.",
                                    "Modeled instruction semantics, frame reasoning, retained solver receipts and Z3 are trusted implementations; no proof-kernel or execution authority is claimed.",
                                    "Nonreturning abort does not expose private callee-stack contents to a subsequent caller step; normal return conservatively havocs every potentially changed private byte, caller-saved GPR and modeled flag."]}
    started = time.perf_counter()
    def deadline(signum, frame):
        report["failure"] = {"type": "OuterDeadline", "message": "55-second proof budget"}
        write(args.out / "RESULT.json", report)
        raise SystemExit(2)
    signal.signal(signal.SIGALRM, deadline)
    signal.alarm(55)
    try:
        prove(Path(__file__).resolve().parent, args, report)
    except Exception as exc:
        report["failure"] = {"type": type(exc).__name__, "message": str(exc)}
    signal.alarm(0)
    report["seconds"] = time.perf_counter() - started
    write(args.out / "RESULT.json", report)
    print(json.dumps({k: report.get(k) for k in ["all_inputs_refinement_passed", "input_bits", "full_six_words_unrestricted", "failure", "model_counts", "seconds"]}), flush=True)
    raise SystemExit(0 if report["all_inputs_refinement_passed"] else 2)


if __name__ == "__main__":
    main()
