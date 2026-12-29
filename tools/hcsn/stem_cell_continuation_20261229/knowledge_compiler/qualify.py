"""Run the fixed finite-program qualification; all answers stay outside compilation."""

import argparse
from dataclasses import asdict
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import statistics
import time
import numpy as np
from .cases import SPLITS, make_case, remap_case
from .checks import contract_checks, integer_check, patch_certificate, weight_digest
from .compiler import Q, compile_program
from .editor import GRAMMAR, propose_from_saved_errors
from .native_bridge import EXPECTED_ELF, NativeBridge
from .reference import integer_step, symbolic_closure
from .runtime import Executor, TemporalBank
from .schema import Program, digest, task_program


def write_json(path, data):
    Path(path).write_text(json.dumps(data, indent=2, allow_nan=False) + "\n")


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def native_history(bridge, case, *, reset=False):
    bank, records = TemporalBank(bridge), []
    previous = [Q // 4] * 4 + [Q // 2] * 4 + [0] * 12
    for values, dt in case["events"]:
        gates, record = bank.advance(case["id"], values, dt, reset_history=reset)
        if reset:
            previous = [Q // 4] * 4 + [Q // 2] * 4 + [0] * 12
        reference_gates, previous = integer_step(record, previous)
        if gates != reference_gates:
            raise AssertionError("time gates differ from independent reference")
        records.append(record)
    return gates, records


def evaluate(program, reference_program, bridge, case, *, trace=False):
    begin = time.perf_counter()
    network = compile_program(program, case["domains"])
    executor = Executor(network, bridge)
    compile_seconds = time.perf_counter() - begin
    gates, history = native_history(bridge, case)
    begin = time.perf_counter()
    observed, rounds = executor.infer(case["facts"], gates, trace=trace)
    native_seconds = time.perf_counter() - begin
    begin = time.perf_counter()
    reference = symbolic_closure(reference_program, frozenset(map(tuple, case["facts"])), gates)
    reference_seconds = time.perf_counter() - begin
    result = dict(id=case["id"], split=case["split"], seed=case["seed"],
                  path_length=case["path_length"], relation_pattern=case["relation_pattern"],
                  history_mode=case["history_mode"], facts=case["facts"], gates=sorted(gates), history=history,
                  expected=sorted(reference), observed=sorted(observed), missing=sorted(reference - observed),
                  extra=sorted(observed - reference), exact=observed == reference,
                  target=case["target"], target_expected=case["target"] in reference,
                  target_observed=case["target"] in observed, rounds=rounds,
                  weight_digest=weight_digest(network), atoms=len(network.atoms),
                  ground_rules=len(network.ground_rules), compile_seconds=compile_seconds,
                  native_seconds=native_seconds, symbolic_seconds=reference_seconds)
    return result, network, executor


def rebind(case, domains):
    mapping = {a: b for kind, values in case["domains"].items() for a, b in zip(values, domains[kind])}
    return {**case, "domains": domains,
            "facts": [(f[0], *(mapping.get(v, v) for v in f[1:])) for f in case["facts"]],
            "target": tuple(mapping.get(v, v) for v in case["target"])}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--repository", required=True)
    parser.add_argument("--native", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    out = Path(args.output)
    out.mkdir(parents=True, exist_ok=False)
    start = time.perf_counter()
    root = Path(__file__).parent
    source_hashes = {p.name: sha(p) for p in sorted(root.glob("*.py"))}
    source_hashes["PROTOCOL_ZH.md"] = sha(root / "PROTOCOL_ZH.md")
    frozen_dir = Path(args.repository) / "tools/hcsn/stem_cell_20261229"
    frozen = {p.name: sha(p) for p in sorted(frozen_dir.glob("*.py"))}
    expected_frozen = json.loads((Path(args.repository) /
                                 "research/hcsn_stem_field_20261229/feature_growth/protocol.json").read_text())["frozen_source_sha256"]
    if frozen != expected_frozen or len(frozen) != 17:
        raise ValueError("the 17 frozen parent sources differ from the prior protocol")
    protocol = dict(schema="hepta.hcsn.typed-horn-qualification.v1", created_utc=datetime.now(timezone.utc).isoformat(),
                    source_hashes=source_hashes, frozen_source_sha256=frozen, elf_sha256=EXPECTED_ELF,
                    seeds=SPLITS, editor_grammar=GRAMMAR, random_integer_probe_seed=5151,
                    packing_timing_repetitions=5, optimizer_steps=0, backward_calls=0, gpu_used=False,
                    future_split_visibility="generator visible to implementer; not passed to compiler or editor",
                    compiler_inputs=["typed source program", "typed finite domains"],
                    runtime_host_operations=["typed parsing", "sparse gather/scatter", "strict >0 threshold",
                                             "convergence comparison", "fact/scope/revision management", "FFI"],
                    reference_separation="relational join evaluator never reads network weights")
    protocol["protocol_id"] = digest(protocol)
    write_json(out / "protocol.json", protocol)
    bridge = NativeBridge(args.native, args.repository)
    full = task_program()
    parent = Program(full.relations, tuple(rule for rule in full.rules if rule.name != "bridge_edge"))
    write_json(out / "reference_program.json", full.data())
    write_json(out / "parent_program.json", parent.data())
    development = []
    for seed in SPLITS["development"]:
        record, _, _ = evaluate(parent, full, bridge, make_case("development", seed))
        development.append(record)
    write_json(out / "development_errors.json", development)
    rules, support = propose_from_saved_errors(out / "development_errors.json", GRAMMAR)
    write_json(out / "editor_candidates.json", dict(grammar=GRAMMAR, error_source_sha256=sha(out / "development_errors.json"),
                                                     supports=support, candidates=[asdict(r) for r in rules]))
    trials = []
    for rule in rules:
        program = Program(parent.relations, parent.rules + (rule,))
        exact, target_exact = 0, 0
        for record in development:
            case = make_case("development", record["seed"])
            net = compile_program(program, case["domains"])
            result, _ = Executor(net, bridge).infer(case["facts"], map(tuple, record["gates"]))
            exact += result == frozenset(map(tuple, record["expected"]))
            target_exact += (case["target"] in result) == record["target_expected"]
        trials.append(dict(rule=rule.name, exact_closures=exact, target_exact=target_exact,
                           program_digest=digest(program.data()), accepted=exact == len(development)))
    accepted = [r for r, trial in zip(rules, trials) if trial["accepted"]]
    if len(accepted) != 1:
        write_json(out / "selection.json", dict(trials=trials, accepted=False))
        raise AssertionError("finite editor did not produce exactly one development-qualified patch")
    selected = Program(parent.relations, parent.rules + (accepted[0],))
    canonical = {"Node": tuple(f"n{i}" for i in range(6)), "User": tuple(f"u{i}" for i in range(3)),
                 "Task": tuple(f"t{i}" for i in range(3))}
    parent_net, adopted = compile_program(parent, canonical), compile_program(selected, canonical)
    parent_manifest = parent_net.save(out / "parent_model")
    adopted_manifest = adopted.save(out / "adopted_model")
    write_json(out / "selected_program.json", selected.data())
    temporal = TemporalBank(bridge)
    np.savez_compressed(out / "temporal_gate_weights_q24.npz",
                        weights=np.rint(temporal.weights * Q).astype("<i8"),
                        bias=np.rint(temporal.bias * Q).astype("<i8"))
    certificate = patch_certificate(parent_net, adopted, out / "weight_patch.npz")
    selection = dict(schema="hepta.hcsn.finite-error-guided-rule-patch.v1", trials=trials,
                     selected_rule=accepted[0].name, candidate_count=len(rules),
                     predecessor_model_id=parent_manifest["model_id"], model_id=adopted_manifest["model_id"],
                     selected_program_digest=digest(selected.data()), selected_program_file_sha256=sha(out / "selected_program.json"),
                     temporal_gate_weights_sha256=sha(out / "temporal_gate_weights_q24.npz"),
                     error_source_sha256=sha(out / "development_errors.json"),
                     future_examples_seen=0, optimizer_steps=0, backward_calls=0, patch_certificate=certificate)
    write_json(out / "selection.json", selection)
    selection_hash = sha(out / "selection.json")
    no_recursion = Program(selected.relations, tuple(r for r in selected.rules if r.name != "route_transitive"))
    future, ablations, equivalences = [], [], []
    capacity_models = {6: dict(manifest=adopted_manifest, weight_digest=weight_digest(adopted))}
    for split in ("future_combinations", "future_lengths"):
        for seed in SPLITS[split]:
            case = make_case(split, seed)
            record, network, executor = evaluate(selected, full, bridge, case, trace=seed == 15004)
            if not record["exact"]:
                write_json(out / "failed_case.json", record)
                raise AssertionError("future neural closure differs from independent symbolic reference")
            count = len(case["domains"]["Node"])
            if count not in capacity_models:
                capacity_models[count] = dict(manifest=network.save(out / f"capacity_n{count}"),
                                              weight_digest=weight_digest(network))
            if record["weight_digest"] != capacity_models[count]["weight_digest"]:
                raise AssertionError("renaming changed constant-free logical weight structure")
            future.append(record)
            reference = frozenset(map(tuple, record["expected"]))
            ag = frozenset(map(tuple, record["gates"]))
            for name, source in (("remove_bridge_rule", parent), ("remove_recursive_rule", no_recursion)):
                ablated = compile_program(source, case["domains"])
                observed, _ = Executor(ablated, bridge).infer(case["facts"], ag)
                ablations.append(dict(case=case["id"], ablation=name, exact=observed == reference,
                                      target_exact=(case["target"] in observed) == record["target_expected"],
                                      missing=len(reference - observed), extra=len(observed - reference)))
            reset_gates, _ = native_history(bridge, case, reset=True)
            reset, _ = executor.infer(case["facts"], reset_gates)
            ablations.append(dict(case=case["id"], ablation="reset_history_each_event", exact=reset == reference,
                                  target_exact=(case["target"] in reset) == record["target_expected"],
                                  missing=len(reference - reset), extra=len(reset - reference)))
            if seed in (9204, 9211, 15004):
                for permute in (False, True):
                    renamed, mapping = remap_case(case, reorder_domains=permute)
                    other, nn, _ = evaluate(selected, full, bridge, renamed)
                    mapped = frozenset((f[0], *(mapping.get(t, t) for t in f[1:])) for f in reference)
                    if frozenset(map(tuple, other["observed"])) != mapped or weight_digest(nn) != weight_digest(network):
                        raise AssertionError("entity renaming/permutation equivariance failed")
                    equivalences.append(dict(original=case["id"], renamed=renamed["id"],
                                             permuted_domains=permute, equal=True, weight_bytes_equal=True))
    write_json(out / "future_traces.json", future)
    write_json(out / "ablations.json", ablations)
    write_json(out / "equivariance.json", equivalences)
    witness = rebind(make_case("future_combinations", 9204), canonical)
    contracts = contract_checks(selected, adopted, bridge, witness, out / "adopted_model")
    write_json(out / "contract_checks.json", contracts)
    exact_integer = integer_check(Executor(adopted, bridge))
    benchmark_case = make_case("future_lengths", 15004)
    benchmark_net = compile_program(selected, benchmark_case["domains"])
    gates, _ = native_history(bridge, benchmark_case)
    plans = {mode: Executor(benchmark_net, bridge, packing=mode) for mode in ("sequential", "compact")}
    timings = {mode: [] for mode in plans}
    expected = symbolic_closure(full, benchmark_case["facts"], gates)
    for repeat in range(5):
        for mode in (("sequential", "compact") if repeat % 2 == 0 else ("compact", "sequential")):
            now = time.perf_counter()
            observed, _ = plans[mode].infer(benchmark_case["facts"], gates)
            timings[mode].append(time.perf_counter() - now)
            if observed != expected:
                raise AssertionError("packing optimization changed results")
    packed = {mode: dict(seconds=timings[mode], median_seconds=statistics.median(timings[mode]),
                        dense_multiply_cells_per_round=e.and_layer.dense_cells + e.or_layer.dense_cells,
                        native_calls_per_round=len(e.and_layer.blocks) + len(e.or_layer.blocks))
              for mode, e in plans.items()}
    packed["median_speedup"] = packed["sequential"]["median_seconds"] / packed["compact"]["median_seconds"]
    packed["weight_semantics_equal"] = True
    write_json(out / "packing_benchmark.json", packed)
    bridge.save_log(out / "native_calls.json")
    if {p.name: sha(p) for p in sorted(frozen_dir.glob("*.py"))} != frozen:
        raise AssertionError("frozen parent sources changed during qualification")
    if {name: sha(root / name) for name in source_hashes} != source_hashes or sha(out / "selection.json") != selection_hash:
        raise AssertionError("qualification source or selected patch changed after protocol freeze")
    if sha(Path(args.native) / "hcsn_state_readout.so") != EXPECTED_ELF:
        raise AssertionError("qualified ELF was modified")
    ablation_summary = {}
    for name in ("remove_bridge_rule", "remove_recursive_rule", "reset_history_each_event"):
        rows = [a for a in ablations if a["ablation"] == name]
        ablation_summary[name] = dict(cases=len(rows), exact_closures=sum(r["exact"] for r in rows),
                                      exact_target_queries=sum(r["target_exact"] for r in rows))
    dev_patterns = {tuple(make_case("development", s)["relation_pattern"]) for s in SPLITS["development"]}
    future_patterns = {tuple(r["relation_pattern"]) for r in future}
    result = dict(schema="hepta.hcsn.typed-horn-qualification-result.v1", passed=True,
                  protocol_id=protocol["protocol_id"], selected_model_id=adopted_manifest["model_id"],
                  source_rule_count=len(selected.rules), relation_count=len(selected.relations),
                  canonical_atoms=len(adopted.atoms), canonical_ground_rule_neurons=len(adopted.ground_rules),
                  canonical_stored_parameters=adopted_manifest["parameter_count"],
                  candidate_count=len(rules), development_cases=len(development),
                  parent_development_exact=sum(r["exact"] for r in development),
                  selected_development_exact=next(r["exact_closures"] for r in trials if r["accepted"]),
                  future_cases=len(future), future_exact_closures=sum(r["exact"] for r in future),
                  future_positive_action_queries=sum(r["target_expected"] for r in future),
                  future_max_path_length=max(r["path_length"] for r in future),
                  future_max_rounds=max(len(r["rounds"]) for r in future),
                  unique_development_relation_patterns=len(dev_patterns), unique_future_relation_patterns=len(future_patterns),
                  pattern_overlap=len(dev_patterns & future_patterns), equivariance_checks=len(equivalences),
                  capacity_models={n: dict(atoms=len(v["manifest"]["atoms"]),
                                           ground_rules=len(v["manifest"]["ground_rules"]),
                                           stored_parameters=v["manifest"]["parameter_count"]) for n, v in capacity_models.items()},
                  ablations=ablation_summary, numeric_checks=exact_integer, native_calls=bridge.calls,
                  native_infer_seconds=sum(r["native_seconds"] for r in future),
                  symbolic_reference_seconds=sum(r["symbolic_seconds"] for r in future),
                  compile_seconds=sum(r["compile_seconds"] for r in future),
                  optimizer_steps=0, backward_calls=0, gpu_used=False,
                  frozen_parent_sources_unchanged=True, frozen_elf_unchanged=True,
                  packing_median_speedup=packed["median_speedup"], elapsed_seconds=time.perf_counter() - start,
                  limits=["finite typed inputs; no raw-language or image grounding", "23 human-specified semantic rules",
                          "finite error-guided grammar repair is not open-ended knowledge discovery",
                          "domain growth recompiles grounded weights", "host thresholds and scheduling remain",
                          "predicted effects do not execute tools", "reference is a valid same-information symbolic baseline"])
    write_json(out / "result.json", result)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
