"""Replay already-exposed source credit to diagnose alpha-memory coverage.

No new oracle call, model forward, calibration fit or confirmation sample is
created here. The complete original artifact is checked before fitting counts.
"""

import argparse
import hashlib
import json
from pathlib import Path
import tarfile
import time

from .model_protocol import canonical, digest, file_sha
from .software_alpha import observation_contract
from .software_memory_audit import measure, validate_outcome
from .software_memory_evaluate import read_frozen
from .software_memory_policy import exact_observation, select
from .software_mixed_cases import mixed_cases
from .software_tasks import SPLIT_SEEDS
from .source_key_memory import REPRESENTATIONS, SourceKeyMemory


PARENT_ARCHIVE_SHA = "814a1b2ae93bf4100d3294e04266fb41d1df12b8252a71173c19130329676023"
PARENT_PROTOCOL_SHA = "66aa78b78fd564e325b55cfbf1fade71a760a3d34c03033a937747b6eebc52bc"


def rows(path):
    return [json.loads(line) for line in Path(path).read_text().splitlines()]


def source_replay(root):
    if file_sha(root/"memory_evidence.tar.gz") != PARENT_ARCHIVE_SHA:
        raise ValueError("exact original Kaggle v1 archive required")
    extracted = root/"extracted"
    files = []
    with tarfile.open(root/"memory_evidence.tar.gz", "r:gz") as archive:
        for member in archive.getmembers():
            name = Path(member.name)
            if name.is_absolute() or ".." in name.parts or not member.isfile():
                raise ValueError("bounded original regular-file archive required")
            path = extracted/name
            if path.is_symlink() or not path.resolve().is_relative_to(extracted.resolve()):
                raise ValueError("original extracted file escapes its root")
            data = archive.extractfile(member).read()
            if path.read_bytes() != data:
                raise ValueError("extracted source or observation differs from original bytes")
            files.append(dict(path=str(name), bytes=len(data), sha256=hashlib.sha256(data).hexdigest()))
    plan = json.loads((extracted/"confirmation/plan.json").read_text())
    for name, expected in plan["source_sha256"].items():
        if Path(name).name != name or file_sha(Path(__file__).with_name(name)) != expected:
            raise ValueError("original replay consumer source changed")
    return files, extracted


def decision_core(selection):
    fields = ("score", "known", "conflicts", "observed_program_labels", "observed_source_groups")
    return dict(selected_index=selection["selected_index"], eligible=selection["eligible"],
        forecasts=[{field: row[field] for field in fields} for row in selection["forecasts"]])


def run(original, output):
    original, output = Path(original), Path(output)
    output.mkdir(parents=True, exist_ok=False)
    started, cpu = time.perf_counter_ns(), time.process_time_ns()
    files, root = source_replay(original)
    protocol, parent, ordinary = read_frozen(root/"frozen", PARENT_PROTOCOL_SHA)
    memories = {mode: SourceKeyMemory(mode) for mode in REPRESENTATIONS}
    feedback = rows(root/"frozen/ORIGINAL_FEEDBACK.jsonl")
    training = []
    for item in feedback:
        validate_outcome(item["case"], item["outcome"])
        if observation_contract(item["outcome"])["status"] != "OBSERVED_IN_CONTRACT":
            raise ValueError("original training/development observation outside alpha contract")
        if item["case"]["split"] == "train":
            training.append(exact_observation(item["case"], item["outcome"]))
    for memory in memories.values():
        for row in training:
            memory.observe(row)
    if memories["identity"].counts != ordinary["binding_guarded"].counts:
        raise ValueError("identity control differs from original count learner")
    development = {row["pair_id"]: row for row in json.loads(
        (root/"frozen/DEVELOPMENT_SELECTIONS.json").read_text())["binding_guarded"]}
    calibration_equivalence = []
    for item in mixed_cases(SPLIT_SEEDS["development"], 2, 16, "development"):
        expected = decision_core(development[item["pair_id"]]["selection"])
        for mode, memory in memories.items():
            observed = decision_core(select(memory, item["cases"]))
            calibration_equivalence.append(dict(pair_id=item["pair_id"], mode=mode, equal=observed == expected))
    if not all(row["equal"] for row in calibration_equivalence):
        raise ValueError("alpha changed original selected calibration examples; reuse is not valid")
    checkpoint = dict(schema="hepta.alpha-memory-development-checkpoint.v1",
        memories={mode: memory.snapshot() for mode, memory in memories.items()},
        calibration=parent["calibration"]["binding_guarded"],
        prior=parent["calibration_receipts"]["binding_guarded"]["prior"],
        parent_checkpoint_sha256=protocol["checkpoint_sha256"], parent_protocol_sha256=PARENT_PROTOCOL_SHA,
        actual_original_train_programs=len(training), original_training_sha256=digest(training),
        calibration_reused_without_refit=True, authority=False, adoption_status="NO_ADOPTION")
    (output/"CHECKPOINT.json").write_text(canonical(checkpoint)+"\n")
    observations = rows(root/"confirmation/observations.jsonl")
    by_observation = {(row["pair_id"], row["candidate_index"]): row for row in observations}
    if len(by_observation) != len(observations):
        raise ValueError("original observations contain duplicate operation slots")
    for row in observations:
        if (validate_outcome(row["case"], row["outcome"]) is not row["goal_error"]
                or observation_contract(row["outcome"])["status"] != "OBSERVED_IN_CONTRACT"):
            raise ValueError("original execution truth or observation contract differs")
    decisions = rows(root/"confirmation/decisions.jsonl")
    populations, predictions = {}, []
    identity_exact = True
    for decision in decisions:
        items = [by_observation[(decision["pair_id"], index)] for index in range(2)]
        pair = [item["case"] for item in items]
        if [case["task_id"] for case in pair] != decision["task_ids"]:
            raise ValueError("original public selection order differs")
        collection = populations.setdefault(decision["population"], {mode: [] for mode in REPRESENTATIONS})
        for mode, memory in memories.items():
            selection = select(memory, pair, checkpoint["calibration"])
            if mode == "identity":
                old = decision["selections"]["binding_guarded"]
                identity_exact &= (decision_core(selection) == decision_core(old)
                    and selection["selected_risk"] == old["selected_risk"] and selection["decision"] == old["decision"])
            result = dict(pair_id=decision["pair_id"], source_group=decision["source_group"],
                context=pair[0]["public"]["context"], selection=selection,
                goal_error=items[selection["selected_index"]]["goal_error"])
            collection[mode].append(result)
            predictions.append(dict(population=decision["population"], mode=mode, **result))
    if not identity_exact:
        raise ValueError("identity controller differs from the original executed controller")
    with (output/"REPLAYED_PREDICTIONS.jsonl").open("x") as stream:
        for row in predictions:
            stream.write(canonical(row)+"\n")
    result = dict(schema="hepta.alpha-memory-exposed-development.v1", status="DEVELOPMENT_ONLY",
        archive_sha256=PARENT_ARCHIVE_SHA, original_members_verified=len(files),
        original_sources_verified=len(json.loads((root/"confirmation/plan.json").read_text())["source_sha256"]),
        source_sha256={path.name: file_sha(path) for path in Path(__file__).parent.glob("*.py")},
        identity_matches_original_controller=True, calibration_equivalence=calibration_equivalence,
        calibration_fits=0, memory_updates=len(training)*len(memories), unique_original_training_programs=len(training),
        actual_new_program_executions=0, actual_new_model_forwards=0, new_independent_samples=0,
        populations={name: {mode: measure(records, checkpoint["prior"]) for mode, records in modes.items()}
                     for name, modes in populations.items()},
        checkpoint_sha256=file_sha(output/"CHECKPOINT.json"), replay_predictions_sha256=file_sha(output/"REPLAYED_PREDICTIONS.jsonl"),
        wall_ns=time.perf_counter_ns()-started, cpu_ns=time.process_time_ns()-cpu,
        frozen_future_confirmation=False, adoption_status="NO_ADOPTION", seven_cell_superiority=False)
    (output/"RESULT.json").write_text(canonical(result)+"\n")
    (output/"ORIGINAL_MEMBERS.json").write_text(canonical(files)+"\n")
    print(canonical(dict(status=result["status"], wall_ns=result["wall_ns"], checkpoint_sha256=result["checkpoint_sha256"],
        populations={name: {mode: {key: row[key] for key in ("eligible_pairs", "proposed", "false_proposals", "unqualified_deferred")}
                           for mode, row in modes.items()} for name, modes in result["populations"].items()})))
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--original", required=True)
    parser.add_argument("--output", required=True)
    arguments = parser.parse_args()
    run(arguments.original, arguments.output)
