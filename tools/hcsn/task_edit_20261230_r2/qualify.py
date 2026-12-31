"""Pre-registered task edit: fit, calibrate once, freeze, then report held-out tasks."""
import argparse
from dataclasses import asdict
from datetime import datetime, timezone
import gzip
import hashlib
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import time
import uuid

import numpy as np
import scipy

from . import editing, model, tasks


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
OWN_FILES = ("model.py", "editing.py", "tasks.py", "qualify.py", "test_protocol.py",
             "PROTOCOL_ZH.md", "MATHEMATICS_ZH.md", "SOURCE_DEPENDENCIES.json")


def fingerprint():
    manifest = json.loads((HERE / "SOURCE_DEPENDENCIES.json").read_text())
    result = {}
    for item in manifest["files"]:
        path = ROOT / item["path"]
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        if digest != item["sha256"]:
            raise ValueError("Frozen dependency changed: " + item["path"])
        result[item["path"]] = digest
    for name in OWN_FILES:
        path = HERE / name
        result[str(path.relative_to(ROOT))] = hashlib.sha256(path.read_bytes()).hexdigest()
    return result


def write_json(path, value):
    raw = (json.dumps(value, indent=2, allow_nan=False) + "\n").encode()
    with Path(path).open("xb") as output:
        output.write(raw)
    return hashlib.sha256(raw).hexdigest()


def collect(split, cells, stream, *, fields=None, selection=None, directory=None):
    if split == "heldout" and (fields is None or selection is None or directory is None):
        raise ValueError("Held-out execution requires previously frozen fields and selection")
    seed_base, pair_count = tasks.SPLITS[split]
    scenarios = tasks.HELDOUT_SCENARIOS if split == "heldout" else tasks.BASE_SCENARIOS
    arrays = {name: [] for name in ("hcsn", "ewma", "labels", "kinds", "ids", "base_hcsn", "base_ewma")}
    records, forward_calls, cold_expected = [], 0, None
    for scenario_index, scenario in enumerate(scenarios):
        family_records = []
        for pair in range(pair_count):
            seed = seed_base + 100000 * scenario_index + pair
            for mirror in (1, -1):
                inputs, truth = tasks.episode(scenario, seed, mirror)
                bank = model.ObservationBank(cells)
                for observation in inputs:
                    bank.observe(observation)
                result = bank.terminal(ablate=split == "heldout")
                forward_calls += result["core_calls"]
                scores = dict(result["baselines"])
                scores["known_process_bayes"] = tasks.known_process_score(inputs[:, 0], scenario)
                if fields is not None:
                    for name, field in fields.items():
                        representation = name.split("_", 1)[0]
                        scores[name] = float(model.score(field, result[representation]))
                    for representation in ("hcsn", "ewma"):
                        selected = representation + "_" + selection[representation]["selected"]
                        scores[representation + "_selected"] = scores[selected]
                        for mode, positions in (("erase_fast", (0, 1)), ("erase_slow", (2, 3)),
                                                ("erase_both", (0, 1, 2, 3))):
                            if representation == "hcsn":
                                ablated = result["ablations"][mode]
                            else:
                                u = result["ewma"][:4].copy()
                                u[list(positions)] = 0.
                                ablated = model.features(u)
                            scores[representation + "_" + mode] = float(model.score(fields[selected], ablated))
                record = dict(split=split, scenario=scenario.name, kind=scenario.kind,
                    scenario_index=scenario_index, pair=pair, seed=seed, mirror=mirror,
                    row_id=2 * seed + int(mirror == -1), label=int(truth[-1]),
                    observations="".join("+" if x > 0 else "-" for x in inputs[:, 0]),
                    latent_evaluation_path="".join("+" if x > 0 else "-" for x in truth),
                    observation_input_f64le_sha256=tasks.input_hash(inputs),
                    distractor_f64le_sha256=tasks.input_hash(inputs[:, 1:]),
                    features={name: result[name].tolist() for name in ("hcsn", "ewma")},
                    scores={name: float(value) for name, value in scores.items()},
                    core_calls=result["core_calls"])
                if split == "heldout":
                    record["state_erasure_features"] = {name: value.tolist() for name, value in result["ablations"].items()}
                stream.write((editing.canonical_json(record) + "\n").encode())
                family_records.append(record)
                for representation in ("hcsn", "ewma"):
                    arrays[representation].append(result[representation])
                arrays["labels"].append(record["label"])
                arrays["kinds"].append(scenario.kind)
                arrays["ids"].append(record["row_id"])
                arrays["base_hcsn"].append(scores["hcsn_fast"])
                arrays["base_ewma"].append(scores["ewma_fast"])
                if split == "heldout" and scenario_index == 0 and pair == 0 and mirror == 1:
                    with (directory / "COLD_INPUTS.npy").open("xb") as handle:
                        np.save(handle, inputs, allow_pickle=False)
                    cold_expected = dict(
                        input_sha256=tasks.input_hash(inputs), features=result["hcsn"].tolist(),
                        selected_scores={r: scores[r + "_selected"] for r in ("hcsn", "ewma")},
                        states=result["states"], core_calls=2 * (len(inputs) + 1))
        records.append((scenario, family_records))
        print(json.dumps(dict(phase=split, scenario=scenario.name,
                              completed_pairs=pair_count, cumulative_core_calls=forward_calls)), flush=True)
    return {name: np.asarray(value) for name, value in arrays.items()}, records, forward_calls, cold_expected


def cold_run(directory, output_path):
    directory = Path(directory)
    selection = json.loads((directory / "SELECTION.json").read_text())
    raw = (directory / "FIELDS.npz").read_bytes()
    if hashlib.sha256(raw).hexdigest() != selection["field_archive_sha256"]:
        raise ValueError("Frozen field archive changed before cold consumption")
    fields = model.loads_fields(raw, selection["binding"])
    inputs = np.load(directory / "COLD_INPUTS.npy", allow_pickle=False)
    bank = model.ObservationBank(model.CLOCK.load_cells())
    for row in inputs:
        bank.observe(row)
    terminal = bank.terminal()
    result = dict(input_sha256=tasks.input_hash(inputs), features=terminal["hcsn"].tolist(),
                  selected_scores={r: float(model.score(fields[r + "_" + selection[r]["selected"]], terminal[r]))
                                   for r in ("hcsn", "ewma")},
                  states=terminal["states"], core_calls=terminal["core_calls"])
    write_json(output_path, result)


def main_run(output_directory, protocol_commit):
    if len(protocol_commit) != 40 or any(x not in "0123456789abcdef" for x in protocol_commit):
        raise ValueError("A full published protocol commit is required")
    directory = Path(output_directory)
    directory.mkdir(parents=True, exist_ok=False)
    started = time.monotonic()
    started_at = datetime.now(timezone.utc).isoformat()
    execution_id = str(uuid.uuid4())
    before = fingerprint()
    cells = model.CLOCK.load_cells()
    core_binding = {name: dict(model_id=cell.identity, core_id=cell.core_id, runtime=cell.runtime)
                    for name, cell in cells.items()}
    binding = dict(protocol_commit=protocol_commit, feature_contract=model.FEATURE_CONTRACT,
                   vocabulary_order=[-1, 1], reset="both published initial states per episode",
                   target="centered binary latent-terminal label score", cells=core_binding,
                   feature_source_sha256=before[str((HERE / "model.py").relative_to(ROOT))])
    event_path = directory / "EXECUTION.jsonl"
    def event(kind, **values):
        with event_path.open("a", encoding="utf-8") as handle:
            handle.write(editing.canonical_json(dict(event=kind, utc=datetime.now(timezone.utc).isoformat(),
                                                      execution_id=execution_id, **values)) + "\n")
    event("started", protocol_commit=protocol_commit, source_sha256=before, provider=os.environ.get("HCSN_EXECUTION_PROVIDER", "unspecified CPU"))
    with gzip.open(directory / "TRAIN_EPISODES.jsonl.gz", "xb") as stream:
        train, _, train_calls, _ = collect("train", cells, stream)
    with gzip.open(directory / "CALIBRATION_EPISODES.jsonl.gz", "xb") as stream:
        calibration, _, calibration_calls, _ = collect("calibration", cells, stream)
    fields, fitting, selection, geometry = {}, {}, {}, {}
    bank = model.ObservationBank(cells)
    for representation in ("hcsn", "ewma"):
        proposed, fit = editing.fit_candidates(train[representation], train["labels"], train["kinds"],
                                               train["ids"], bank.prior(representation), representation)
        fields.update({representation + "_" + name: field for name, field in proposed.items()})
        fitting[representation] = fit
        geometry[representation] = editing.retention_geometry(train[representation], train["kinds"])
        selection[representation] = editing.select_candidate(proposed,
            dict(design=calibration[representation], labels=calibration["labels"], kinds=calibration["kinds"]),
            calibration["base_" + representation])
    raw_fields = model.dumps_fields(fields, binding)
    with (directory / "FIELDS.npz").open("xb") as handle:
        handle.write(raw_fields)
    selection.update(binding=binding, field_archive_sha256=hashlib.sha256(raw_fields).hexdigest(),
                     holdout_started=False, train_calibration_ids_disjoint=not bool(
                         set(train["ids"]) & set(calibration["ids"])))
    selection_sha256 = write_json(directory / "SELECTION.json", selection)
    write_json(directory / "TRAINING.json", dict(fitting=fitting, geometry=geometry))
    frozen = json.loads((directory / "SELECTION.json").read_text())
    fields = model.loads_fields((directory / "FIELDS.npz").read_bytes(), frozen["binding"])
    event("selection_frozen", selection_sha256=selection_sha256,
          field_archive_sha256=selection["field_archive_sha256"],
          selected={name: selection[name]["selected"] for name in ("hcsn", "ewma")})
    with gzip.open(directory / "HELDOUT_EPISODES.jsonl.gz", "xb") as stream:
        heldout, grouped, heldout_calls, expected_cold = collect(
            "heldout", cells, stream, fields=fields, selection=frozen, directory=directory)
    summaries = {scenario.name: tasks.group_summary(records, index)
                 for index, (scenario, records) in enumerate(grouped)}
    task_admission = {}
    for representation in ("hcsn", "ewma"):
        chosen = representation + "_selected"
        changes = {name: values[chosen]["mean_paired_accuracy_change"] for name, values in summaries.items()}
        edited = frozen[representation]["selected"] != "prior"
        task_admission[representation] = dict(
            calibrated_edit_selected=edited, heldout_accuracy_changes=changes,
            iid_edit_gain_pass=changes["static_iid"] >= editing.MIN_EDIT_GAIN,
            iid_protected_budget_pass=min(changes[name] for name in ("markov_iid", "forced_iid")) >= -editing.MAX_PROTECTED_DROP,
            independent_family_edit_gain_pass=changes["static_long_shift"] >= editing.MIN_EDIT_GAIN,
            independent_family_protected_budget_pass=min(changes[name] for name in ("markov_high_hazard", "double_switch")) >= -editing.MAX_PROTECTED_DROP,
            deployment_adopted=False, statistical_population_noninferiority_claimed=False)
        task_admission[representation]["finite_panel_task_budget_pass"] = bool(edited and all(
            task_admission[representation][key] for key in ("iid_edit_gain_pass", "iid_protected_budget_pass",
                "independent_family_edit_gain_pass", "independent_family_protected_budget_pass")))
    cold_output = directory / "COLD_RESULT.json"
    cold = subprocess.run([sys.executable, "-B", "-m", "tools.hcsn.task_edit_20261230_r2.qualify",
                           "--cold-directory", str(directory), "--cold-output", str(cold_output)],
                          cwd=ROOT, capture_output=True, text=True, timeout=60, check=False)
    (directory / "COLD_STDOUT.log").write_text(cold.stdout)
    (directory / "COLD_STDERR.log").write_text(cold.stderr)
    if cold.returncode != 0:
        raise RuntimeError("Cold readout consumption failed; original logs retained")
    cold_actual = json.loads(cold_output.read_text())
    all_records = [row for _, rows in grouped for row in rows]
    expected_main_calls = 2 * (2 * 3 * 64 * 2 * 65
                              + 128 * 2 * sum(s.length + 1 for s in tasks.HELDOUT_SCENARIOS))
    expected_main_calls += 2 * len(all_records)
    checks = dict(
        source_bytes_unchanged=before == fingerprint(),
        source_protocol_selection_unchanged=hashlib.sha256((directory / "SELECTION.json").read_bytes()).hexdigest() == selection_sha256,
        all_split_row_ids_disjoint=(not bool(set(train["ids"]) & set(calibration["ids"]))
            and not bool((set(train["ids"]) | set(calibration["ids"])) & set(heldout["ids"]))),
        actual_core_call_count_matches_protocol=train_calls + calibration_calls + heldout_calls == expected_main_calls,
        f32_fields_cold_consumed=cold_actual == expected_cold,
        all_state_erasure_is_zero_score=all(row["scores"][r + "_erase_both"] == 0.
                                          for row in all_records for r in ("hcsn", "ewma")),
        all_state_erasure_is_balanced_chance=all(summary[r + "_erase_both"]["accuracy"] == .5
                                               for summary in summaries.values() for r in ("hcsn", "ewma")),
        reported_fields_are_finite=all(np.isfinite(value).all() for value in fields.values()))
    result = dict(schema="hepta.hcsn.task-edit-independent-tasks.v1", protocol_commit=protocol_commit,
        execution_id=execution_id, provider=os.environ.get("HCSN_EXECUTION_PROVIDER", "unspecified CPU"),
        started_at_utc=started_at, runtime_seconds=time.monotonic() - started,
        source_sha256=before, binding=binding, scenarios=[asdict(s) for s in tasks.HELDOUT_SCENARIOS],
        fitting=fitting, exact_protection_geometry=geometry, selection=frozen, task_admission=task_admission,
        heldout=summaries, checks=checks, mechanical_acceptance=all(checks.values()),
        core_calls=dict(training=train_calls, calibration=calibration_calls, heldout_and_erasures=heldout_calls,
                        cold_process=cold_actual["core_calls"], total=train_calls + calibration_calls + heldout_calls + cold_actual["core_calls"]),
        cold_process_returncode=cold.returncode,
        versions=dict(python=platform.python_version(), numpy=np.__version__, scipy=scipy.__version__),
        scope="Persistent F32 quadratic readout on authored continuous states, supplied labels and fixed synthetic tasks. No recurrent-core learning, universal knowledge writing, production adoption or SNN/Transformer advantage.")
    write_json(directory / "RESULTS.json", result)
    event("finished", mechanical_acceptance=result["mechanical_acceptance"],
          task_admission=task_admission, core_calls=result["core_calls"],
          source_bytes_unchanged=checks["source_bytes_unchanged"], runtime_seconds=result["runtime_seconds"])
    print(json.dumps(dict(execution_id=execution_id, mechanical_acceptance=result["mechanical_acceptance"],
                         task_admission=task_admission, core_calls=result["core_calls"],
                         runtime_seconds=result["runtime_seconds"]), indent=2), flush=True)
    return result["mechanical_acceptance"]


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--run", action="store_true")
    parser.add_argument("--protocol-commit")
    parser.add_argument("--output-directory")
    parser.add_argument("--cold-directory")
    parser.add_argument("--cold-output")
    args = parser.parse_args()
    if args.cold_directory is not None:
        if args.run or args.cold_output is None:
            parser.error("Cold consumption requires only its directory and output")
        cold_run(args.cold_directory, args.cold_output)
    else:
        if not args.run or not args.protocol_commit or not args.output_directory:
            parser.error("Explicit --run, --protocol-commit and new --output-directory required")
        raise SystemExit(0 if main_run(args.output_directory, args.protocol_commit) else 1)
