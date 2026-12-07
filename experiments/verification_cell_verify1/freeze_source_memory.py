"""Seal a new source-memory panel without refitting any learned parameter."""

import argparse
import json
from pathlib import Path
import shutil
import subprocess
import time

from .model_protocol import canonical, file_sha
from .source_memory_cold import load_checkpoint
from .source_memory_exposure import read_registry
from .software_source_checker import cost_protocol


def freeze(repository, parent, development, exposure, output):
    repository, parent, development, exposure, output = map(lambda p: Path(p).resolve(), (repository, parent, development, exposure, output))
    source = repository/"experiments/verification_cell_verify1"
    tracked = set(subprocess.run(["git", "ls-files", "experiments/verification_cell_verify1"], cwd=repository,
        capture_output=True, text=True, check=True).stdout.splitlines())
    files = sorted(source.glob("*.py"))
    if any(path.relative_to(repository).as_posix() not in tracked for path in files):
        raise ValueError("commit all execution source before sealing new populations")
    subprocess.run(["git", "diff", "--exit-code", "HEAD", "--", "experiments/verification_cell_verify1"],
        cwd=repository, capture_output=True, check=True)
    checkpoint, _ = load_checkpoint(development/"CHECKPOINT.json", file_sha(development/"CHECKPOINT.json"))
    result = json.loads((development/"RESULT.json").read_text())
    if (result["status"] != "DEVELOPMENT_ONLY" or result["checkpoint_sha256"] != file_sha(development/"CHECKPOINT.json")
            or file_sha(parent/"CHECKPOINT.json") != checkpoint["parent_checkpoint_sha256"]
            or result["archive_sha256"] != "814a1b2ae93bf4100d3294e04266fb41d1df12b8252a71173c19130329676023"):
        raise ValueError("exact independently audited development lineage required")
    output.mkdir(parents=True, exist_ok=False)
    for original, name in (("CHECKPOINT.json", "PARENT_CHECKPOINT.json"),
            ("ORIGINAL_FEEDBACK.jsonl", "ORIGINAL_FEEDBACK.jsonl"),
            ("DEVELOPMENT_SELECTIONS.json", "PARENT_DEVELOPMENT_SELECTIONS.json"),
            ("COLD_REQUEST.json", "COLD_REQUEST.json")):
        shutil.copyfile(parent/original, output/name)
    shutil.copyfile(development/"CHECKPOINT.json", output/"CHECKPOINT.json")
    read_registry(exposure)
    shutil.copyfile(exposure, output/"PRIOR_PUBLIC_IDS.json")
    (output/"SOURCE_CHECKER_PROTOCOL.json").write_text(canonical(cost_protocol())+"\n")
    protocol = dict(schema="hepta.alpha-memory-confirmation-protocol.v1",
        checkpoint_sha256=file_sha(output/"CHECKPOINT.json"),
        frozen_sha256={path.name: file_sha(path) for path in output.iterdir() if path.name != "CHECKPOINT.json"},
        source_sha256={path.name: file_sha(path) for path in files},
        source_git_commit=subprocess.run(["git", "rev-parse", "HEAD"], cwd=repository,
            capture_output=True, text=True, check=True).stdout.strip(),
        populations=[dict(name="source-memory-primary/978001", seed=978001, groups_per_family=10, slot_base=1280, renamed=False),
                     dict(name="source-memory-primary/978003", seed=978003, groups_per_family=10, slot_base=1408, renamed=False),
                     dict(name="source-memory-alpha/978009", seed=978009, groups_per_family=10, slot_base=1536, renamed=True)],
        include_declared_edges=True,
        planned=dict(source_groups=184, new_parameter_groups=180, exposed_edge_groups=4,
                     pairs=552, original_programs=736, program_executions=1472),
        maximum_study_seconds=300,
        gates=dict(minimum_eligible_pairs=90, minimum_eligible_groups=30, maximum_ece=.1,
            maximum_brier_excess=.02, minimum_renamed_coverage_gain_pairs=90,
            maximum_false_proposals=0, require_every_original_alpha_observation_in_contract=True),
        cost_design=dict(populations=["source-memory-primary/978003", "source-memory-alpha/978009"],
            source_group_indices=[0, 1], source_groups=24, pairs=72,
            schedule=["sha", "identity", "identity", "sha", "sha", "alpha", "alpha", "sha"],
            planned_maximum_program_executions=1152,
            selection="memory proposal first only when propose_candidate; otherwise same public-SHA order",
            oracle="new actual program subprocess for each attempted candidate; stop on independent success or exhaust both",
            baseline_pairing="each S-I-I-S / S-A-A-S comparison uses its own actual S blocks",
            scope="same finite source groups as prediction confirmation; repeats are not new independent samples"),
        fitting=dict(new_training_labels=0, new_calibration_fits=0, new_model_forwards=0,
            checkpoint_replayed_without_parameter_change=True),
        selection_before_new_outcomes=True, frozen_unix_ns=time.time_ns(),
        observations="positional finite JSON inputs and normal finite JSON observations; any out-of-contract row remains a HOLD",
        scope="ordinary representation and memory mechanism on declared templates, not seven-cell superiority or RSI",
        iid_claim=False, statistical_calibration_certificate=False, adoption_status="NO_ADOPTION")
    (output/"PROTOCOL.json").write_text(canonical(protocol)+"\n")
    return dict(protocol_sha256=file_sha(output/"PROTOCOL.json"), checkpoint_sha256=protocol["checkpoint_sha256"],
                source_git_commit=protocol["source_git_commit"], new_populations_generated=False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for name in ("repository", "parent", "development", "exposure", "output"):
        parser.add_argument("--"+name, required=True)
    arguments = parser.parse_args()
    print(canonical(freeze(arguments.repository, arguments.parent, arguments.development, arguments.exposure, arguments.output)))
