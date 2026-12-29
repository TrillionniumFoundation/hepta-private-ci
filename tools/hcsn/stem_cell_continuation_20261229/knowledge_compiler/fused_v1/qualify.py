"""Fixed-input, weight-external qualification of fused HIA closure."""

import argparse
from dataclasses import replace
import hashlib
import json
from pathlib import Path
import resource
import statistics
import time
import numpy as np
from ..cases import SPLITS, make_case
from ..checks import weight_digest
from ..compiler import Layer, Network, compile_program, frozen
from ..native_bridge import EXPECTED_ELF, NativeBridge
from ..qualify import native_history
from ..reference import symbolic_closure
from ..runtime import Executor as DenseExecutor
from ..schema import Literal, Program, Relation, Rule, digest, lit
from .backend import PIN, Executor, Kernel, build


def write(path, data):
    Path(path).write_text(json.dumps(data, indent=2, allow_nan=False) + "\n")


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read_program(path):
    data = json.loads(Path(path).read_text())
    def literal(value):
        return Literal(value["relation"], tuple(value["terms"]), value["negative"])
    return Program(tuple(Relation(v["name"], tuple(v["types"]), v["source"]) for v in data["relations"]),
                   tuple(Rule(r["name"], literal(r["head"]), tuple(map(literal, r["body"]))) for r in data["rules"]))


def exhaustive_syntax(kernel, output):
    domains = {"T": ("a", "b")}
    sources = (Relation("p", ("T",), "input"), Relation("q", ("T",), "input"),
               Relation("link", ("T", "T"), "input"), Relation("blocked", ("T",), "input"))
    derived = tuple(Relation(name, ("T",)) for name in ("duplicate", "contradiction", "diagonal", "to_a", "accepted"))
    relations = sources + derived + (Relation("path", ("T", "T")), Relation("constant_alarm", ()))
    x, y, z = "?x", "?y", "?z"
    rules = (
        Rule("duplicate", lit("duplicate", x), (lit("p", x), lit("p", x))),
        Rule("contradiction", lit("contradiction", x), (lit("p", x), lit("p", x, negative=True))),
        Rule("diagonal", lit("diagonal", x), (lit("link", x, x),)),
        Rule("constant_argument", lit("to_a", x), (lit("link", x, "a"), lit("q", "a"))),
        Rule("zero_arity_head", lit("constant_alarm"), (lit("q", "a"),)),
        Rule("negative_input", lit("accepted", x), (lit("p", x), lit("blocked", x, negative=True))),
        Rule("path_base", lit("path", x, y), (lit("link", x, y),)),
        Rule("path_recursive", lit("path", x, z), (lit("path", x, y), lit("link", y, z))),
    )
    program = Program(relations, rules)
    network = compile_program(program, domains)
    network.save(output / "syntax_model")
    write(output / "syntax_program.json", program.data())
    executor = Executor(network, kernel)
    primitive = [a for a, source in zip(network.atoms, network.sources) if source == "input"]
    if len(primitive) != 10:
        raise AssertionError("fixed exhaustive fact universe changed")
    maximum_rounds = 0
    with (output / "syntax_traces.jsonl").open("x") as handle:
        for mask in range(1 << len(primitive)):
            facts = frozenset(a for bit, a in enumerate(primitive) if mask & (1 << bit))
            observed, trace = executor.infer(facts)
            reference = symbolic_closure(program, facts)
            if observed != reference:
                raise AssertionError(f"generic syntax mismatch at mask {mask}")
            maximum_rounds = max(maximum_rounds, len(trace))
            handle.write(json.dumps(dict(mask=mask, closure=sorted(observed), rounds=len(trace))) + "\n")
    invalid = (
        Rule("negative_recursion", lit("duplicate", x), (lit("p", x), lit("duplicate", x, negative=True))),
        Rule("unbound", lit("duplicate", x), (lit("p", x, negative=True),)),
        Rule("write_input", lit("p", x), (lit("q", x),)),
        Rule("outside", lit("constant_alarm"), (lit("q", "unknown"),)),
        Rule("arity", lit("duplicate", x), (lit("p", x, y),)),
    )
    for rule in invalid:
        try:
            compile_program(Program(relations, (rule,)), domains)
        except ValueError:
            continue
        raise AssertionError("compiler accepted syntax outside the proof conditions")
    return dict(exact_closures=1024, rules=8, atoms=len(network.atoms),
                ground_rule_neurons=len(network.ground_rules), maximum_rounds=maximum_rounds,
                rejected_invalid_programs=len(invalid), formal_machine_refinement=False)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--repository", required=True)
    parser.add_argument("--native-baseline", required=True)
    parser.add_argument("--compiler", required=True)
    parser.add_argument("--baseline-results", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    out, baseline = Path(args.output), Path(args.baseline_results)
    out.mkdir(parents=True, exist_ok=False)
    started = time.perf_counter()
    root = Path(__file__).parent
    source_hashes = {p.name: sha(p) for p in sorted(root.glob("*.py"))}
    parent_hashes = {p.name: sha(p) for p in sorted(root.parent.glob("*.py"))}
    baseline_inputs = {name: sha(baseline / name) for name in ("protocol.json", "selected_program.json", "parent_program.json", "future_traces.json")}
    protocol = dict(schema="hepta.hcsn.fused-closure-qualification.v1", source_hashes=source_hashes,
                    parent_source_hashes=parent_hashes, baseline_inputs=baseline_inputs,
                    compiler_commit=PIN, baseline_elf_sha256=EXPECTED_ELF,
                    future_seeds={k: v for k, v in SPLITS.items() if k != "development"},
                    benchmark_repetitions=7, exhaustive_syntax_cases=1024,
                    weight_zero_ablation="zero all AND weight entries for the selected bridge repair; preserve all other coefficients",
                    full_state_trace_case="future_lengths-15004", full_trace_maximum_rounds=128,
                    fixed_abi_buffer_limit=1 << 20, optimizer_steps=0, backward_calls=0)
    protocol["protocol_id"] = digest(protocol)
    write(out / "protocol.json", protocol)
    identity = build(out / "native", args.compiler)
    kernel = Kernel(out / "native")
    baseline_bridge = NativeBridge(args.native_baseline, args.repository)
    selected, parent = read_program(baseline / "selected_program.json"), read_program(baseline / "parent_program.json")
    previous = {r["id"]: r for r in json.loads((baseline / "future_traces.json").read_text())}
    records, ablations, futures = [], [], []
    totals = {k: 0.0 for k in ("compile_seconds", "dense_prepare_seconds", "fused_prepare_seconds",
                               "dense_seconds", "fused_seconds", "symbolic_seconds", "history_seconds")}
    for split in ("future_combinations", "future_lengths"):
        for seed in SPLITS[split]:
            case = make_case(split, seed)
            now = time.perf_counter()
            network = compile_program(selected, case["domains"])
            totals["compile_seconds"] += time.perf_counter() - now
            if weight_digest(network) != previous[case["id"]]["weight_digest"]:
                raise AssertionError("fused qualification changed the baseline logical weights")
            now = time.perf_counter()
            dense = DenseExecutor(network, baseline_bridge)
            totals["dense_prepare_seconds"] += time.perf_counter() - now
            now = time.perf_counter()
            fused = Executor(network, kernel)
            totals["fused_prepare_seconds"] += time.perf_counter() - now
            now = time.perf_counter()
            gates, history = native_history(baseline_bridge, case)
            totals["history_seconds"] += time.perf_counter() - now
            if sorted(gates) != list(map(tuple, previous[case["id"]]["gates"])):
                raise AssertionError("fused test altered HCSN historical gates")
            capture = seed == 15004
            now = time.perf_counter()
            dense_result, dense_trace = dense.infer(case["facts"], gates, trace=capture)
            dense_seconds = time.perf_counter() - now
            now = time.perf_counter()
            fused_result, fused_trace = fused.infer(case["facts"], gates, capture_states=capture,
                                                    max_rounds=128 if capture else None)
            fused_seconds = time.perf_counter() - now
            now = time.perf_counter()
            reference = symbolic_closure(selected, frozenset(case["facts"]), gates)
            symbolic_seconds = time.perf_counter() - now
            if not dense_result == fused_result == reference == frozenset(map(tuple, previous[case["id"]]["expected"])):
                raise AssertionError("fused result differs from dense, symbolic, or retained baseline")
            if [(t["new_atoms"], t["active_rules"]) for t in dense_trace] != [(t["new_atoms"], t["active_rules"]) for t in fused_trace]:
                raise AssertionError("fused intermediate layer counts differ from dense")
            if capture and [t["state_sha256"] for t in dense_trace] != [t["state_sha256"] for t in fused_trace]:
                raise AssertionError("fused intermediate states differ from dense")
            for mode, elapsed in (("dense_seconds", dense_seconds), ("fused_seconds", fused_seconds), ("symbolic_seconds", symbolic_seconds)):
                totals[mode] += elapsed
            records.append(dict(id=case["id"], exact=True, target=case["target"], target_value=case["target"] in reference,
                                closure=sorted(fused_result), gates=sorted(gates), history=history,
                                dense_seconds=dense_seconds, fused_seconds=fused_seconds,
                                symbolic_seconds=symbolic_seconds, fused_trace=fused_trace,
                                logical_weights_sha256=weight_digest(network), external_csr_sha256=fused.weights.digest))
            futures.append((case, fused, dense, gates, reference))
            layer = network.conjunction
            modified = np.array(layer.values)
            rows = [i for i, name in enumerate(network.ground_rules) if name == "repair_bridge_forward"]
            for i in rows:
                modified[layer.row_ptr[i]:layer.row_ptr[i + 1]] = 0
            altered = replace(network, conjunction=Layer(layer.inputs, layer.row_ptr, layer.columns, frozen(modified), layer.bias))
            without, _ = Executor(altered, kernel).infer(case["facts"], gates)
            expected_parent = symbolic_closure(parent, frozenset(case["facts"]), gates)
            if without != expected_parent or without == reference:
                raise AssertionError("external weight-zero ablation did not reproduce the missing-rule parent")
            ablations.append(dict(case=case["id"], disabled_neurons=len(rows), expected_parent_exact=True,
                                  differs_from_full=True, missing=sorted(reference - without), extra=sorted(without - reference)))
            if capture:
                np.save(out / "longest_case_csr_weights.npy", fused.weights.data, allow_pickle=False)
                np.save(out / "negative_control_and_values.npy", modified, allow_pickle=False)
    write(out / "future_traces.json", records)
    write(out / "weight_zero_ablations.json", ablations)
    syntax = exhaustive_syntax(kernel, out)
    case, fused, dense, gates, reference = next(v for v in futures if v[0]["seed"] == 15004)
    times = {"dense": [], "fused": [], "symbolic": []}
    for repetition in range(7):
        order = ("dense", "fused", "symbolic") if repetition % 2 == 0 else ("symbolic", "fused", "dense")
        for mode in order:
            now = time.perf_counter()
            result = symbolic_closure(selected, frozenset(case["facts"]), gates) if mode == "symbolic" else (dense if mode == "dense" else fused).infer(case["facts"], gates)[0]
            times[mode].append(time.perf_counter() - now)
            if result != reference:
                raise AssertionError("timed run changed the result")
    try:
        fused.infer(case["facts"], gates, max_rounds=1)
    except RuntimeError:
        pass
    else:
        raise AssertionError("native fixed-point budget exhaustion returned a complete answer")
    medians = {k: statistics.median(v) for k, v in times.items()}
    write(out / "benchmark.json", dict(seconds=times, medians=medians,
                                       dense_over_fused=medians["dense"] / medians["fused"],
                                       symbolic_over_fused=medians["symbolic"] / medians["fused"]))
    write(out / "fused_native_calls.json", dict(identity=identity, count=len(kernel.calls), calls=kernel.calls))
    baseline_bridge.save_log(out / "baseline_native_calls.json")
    if {p.name: sha(p) for p in sorted(root.glob("*.py"))} != source_hashes or {p.name: sha(p) for p in sorted(root.parent.glob("*.py"))} != parent_hashes:
        raise AssertionError("source changed during qualification")
    if {name: sha(baseline / name) for name in baseline_inputs} != baseline_inputs or sha(Path(args.native_baseline) / "hcsn_state_readout.so") != EXPECTED_ELF:
        raise AssertionError("frozen dense baseline changed")
    result = dict(schema="hepta.hcsn.fused-closure-result.v1", passed=True, protocol_id=protocol["protocol_id"],
                  elf_sha256=identity["elf_sha256"], core_sha256=identity["core_sha256"], build_seconds=identity["build_seconds"],
                  exact_future_closures=len(records), future_cases=44, future_positive_queries=sum(r["target_value"] for r in records),
                  exact_intermediate_counts=sum(len(r["fused_trace"]) for r in records),
                  exact_full_state_rounds=16, weight_ablations_exact=len(ablations), syntax=syntax,
                  timing_totals=totals, benchmark_medians=medians,
                  dense_over_fused_total=totals["dense_seconds"] / totals["fused_seconds"],
                  symbolic_over_fused_total=totals["symbolic_seconds"] / totals["fused_seconds"],
                  dense_over_fused_median=medians["dense"] / medians["fused"],
                  symbolic_over_fused_median=medians["symbolic"] / medians["fused"],
                  fused_calls=len(kernel.calls), baseline_calls=baseline_bridge.calls, ffi_per_logical_inference=1,
                  measured_peak_process_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024,
                  peak_scope="whole Python qualification process including compiler, native matrices and retained audit logs",
                  total_seconds=time.perf_counter() - started, zero_training=True,
                  baseline_unchanged=True, host_threshold=False, host_closure_loop=False,
                  formal_machine_refinement=False, production_adopted=False)
    write(out / "result.json", result)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
