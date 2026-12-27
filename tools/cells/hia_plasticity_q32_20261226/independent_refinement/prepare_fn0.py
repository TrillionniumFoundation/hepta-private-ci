"""Independent fn0 pointer-ABI lemma preparation, not a public-wrapper summary."""
import argparse
import hashlib
import json
from pathlib import Path
import signal
import time
import z3
from binding import bind
from core_model import q32_mul
from model_x64_composed import Executor, State
from prepare_partition import check, nodes, save_query, variables, write_json
from qualify import Theory

PINNED = {
    "model_x64_composed.py": "5f7f599ab634a167b306b8059a3bee317fd9e4a000df50b2beb10a8583aa1d01",
    "model_x64.py": "6944922a449bb9bc2409638118896b7b1613c0c0b1f6e75dae0cd78f24345701",
    "binding.py": "d5f83e118be4f8b2c548afe7f8a32f60c8922b12a5c73f21f4acb0af5fd6aff8",
    "core_model.py": "5a11f1d666fd9a552bea88fbab2970a858f60a8e37237eceba682c9cdceb73fc",
    "qualify.py": "ad95961062a40fecfbaa6ed259a16ebde5bdb8c59e4d3a8ac806261881ecd2d9",
    "prepare_partition.py": "2adf85cfac77991a99f5419fc414907ebae6450c259afab979f7fb6f85a8fa80",
    "program.so": "89f1f72ae942c163dc481579fb56ccaf75512ae69a81641d7c512f514d27f099",
    "native/program.core.json": "735b77d8b9fb143c9866c34520674eedab8b6e2f6fd17bc23ad8c9f4f77d976b",
}


class Fn0Executor(Executor):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.frame_faults = []
        self.write_inventory = set()

    def caller_region_allowed(self, offset, size, write):
        return size == 8 and (offset == 40 if write else offset in (40, 48, 56))

    def memory(self, state, address, size, value=None):
        if value is not None:
            offset = self.offset(address)
            self.write_inventory.add((state.pc, offset, size))
            allowed = offset is not None and ((-4096 <= offset and offset + size <= 0) or (offset == 40 and size == 8))
            if not allowed:
                self.frame_faults.append(state.path)
        return super().memory(state, address, size, value)


def snapshot_word(state, offset):
    if offset in state.stack_words:
        return state.stack_words[offset]
    return z3.Concat(*[state.stack[offset + i] for i in reversed(range(8))])


def caller_conditions(machine):
    t, sp = machine.t, machine.sp
    image_base = machine.codebase - t.bv(0x1020)
    return [z3.UGE(sp, 4096), z3.ULE(sp, (1 << 64) - 80), sp & t.bv(15) == 8,
            z3.UGE(machine.codebase, 0x1020), z3.ULE(machine.codebase, (1 << 64) - 65536),
            z3.Or(z3.ULE(sp + t.bv(64), image_base), z3.UGE(sp - t.bv(4096), image_base + t.bv(0x3000)))]


def prepare(root, args, report):
    if z3.get_version_string() != "4.15.4":
        raise ValueError("solver version")
    for name, expected in PINNED.items():
        if hashlib.sha256((root / name).read_bytes()).hexdigest() != expected:
            raise ValueError("source identity: " + name)
    binding = bind((root / "program.so").read_bytes(), "q32_mul")
    binding["entry"] = 0
    report["binding"] = dict(binding["binding"], proof_entry="__hia_native_fn_0", proof_entry_text_offset=0,
                              public_wrapper_used_as_callee_lemma=False)
    t = Theory(60000, 2, args.signs)
    machine = Fn0Executor(t, binding, [], None, acyclic_scalar_calls=True)
    machine.initial[7] = machine.sp + t.bv(48)
    machine.initial[6] = machine.sp + t.bv(40)
    output_initial = z3.BitVec("arbitrary_initial_output_word", 64, ctx=t.ctx)
    word_map = {0: machine.return_address, 40: output_initial, 48: t.words[0], 56: t.words[1]}
    byte_map = {offset + i: z3.Extract(8 * i + 7, 8 * i, value)
                for offset, value in word_map.items() for i in range(8)}
    initial = State(0, z3.BoolVal(True, ctx=t.ctx), dict(machine.initial),
                    {f: z3.Bool("initial_" + f, ctx=t.ctx) for f in ("zf", "cf", "sl")},
                    byte_map, dict(word_map), t.memory)
    outcomes = machine.run(initial_state=initial)
    false = z3.BoolVal(False, ctx=t.ctx)
    abort = z3.Or(*[r["path"] for r in outcomes if r["kind"] == "abort"], false)
    covered = z3.Or(*[r["path"] for r in outcomes], false)
    protected = []
    output = t.bv(0)
    for outcome in outcomes:
        state = outcome["state"]
        protected.append(z3.And(outcome["path"], z3.Or(
            snapshot_word(state, 0) != machine.return_address,
            snapshot_word(state, 48) != t.words[0], snapshot_word(state, 56) != t.words[1],
            outcome["memory"] != t.memory)))
        if outcome["kind"] == "return":
            output = z3.If(outcome["path"], snapshot_word(state, 40), output)
    expected_abort, expected_value = q32_mul(z3, *t.words)
    assumptions = caller_conditions(machine)
    report["front_obligations"] = []
    obligations = [
        ("internal_caller_contract_nonvacuous", z3.BoolVal(True, ctx=t.ctx), "sat"),
        ("internal_memory_and_arithmetic_faults", z3.Or(*machine.faults, false), "unsat"),
        ("internal_sysv_alignment_and_callee_saved", z3.Or(*machine.abi_faults, false), "unsat"),
        ("internal_all_inputs_terminal", z3.Not(covered), "unsat"),
        ("write_frame_private_stack_or_output_only", z3.Or(*machine.frame_faults, false), "unsat"),
        ("caller_inputs_return_address_external_memory_preserved", z3.Or(*protected, false), "unsat"),
    ]
    report["model_counts"] = {"instructions": len(machine.code), "steps": machine.steps,
                              "terminal_paths": len(outcomes), "maximum_private_stack_bytes": -machine.minimum_stack_offset}
    report["write_inventory"] = [{"text_offset": pc, "stack_offset": offset, "bytes": size}
                                 for pc, offset, size in sorted(machine.write_inventory, key=lambda r: (r[0], -999999 if r[1] is None else r[1], r[2]))]
    for name, violation, expected in obligations:
        record = check(args.out / (name + ".smt2"), [*assumptions, violation], t.ctx, expected, 5000)
        report["front_obligations"].append(record)
        write_json(args.out / "PREPARED.json", report)
        if record["result"] != expected:
            raise RuntimeError("internal obligation not established: " + name)
    report["front_six_passed"] = True
    violation = z3.Or(abort != expected_abort, z3.And(z3.Not(abort), output != expected_value))
    _, original_sha = save_query(args.out / "original_refinement.smt2", [*assumptions, violation], t.ctx)
    _, stronger_sha = save_query(args.out / "violation_only.smt2", [violation], t.ctx)
    report["factorization"] = {"original_query_sha256": original_sha, "stronger_query_sha256": stronger_sha,
                               "assumption_variables": variables(z3.And(*assumptions)), "violation_variables": variables(violation)}
    replacements = []
    report["sign_lemmas"] = []
    for node in nodes(violation):
        if not z3.is_app_of(node, z3.Z3_OP_SLEQ):
            continue
        left, right = node.children()
        if not z3.is_bv_value(left) or left.as_long() != 0 or not z3.is_app_of(right, z3.Z3_OP_CONCAT):
            continue
        high = right.arg(0)
        if not z3.is_bv_value(high) or high.size() != 1 or right.size() != 64:
            continue
        replacement = z3.BoolVal(high.as_long() == 0, ctx=t.ctx)
        record = check(args.out / ("sign_lemma_" + str(len(replacements)) + ".smt2"), [node != replacement], t.ctx, "unsat", 1000)
        record.update(expression=node.sexpr(), replacement=str(replacement))
        report["sign_lemmas"].append(record)
        write_json(args.out / "PREPARED.json", report)
        if record["result"] != "unsat":
            raise RuntimeError("internal sign replacement unproved")
        replacements.append((node, replacement))
    pruned = z3.simplify(z3.substitute(violation, *replacements))
    _, pruned_sha = save_query(args.out / "sign_pruned.smt2", [pruned], t.ctx)
    report["proved_sign_pruning"] = {"original_DAG_nodes": len(nodes(violation)), "pruned_DAG_nodes": len(nodes(pruned)),
                                      "query_sha256": pruned_sha, "variables": variables(pruned), "sign_lemma_count": len(replacements)}
    report["preparation_complete"] = True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--signs", choices=("00", "01", "10", "11"), required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=False)
    report = {"schema": "hepta.q32.internal-fn0-pointer-abi.preparation.v1", "sources": PINNED,
              "source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              "input_partition": {"fixed_sign_bits": args.signs, "remaining_input_bits": 126},
              "front_six_passed": False, "preparation_complete": False, "refinement_status": "pending",
              "borrowed_buffers": {"input_pointer_rsp_offset": 48, "input_words": 2, "output_pointer_rsp_offset": 40, "output_words": 1},
              "external_contract": ["Mapped initialized private stack span [entry_RSP-4096,entry_RSP+64), disjoint from the fixed immutable image.",
                                    "RDI=entry_RSP+48; RSI=entry_RSP+40; input words and output slot are distinct from the return slot and callee-private stack.",
                                    "Same SysV alignment, valid continuation, nonreturning abort and trusted loader/model/Z3 boundary as the frozen public caller contract.",
                                    "Private stack bytes, initial output, caller-saved registers and flags are arbitrary; no zero initialization is assumed."],
              "execution_authorized": False}
    started = time.perf_counter()
    def deadline(signum, frame):
        report["failure"] = {"type": "OuterDeadline", "message": "55-second preparation budget"}
        write_json(args.out / "PREPARED.json", report)
        raise SystemExit(2)
    signal.signal(signal.SIGALRM, deadline)
    signal.alarm(55)
    try:
        prepare(Path(__file__).resolve().parent, args, report)
    except Exception as exc:
        report["failure"] = {"type": type(exc).__name__, "message": str(exc)}
    signal.alarm(0)
    report["seconds"] = time.perf_counter() - started
    write_json(args.out / "PREPARED.json", report)
    print(json.dumps({k: report.get(k) for k in ["input_partition", "front_six_passed", "preparation_complete", "failure", "model_counts", "proved_sign_pruning", "seconds"]}), flush=True)
    raise SystemExit(0 if report["preparation_complete"] else 2)


if __name__ == "__main__":
    main()
