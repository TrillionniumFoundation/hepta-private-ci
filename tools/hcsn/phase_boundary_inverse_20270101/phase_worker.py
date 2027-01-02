"""Fresh-process boundary queries, F32 materialization and real HCSN consumption."""
import argparse
from datetime import datetime, timezone
from functools import lru_cache
import gzip
import hashlib
import json
from pathlib import Path
import platform
import time
import numpy as np
import scipy

from io_common import canonical, digest, load_upstream, process_identity, read_json, write_new


def prepare(args, module):
    folder = Path(args.output)
    folder.mkdir(parents=True, exist_ok=False)
    spec = read_json(args.protocol)
    source = Path(__file__).parent
    frozen = dict(spec)
    frozen["frozen_utc"] = datetime.now(timezone.utc).isoformat()
    frozen["programs"] = {p.name: digest(p.read_bytes()) for p in sorted(source.glob("*.py"))}
    upstream = Path(args.source_root)/"tools/hcsn/phase_type_stem_20270101"
    frozen["upstream"] = {p.name: digest(p.read_bytes()) for p in sorted(upstream.iterdir())
                          if p.is_file() and p.suffix in (".py", ".md")}
    frozen["prepare_process"] = process_identity()
    write_new(folder/"PROTOCOL.json", frozen)
    # No target parameter or task label is generated before PROTOCOL.json exists.
    config = spec["teacher_generation"]
    rng = np.random.default_rng(config["seed"])
    values = {name: int(rng.integers(low, high+1))/config["denominator"]
              for name, (low, high) in config["inclusive_integer_ranges"].items()}
    teacher = module.Model.authored(values["rate"], {s: values[s] for s in ("coarse", "medium", "precise")})
    raw_parent = Path(args.parent).read_bytes()
    parent = module.Model.loads(raw_parent)
    write_new(folder/"teacher.json", teacher.dumps())
    write_new(folder/"parent.json", raw_parent)
    return {"teacher_id": teacher.identity, "parent_id": parent.identity,
            "parameters_not_given_to_solver": values,
            "protocol_sha256": digest((folder/"PROTOCOL.json").read_bytes()),
            "stored_parameter_bytes": int(teacher.rate.nbytes+teacher.emission.nbytes),
            "prepare_process": process_identity()}


def query(args, module):
    protocol = read_json(args.protocol)
    teacher_raw = Path(args.model).read_bytes()
    model = module.Model.loads(teacher_raw)
    states, before, rows = {}, {}, []
    plan = protocol["observation_contract"]["node_queries"][args.node]
    for _, sensor, _, _ in plan:
        if sensor not in states:
            states[sensor], _ = model.observe(model.initial(), 1, sensor, 0.)
            before[sensor] = model.checkpoint(states[sensor])
    for qid, sensor, elapsed, role in plan:
        prediction = model.forecast(states[sensor], elapsed, 0.)
        rows.append({"query_id": qid, "sensor": sensor, "observation": 1,
                     "observation_elapsed": 0., "forecast_elapsed": elapsed,
                     "role": role, "probability_plus": prediction.probability_plus})
    if any(model.checkpoint(states[s]) != raw for s, raw in before.items()):
        raise AssertionError("forecast changed the queried state")
    return {"schema": "hepta.phase4.boundary-observation-shard.v1", "node": args.node,
            "teacher_model_id": model.identity, "model_artifact_sha256": digest(teacher_raw),
            "source_commit": protocol["source_commit"], "model_blob": protocol["model_blob"],
            "runtime_id": module.RUNTIME_ID, "protocol_sha256": digest(Path(args.protocol).read_bytes()),
            "observations": rows, "hidden_probabilities_exported": False,
            "observe_calls": len(states), "forecast_calls": len(rows),
            "state_checkpoint_sha256": {s: digest(raw) for s, raw in before.items()},
            "process": process_identity()}


def materialize(args, module):
    solution = read_json(args.solution)
    if solution["status"] != "F32_CANDIDATE_RESOLVED":
        raise ValueError("unresolved solution must remain NoUpdate")
    parent = module.Model.loads(Path(args.parent).read_bytes())
    values = solution["parameters_f32"]
    candidate = module.Model.authored(values["rate"],
                                     {s: values[s] for s in ("coarse", "medium", "precise")},
                                     parent=parent.identity)
    raw = candidate.dumps()
    if module.Model.loads(raw).dumps() != raw:
        raise AssertionError("F32 artifact roundtrip changed bytes")
    artifact = write_new(args.output, raw)
    return {"schema": "hepta.phase4.f32-materialization.v1", "artifact": artifact,
            "candidate_id": candidate.identity, "parent_id": parent.identity,
            "f32_count": int(candidate.rate.size+candidate.emission.size),
            "parameter_bytes": int(candidate.rate.nbytes+candidate.emission.nbytes),
            "model_forward_calls": 0, "solution_sha256": digest(Path(args.solution).read_bytes()),
            "process": process_identity()}


def verify_boundaries(args, module):
    protocol = read_json(args.protocol)
    model_raw, parent_raw = Path(args.model).read_bytes(), Path(args.parent).read_bytes()
    candidate, parent = module.Model.loads(model_raw), module.Model.loads(parent_raw)
    merged = read_json(args.inputs)
    residuals, parent_residuals, states, actual_values = {}, {}, {}, {}
    for row in merged["observations"]:
        sensor = row["sensor"]
        if sensor not in states:
            states[sensor], _ = candidate.observe(candidate.initial(), 1, sensor, 0.)
        actual = candidate.forecast(states[sensor], row["forecast_elapsed"]).probability_plus
        actual_values[row["query_id"]] = actual
        pstate, _ = parent.observe(parent.initial(), 1, sensor, 0.)
        pvalue = parent.forecast(pstate, row["forecast_elapsed"]).probability_plus
        residuals[row["query_id"]] = abs(actual-row["probability_plus"])
        parent_residuals[row["query_id"]] = abs(pvalue-row["probability_plus"])
    old, _ = parent.observe(parent.initial(), 1, "precise", 0.)
    rejected = False
    try:
        candidate.restore(parent.checkpoint(old))
    except ValueError:
        rejected = True
    tolerance = protocol["observation_contract"]["functional_tolerance"]
    return {"schema": "hepta.phase4.cold-boundary-verification.v1",
            "process": process_identity(), "candidate_id": candidate.identity,
            "expected_teacher_id": merged["teacher_model_id"],
            "weights_identity_matches_observed_teacher": candidate.identity == merged["teacher_model_id"],
            "artifact_roundtrip_exact": candidate.dumps() == model_raw,
            "parent_bytes_unchanged": Path(args.parent).read_bytes() == parent_raw,
            "candidate_bytes_unchanged": Path(args.model).read_bytes() == model_raw,
            "old_parent_state_rejected": rejected,
            "calibration_and_unused_q3_residuals": residuals,
            "actual_probability_outputs": actual_values,
            "parent_residuals": parent_residuals,
            "boundary_gate": max(residuals.values()) <= tolerance,
            "hidden_state_used_as_solver_input": False}


def generate_data(args, module, qualification):
    protocol = read_json(args.protocol)
    folder = Path(args.output)
    folder.mkdir(parents=True, exist_ok=False)
    spec = protocol["task_protocol"]
    laws = {"target": module.Model.loads(Path(args.teacher).read_bytes()),
            "retention": module.Model.loads(Path(args.parent).read_bytes())}
    inputs, labels = folder/"inputs.jsonl.gz", folder/"labels.jsonl.gz"
    count, events = 0, 0
    with gzip.open(inputs, "xb") as xout, gzip.open(labels, "xb") as yout:
        for law in spec["laws_by_node"][args.node]:
            generator = laws[law]
            for group, seed in zip(spec["group_order"], spec["seeds"][args.node][law]):
                design = spec["groups"][group]
                rng = np.random.default_rng(seed)
                for episode in range(spec["episodes_per_group_per_node_per_law"]):
                    obs, pending, delay, label = qualification.simulate(
                        rng, design["spacings"], design["delays"], float(generator.rate[0]),
                        generator.accuracy_by_sensor)
                    eid = f"{args.node}/{law}/{group}/{episode}"
                    xout.write(canonical({"episode_id": eid, "law": law, "group": group,
                                          "observations": obs, "pending": pending, "delay": delay})+b"\n")
                    yout.write(canonical({"episode_id": eid, "target": label})+b"\n")
                    count += 1
                    events += len(obs)
    return {"schema": "hepta.phase4.fresh-task-inputs.v1", "node": args.node,
            "independent_episodes": count, "observation_events": events,
            "inputs_sha256": digest(inputs.read_bytes()), "labels_sha256": digest(labels.read_bytes()),
            "protocol_sha256": digest(Path(args.protocol).read_bytes()),
            "generator_weight_ids": {law: model.identity for law, model in laws.items()},
            "historical_panels_accessed": False, "candidate_predictions_accessed": False,
            "source_simulator": "unaltered upstream qualify.simulate",
            "process": process_identity()}


def consume(args, module, reference):
    protocol = read_json(args.protocol)
    raw_model = Path(args.model).read_bytes()
    model = module.Model.loads(raw_model)
    truth = {"target": module.Model.loads(Path(args.teacher).read_bytes()),
             "retention": module.Model.loads(Path(args.parent).read_bytes())}
    refs = {law: reference.Oracle(float(value.rate[0]), value.accuracy_by_sensor)
            for law, value in truth.items()}
    own = reference.Oracle(float(model.rate[0]), model.accuracy_by_sensor)
    for oracle in list(refs.values())+[own]:
        oracle.transition = lru_cache(maxsize=8192)(oracle.transition)
    own_error = {"state": 0., "evidence": 0., "forecast": 0.}
    errors = {law: dict(own_error) for law in truth}
    counts = {"episodes": 0, "observe": 0, "forecast": 0}
    ids, seen_laws, grouped_counts = set(), set(), {}
    trace = hashlib.sha256()
    start = time.perf_counter()
    with gzip.open(args.inputs, "rb") as records, gzip.open(args.output, "xb") as output:
        for line in records:
            row = json.loads(line)
            law = row["law"]
            if law not in protocol["task_protocol"]["laws_by_node"][args.node]:
                raise ValueError("input law is not assigned to this node")
            if row["group"] not in protocol["task_protocol"]["group_order"]:
                raise ValueError("unknown task group")
            if row["episode_id"] in ids or not row["episode_id"].startswith(args.node+"/"+law+"/"+row["group"]+"/"):
                raise ValueError("duplicate or misassigned episode")
            ids.add(row["episode_id"])
            seen_laws.add(law)
            group_key = law+"/"+row["group"]
            grouped_counts[group_key] = grouped_counts.get(group_key, 0)+1
            oracle = refs[law]
            state, correct, baseline = model.initial(), own.initial(), oracle.initial()
            controls = reference.Baselines(oracle.rate, oracle.accuracy_by_sensor) if args.controls else None
            if controls is not None:
                controls.oracle = oracle
            for observed, sensor, elapsed in row["observations"]:
                state, evidence = model.observe(state, observed, sensor, elapsed)
                correct, own_evidence = own.observe(correct, observed, sensor, elapsed)
                baseline, law_evidence = oracle.observe(baseline, observed, sensor, elapsed)
                for slot, expected, mass in ((own_error, correct, own_evidence),
                                              (errors[law], baseline, law_evidence)):
                    slot["state"] = max(slot["state"], float(np.max(
                        np.abs(state.probabilities-np.asarray(expected.probabilities)))))
                    slot["evidence"] = max(slot["evidence"], abs(evidence-mass))
                if controls is not None:
                    controls.observe(observed, sensor, elapsed)
                trace.update(state.probabilities.tobytes())
                counts["observe"] += 1
            pending, delay = row["pending"], row["delay"]
            value = model.forecast(state, pending, delay).probability_plus
            own_p = own.forecast(correct, pending, delay)
            law_p = oracle.forecast(baseline, pending, delay)
            own_error["forecast"] = max(own_error["forecast"], abs(value-own_p))
            errors[law]["forecast"] = max(errors[law]["forecast"], abs(value-law_p))
            results = controls.forecast(pending, delay) if controls is not None else {}
            results.update(actual_model=value, exact_four_state_bayes=law_p)
            output.write(canonical({"episode_id": row["episode_id"], "law": law,
                                    "group": row["group"], "probabilities": results})+b"\n")
            counts["forecast"] += 1
            counts["episodes"] += 1
    tolerance = protocol["observation_contract"]["functional_tolerance"]
    expected = {law+"/"+group: protocol["task_protocol"]["episodes_per_group_per_node_per_law"]
                for law in protocol["task_protocol"]["laws_by_node"][args.node]
                for group in protocol["task_protocol"]["group_order"]}
    if grouped_counts != expected:
        raise ValueError("task panel does not contain exactly the frozen groups")
    if Path(args.model).read_bytes() != raw_model:
        raise AssertionError("consumer modified its model file")
    return {"schema": "hepta.phase4.cold-task-consumer.v1", "node": args.node,
            "candidate_id": model.identity, "artifact_sha256": digest(raw_model),
            "inputs_sha256": digest(Path(args.inputs).read_bytes()),
            "predictions_sha256": digest(Path(args.output).read_bytes()),
            "full_trace_state_sha256": trace.hexdigest(), "actual_model_calls": counts,
            "own_parameter_oracle_max_errors": own_error,
            "own_parameter_numerical_gate": max(own_error.values()) <= tolerance,
            "known_law_oracle_max_errors": {law: errors[law] for law in sorted(seen_laws)},
            "law_oracle_agreement_diagnostic": {law: max(errors[law].values()) <= tolerance for law in sorted(seen_laws)},
            "grouped_episode_counts": grouped_counts,
            "task_labels_read": False, "teacher_parameters_used_only_by_independent_oracle": True,
            "model_bytes_unchanged": True, "elapsed_seconds": time.perf_counter()-start,
            "native_hia_calls": 0, "optimizer_steps": 0,
            "environment": {"numpy": np.__version__, "scipy": scipy.__version__, "platform": platform.platform()},
            "process": process_identity()}


def score_tasks(args, reference):
    policy = read_json(args.protocol)["task_quality_policy"]
    def records(path):
        with gzip.open(path, "rb") as stream:
            values = [json.loads(line) for line in stream]
        result = {row["episode_id"]: row for row in values}
        if len(result) != len(values):
            raise ValueError("duplicate episode identities")
        return result
    candidate, parent, labels = records(args.inputs), records(args.parent_predictions), records(args.labels)
    if not set(candidate) == set(parent) == set(labels):
        raise ValueError("prediction and label identities differ")
    groups, pooled = {}, {}
    for eid, row in candidate.items():
        if any(row[k] != parent[eid][k] for k in ("law", "group")):
            raise ValueError("parent/candidate panel mismatch")
        key = row["law"]+"/"+row["group"]
        cell = groups.setdefault(key, {"labels": [], "probabilities": {}})
        cell["labels"].append(labels[eid]["target"])
        probs = dict(row["probabilities"])
        probs["reconstructed_phase_model"] = probs.pop("actual_model")
        probs["original_authored_parent"] = parent[eid]["probabilities"]["actual_model"]
        for name, value in probs.items():
            cell["probabilities"].setdefault(name, []).append(value)
        whole = pooled.setdefault(row["law"], {"labels": [], "probabilities": {}})
        whole["labels"].append(labels[eid]["target"])
        for name, value in probs.items():
            whole["probabilities"].setdefault(name, []).append(value)
    def summarize(cell):
        p, y = cell["probabilities"], cell["labels"]
        tail_count = int(np.ceil(len(y)*policy["tail_fraction"]))
        metrics = {name: reference.score(v, y) for name, v in p.items()}
        for name, v in p.items():
            losses = reference.losses(v, y)["log_loss"]
            metrics[name]["tail_nll_mean"] = float(np.sort(losses)[-tail_count:].mean())
        return {"episodes": len(y), "tail_episodes": tail_count, "metrics": metrics,
                "paired": {name: reference.paired_comparison(p["reconstructed_phase_model"], v, y)
                           for name, v in p.items() if name != "reconstructed_phase_model"}}
    return {"schema": "hepta.phase4.cold-task-scores.v1", "node": args.node,
            "independent_episodes": len(labels),
            "groups": {key: summarize(cell) for key, cell in groups.items()},
            "pooled": {key: summarize(cell) for key, cell in pooled.items()},
            "task_quality_policy": policy,
            "scoring": "unaltered upstream log loss, Brier, accuracy, paired normal 95% intervals",
            "labels_used_for_fitting": False, "known_synthetic_laws_only": True,
            "process": process_identity()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["prepare", "query", "materialize", "verify", "data", "consume", "score"])
    parser.add_argument("--source-root", required=True)
    parser.add_argument("--receipt", required=True)
    for option in ("protocol", "output", "model", "parent", "teacher", "solution",
                   "inputs", "labels", "parent-predictions"):
        parser.add_argument("--"+option)
    parser.add_argument("--node", choices=["A", "B"])
    parser.add_argument("--controls", action="store_true")
    args = parser.parse_args()
    module, reference, qualification = load_upstream(args.source_root)
    commands = {
        "prepare": lambda: prepare(args, module),
        "query": lambda: query(args, module),
        "materialize": lambda: materialize(args, module),
        "verify": lambda: verify_boundaries(args, module),
        "data": lambda: generate_data(args, module, qualification),
        "consume": lambda: consume(args, module, reference),
        "score": lambda: score_tasks(args, reference),
    }
    result = commands[args.command]()
    result["worker_source_sha256"] = digest(Path(__file__).read_bytes())
    write_new(args.receipt, result)
    print(json.dumps({"command": args.command, "receipt": args.receipt,
                      "pid": result.get("process", {}).get("pid", result.get("prepare_process", {}).get("pid"))}))


if __name__ == "__main__":
    main()
