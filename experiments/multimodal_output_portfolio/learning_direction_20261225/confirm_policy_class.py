"""Maintained confirmation entry; the original scientific sources stay hash-bound."""

import argparse
import gzip
import hashlib
import json
import math
from pathlib import Path
import platform
import re
import sys
import time
import types

import numpy as np

HERE = Path(__file__).resolve().parent
study = None  # Loaded only after checking the original experiment's source receipt.
REPOSITORY = "TrillionniumFoundation/hepta-private-ci"
REPO_DIRECTORY = "experiments/multimodal_output_portfolio/learning_direction_20261225"
PROTOCOL_NAME = "CONFIRM_POLICY_CLASS_PROTOCOL_ZH.md"
ORIGINAL_RESULTS_SHA256 = "f0ffe4d29fdaeae75978267e87eab0375812ff8e05a4f1474f56f435c17fbede"
ORIGINAL_PROTOCOL_SHA256 = "8bbb34bcfb09bfdb115070a410154d99371ba1f07f782ba9706698d20752628f"
SCHEDULES = ((), (0,), (1,), (0, 0), (0, 1), (1, 0), (1, 1))
CANDIDATES = tuple(
    {"index": i, "name": name, "class": "static", "schedule": list(schedule)}
    for i, (name, schedule) in enumerate(zip(("Emit", "A", "B", "AA", "AB", "BA", "BB"), SCHEDULES))
) + (
    {"index": 7, "name": "stochastic_actor", "class": "stochastic_actor", "schedule": None},
    {"index": 8, "name": "argmax_actor", "class": "argmax_actor", "schedule": None},
)
PROTOCOL = {
    "revision": 1, "confirm_seed": 202612252, "confirm_contexts": 384,
    "validation_contexts": 48, "eta": 4.0, "cost_per_unit": 0.012,
    "initialization_units": 1, "controller_units": 1, "decoder_units": 2,
    "refinement_units": 5, "hard_budget_units": 15, "max_refinements": 2,
    "candidates": CANDIDATES,
    "selection": "max validation root CE; exact ties min expected units then min fixed index",
    "argmax_action_ties": ["Emit", "A", "B"],
    "confirm_selection": "none; validation selection remains frozen",
    "statistical_inference": "point estimates only; any confidence diagnostic is separate",
}


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def data_digest(data):
    return hashlib.sha256(b"".join(array.tobytes() for array in data)).hexdigest()


def write_json(path, payload):
    Path(path).write_text(json.dumps(payload, indent=2, sort_keys=True, allow_nan=False) + "\n")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def load_historical_study(source_path, source_hashes):
    """Execute only original, receipt-matched bytes, including both primitives.

    A historical file keeps its original sibling primitive directory layout.
    No source is imported or bytecode cache consumed before all hashes match.
    """
    source_path = Path(source_path).resolve(strict=True)
    primitive_root = source_path.parent.parent / "recursive_training_20261224"
    paths = {"shared_learning_study.py": source_path,
             "restricted_actor.py": primitive_root / "restricted_actor.py",
             "risk_kernel.py": primitive_root / "risk_kernel.py"}
    require(set(source_hashes) == set(paths), "unexpected original source family")
    contents = {}
    for name, path in paths.items():
        raw = path.read_bytes()
        require(hashlib.sha256(raw).hexdigest() == source_hashes[name],
                f"original source changed: {name}")
        contents[name] = raw
    for name in paths:
        existing = sys.modules.get(Path(name).stem)
        require(existing is None or (
            getattr(existing, "__hepta_verified_source_sha256__", None) == source_hashes[name]
            and Path(existing.__file__).resolve() == paths[name].resolve()),
            f"unverified module already loaded: {name}")
    old_path, created = list(sys.path), []
    try:
        for name in ("risk_kernel.py", "restricted_actor.py", "shared_learning_study.py"):
            module_name = Path(name).stem
            if module_name in sys.modules:
                continue
            module = types.ModuleType(module_name)
            module.__file__, module.__package__ = str(paths[name]), ""
            sys.modules[module_name] = module
            created.append(module_name)
            exec(compile(contents[name], str(paths[name]), "exec"), module.__dict__)
            module.__hepta_verified_source_sha256__ = source_hashes[name]
        return sys.modules["shared_learning_study"]
    except Exception:
        for name in created:
            sys.modules.pop(name, None)
        raise
    finally:
        sys.path[:] = old_path


def publication_identity():
    return {f"{REPO_DIRECTORY}/{name}": digest(HERE / name)
            for name in (Path(__file__).name, PROTOCOL_NAME)}


def verify_publication(path):
    require(path is not None, "confirm requires the root-verified GitHub publication receipt")
    receipt = json.loads(Path(path).read_text())
    require(receipt.get("repository") == REPOSITORY, "publication repository mismatch")
    require(receipt.get("publication_verified") is True, "publication has not been verified")
    require(re.fullmatch(r"[0-9a-f]{40}", receipt.get("commit", "")) is not None,
            "publication receipt requires a full Git commit")
    require(receipt.get("files") == publication_identity(), "published source/protocol hash mismatch")
    return receipt


def load_inputs(directory, historical_study_source=None):
    global study
    directory = Path(directory)
    require(digest(directory / "results.json") == ORIGINAL_RESULTS_SHA256,
            "original results artifact mismatch")
    require(digest(directory / "protocol.json") == ORIGINAL_PROTOCOL_SHA256,
            "original protocol artifact mismatch")
    original = json.loads((directory / "results.json").read_text())
    freeze = original["freeze"]
    selected_source = HERE / "shared_learning_study.py" if historical_study_source is None else historical_study_source
    study = load_historical_study(selected_source, freeze["sources"])
    require(freeze["protocol"] == study.PROTOCOL, "original training protocol changed")
    require(study.PROTOCOL["static_schedules"] == [list(s) for s in SCHEDULES], "static support changed")
    for key in ("cost_per_unit", "initialization_units", "controller_units", "decoder_units",
                "refinement_units", "hard_budget_units", "max_refinements"):
        require(study.PROTOCOL[key] == PROTOCOL[key], f"original {key} changed")
    require(study.PROTOCOL["eta_evaluation"] == PROTOCOL["eta"], "risk parameter changed")
    source_paths = {"shared_learning_study.py": Path(study.__file__),
                    "restricted_actor.py": study.PRIMITIVES / "restricted_actor.py",
                    "risk_kernel.py": study.PRIMITIVES / "risk_kernel.py"}
    for name, expected in freeze["sources"].items():
        require(digest(source_paths[name]) == expected, f"original source changed: {name}")
    data = study.dataset()
    require({name: data_digest(split) for name, split in data.items()} == freeze["data_hashes"],
            "original split bytes changed")
    require(len(data["validation"][0]) == PROTOCOL["validation_contexts"], "validation count changed")
    models = []
    expected_keys = [(seed, kind) for seed in (17, 71)
                     for kind in ("root_ce", "mean_conditional_ce", "risk_neutral")]
    require([(row["seed"], row["objective"]) for row in original["runs"]] == expected_keys,
            "frozen six-model family changed")
    for row in original["runs"]:
        path = directory / row["weights_file"]
        require(path.name == row["weights_file"], "weight filename must be local")
        require(digest(path) == row["weights_sha256"], f"weight artifact mismatch: {path.name}")
        with np.load(path, allow_pickle=False) as payload:
            require(payload.files == ["theta"], "unexpected weight fields")
            theta = payload["theta"].copy()
        require(theta.shape == (214,) and theta.dtype == np.float64 and np.isfinite(theta).all(),
                "invalid frozen parameter vector")
        require(hashlib.sha256(theta.tobytes()).hexdigest() == row["parameter_words_sha256"],
                "parameter bytes changed")
        theta.flags.writeable = False
        baseline = row["static_selection"]
        require(baseline["index"] in range(7) and
                baseline["schedule"] == list(SCHEDULES[baseline["index"]]), "invalid original baseline")
        models.append((row, theta))
    return original, models, data


def softmax(logits):
    mass = np.exp(logits - np.max(logits))
    return mass / math.fsum(mass)


def routes(p, x, candidate):
    """Return physical route law; no target/label is accepted by this interface."""
    h = np.tanh(x @ p["enc_w"] + p["enc_b"])
    if candidate < 7:
        schedule = SCHEDULES[candidate]
        for modality in schedule:
            h, _ = study.refine(p, x, h, modality)
        return [(1.0, h, schedule, 0)]

    def visit(hidden, schedule, counts, probability, calls):
        depth = len(schedule)
        if depth == 2:
            return [(probability, hidden, schedule, calls)]
        features = np.concatenate((hidden, [1.0 - depth / 2.0], counts / 2.0))
        logits = features @ p["act_w"] + p["act_b"]
        if candidate == 8:
            actions = [(int(np.argmax(logits)), 1.0)]
        else:
            actions = list(enumerate(softmax(logits)))
        result = []
        for action, mass in actions:
            # Every visited nonterminal controller is charged, including Emit.
            if action == 0:
                result.append((probability * mass, hidden, schedule, calls + 1))
            else:
                modality = action - 1
                next_h, _ = study.refine(p, x, hidden, modality)
                next_counts = counts.copy()
                next_counts[modality] += 1
                result.extend(visit(next_h, schedule + (modality,), next_counts,
                                    probability * mass, calls + 1))
        return result

    require(candidate in (7, 8), "candidate outside frozen support")
    return visit(h, (), np.zeros(2), 1.0, 0)


def physical_law(theta, x, target, candidate):
    p = study.views(theta)
    # Freeze route choices before targets enter the terminal scoring operation.
    route_law = routes(p, x, candidate)
    correct = (study.BITS == target).astype(float)
    both = correct.prod(axis=1)
    scores = 0.25 * correct.sum(axis=1) + 0.5 * both
    atoms = []
    for probability, h, schedule, calls in route_law:
        expected_calls = 0 if candidate < 7 else min(len(schedule) + 1, 2)
        require(calls == expected_calls, "controller invocation accounting mismatch")
        units = 1 + calls + 5 * len(schedule) + 2
        require(units <= 15, "hard work budget exceeded")
        output_mass = softmax(study.BITS @ (h @ p["head_w"] + p["head_b"]))
        for output, mass in enumerate(output_mass):
            atoms.append({"probability": float(probability * mass), "output_index": output,
                          "score": float(scores[output]), "both_correct": float(both[output]),
                          "accuracy_a": float(correct[output, 0]),
                          "accuracy_b": float(correct[output, 1]), "units": units,
                          "controller_calls": calls, "schedule": list(schedule)})
    require(all(atom["probability"] > 0 for atom in atoms), "nonpositive physical probability")
    require(abs(math.fsum(a["probability"] for a in atoms) - 1.0) < 1e-12,
            "physical law is not normalized")
    return atoms


def aggregate(laws):
    n = len(laws)
    require(n > 0, "empty context sample")
    eta, price = PROTOCOL["eta"], PROTOCOL["cost_per_unit"]
    z = [math.fsum(a["probability"] * math.exp(-eta * (a["score"] - price * a["units"]))
                   for a in law) for law in laws]
    conditional = [-math.log(value) / eta for value in z]
    root_ce = -math.log(math.fsum(z) / n) / eta
    atoms = [a for law in laws for a in law]
    lower = min(a["score"] - price * a["units"] for a in atoms)
    flattened = lower - math.log(math.fsum(
        a["probability"] / n * math.exp(-eta * (a["score"] - price * a["units"] - lower))
        for a in atoms)) / eta
    require(abs(flattened - root_ce) < 2e-12, "nested/flattened root CE mismatch")

    def mean(key):
        return math.fsum(a["probability"] * a[key] / n for a in atoms)

    result = dict(root_ce=root_ce, mean_conditional_ce=math.fsum(conditional) / n,
                  mean_net_reward=mean("score") - price * mean("units"),
                  joint_score=mean("score"), both_correct=mean("both_correct"),
                  accuracy_a=mean("accuracy_a"), accuracy_b=mean("accuracy_b"),
                  expected_units=mean("units"), expected_controller_calls=mean("controller_calls"),
                  max_units=max(a["units"] for a in atoms), worst_context_ce=min(conditional),
                  context_count=n, terminal_atoms=len(atoms), flattened_ce_error=abs(flattened - root_ce))
    return result, z


def evaluate(theta, data, candidate):
    laws = [physical_law(theta, x, y, candidate) for x, y in zip(*data)]
    metrics, z = aggregate(laws)
    return metrics, laws, z


def select(metrics):
    require(len(metrics) == 9, "all nine candidates are required")
    return min(range(9), key=lambda index: (-metrics[index]["root_ce"],
                                           metrics[index]["expected_units"], index))


def identity_without_scores(law):
    return [{key: atom[key] for key in ("probability", "output_index", "units",
                                       "controller_calls", "schedule")} for atom in law]


def structural_checks(models, data):
    """Only original training contexts and artificial accounting fixtures; no confirm data."""
    sample = tuple(array[:2] for array in data["train"])
    comparisons = []
    for row, theta in models:
        require(row["static_selection"]["index"] in [c["index"] for c in CANDIDATES],
                "original selected baseline absent from candidate family")
        for candidate in range(9):
            measured, laws, _ = evaluate(theta, sample, candidate)
            if candidate < 8:
                original = study.metrics(theta, sample, None if candidate == 7 else SCHEDULES[candidate])
                error = max(abs(measured[key] - original[key]) for key in original)
                require(error < 3e-12, "independent physical enumeration disagrees with frozen evaluator")
                comparisons.append(error)
            flipped = [physical_law(theta, x, 1.0 - y, candidate) for x, y in zip(*sample)]
            require([identity_without_scores(law) for law in laws] ==
                    [identity_without_scores(law) for law in flipped], "labels changed physical control law")

    fixture = models[0][1].copy()
    p = study.views(fixture)
    p["act_w"][:] = 0.0
    p["act_b"][:] = [1.0, 0.0, 0.0]
    immediate, dynamic_laws, _ = evaluate(fixture, sample, 8)
    static, static_laws, _ = evaluate(fixture, sample, 0)
    for dynamic, baseline in zip(dynamic_laws, static_laws):
        for actual, expected in zip(dynamic, baseline):
            require(actual["probability"] == expected["probability"] and
                    actual["output_index"] == expected["output_index"] and
                    actual["score"] == expected["score"], "immediate Emit output law changed")
            require(actual["units"] == expected["units"] + 1 == 4 and
                    actual["controller_calls"] == 1, "immediate Emit controller was not paid")
    for key in ("root_ce", "mean_conditional_ce", "mean_net_reward"):
        require(abs(immediate[key] - static[key] + 0.012) < 2e-12,
                "identical-law dynamic Emit must lose exactly 0.012")
    p["act_b"][:] = [0.0, 1.0, 0.0]
    longest, laws, _ = evaluate(fixture, sample, 8)
    require(all(a["units"] == 15 and a["controller_calls"] == 2 and a["schedule"] == [0, 0]
                for law in laws for a in law), "two-refinement work accounting mismatch")
    p["act_b"][:] = [0.0, -3.0, 0.0]
    p["act_w"][8, 1] = 4.0
    once, laws, _ = evaluate(fixture, sample, 8)
    require(all(a["units"] == 10 and a["controller_calls"] == 2 and a["schedule"] == [0]
                for law in laws for a in law), "one-refinement work accounting mismatch")
    ties = [{"root_ce": 0.0, "expected_units": 15.0} for _ in CANDIDATES]
    ties[4]["expected_units"] = ties[5]["expected_units"] = 3.0
    require(select(ties) == 4, "tie work/index order changed")
    ties[8]["root_ce"] = np.nextafter(0.0, 1.0).item()
    require(select(ties) == 8, "selection uses rounded or approximate ties")
    return {"passed": True, "source_identity": publication_identity(), "models_checked": len(models),
            "data_used": "first two original training contexts only; confirmation not generated",
            "old_evaluator_max_abs_error": max(comparisons),
            "immediate_emit_root_ce_difference": immediate["root_ce"] - static["root_ce"],
            "argmax_fixture_units": [immediate["max_units"], once["max_units"], longest["max_units"]],
            "checks": ["all frozen artifacts", "baseline inclusion", "physical law normalization",
                       "same old stochastic/static law", "labels do not alter routes or output law",
                       "controller payments 4/10/15", "static identical-law delta -0.012",
                       "exact CE/work/index ties"]}


def confirmation_data():
    rng = np.random.default_rng(PROTOCOL["confirm_seed"])
    x = rng.uniform(-1, 1, (PROTOCOL["confirm_contexts"], 4))
    margin = np.column_stack((x[:, 0] + 0.75 * x[:, 1] * x[:, 2],
                              x[:, 1] - 0.75 * x[:, 0] * x[:, 3]))
    return x, (margin >= 0).astype(float)


def record_laws(handle, model, split, candidate, laws, z):
    for context_index, (law, exp_return) in enumerate(zip(laws, z)):
        handle.write(json.dumps({"model": model, "split": split, "candidate": candidate,
                                 "context_index": context_index,
                                 "conditional_exp_negative_return": exp_return, "atoms": law},
                                sort_keys=True, allow_nan=False) + "\n")


def confirm(models, original_data, output, receipt):
    started = time.monotonic()
    selections = []
    with gzip.open(output / "candidate_laws.jsonl.gz", "wt", encoding="utf-8") as handle:
        for row, theta in models:
            model = f"seed{row['seed']}_{row['objective']}"
            metrics = []
            for candidate in range(9):
                measured, laws, z = evaluate(theta, original_data["validation"], candidate)
                metrics.append(measured)
                record_laws(handle, model, "validation", candidate, laws, z)
            baseline = row["static_selection"]["index"]
            for index in range(7):
                require(abs(metrics[index]["root_ce"] - row["static_validation"][index]["root_ce"]) < 3e-12,
                        "recomputed static validation CE differs from original record")
            require(abs(metrics[7]["root_ce"] - row["dynamic"]["validation"]["root_ce"]) < 3e-12,
                    "recomputed stochastic validation CE differs from original record")
            chosen = select(metrics)
            require(metrics[chosen]["root_ce"] >= metrics[baseline]["root_ce"],
                    "included baseline was not selectable")
            selections.append({"model": model, "seed": row["seed"], "objective": row["objective"],
                               "selected_index": chosen, "selected_candidate": CANDIDATES[chosen],
                               "original_static_baseline": row["static_selection"],
                               "weight_sha256": row["weights_sha256"], "validation": metrics})

        # Persist the complete empirical selection before creating the new sample.
        selection_path = output / "validation_selection.json"
        write_json(selection_path, {"protocol": PROTOCOL, "publication": receipt,
                                   "validation_hash": data_digest(original_data["validation"]),
                                   "runs": selections})
        selection_hash = digest(selection_path)
        new_data = confirmation_data()
        old_rows = {tuple(x) for split in original_data.values() for x in split[0]}
        require(not any(tuple(x) in old_rows for x in new_data[0]), "confirmation overlaps old contexts")
        np.savez(output / "confirmation_data.npz", x=new_data[0], y=new_data[1])
        results = []
        for (row, theta), selected in zip(models, selections):
            metrics = []
            for candidate in range(9):
                measured, laws, z = evaluate(theta, new_data, candidate)
                metrics.append(measured)
                record_laws(handle, selected["model"], "confirmation", candidate, laws, z)
            chosen = selected["selected_index"]
            baseline = selected["original_static_baseline"]["index"]
            results.append({"model": selected["model"], "selected_index": chosen,
                            "selected_candidate": CANDIDATES[chosen], "original_static_baseline_index": baseline,
                            "confirmation": metrics,
                            "each_candidate_minus_original_static_root_ce": [
                                metric["root_ce"] - metrics[baseline]["root_ce"] for metric in metrics],
                            "selected_minus_original_static_root_ce": metrics[chosen]["root_ce"] - metrics[baseline]["root_ce"],
                            "selected_minus_original_static_expected_units": metrics[chosen]["expected_units"] - metrics[baseline]["expected_units"]})
    require(digest(selection_path) == selection_hash, "selection changed during confirmation")
    payload = {"protocol": PROTOCOL, "publication": receipt, "runs": results,
               "validation_selection_sha256": selection_hash, "confirm_data_sha256": data_digest(new_data),
               "original_results_sha256": ORIGINAL_RESULTS_SHA256,
               "source_identity": publication_identity(), "wall_seconds": time.monotonic() - started,
               "python": platform.python_version(), "numpy": np.__version__,
               "limitations": ["old validation is reused empirical selection, not an independent acceptance guarantee",
                               "confirmation is never used to reselect modes",
                               "argmax actor logits are not oracle optimal action values",
                               "finite binary outputs and abstract work costs; no natural-media or hardware claim",
                               "all values are point estimates; no statistical adoption claim"]}
    write_json(output / "confirmation_results.json", payload)
    return payload


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("check", "confirm"))
    parser.add_argument("--weights-dir", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--publication-receipt", type=Path)
    parser.add_argument("--historical-study-source", type=Path,
                        help="original receipt-matched study file in its retained source layout")
    args = parser.parse_args()
    receipt = verify_publication(args.publication_receipt) if args.mode == "confirm" else None
    require(not args.output_dir.exists() or not any(args.output_dir.iterdir()),
            "output directory must be new or empty; prior results are never overwritten")
    original, models, data = load_inputs(args.weights_dir, args.historical_study_source)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    write_json(args.output_dir / "frozen_inputs.json", {
        "protocol": PROTOCOL, "publication": receipt, "source_identity": publication_identity(),
        "original_study_source": {"path": study.__file__, "sha256": digest(study.__file__),
                                  "explicit_historical_source": args.historical_study_source is not None},
        "original_freeze": original["freeze"], "original_results_sha256": ORIGINAL_RESULTS_SHA256,
        "weights": [{key: row[key] for key in ("seed", "objective", "weights_file", "weights_sha256",
                                               "parameter_words_sha256")} for row, _ in models]})
    if args.mode == "check":
        result = structural_checks(models, data)
        write_json(args.output_dir / "structural_checks.json", result)
        print(json.dumps(result, indent=2, allow_nan=False))
    else:
        result = confirm(models, data, args.output_dir, receipt)
        print(json.dumps({"output_dir": str(args.output_dir), "confirm_data_sha256": result["confirm_data_sha256"],
                          "runs": [{key: row[key] for key in ("model", "selected_index", "original_static_baseline_index",
                                                               "selected_minus_original_static_root_ce")} for row in result["runs"]]},
                         indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
