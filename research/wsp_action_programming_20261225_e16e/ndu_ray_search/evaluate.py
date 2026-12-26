import os
for variable in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[variable] = "1"
import argparse
from collections import Counter, defaultdict
from fractions import Fraction
import gzip
import hashlib
import json
from pathlib import Path
import resource
import signal
import time
import traceback
import zipfile

import numpy as np
from reference_data import load_reference, load_cases, pinned
from search import identity, load_directions


def save(path, value):
    content = (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()
    if path.suffix == ".gz":
        content = gzip.compress(content, mtime=0)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as stream:
        stream.write(content)
    return identity(content)


def load_candidates(options, protocol):
    result = json.loads(pinned(options.search / "RESULT.private.json"))
    assert result["completed"] is True
    intent = json.loads(pinned(options.search / "INTENT.json"))
    assert intent["protocol"] == protocol
    for name, source_identity in intent["sources"].items():
        pinned(Path(__file__).with_name(name), source_identity)
    frozen = json.loads(pinned(options.search / "FROZEN_PARAMETERS.private.json", result["frozen_candidates"]))
    pinned(options.fit, frozen["fit_archive"])
    assert 3 <= frozen["candidate_count"] == len(frozen["candidates"]) <= protocol["maximum_candidates"]
    directions = load_directions(options.fit, protocol)
    deltas, expected = {}, {}
    radius = Fraction(protocol["radius"])
    for name, entry in frozen["candidates"].items():
        direction, rule = name.split("__")
        assert direction in directions and rule in protocol["candidate_rules"]
        position = Fraction(entry["position"])
        assert 0 <= position <= 1 and entry["kind"] in ("open_cell", "endpoint")
        content = pinned(options.search / (name + ".f64le"), entry["parameters"])
        parameters = np.frombuffer(content, dtype="<f8").reshape(3, 53)
        reconstructed = np.array([float(Fraction(float(value)) * position) for value in directions[direction].ravel()], dtype="<f8")
        assert parameters.tobytes() == reconstructed.tobytes() and np.isfinite(parameters).all()
        assert sum((Fraction(float(value)) ** 2 for value in parameters.ravel()), Fraction()) <= radius ** 2
        deltas[name] = parameters
        expected[name] = pinned(options.search / (name + ".actions.private.bin"), entry["real_affine_actions"])
        assert len(expected[name]) == 80425
    assert all(direction + "__maximum_NDU" in deltas for direction in directions)
    with zipfile.ZipFile(options.fit) as archive:
        fitted = json.loads(archive.read("RESULT.json"))
        content = archive.read("teacher_support_adam.f64le")
        assert hashlib.sha256(content).hexdigest() == fitted["arms"]["teacher_support_adam"]["sha256"]
        deltas["teacher_support_adam"] = np.frombuffer(content, dtype="<f8").reshape(3, 53)
    return frozen, deltas, expected


def execute(options, protocol, progress):
    started = time.process_time()
    reference = load_reference(options.reference, protocol)
    frozen, deltas, expected = load_candidates(options, protocol)
    cases = load_cases(reference)
    assert [case["name"] for case in cases] == frozen["world_order"]
    assert [len(case["keys"]) for case in cases] == frozen["world_states"]
    parameter_pins = {label: identity(parameters.astype("<f8").tobytes()) for label, parameters in deltas.items()}
    save(options.output / "PARAMETERS_FROZEN.json", {"parameters": parameter_pins,
         "search_manifest": identity((options.search / "FROZEN_PARAMETERS.private.json").read_bytes()),
         "source": identity(Path(__file__).read_bytes()), "source_search": identity((options.search / "RESULT.private.json").read_bytes()),
         "evaluation_protocol": identity(Path(__file__).with_name("EVALUATION_PROTOCOL.json").read_bytes()),
         "independent_law_used_for_parameter_selection": False, "world_JSON_contains_both_laws": True})
    labels = ["e6", "zero159", *deltas]
    mismatches = {label: Counter() for label in expected}
    counts, action_pins = Counter(), []
    state_offset = 0
    for case in cases:
        progress.update(phase="original_F64_actions", case=case["name"])
        actions = {"e6": case["e6_actions"], "zero159": case["zero_actions"]}
        duplicate_actions = {}
        for label, parameters in deltas.items():
            parameter_hash = parameter_pins[label]["sha256"]
            if parameter_hash in duplicate_actions:
                selected = duplicate_actions[parameter_hash]
                counts["identical_parameter_action_reuses"] += len(case["keys"])
            else:
                selected = bytearray(len(case["keys"]))
                for position in range(len(case["keys"])):
                    selected[position], _ = reference["policy"].action(np, case["parent"][position], 0.0,
                        case["features"][position], case["posterior"][position], case["masks"][position], "direct159", parameters)
                    counts["single_state_residual_forwards"] += 1
                selected = bytes(selected)
                duplicate_actions[parameter_hash] = selected
            actions[label] = selected
            if label in expected:
                differences = [actual != wanted for actual, wanted in zip(selected, expected[label][state_offset:state_offset + len(selected)], strict=True)]
                mismatches[label]["all_states"] += sum(differences)
                mismatches[label]["roots"] += differences[0]
                mismatches[label]["worlds"] += any(differences)
        action_pins.append(save(options.output / "actions" / (case["name"] + ".json.gz"),
                                {label: value.hex() for label, value in actions.items()}))
        state_offset += len(case["keys"])
    assert state_offset == 80425
    save(options.output / "ALL_ACTIONS_FROZEN.json", {"parameter_pins": parameter_pins, "action_pins": action_pins,
         "worlds": len(cases), "independent_law_used_to_choose_actions": False, "world_JSON_contains_both_laws": True})
    pools = {law: {label: defaultdict(Fraction) for label in labels} for law in ("learned", "independent")}
    calls = {law: {label: Fraction() for label in labels} for law in pools}
    changes = {law: {baseline: {label: [] for label in labels} for baseline in ("e6", "zero159")} for law in pools}
    for world_index, case in enumerate(cases):
        progress.update(phase="exact_PMFs", case=case["name"])
        record = {}
        raw = reference["storage"].load(options.output / "actions" / (case["name"] + ".json.gz"), action_pins[world_index])
        for law_name in pools:
            progress["law"] = law_name
            world = case["world"]
            law = case["law"] if law_name == "learned" else reference["original"].parse_law(world["raw_laws"][law_name], world["states"], world["masks"])
            if law_name == "independent":
                for position, mask in enumerate(world["masks"]):
                    for selected in (1, 2, 3):
                        if mask[selected]:
                            assert sorted((child, fee) for _, child, fee in law["edges"][position][selected]) == sorted((child, fee) for _, child, fee in case["law"]["edges"][position][selected])
            posterior = [Fraction(value) for value in world["raw_laws"][law_name]["posterior"]]
            local, cache = {}, {}
            for label in labels:
                actions = bytes.fromhex(raw[label])
                if actions not in cache:
                    cache[actions] = reference["risk"].policy_pmf(law, posterior, case["augmented"], actions, counts)
                distribution = cache[actions]
                local[label] = distribution
                for payoff, probability in distribution["payoff"].items():
                    pools[law_name][label][payoff] += probability / 177
                calls[law_name][label] += distribution["calls"] / 177
            for baseline in changes[law_name]:
                for label in labels:
                    changes[law_name][baseline][label].append(local[label]["mean"] - local[baseline]["mean"])
            record[law_name] = {label: {"payoff": [[str(payoff), str(probability)] for payoff, probability in sorted(value["payoff"].items())],
                                       **{key: str(value[key]) for key in ("mean", "calls", "fees", "completion")}} for label, value in local.items()}
        save(options.output / "pmfs" / (case["name"] + ".json.gz"), record)
    metrics, budgets, root_changes = {}, {}, {}
    for law_name in pools:
        exact = {label: reference["summary"].metrics(pools[law_name][label], calls[law_name][label], reference["eta"]) for label in labels}
        metrics[law_name] = {label: reference["summary"].display(values) for label, values in exact.items()}
        budgets[law_name] = {baseline: {label: {
            "mean": values["mean"] >= exact[baseline]["mean"], "risk": values["pooled_CVaR95"] <= exact[baseline]["pooled_CVaR95"],
            "calls": values["calls"] <= exact[baseline]["calls"], "NDU_strict": values["J"] > exact[baseline]["J"]}
            for label, values in exact.items()} for baseline in ("e6", "zero159")}
        root_changes[law_name] = {baseline: {label: {"positive": sum(value > 0 for value in values),
            "negative": sum(value < 0 for value in values), "equal": sum(value == 0 for value in values)}
            for label, values in changes[law_name][baseline].items()} for baseline in ("e6", "zero159")}
    return {"completed": True, "labels": labels, "metrics": metrics, "budgets": budgets, "root_mean_changes": root_changes,
            "real_affine_action_mismatches": {label: dict(value) for label, value in mismatches.items()}, "counts": dict(counts),
            "finite_exposed_development_only": True, "new_worlds": 0, "model_backward_calls": 0, "production_adoption": False,
            "source_search": identity((options.search / "RESULT.private.json").read_bytes()),
            "CPU_seconds": time.process_time() - started}


def interrupted(signum, frame):
    raise TimeoutError("frozen ray evaluation resource limit")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--reference", type=Path, required=True)
    parser.add_argument("--fit", type=Path, required=True)
    parser.add_argument("--search", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    options = parser.parse_args()
    options.output.mkdir(parents=True, exist_ok=False)
    protocol = json.loads(Path(__file__).with_name("PROTOCOL.json").read_bytes())
    contract = json.loads(Path(__file__).with_name("EVALUATION_PROTOCOL.json").read_bytes())
    save(options.output / "INTENT.json", {"contract": contract, "source": identity(Path(__file__).read_bytes()),
                                         "protocol": identity(Path(__file__).with_name("PROTOCOL.json").read_bytes())})
    resource.setrlimit(resource.RLIMIT_CPU, (contract["CPU_soft_seconds"], contract["CPU_hard_seconds"]))
    resource.setrlimit(resource.RLIMIT_AS, (contract["address_space_bytes"], contract["address_space_bytes"]))
    resource.setrlimit(resource.RLIMIT_FSIZE, (contract["per_file_bytes"], contract["per_file_bytes"]))
    signal.signal(signal.SIGXCPU, interrupted)
    signal.signal(signal.SIGALRM, interrupted)
    signal.alarm(contract["wall_seconds"])
    progress, started = {"phase": "validation"}, time.monotonic()
    try:
        result = execute(options, protocol, progress)
        assert sum(path.stat().st_size for path in options.output.rglob("*") if path.is_file()) <= contract["total_output_bytes"]
    except BaseException as error:
        result = {"completed": False, "progress": progress, "error": repr(error), "traceback": traceback.format_exc(), "production_adoption": False}
    finally:
        signal.alarm(0)
    result.update(wall_seconds=time.monotonic() - started, peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    save(options.output / "RESULT.json", result)
    print(json.dumps({name: value for name, value in result.items() if name in ("completed", "error", "progress", "real_affine_action_mismatches", "CPU_seconds", "wall_seconds")}), flush=True)
    return 0 if result["completed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
