import os
for variable in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[variable] = "1"
import argparse
from collections import Counter, defaultdict
from fractions import Fraction
import gzip
import hashlib
import io
import json
from pathlib import Path
import resource
import signal
import sys
import time
import traceback
import zipfile

import numpy as np
from build_constraints import formal_support, import_file


def save(path, value):
    content = (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()
    if path.suffix == ".gz":
        content = gzip.compress(content, mtime=0)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as stream:
        stream.write(content)
    return {"bytes": len(content), "sha256": hashlib.sha256(content).hexdigest()}


def load_fit(path, radius, contract, action_protocol):
    expected_labels = {scope + "_" + method for scope in action_protocol["candidate_scopes"] for method in ("direct", "adam")}
    with zipfile.ZipFile(path) as archive:
        members = archive.infolist()
        assert len(members) <= 32 and len({entry.filename for entry in members}) == len(members)
        assert sum(entry.file_size for entry in members) <= 8 << 20
        assert all(entry.file_size <= 4 << 20 for entry in members)
        fitted = json.loads(archive.read("RESULT.json"))
        lineage = json.loads(archive.read("PROTOCOL.json"))
        assert fitted["completed"] is True and set(fitted["arms"]) == expected_labels
        assert fitted["source_sha256"] == contract["fit_source_sha256"]
        assert lineage["input_sha256"] == contract["fit_input_sha256"]
        assert lineage["protocol"]["sha256"] == contract["action_protocol_sha256"]
        assert lineage["solver"]["sha256"] == contract["fit_solver_sha256"]
        assert lineage["runner"]["sha256"] == contract["fit_runner_sha256"]
        assert {name: value for name, value in lineage.items() if name not in ("input_sha256", "protocol", "solver", "runner")} == action_protocol
        deltas = {}
        for label, details in fitted["arms"].items():
            content = archive.read(label + ".f64le")
            assert hashlib.sha256(content).hexdigest() == details["sha256"]
            parameters = np.frombuffer(content, dtype="<f8").reshape(3, 53)
            assert np.isfinite(parameters).all()
            assert sum((Fraction(float(value)) ** 2 for value in parameters.ravel()), Fraction()) <= radius ** 2
            deltas[label] = parameters
    return deltas


def verify_case(case, prepared, saved, keys):
    assert case["name"] == prepared["name"] == saved["name"]
    assert case["world"] == saved["world"] and case["features"] == saved["features"]
    assert len(keys) == len(set(keys)) and keys[0] == (0, Fraction(0))
    assert keys == sorted(keys)
    assert len(bytes.fromhex(saved["teacher_actions_hex"])) == len(keys)


def evaluate(options, contract, progress):
    started = time.process_time()
    reference = options.reference
    sys.path[:0] = [str(reference), str(reference.parent)]
    scientific = json.loads((reference / "PROTOCOL.json").read_bytes())
    assert hashlib.sha256((reference / "PROTOCOL.json").read_bytes()).hexdigest() == contract["scientific_protocol_sha256"]
    assert hashlib.sha256((reference.parent / "io_tools.py").read_bytes()).hexdigest() == scientific["shared_files"]["io_tools.py"]["sha256"]
    storage = import_file(reference.parent / "io_tools.py", "evaluation_storage")
    for filename in ("risk_graph.py", "risk_summary.py", "policy.py", "prepare_teacher.py"):
        storage.read(reference / filename, scientific["source_files"][filename])
    storage.read(Path(scientific["original_value_core"]["file"]), scientific["original_value_core"])
    risk = import_file(reference / "risk_graph.py", "evaluation_risk")
    summary = import_file(reference / "risk_summary.py", "evaluation_summary")
    policy = import_file(reference / "policy.py", "evaluation_policy")
    teacher = import_file(reference / "prepare_teacher.py", "evaluation_teacher")
    original = import_file(Path(scientific["original_value_core"]["file"]), "evaluation_original_value")
    prior_evaluation_raw = storage.read(reference / "EVALUATION_PROTOCOL.json")
    assert hashlib.sha256(prior_evaluation_raw).hexdigest() == contract["prior_evaluation_protocol_sha256"]
    prior_evaluation = json.loads(prior_evaluation_raw)
    preparation = storage.load(reference / "PREPARATION_RESULT.json", prior_evaluation["preparation"])
    dataset_root, prepared_root = Path(scientific["dataset_root"]), Path(scientific["preparation_output"])
    dataset = storage.load(dataset_root / "DATASET.json", scientific["dataset"])
    assert len(dataset["cases"]) == len(preparation["cases"]) == contract["worlds"] == 177
    eta = Fraction(scientific["risk"]["eta"])
    radius = Fraction(scientific["fit"]["radius"])
    action_protocol_raw = Path(__file__).with_name("PROTOCOL.json").read_bytes()
    assert hashlib.sha256(action_protocol_raw).hexdigest() == contract["action_protocol_sha256"]
    deltas = load_fit(options.fit, radius, contract, json.loads(action_protocol_raw))
    deltas["zero159"] = np.zeros((3, 53))
    deltas["negative_support_direct"] = -deltas["teacher_support_direct"]
    prior_root = Path(prior_evaluation["fit_root"])
    prior_parameters = storage.load(prior_root / "FITTED_PARAMETERS_FROZEN.json", prior_evaluation["parameters_frozen"])
    for method in ("direct", "adam"):
        entry = prior_parameters[method]
        deltas["prior_MSE_" + method] = np.frombuffer(storage.read(prior_root / entry["file"], entry), dtype="<f8").reshape(3, 53)
    parameter_pins = {label: storage.pin(parameters.astype("<f8").tobytes()) for label, parameters in deltas.items()}
    source_pins = {name: storage.pin(storage.read(reference / name)) for name in ("risk_graph.py", "policy.py", "risk_summary.py", "prepare_teacher.py")}
    save(options.output / "PARAMETERS_FROZEN.json", {"parameters": parameter_pins, "original_sources": source_pins,
         "source": storage.pin(Path(__file__).read_bytes()), "fit_archive": storage.pin(options.fit.read_bytes()),
         "independent_law_used_for_parameter_selection": False, "world_JSON_contains_both_laws": True,
         "evaluation_contract": storage.pin(Path(__file__).with_name("EVALUATION_CONTRACT.json").read_bytes()), "production_adoption": False})
    labels = ["e6", "teacher", *deltas]
    arrays = {}
    for name, shape, dtype in (("out", (-1, 4), "<f8"), ("scores", (-1, 6), "<f8"), ("actions", (-1,), "u1")):
        entry = dataset["global_arrays"][name]
        arrays[name] = np.frombuffer(storage.read(dataset_root / entry["file"], entry), dtype=dtype).reshape(shape)
    counts = Counter()
    matches = {label: Counter() for label in labels}
    action_pins = []
    for case, prepared in zip(dataset["cases"], preparation["cases"], strict=True):
        progress.update(phase="single_state_actions", case=case["name"])
        world = storage.load(dataset_root / case["world"]["file"], case["world"])
        saved = storage.load(prepared_root / prepared["case"]["file"], prepared["case"])
        keys = [(position, Fraction(fee)) for position, fee in saved["keys"]]
        verify_case(case, prepared, saved, keys)
        hidden = np.load(io.BytesIO(storage.read(dataset_root / case["features"]["file"], case["features"])), allow_pickle=False)
        physical, features = teacher.feature_rows(np, hidden, world, keys, eta)
        posterior = [Fraction(value) for value in world["raw_laws"]["learned"]["posterior"]]
        law = original.parse_law(world["raw_laws"]["learned"], world["states"], world["masks"])
        edges = risk.rebind(law, keys, {key: number for number, key in enumerate(keys)})
        teacher_actions = bytes.fromhex(saved["teacher_actions_hex"])
        assert all(world["masks"][keys[row][0]][selected] for row, selected in enumerate(teacher_actions))
        support = formal_support(edges, teacher_actions)
        actions = {label: bytearray(len(keys)) for label in labels}
        actions["teacher"] = teacher_actions
        actions["e6"] = arrays["actions"][case["start"] + physical].tobytes()
        for row, position in enumerate(physical):
            parent = arrays["out"][case["start"] + position, :3]
            parent_belief_score = arrays["scores"][case["start"] + position, 5]
            for label, parameters in deltas.items():
                selected, scores = policy.action(np, parent, parent_belief_score, features[row], posterior[position],
                                                world["masks"][position], "direct159", parameters)
                actions[label][row] = selected
                counts["single_state_residual_forwards"] += 1
            for label, selected in actions.items():
                correct = selected[row] == teacher_actions[row]
                matches[label]["all_states"] += correct
                matches[label]["teacher_support"] += correct and row in support
                matches[label]["roots"] += correct and row == 0
        record = {label: bytes(action).hex() for label, action in actions.items()}
        action_pins.append(save(options.output / "actions" / (case["name"] + ".json.gz"), record))
        counts["all_states"] += len(keys)
        counts["teacher_support_states"] += len(support)
    assert counts["all_states"] == contract["augmented_states"]
    save(options.output / "ALL_ACTIONS_FROZEN.json", {"worlds": 177, "action_pins": action_pins,
         "parameter_pins": parameter_pins, "independent_law_used_to_choose_actions": False,
         "world_JSON_contains_both_laws": True})
    pools = {law: {label: defaultdict(Fraction) for label in labels} for law in ("learned", "independent")}
    calls = {law: {label: Fraction() for label in labels} for law in pools}
    changes = {law: {label: [] for label in labels} for law in pools}
    for world_index, (case, prepared) in enumerate(zip(dataset["cases"], preparation["cases"], strict=True)):
        progress.update(phase="exact_PMFs", case=case["name"])
        world = storage.load(dataset_root / case["world"]["file"], case["world"])
        saved = storage.load(prepared_root / prepared["case"]["file"], prepared["case"])
        keys = [(position, Fraction(fee)) for position, fee in saved["keys"]]
        verify_case(case, prepared, saved, keys)
        augmented = {"keys": keys, "index": {key: number for number, key in enumerate(keys)}}
        action_record = storage.load(options.output / "actions" / (case["name"] + ".json.gz"), action_pins[world_index])
        record = {}
        own = original.parse_law(world["raw_laws"]["learned"], world["states"], world["masks"])
        for law_name in pools:
            progress["law"] = law_name
            law = own if law_name == "learned" else original.parse_law(world["raw_laws"][law_name], world["states"], world["masks"])
            if law_name == "independent":
                for position, mask in enumerate(world["masks"]):
                    for selected in (1, 2, 3):
                        if mask[selected]:
                            assert sorted((child, fee) for _, child, fee in law["edges"][position][selected]) == sorted((child, fee) for _, child, fee in own["edges"][position][selected])
            posterior = [Fraction(value) for value in world["raw_laws"][law_name]["posterior"]]
            local, cache = {}, {}
            for label in labels:
                actions = bytes.fromhex(action_record[label])
                if actions not in cache:
                    cache[actions] = risk.policy_pmf(law, posterior, augmented, actions, counts)
                distribution = cache[actions]
                local[label] = distribution
                for payoff, probability in distribution["payoff"].items():
                    pools[law_name][label][payoff] += probability / 177
                calls[law_name][label] += distribution["calls"] / 177
                changes[law_name][label].append(distribution["mean"] - local["e6"]["mean"])
            record[law_name] = {label: {"payoff": [[str(payoff), str(probability)] for payoff, probability in sorted(value["payoff"].items())],
                               **{key: str(value[key]) for key in ("mean", "calls", "fees", "completion")}} for label, value in local.items()}
        save(options.output / "pmfs" / (case["name"] + ".json.gz"), record)
    metrics, budgets, root_changes = {}, {}, {}
    for law_name in pools:
        exact = {label: summary.metrics(pools[law_name][label], calls[law_name][label], eta) for label in labels}
        baseline = exact["e6"]
        metrics[law_name] = {label: summary.display(values) for label, values in exact.items()}
        budgets[law_name] = {label: {"mean": values["mean"] >= baseline["mean"],
                                    "risk": values["pooled_CVaR95"] <= baseline["pooled_CVaR95"],
                                    "calls": values["calls"] <= baseline["calls"], "NDU_strict": values["J"] > baseline["J"]}
                             for label, values in exact.items()}
        root_changes[law_name] = {label: {"positive": sum(value > 0 for value in values), "negative": sum(value < 0 for value in values),
                                          "equal": sum(value == 0 for value in values)} for label, values in changes[law_name].items()}
    result = {"completed": True, "labels": labels, "metrics": metrics, "budgets": budgets, "root_mean_changes": root_changes,
              "counts": dict(counts), "teacher_action_agreement": {label: dict(value) for label, value in matches.items()},
              "finite_development_only": True, "new_worlds": 0, "model_backward_calls": 0, "production_adoption": False,
              "rollback_policy_parent": "analytic_terminal_only + zero159, not original E6",
              "CPU_seconds": time.process_time() - started}
    return result


def interrupted(signum, frame):
    raise TimeoutError("predeclared evaluation CPU or wall bound")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--reference", type=Path, required=True)
    parser.add_argument("--fit", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    options = parser.parse_args()
    options.output.mkdir(parents=True, exist_ok=False)
    contract_raw = Path(__file__).with_name("EVALUATION_CONTRACT.json").read_bytes()
    contract = json.loads(contract_raw)
    progress = {"phase": "validation"}
    result = {"completed": False, "progress": progress, "production_adoption": False}
    save(options.output / "INTENT.json", {"contract": contract, "contract_sha256": hashlib.sha256(contract_raw).hexdigest(),
         "evaluator_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(), "completed": False})
    resource.setrlimit(resource.RLIMIT_CPU, (contract["CPU_soft_seconds"], contract["CPU_hard_seconds"]))
    resource.setrlimit(resource.RLIMIT_AS, (contract["address_space_bytes"], contract["address_space_bytes"]))
    resource.setrlimit(resource.RLIMIT_FSIZE, (contract["per_file_bytes"], contract["per_file_bytes"]))
    signal.signal(signal.SIGXCPU, interrupted)
    signal.signal(signal.SIGALRM, interrupted)
    signal.alarm(contract["wall_seconds"])
    started = time.monotonic()
    try:
        result = evaluate(options, contract, progress)
        assert sum(path.stat().st_size for path in options.output.rglob("*") if path.is_file()) <= contract["total_output_bytes"]
    except BaseException as error:
        result = {"completed": False, "progress": progress, "error": repr(error), "traceback": traceback.format_exc(), "production_adoption": False}
    finally:
        signal.alarm(0)
        result.update(wall_seconds=time.monotonic() - started, peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
        save(options.output / "RESULT.json", result)
    print(json.dumps({name: value for name, value in result.items() if name in ("completed", "error", "progress", "budgets", "CPU_seconds", "wall_seconds")}, indent=2))
    return 0 if result["completed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
