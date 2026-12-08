"""Pure-file contract for a separate, bounded dynamic-actor qualification.

No provider, Torch, generator or optimizer is imported here. A complete four
task scientific gate remains separate from original-provider ledger admission.
"""

import hashlib
import json
import os
from pathlib import Path, PurePosixPath


PROFILE = "hepta.dynamic-actor.root-success-independent-qualification.v1"
ACTOR_PROFILE = "hepta.proper-pair.dynamic-last-layer-actor-root.v1"
ESTIMATOR_PROFILE = "hepta.proper-pair.dynamic-last-layer-root-success.v1"
ANCESTORS = ("hepta-17-32", "ordinary-17-32", "hepta-29-32", "ordinary-29-32")
STUDY_SEEDS = dict(zip(ANCESTORS, range(2026120821, 2026120825), strict=True))
CASES = [[source, subset] for source in (0, 1) for subset in (1, 2, 8, 15)]
HORIZON, MAX_ROOTS = 3, 8
ESTIMATES = ({"index": 0, "ambient_grad_enabled": True}, {"index": 1, "ambient_grad_enabled": False})
BASE_SOURCE = "88a34c7a19a33822247e8279d18f667c84107774d0892f962fde89951ef5c433"
BASE_ARCHIVE = "794903b909a9e09e8f0893d42759dae2e10b1e2e09acf56111299cc0b1267f3d"
ANCESTOR_MANIFEST = "8c9886d38db879fe86a6904e1c19ba19f5ed604d5db89231ef9adf4d5277c9e0"
ENVIRONMENT = "7ac453e7d60281a7e9f9a085cff1c0be9e8ffcb0cc936ed4ed870830a0213e2d"
PROBE_FILE = "60fc3b68cb6d6e700d1952e09f675624f25d810ef23f87cd58baef125ab2ff13"
QUALIFIED = "dd1163b1081d53585dbd94505109ddad2a4e771c674019ce5043beddc86a868f"
QUALIFIED_LEDGER = "4e38cd601758b706633f44a570c7e61ae1b55842051d4dad7ba02e9b702e05b5"
QUALIFIED_SCIENCE = "dd0ba399f268f8b6e41f8308b5be6bd2a0ae443e168402338d9bbca99bc2348f"
LOCKED_MODULES = {
    "paired_global_objective_v1.py": "4886dbf2ca08d8cc6df071ed04e0206cc891882a1c335dd1e222e6092937d4b9",
    "paired_global_multiplier_v1.py": "e4daef2ccf1aaa1d7cc7dc967dbbcc395aaa6d2def0a00fbe0f45f4d55e18700",
    "root_success_paired_gradient_v1.py": "f1734a9aaae0de65b175a6b786e9f28f76a97ed607cc18a40655af9f432087d6",
    "dynamic_pair_actor_root_v1.py": "62575c1ec89a4206675c486f8b273edbcb0305450967520ec09b6b546418d33b",
    "dynamic_pair_root_success_v1.py": "13613cc79eb52512c4aed578ee3ef3d54244766dda6a8105359dfa2283821bb3",
    "dynamic_cycle_gradient_v1.py": "41f3b5283f02a97f64328079e561d59a9ac6b6eda44f51ef76a33d4e9f4b79e7",
    "dynamic_own_excluded_cycle_v1.py": "304dcd8a16cf8bdee97e9802a17bf0fc45d24955a3b3773efbe669c847608da0",
}
NEW_MODULES = ("dynamic_actor_qualification_contract_v1.py", "run_dynamic_actor_qualification_v1.py")
RESOURCES = {"provider_job_seconds": 600, "science_seconds": 480, "retention_reserve_seconds": 120,
    "complete_export_max_bytes": 128 * 2**20, "complete_export_max_files": 32,
    "archive_part_max_bytes": 8 * 2**20, "local_raw_archives_copies_max_bytes": 2 * 2**30,
    "dispatch_free_disk_min_bytes": 8 * 2**30, "one_logical_task_per_provider_job": True}


def require(value, message):
    if not value:
        raise ValueError(message)


def sha(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def identity(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()).hexdigest()


def fsync_directory(path):
    descriptor = os.open(Path(path), os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def write_json(path, value):
    with Path(path).open("x") as stream:
        json.dump(value, stream, indent=2, sort_keys=True, allow_nan=False); stream.write("\n")
        stream.flush(); os.fsync(stream.fileno())
    fsync_directory(Path(path).parent)
    return sha(path)


def regular(root, name):
    root, relative = Path(root).resolve(), PurePosixPath(name)
    require(type(name) is str and name and "\\" not in name and not relative.is_absolute()
            and ".." not in relative.parts and str(relative) == name and name != ".", "Unsafe relative path")
    path = root / relative
    require(path.is_file() and not path.is_symlink() and path.resolve().is_relative_to(root)
            and not any(p.is_symlink() for p in path.parents if p.is_relative_to(root)), "Missing or escaping file")
    return path


def read_pinned(path, pin):
    require(type(pin) is str and len(pin) == 64 and sha(path) == pin, "Pinned bytes changed")
    return json.loads(Path(path).read_bytes())


def inventory(root):
    root, files = Path(root).resolve(), {}
    def fail(error):
        raise error
    for directory, dirs, names in os.walk(root, onerror=fail, followlinks=False):
        require(not any((Path(directory) / n).is_symlink() for n in dirs + names), "Symlink in original tree")
        for name in names:
            path = Path(directory) / name
            require(path.is_file(), "Nonregular scientific member")
            files[path.relative_to(root).as_posix()] = {"sha256": sha(path), "bytes": path.stat().st_size}
    return dict(sorted(files.items()))


def root_counts(number):
    return {"data_draws": number, "source_constructor_calls": number, "encoded_initial_states": 2 * number,
        "generator_particles": 2 * number, "core_transitions": 6 * number, "actor_scored_decisions": 6 * number,
        "core_gradient_representation_calls": 0, "media_files": 8 * number, "optimizer_updates": 0}


def population():
    return {"ancestors": list(ANCESTORS), "logical_tasks": 4, "study_seeds": STUDY_SEEDS,
        "cases": CASES, "data_role": "QUALIFICATION", "estimates_per_ancestor": list(ESTIMATES),
        "horizon": HORIZON, "max_complete_roots_per_estimate": MAX_ROOTS, "root_stride": 8,
        "per_ancestor_root_range": [2, 16], "per_ancestor_maximum_counts": root_counts(16),
        "complete_profile_root_range": [8, 64], "complete_profile_maximum_counts": root_counts(64),
        "additional_native_replays": 0, "optimizer_updates": 0,
        "derived_gradients_per_estimate": ["original_root_success", "centered_cycle", "own_excluded_cycle"],
        "three_derived_gradients_share_the_same_original_roots": True}


def declared_plan(ancestor, estimate_index):
    seed = STUDY_SEEDS[ancestor]
    rows = []
    for attempt in range(MAX_ROOTS):
        root_index = 8 * estimate_index + attempt
        def owned(*parts):
            return int(identity([ACTOR_PROFILE, seed, root_index, *parts])[:16], 16) % 2**63
        streams = {"study_seed": seed, "root_index": root_index, "data_seed": owned("data"),
            "paths": [{"particle": j, **{kind + "_seed": owned(j, kind)
                       for kind in ("action", "core", "emission")}} for j in range(2)]}
        rows.append({"attempt": attempt, "root_index": root_index, "generation_streams": streams,
            "acceptance_seed": int(identity([ESTIMATOR_PROFILE, "acceptance", seed, estimate_index, attempt])[:16], 16)})
    return rows


def all_stream_seeds():
    seeds = []
    for ancestor in ANCESTORS:
        for estimate in ESTIMATES:
            for row in declared_plan(ancestor, estimate["index"]):
                streams = row["generation_streams"]
                seeds.extend((row["acceptance_seed"], streams["data_seed"]))
                seeds.extend(path[kind + "_seed"] for path in streams["paths"]
                             for kind in ("action", "core", "emission"))
    require(len(seeds) == len(set(seeds)) == 512, "Declared seeds collide; no adaptive replacement")
    return seeds


def task_rows(protocol_sha256):
    return [{"ancestor": ancestor, "mode": "ancestor", "runtime_profile": "kaggle-qiqian",
        "logical_task_id": identity({"protocol_sha256": protocol_sha256, "ancestor": ancestor}),
        "execution_key": f"ndu-dynamic-actor-88bf-{protocol_sha256[:12]}-{i:02d}"}
        for i, ancestor in enumerate(ANCESTORS)]


def read_protocol(path, pin):
    value = read_pinned(path, pin)
    require(value["schema"] == PROFILE and value["status"] == "sealed_before_scientific_execution",
            "A draft cannot execute or qualify science")
    require(value["population"] == population() and value["resources"] == RESOURCES,
            "Predeclared population or resource boundaries changed")
    require(value["runtime"]["profile"] == "kaggle-qiqian" and len(value["runtime"]["environment"]) == 18
            and identity(value["runtime"]["environment"]) == value["runtime"]["environment_sha256"] == ENVIRONMENT
            and value["runtime"]["probe_file_sha256"] == PROBE_FILE, "Actual numerical profile changed")
    require(value["parents"] == {"base_source_sha256": BASE_SOURCE, "base_archive_sha256": BASE_ARCHIVE,
        "ancestor_manifest_sha256": ANCESTOR_MANIFEST, "qualified_sha256": QUALIFIED,
        "qualified_ledger_sha256": QUALIFIED_LEDGER, "qualified_science_sha256": QUALIFIED_SCIENCE},
        "Immutable mathematical/model/qualification ancestry changed")
    require(set(value["source_files"]) == set(LOCKED_MODULES) | set(NEW_MODULES)
            and all(value["source_files"][n] == pin for n, pin in LOCKED_MODULES.items())
            and value["source_files"][Path(__file__).name] == sha(__file__), "Reviewed source changed")
    require(value["optimizer_updates"] == 0 and value["TRAIN_DEV_TEST_opened"] is False
            and value["automatic_scientific_retry"] is False
            and value["old_UNKNOWN_or_other_study_result_reused"] is False
            and value["generator_training_or_controller_benefit_claimed"] is False,
            "Qualification scope, retry or claim boundary changed")
    all_stream_seeds()
    return value


def verify_source(manifest_path, protocol):
    manifest_path = Path(manifest_path).resolve()
    manifest = read_pinned(manifest_path, protocol["source_manifest_sha256"])
    require(manifest["schema"] == PROFILE + ".source" and manifest["files"] == protocol["source_files"]
            and manifest_path.parent == Path(__file__).resolve().parent, "Code is outside sealed source")
    actual = inventory(manifest_path.parent)
    require(set(actual) == set(manifest["files"]) | {manifest_path.name}, "Undeclared/missing source member")
    require(all(actual[name]["sha256"] == pin for name, pin in manifest["files"].items()), "Source bytes changed")


def verify_inputs(root, protocol):
    root = Path(root).resolve()
    require(inventory(root) == protocol["input_files"], "Sealed input set or bytes changed")
    probe = read_pinned(regular(root, "KAGGLE_ENVIRONMENT_PROBE.json"), PROBE_FILE)
    require(probe["environment"] == protocol["runtime"]["environment"], "Actual probe environment differs")
    entries = read_pinned(regular(root, "CHECKPOINTS.json"), ANCESTOR_MANIFEST)["checkpoints"]
    require(entries == protocol["ancestor_inputs"] and [r["label"] for r in entries] == list(ANCESTORS), "Ancestors changed")
    gate = read_pinned(regular(root, "qualification/QUALIFIED.json"), QUALIFIED)
    read_pinned(regular(root, "qualification/OFFICIAL_ATTEMPTED_LEDGER.json"), QUALIFIED_LEDGER)
    read_pinned(regular(root, "qualification/SCIENTIFIC_FILES_QUALIFIED.json"), QUALIFIED_SCIENCE)
    require(gate["overall_execution_qualification"] is True and gate["original_scientific_attempts"] == 5
            and gate["official_attempted_ledger_sha256"] == QUALIFIED_LEDGER
            and gate["scientific_five_part_sha256"] == QUALIFIED_SCIENCE, "Prior objective qualification incomplete")


def seal_task(root, receipt):
    receipt["all_files_sha256"] = write_json(Path(root) / "ALL_FILES.json",
        {"schema": PROFILE + ".inventory", "files": inventory(root)})
    return write_json(Path(root) / "TASK.json", receipt)


def verify_task(root, pin, protocol, protocol_pin):
    """Verify retained science without importing a tensor library or model."""
    root = Path(root).resolve()
    task = read_pinned(root / "TASK.json", pin)
    require(task["schema"] == PROFILE + ".task" and task["status"] == "complete"
            and task["protocol_sha256"] == protocol_pin and task["source_manifest_sha256"] == protocol["source_manifest_sha256"]
            and task["environment"] == protocol["runtime"]["environment"] and task["environment_sha256"] == ENVIRONMENT,
            "Incomplete task or different source/runtime")
    declared = next(row for row in task_rows(protocol_pin) if row["ancestor"] == task["ancestor"])
    ancestor = next(row for row in protocol["ancestor_inputs"] if row["label"] == task["ancestor"])
    require(all(task[k] == v for k, v in declared.items()) and task["optimizer_updates"] == 0
            and task["base_source_sha256"] == BASE_SOURCE
            and task["ancestor_file_sha256"] == ancestor["file_sha256"]
            and task["ancestor_model_sha256"] == ancestor["model_sha256"]
            and task["TRAIN_DEV_TEST_opened"] is False and task["model_unchanged"] is True
            and task["global_torch_rng_before_sha256"] == task["global_torch_rng_after_sha256"], "Task scope differs")
    original = read_pinned(root / "ALL_FILES.json", task["all_files_sha256"])
    require(original["schema"] == PROFILE + ".inventory", "Wrong inventory")
    actual = inventory(root)
    require(set(actual) == set(original["files"]) | {"TASK.json", "ALL_FILES.json"}
            and all(actual[name] == row for name, row in original["files"].items())
            and not any(PurePosixPath(n).name == "FAILED.json" for n in actual), "Missing, changed or failed original prefix")
    qualification = read_pinned(regular(root, "QUALIFICATION.json"), task["qualification_sha256"])
    require(qualification["status"] == "qualified_recorded_interfaces" and qualification["model_before"] == qualification["model_after"]
            and len(qualification["estimates"]) == 2 and qualification["additional_native_calls"] == 0,
            "Incomplete recorded-interface qualification")
    roots = 0
    for declared_estimate, row in zip(ESTIMATES, qualification["estimates"], strict=True):
        index = declared_estimate["index"]
        require(row["estimate_index"] == index and row["ambient_grad_enabled"] == declared_estimate["ambient_grad_enabled"]
                and row["ambient_grad_mode_restored"] is True and row["recorded_gradient_matches_return"] is True
                and row["recorded_analytic_score_passed"] is True
                and row["postprocess"]["three_same_root_gradients_correlated"] is True
                and row["postprocess"]["original_success_gradient_matches_native_wrapper"] is True
                and row["postprocess"]["new_model_calls"] == row["postprocess"]["new_generator_particles"] == 0,
                "Missing ordinary/no-grad or full same-root gradient check")
        directory = root / f"ESTIMATE-{index:02d}"
        estimate = read_pinned(directory / "RESULT.json", row["result_sha256"])
        claim = json.loads((directory / "CLAIM.json").read_bytes())
        for filename, item in (("RECORDED_POSTPROCESS_INPUTS.pt", row["postprocess"]["inputs_packet"]),
                               ("SAME_ROOT_GRADIENTS.pt", row["postprocess"]["gradients_packet"])):
            path = regular(directory, filename)
            require(sha(path) == item["file_sha256"] and path.stat().st_size == item["bytes"], "Postprocess packet changed")
        require(claim["plan"] == declared_plan(task["ancestor"], index) and claim["estimate_index"] == index
                and claim["study_seed"] == STUDY_SEEDS[task["ancestor"]]
                and estimate["status"] == "complete_declared_capped_actor_estimator"
                and estimate["horizon"] == HORIZON and estimate["max_roots"] == MAX_ROOTS,
                "The original estimate identity changed")
        n = estimate["completed_root_queries"]
        accepted = estimate["accepted_attempt"]
        require(type(n) is int and 1 <= n <= MAX_ROOTS and len(estimate["roots"]) == n
                and ((accepted is None and n == MAX_ROOTS) or (type(accepted) is int and accepted == n - 1))
                and estimate["declared_cap_zero_gradient"] == (accepted is None)
                and estimate["actual_counts"] == root_counts(n), "Incorrect stopped population or cap convention")
        for j, item in enumerate(estimate["roots"]):
            require(item["attempt"] == j and item["root_index"] == 8 * index + j
                    and item["accepted"] == (accepted == j) and item["counts"] == root_counts(1), "Incomplete root sequence")
            pair = read_pinned(directory / f"ROOT-{j:02d}/PAIR/RESULT.json", item["pair_result_sha256"])
            require(pair["plan"] == claim["plan"][j]["generation_streams"] and pair["horizon"] == HORIZON
                    and pair["counts"] == root_counts(1) and pair["canonical_X"] == item["canonical_X"], "Pair differs")
        roots += n
    require(task["completed_root_queries"] == qualification["completed_root_queries"] == roots
            and task["counts"] == root_counts(roots), "Actual root totals differ")
    for name in ("image.png", "audio.wav", "video.apng", "text.txt"):
        require(sum(PurePosixPath(n).name == name for n in actual) == 2 * roots, "Retained media count differs")
    require(sum(PurePosixPath(n).match("STEP-*-TRACE.pt") for n in actual) == 6 * roots
            and sum(PurePosixPath(n).match("STEP-*-POLICY.pt") for n in actual) == 6 * roots,
            "Retained native/actor-decision population differs")
    return task


def collect_profile(protocol_path, protocol_pin, tasks, output):
    protocol = read_protocol(protocol_path, protocol_pin)
    require(len(tasks) == 4, "All four new original ancestors are required")
    rows = [verify_task(row["directory"], row["task_sha256"], protocol, protocol_pin) for row in tasks]
    require({r["ancestor"] for r in rows} == set(ANCESTORS)
            and len({r["logical_task_id"] for r in rows}) == len({r["execution_key"] for r in rows}) == 4,
            "Repeated/missing/substituted task")
    roots = sum(r["completed_root_queries"] for r in rows)
    root = Path(output).resolve()
    require(all(not root.is_relative_to(Path(r["directory"]).resolve()) for r in tasks), "Collector would alter originals")
    root.mkdir(parents=True, exist_ok=False)
    result = {"schema": PROFILE + ".scientific-files", "status": "qualified_pending_original_provider_ledger",
        "protocol_sha256": protocol_pin, "source_manifest_sha256": protocol["source_manifest_sha256"],
        "environment_sha256": ENVIRONMENT, "tasks": tasks, "completed_root_queries": roots, "counts": root_counts(roots),
        "optimizer_updates": 0, "TRAIN_DEV_TEST_opened": False, "overall_execution_qualification": False,
        "original_provider_ledger_verified_here": False, "native_unbiasedness_or_training_benefit_claimed": False,
        "collector_imported_Torch_or_executed_model": False, "collector_source_sha256": sha(__file__)}
    write_json(root / "SCIENTIFIC_FILES_QUALIFIED.json", result)
    return result
