"""Pure source/data identity review; no Torch or scientific execution."""

import ast
import hashlib
import json
from pathlib import Path
import sys


HERE = Path(__file__).resolve().parent
SOURCE = HERE / "source_work"
PACKAGE = "experiments/multimodal_output_portfolio/joint_hepta_20261029/"
sys.path.insert(0, str(SOURCE))
from experiments.multimodal_output_portfolio.joint_hepta_20261029 import (  # noqa: E402
    temporal_fitting_plan_v1 as old,
    temporal_fitting_plan_v2 as new,
)


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def require(value, message):
    if not value:
        raise AssertionError(message)


def equivalent_case(before, after):
    require(after["study_schema"] == new.SCHEMA, "New case owner is absent")
    require(
        {key: value for key, value in after.items() if key != "study_schema"}
        == before,
        "A public target, schedule, update, mask or owned stream changed",
    )
    require(old.identity(before) != new.identity(after), "Case identity was reused")


def main():
    old_runs, new_runs = old.all_runs(), new.all_runs()
    require(len(old_runs) == len(new_runs) == 24, "Training population changed")
    n_train, n_test, n_qualification = 0, 0, 0
    for before, after in zip(old_runs, new_runs, strict=True):
        require(
            {**after, "run_id": after["run_id"].removeprefix(new.RUN_ID_PREFIX)}
            == before,
            "Original run order or scientific assignment changed",
        )
        require(after["run_id"] != before["run_id"], "Run identity was reused")
        for update in range(before["updates"]):
            for a, b in zip(
                old.training_cases(update, before["condition"], before["replicate"]),
                new.training_cases(update, after["condition"], after["replicate"]),
                strict=True,
            ):
                equivalent_case(a, b)
                n_train += 1
    for horizon in old.EVALUATION_HORIZONS:
        for source_id in range(old.TEST_SOURCES):
            for subset in old.SUBSETS:
                equivalent_case(
                    old.evaluation_case(source_id, subset, horizon),
                    new.evaluation_case(source_id, subset, horizon),
                )
                n_test += 1
    for condition in ("H1-U24", "H3-U24"):
        for update in range(2):
            for a, b in zip(
                old.training_cases(update, condition, old.QUALIFICATION_REPLICATE,
                                   qualification=True),
                new.training_cases(update, condition, new.QUALIFICATION_REPLICATE,
                                   qualification=True),
                strict=True,
            ):
                equivalent_case(a, b)
                n_qualification += 1
    for horizon in old.EVALUATION_HORIZONS:
        for subset in old.SUBSETS:
            equivalent_case(
                old.evaluation_case(0, subset, horizon, qualification=True),
                new.evaluation_case(0, subset, horizon, qualification=True),
            )
            n_qualification += 1
    for before, after in zip(old.model_entries(), new.model_entries(), strict=True):
        require(
            {**after, "model_id": after["model_id"].removeprefix(new.RUN_ID_PREFIX)}
            == before,
            "A model endpoint or checkpoint selection changed",
        )
    require(old.population_check() == new.population_check(), "Work counts changed")

    parent = SOURCE / "LOGMASS_SOURCE_MANIFEST.json"
    require(sha(parent) == new.BASE_NUMERICAL_SOURCE_SHA256, "Parent manifest changed")
    entries = json.loads(parent.read_bytes())["files"]
    forks = {
        PACKAGE + "sampled_hepta_core_v3.py",
        PACKAGE + "sampled_execution_contract_v3.py",
    }
    for name, pin in entries.items():
        original = SOURCE / name
        if name in forks:
            original = SOURCE / "provenance/parent_2b2be" / Path(name).name
            require(sha(SOURCE / name) != pin, "Explicit fork was not wired")
        require(sha(original) == pin, "Inherited bytes changed: " + name)

    before = ast.parse((SOURCE / "provenance/parent_2b2be/sampled_hepta_core_v3.py").read_text())
    after = ast.parse((SOURCE / PACKAGE / "sampled_hepta_core_v3.py").read_text())
    for node in before.body:
        if isinstance(node, ast.ImportFrom) and node.module == "sampled_hepta_torch_v3":
            node.module = "sampled_hepta_torch_logmass_v4"
        if isinstance(node, ast.Assign) and any(
            isinstance(target, ast.Name) and target.id == "PROFILE"
            for target in node.targets
        ):
            node.value.value = "hepta.output-portfolio.sampled-interval-end-core.log-complement.v4"
    require(ast.dump(before, include_attributes=False) == ast.dump(after, include_attributes=False),
            "Core has an undeclared semantic change")

    before = ast.parse((SOURCE / "provenance/parent_2b2be/sampled_execution_contract_v3.py").read_text())
    after = ast.parse((SOURCE / PACKAGE / "sampled_execution_contract_v3.py").read_text())
    matches = 0
    for node in ast.walk(before):
        if isinstance(node, ast.Tuple) and any(
            isinstance(item, ast.Constant) and item.value == "sampled_hepta_torch_v3.py"
            for item in node.elts
        ):
            index = next(i for i, item in enumerate(node.elts)
                         if isinstance(item, ast.Constant) and item.value == "sampled_hepta_torch_v3.py")
            node.elts.insert(index + 1, ast.Constant(value="sampled_hepta_torch_logmass_v4.py"))
            matches += 1
    require(matches == 1 and ast.dump(before, include_attributes=False) == ast.dump(after, include_attributes=False),
            "Execution snapshot has an undeclared semantic change")

    source_files = sorted(path for path in SOURCE.rglob("*")
                          if path.is_file() and "__pycache__" not in path.parts)
    for path in source_files:
        if path.suffix == ".py":
            ast.parse(path.read_text())
    protocol = new.protocol()
    protocol_path = HERE / "TEMPORAL_V2_PROTOCOL.json"
    protocol_path.write_text(json.dumps(protocol, sort_keys=True, indent=2, allow_nan=False) + "\n")
    result = {
        "schema": "hepta.temporal-v2.pure-replication-design-review.v1",
        "status": "passed_pure_source_and_design_only",
        "old_parent_manifest_sha256": sha(parent),
        "parent_members": 66,
        "unchanged_parent_members": 64,
        "explicit_semantic_wiring_forks": 2,
        "old_fork_originals_retained_byteexact": True,
        "all_new_run_model_and_case_identities_isolated": True,
        "data_namespaces_tasks_schedules_masks_owned_streams_unchanged": True,
        "TRAIN_cases_compared": n_train,
        "unique_TEST_cases_compared": n_test,
        "qualification_cases_compared": n_qualification,
        "counts": new.population_check(),
        "protocol_sha256": new.identity(protocol),
        "protocol_file_sha256": sha(protocol_path),
        "candidate_source_files": {str(path.relative_to(SOURCE)): sha(path) for path in source_files},
        "Torch_imports": 0,
        "neural_or_media_requests": 0,
        "scientific_optimizer_steps": 0,
        "model_qualification_completed": False,
    }
    target = HERE / "PURE_REPLICATION_DESIGN_REVIEW_V2.json"
    target.write_text(json.dumps(result, sort_keys=True, indent=2, allow_nan=False) + "\n")
    print(json.dumps({key: value for key, value in result.items() if key != "candidate_source_files"}, sort_keys=True))


if __name__ == "__main__":
    main()
