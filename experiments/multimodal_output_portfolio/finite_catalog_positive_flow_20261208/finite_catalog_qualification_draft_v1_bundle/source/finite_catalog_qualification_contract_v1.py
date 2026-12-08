"""Pure-file admission for a separate positive-flow native catalog study.

No Torch, provider, random draw or model is imported. Full original files and
the separately admitted original-provider ledger are both required. A cap is
a declared biased estimator event, never a reason to replace a sample.
"""
from collections import Counter
from fractions import Fraction
import hashlib
import json
import math
import os
from pathlib import Path, PurePosixPath


PROFILE = "hepta.finite-catalog.global-positive-flow-native-qualification.v1"
CATALOG_PROFILE = "hepta.finite-catalog.actual-typed-public-posterior.v1"
NATIVE_PROFILE = "hepta.finite-catalog.native-single-output-positive-flow-callbacks.v1"
ESTIMATE_PROFILE = "hepta.finite-catalog.recorded-native-oracle-qualification.v1"
ANCESTORS = ("hepta-17-32", "ordinary-17-32", "hepta-29-32", "ordinary-29-32")
STUDY_SEEDS = dict(zip(ANCESTORS, range(2026120851, 2026120855), strict=True))
CASES = [[source, subset] for source in range(16) for subset in range(1, 16)]
HORIZON, PRIMITIVE_CAP = 2, 64
ESTIMATES = ({"index": 0, "ambient_grad_enabled": True}, {"index": 1, "ambient_grad_enabled": False})
BASE_SOURCE = "88a34c7a19a33822247e8279d18f667c84107774d0892f962fde89951ef5c433"
BASE_ARCHIVE = "794903b909a9e09e8f0893d42759dae2e10b1e2e09acf56111299cc0b1267f3d"
ANCESTOR_MANIFEST = "8c9886d38db879fe86a6904e1c19ba19f5ed604d5db89231ef9adf4d5277c9e0"
PUBLIC_SOURCES = "216b5e3c513b5d46a6b14284bb675e731a1c9443102355d21bc071783f26d147"
ENVIRONMENT = "7ac453e7d60281a7e9f9a085cff1c0be9e8ffcb0cc936ed4ed870830a0213e2d"
PROBE_FILE = "60fc3b68cb6d6e700d1952e09f675624f25d810ef23f87cd58baef125ab2ff13"
LOCKED_MODULES = {
    "paired_global_objective_v1.py": "4886dbf2ca08d8cc6df071ed04e0206cc891882a1c335dd1e222e6092937d4b9",
    "paired_global_multiplier_v1.py": "e4daef2ccf1aaa1d7cc7dc967dbbcc395aaa6d2def0a00fbe0f45f4d55e18700",
    "root_success_paired_gradient_v1.py": "f1734a9aaae0de65b175a6b786e9f28f76a97ed607cc18a40655af9f432087d6",
    "dynamic_pair_actor_root_v1.py": "62575c1ec89a4206675c486f8b273edbcb0305450967520ec09b6b546418d33b",
    "bernoulli_tilted_engine_v1.py": "610deeb30cc287645b6f391869df5056fb0a7625c620b6d15a5252cc2d09070e",
    "virtual_data_root_engine_v1.py": "1d1a11e7f04b4aac9c62ce37a53d273ea067e65955870f1a02eed937a7000430",
    "finite_public_catalog_v1.py": "e70d2b91c213a2f32107c3289c0f86265e684873e4590ad5874fd8eea779a33e",
    "native_catalog_callbacks_v1.py": "1bd589eb9b5bc30820e6e26979772d049f02da950d64f9b2e06cb8c1a101f947",
    "qualify_native_catalog_v1.py": "d41766c0360ac3674813ec26521033536b2e9a9487f5a3b3c90803c92cbf92a7",
}
NEW_MODULES = ("finite_catalog_qualification_contract_v1.py", "run_finite_catalog_qualification_v1.py")
RESOURCES = {"provider_job_seconds": 600, "input_and_science_seconds": 480, "retention_reserve_seconds": 120,
    "complete_export_max_bytes": 128*2**20, "complete_export_max_files": 32, "archive_part_max_bytes": 8*2**20,
    "local_raw_archives_copies_max_bytes": 2*2**30, "dispatch_free_disk_min_bytes": 8*2**30,
    "one_logical_task_per_provider_job": True, "maximum_concurrent_provider_jobs_across_studies": 2,
    "same_account_official_collect_artifacts_fetch_must_be_serial": True}
OBJECTIVE = {"virtual_root": {"instant_utility": 0, "beta": 1, "actor_score": 0},
    "content": {"instant_utility": .5, "beta": .5, "horizon": 2},
    "terminal": "G=1+k(actual_canonical_Y,fresh_posterior_T)", "leaf_probability": "X=1/(1+k)",
    "global_value": "Ustar=1/E_public_class[1/U0(class)]", "uncapped_gradient": "gradient_log_Ustar",
    "external_kernel_bandwidths": [.1, .3, 1.], "external_kernel_is_frozen": True,
    "cap": "single_shared_primitive_counter; whole_zero_gradient_when_exhausted",
    "cap_scalar_objective_common_scaling_or_same_optimum_proved": False,
    "strictly_proper_distribution_learning_claimed": False}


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
    require(type(pin) is str and len(pin) == 64 and sha(path) == pin, "Pinned original bytes changed")
    return json.loads(Path(path).read_bytes())


def inventory(root):
    root, files = Path(root).resolve(), {}
    def fail(error):
        raise error
    for directory, dirs, names in os.walk(root, onerror=fail, followlinks=False):
        require(not any((Path(directory)/n).is_symlink() for n in dirs+names), "Symlink in original tree")
        for name in names:
            path = Path(directory)/name
            require(path.is_file(), "Nonregular original member")
            files[path.relative_to(root).as_posix()] = {"sha256": sha(path), "bytes": path.stat().st_size}
    return dict(sorted(files.items()))


def data_law():
    return {"profile": "hepta.conditional-mechanism.integer-observable.v4", "role": "QUALIFICATION",
        "namespace": "hepta-proper-pair-global-20261208-candidate-v1/qualification", "cases": CASES,
        "sampling": "iid_uniform_with_replacement_complete_case", "target_is_averaged_inside_global_reciprocal_moment": True}


def population():
    return {"ancestors": list(ANCESTORS), "logical_tasks": 4, "study_seeds": STUDY_SEEDS,
        "cases": CASES, "catalog_constructed_once_per_ancestor": True, "complete_catalog_cases_per_ancestor": 240,
        "source_and_public_tensor_constructor_calls_per_ancestor_each": 240,
        "total_source_and_public_tensor_constructor_calls_each": 960,
        "estimates_per_ancestor": list(ESTIMATES), "horizon": HORIZON, "primitive_cap_per_estimate": PRIMITIVE_CAP,
        "joint_count_constraints": "r>=1; r+C+L<=64; L<=C; O<=C; coins<=C+L; accepted_live_edges<=2",
        "individual_safe_maxima_per_estimate_not_simultaneously_attainable": {
            "primitives": 64, "public_draws_and_encoder_calls": 64, "content_core_actor_calls": 63,
            "outer_autograd_calls": 63, "leaf_emission_posterior_kernel_calls": 31, "media_files": 124,
            "coin_calls": 63, "accepted_live_outer_edges": 2},
        "whole_profile_maximum_primitives": 512, "whole_profile_maximum_media_files": 992,
        "additional_native_replays": 0, "optimizer_updates": 0,
        "coverage_is_reported_as_observed_without_extra_sampling": True}


def native_counts(r, c, l, o, coins):
    return {"public_class_draws": r, "encoded_initial_states": r, "content_proposals": c,
        "actor_scored_decisions": c, "outer_score_autograd_calls": o, "core_transition_calls": c,
        "completed_core_transitions": c, "leaf_queries": l, "emission_queries": l, "posterior_target_draws": l,
        "canonical_codec_calls": l, "completed_media_files": 4*l, "kernel_calls": l, "coin_calls": coins}


def total_counts(rows):
    return {name: sum(row[name] for row in rows) for name in native_counts(0, 0, 0, 0, 0)}


def task_rows(protocol_pin):
    return [{"ancestor": ancestor, "mode": "ancestor", "runtime_profile": "kaggle-qiqian",
        "logical_task_id": identity({"protocol_sha256": protocol_pin, "ancestor": ancestor}),
        "execution_key": f"ndu-catalog-native-88bf-{protocol_pin[:12]}-{i:02d}"} for i, ancestor in enumerate(ANCESTORS)]


def read_protocol(path, pin):
    value = read_pinned(path, pin)
    require(value["schema"] == PROFILE and value["status"] == "sealed_before_scientific_execution",
            "A draft cannot execute or qualify science")
    require(value["population"] == population() and value["resources"] == RESOURCES and value["objective"] == OBJECTIVE
            and value["constructor_data_law"] == data_law(), "Scientific population, objective or resources changed")
    runtime = value["runtime"]
    require(runtime["profile"] == "kaggle-qiqian" and len(runtime["environment"]) == 18
            and identity(runtime["environment"]) == runtime["environment_sha256"] == ENVIRONMENT
            and runtime["probe_file_sha256"] == PROBE_FILE, "Observed 18-field runtime changed")
    require(value["parents"] == {"base_source_sha256": BASE_SOURCE, "base_archive_sha256": BASE_ARCHIVE,
        "ancestor_manifest_sha256": ANCESTOR_MANIFEST, "public_sources_sha256": PUBLIC_SOURCES}, "Immutable ancestry changed")
    require(set(value["source_files"]) == set(LOCKED_MODULES) | set(NEW_MODULES)
            and all(value["source_files"][n] == pin for n, pin in LOCKED_MODULES.items())
            and value["source_files"][Path(__file__).name] == sha(__file__), "Reviewed source changed")
    require(value["optimizer_updates"] == 0 and value["TRAIN_DEV_TEST_opened"] is False
            and value["automatic_scientific_retry"] is False and value["old_or_other_study_results_reused"] is False
            and value["generator_training_or_controller_benefit_claimed"] is False, "Qualification scope changed")
    return value


def verify_source(manifest_path, protocol):
    manifest_path = Path(manifest_path).resolve(); manifest = read_pinned(manifest_path, protocol["source_manifest_sha256"])
    require(manifest["schema"] == PROFILE+".source" and manifest["files"] == protocol["source_files"]
            and manifest_path.parent == Path(__file__).resolve().parent, "Code is outside sealed source")
    actual = inventory(manifest_path.parent)
    require(set(actual) == set(manifest["files"]) | {manifest_path.name}
            and all(actual[name]["sha256"] == pin for name, pin in manifest["files"].items()), "Source set or bytes changed")


def verify_inputs(root, protocol):
    require(inventory(root) == protocol["input_files"], "Sealed input set or bytes changed")
    require(read_pinned(regular(root, "KAGGLE_ENVIRONMENT_PROBE.json"), PROBE_FILE)["environment"]
            == protocol["runtime"]["environment"], "Original runtime probe changed")
    entries = read_pinned(regular(root, "CHECKPOINTS.json"), ANCESTOR_MANIFEST)["checkpoints"]
    sources = read_pinned(regular(root, "PUBLIC_SOURCES.json"), PUBLIC_SOURCES)["checkpoints"]
    require(entries == protocol["ancestor_inputs"] and [row["label"] for row in entries] == list(ANCESTORS)
            and all(all(row[k] == original[k] for k in ("label", "file_sha256", "model_sha256", "path"))
                    for row, original in zip(entries, sources, strict=True)), "Original public ancestors changed")
    require(sha(regular(root, "BASE_SOURCE_MANIFEST.json")) == BASE_SOURCE, "Base source manifest changed")


def verify_catalog(root, pin, audit):
    catalog = read_pinned(root/"CATALOG.json", pin); actual = inventory(root)
    require(catalog["profile"] == CATALOG_PROFILE and catalog["status"] == "complete_actual_public_catalog"
            and catalog["law"] == data_law() and len(catalog["cases"]) == 240
            and set(actual) == set(catalog["files"]) | {"CATALOG.json"}
            and all(actual[name] == row for name, row in catalog["files"].items()), "Incomplete original catalog")
    grouped, targets, case_identity = {}, {}, []
    for index, (case, declared) in enumerate(zip(catalog["cases"], CASES, strict=True)):
        require(case["case_index"] == index and [case["source_id"], case["subset"]] == declared
                and case["prior"] == {"numerator": 1, "denominator": 240}, "Complete case mass changed")
        public = regular(root, f"CASE-{index:04d}/PUBLIC.typed.bin").read_bytes()
        target = regular(root, f"CASE-{index:04d}/TARGET.typed.bin").read_bytes()
        require(hashlib.sha256(public).hexdigest() == case["public_id"]
                and hashlib.sha256(target).hexdigest() == case["target_typed_sha256"], "Typed catalog bytes changed")
        grouped.setdefault(public, []).append(index); targets[index] = target
        case_identity.append({k: case[k] for k in ("source_id", "subset", "public_id", "target_typed_sha256")})
    def rational(n, d):
        value = Fraction(n, d)
        return {"numerator": value.numerator, "denominator": value.denominator}
    expected = []
    for public, members in sorted(grouped.items()):
        counts = Counter(targets[i] for i in members)
        expected.append({"public_id": hashlib.sha256(public).hexdigest(), "public_typed_bytes": len(public),
            "case_indices": members, "prior_mass": rational(len(members), 240),
            "posterior_per_case": rational(1, len(members)), "distinct_target_law": [
                {"target_typed_sha256": hashlib.sha256(target).hexdigest(), "case_indices": [i for i in members if targets[i] == target],
                 "posterior_mass": rational(count, len(members))} for target, count in sorted(counts.items())],
            "full_public_byte_comparison_performed": True})
    counts = catalog["counts"]
    require(expected == catalog["classes"] and counts["complete_cases"] == counts["source_constructor_calls"]
            == counts["actual_public_tensor_constructions"] == 240 and counts["public_classes"] == len(expected)
            and counts["model_constructor_calls"] == counts["neural_forward_calls"] == counts["optimizer_updates"] == 0,
            "Catalog grouping, duplicate target mass or constructor cost changed")
    require(audit["catalog_result_sha256"] == pin and audit["complete_cases"] == 240
            and audit["public_classes"] == len(expected) and audit["all_original_files_and_bytes_checked"] is True
            and audit["posterior_integer_positions_exhaustively_checked"] == 240
            and catalog["global_torch_rng_before_sha256"] == catalog["global_torch_rng_after_sha256"], "Catalog audit incomplete")
    return identity({"law": data_law(), "cases": case_identity, "classes": expected})


def verify_estimate(root, declared, row, ancestor, catalog_pin):
    result = read_pinned(root/"QUALIFICATION.json", row["qualification_sha256"])
    claim = json.loads((root/"CLAIM.json").read_bytes())
    require(result["profile"] == ESTIMATE_PROFILE and result["status"] == "qualified_recorded_estimate_interfaces"
            and result["estimate_index"] == claim["estimate_index"] == declared["index"]
            and result["ambient_grad_enabled"] == claim["ambient_grad_enabled"] == declared["ambient_grad_enabled"]
            and result["ambient_grad_mode_restored"] is True and result["horizon"] == claim["horizon"] == HORIZON
            and result["declared_primitive_cap"] == claim["primitive_cap"] == PRIMITIVE_CAP
            and claim["study_seed"] == STUDY_SEEDS[ancestor] and result["catalog_result_sha256"] == catalog_pin,
            "An original estimate identity changed")
    callback = read_pinned(root/"NATIVE/CALLBACKS.json", result["callbacks_sha256"])
    counts, audit = result["native_counts"], result["audit"]
    r, c, l, o, coins = (counts[k] for k in ("public_class_draws", "content_proposals", "leaf_queries", "outer_score_autograd_calls", "coin_calls"))
    require(all(type(v) is int and v >= 0 for v in counts.values()) and r >= 1 and r+c+l <= PRIMITIVE_CAP
            and l <= c and o <= c and coins <= c+l and counts == native_counts(r,c,l,o,coins) == callback["counts"]
            and audit["primitives"] == r+c+l and audit["public_root_queries"] == r
            and audit["content_proposals"] == c and audit["leaf_queries"] == l, "Shared-budget native cost differs")
    status = result["outcome_status"]
    require(status in ("complete_fixed_boundary", "complete_auxiliary_kill", "primitive_cap_zero_gradient")
            and 0 <= audit["completed_outer_edges_before_cap"] <= HORIZON
            and audit["accepted_outer_edges"] == (0 if status == "primitive_cap_zero_gradient" else audit["completed_outer_edges_before_cap"])
            and (status != "primitive_cap_zero_gradient" or (r+c+l == PRIMITIVE_CAP and result["gradient_L2"] == 0))
            and (status != "complete_fixed_boundary" or audit["accepted_outer_edges"] == HORIZON)
            and (status != "complete_auxiliary_kill" or audit["accepted_outer_edges"] < HORIZON), "Wrong stopping/whole-zero convention")
    require(math.isfinite(result["gradient_L2"]) and 0 <= result["gradient_L2"] <= HORIZON*math.sqrt(66)*(1+1e-12)
            and set(audit["analytic_score_max_absolute_error"]) == {"actor.2.weight","actor.2.bias"}
            and all(math.isfinite(v) and 0 <= v <= 128*2**-52 for v in audit["analytic_score_max_absolute_error"].values())
            and result["additional_neural_calls"] == result["optimizer_updates"]
            == audit["additional_neural_forward_calls"] == audit["additional_rng_draws"] == 0
            and audit["complete_query_coin_and_media_records_read"] is True
            and audit["coin_checked_without_redrawing"] is True, "Recorded finite actor score check failed")
    gradient = regular(root, "LOG_U_ASCENT_GRADIENT.pt"); packet = result["gradient_packet"]
    require(sha(gradient) == packet["file_sha256"] and gradient.stat().st_size == packet["bytes"], "Gradient packet changed")
    events = [json.loads(p.read_bytes()) for p in sorted((root/"NATIVE/EVENTS").glob("*.json"))]
    starts = [e for e in events if e["kind"] == "primitive_started"]
    require([e["sequence"] for e in events] == list(range(len(events))) and events[0]["kind"] == "global_path_started"
            and events[-1]["kind"] == "global_path_finished" and events[-1]["status"] == status
            and [e["call_id"] for e in starts] == callback["primitive_callback_ids"] == list(range(1,r+c+l+1))
            and len(events) == callback["engine_events"], "Filtered engine trace")
    operations = Counter(e["operation"] for e in starts)
    require(set(operations) <= {"public_root","oracle_proposal","outer_proposal","leaf"}
            and operations["public_root"] == r and operations["leaf"] == l
            and operations["outer_proposal"] == o and operations["oracle_proposal"]+o == c,
            "Charged encoder/core/outer-autograd/leaf counters differ")
    expected_streams, query_names, leaves = {}, [], {}
    for event in starts:
        call_id, operation = event["call_id"],event["operation"]
        suffix = "public-root" if operation == "public_root" else "leaf" if operation == "leaf" else "content"
        query_name = f"{call_id:06d}-{suffix}"; query_names.append(query_name)
        query = json.loads(regular(root,f"NATIVE/QUERIES/{query_name}/RESULT.json").read_bytes())
        require(query["operation"] == ("public_root" if operation == "public_root" else suffix), "Query kind changed")
        if suffix == "content":
            require(query["outer_proposal"] == (operation == "outer_proposal"), "Inner/outer actor scope changed")
            for role in ("action","core"):
                expected_streams[call_id,role] = None
        elif suffix == "leaf":
            require(query["media_files"] == 4 and query["terminal_target_fresh_not_reused_from_public_root"] is True,
                    "Leaf media/conditional target scope changed")
            leaves[call_id] = query["X"]
            for role in ("emission","posterior-target"):
                expected_streams[call_id,role] = query["public_id"]
        else:
            require(query["private_member_sampled"] is False and query["actor_score_token"] is None,
                    "Virtual root retained a private member or actor token")
            expected_streams[call_id,"public-class"] = ""
    require({path.name for path in (root/"NATIVE/QUERIES").iterdir()} == set(query_names), "Filtered query directory population")
    coin_events = [e for e in events if e["kind"] == "coin_returned"]
    require(len(coin_events) == coins and {p.name for p in (root/"NATIVE/COINS").iterdir()}
            == {f"{e['call_id']:06d}-{e['role']}.pt" for e in coin_events}, "Filtered original coin records")
    for event in coin_events:
        require(event["role"] in ("leaf","oracle_failure_stop","outer_race")
                and event["probability"] == (leaves[event["call_id"]] if event["role"] == "leaf" else .5),
                "Original leaf/continuation coin probability changed")
        expected_streams[event["call_id"],"coin-"+event["role"]] = ""
    caps = [e for e in events if e["kind"] == "primitive_cap"]
    accepted = [e for e in events if e["kind"] == "outer_edge_returned"]
    require(len(caps) == int(status == "primitive_cap_zero_gradient")
            and len(accepted) == audit["completed_outer_edges_before_cap"]
            and (not caps or (caps[0]["primitive_count"] == PRIMITIVE_CAP
                             and not any(e["sequence"] > caps[0]["sequence"] for e in starts))),
            "Cap called a further native primitive or filtered a live prefix")
    stream_rows = [json.loads(p.read_bytes()) for p in sorted((root/"NATIVE/STREAMS").glob("*.json"))]
    require(stream_rows == callback["owned_streams"] and callback["global_torch_rng_before_sha256"]
            == callback["global_torch_rng_after_sha256"]
            and {(s["call_id"],s["role"]) for s in stream_rows} == set(expected_streams)
            and len(stream_rows) == len(expected_streams), "Owned/global RNG audit changed")
    for stream in stream_rows:
        binding = [NATIVE_PROFILE, STUDY_SEEDS[ancestor], declared["index"], stream["call_id"], stream["role"], stream["public_id"]]
        require(stream["binding"] == binding and stream["seed"] == int(identity(binding)[:16],16) % 2**63
                and stream["private_target_or_member_in_binding"] is False
                and expected_streams[stream["call_id"],stream["role"]] in (None,stream["public_id"]),
                "Undeclared generation seed binding")
    require(row["native_counts"] == counts and row["outcome_status"] == status and row["primitives"] == r+c+l
            and row["outer_autograd_observed"] == (o > 0) and row["leaf_query_observed"] == (l > 0)
            and row["cap_observed"] == (status == "primitive_cap_zero_gradient")
            and row["mixed_posterior_leaf_queries_observed"] == audit["actual_mixed_posterior_leaf_queries"]
            and 0 <= audit["actual_mixed_posterior_leaf_queries"] <= l, "Outcome/coverage summary differs")
    return counts, [stream["seed"] for stream in stream_rows]


def seal_task(root, receipt):
    receipt["all_files_sha256"] = write_json(Path(root)/"ALL_FILES.json", {"schema": PROFILE+".inventory", "files": inventory(root)})
    return write_json(Path(root)/"TASK.json", receipt)


def verify_task(root, pin, protocol, protocol_pin):
    root = Path(root).resolve(); task = read_pinned(root/"TASK.json", pin)
    require(task["schema"] == PROFILE+".task" and task["status"] == "complete" and task["protocol_sha256"] == protocol_pin
            and task["source_manifest_sha256"] == protocol["source_manifest_sha256"]
            and task["environment"] == protocol["runtime"]["environment"] and task["environment_sha256"] == ENVIRONMENT,
            "Incomplete task or different source/runtime")
    declared = next(row for row in task_rows(protocol_pin) if row["ancestor"] == task["ancestor"])
    ancestor = next(row for row in protocol["ancestor_inputs"] if row["label"] == task["ancestor"])
    require(all(task[k] == v for k,v in declared.items()) and task["base_source_sha256"] == BASE_SOURCE
            and task["ancestor_file_sha256"] == ancestor["file_sha256"] and task["ancestor_model_sha256"] == ancestor["model_sha256"]
            and task["model_unchanged"] is True and task["optimizer_updates"] == 0 and task["TRAIN_DEV_TEST_opened"] is False
            and task["global_torch_rng_before_sha256"] == task["global_torch_rng_after_sha256"], "Original scope differs")
    original = read_pinned(root/"ALL_FILES.json", task["all_files_sha256"]); actual = inventory(root)
    require(original["schema"] == PROFILE+".inventory" and set(actual) == set(original["files"]) | {"TASK.json","ALL_FILES.json"}
            and all(actual[name] == row for name,row in original["files"].items())
            and not any(PurePosixPath(name).name == "FAILED.json" for name in actual), "Incomplete or failed original prefix")
    result = read_pinned(root/"QUALIFICATION.json", task["qualification_sha256"])
    require(result["status"] == "qualified_recorded_interfaces_with_observed_coverage" and result["model_before"] == result["model_after"]
            and result["ancestor"] == task["ancestor"] and len(result["estimates"]) == 2
            and result["optimizer_updates"] == result["additional_native_calls"] == 0, "Missing original qualification")
    model = result["model_packet"]
    require(actual["MODEL_BEFORE.pt"] == {"sha256": model["file_sha256"], "bytes": model["bytes"]}, "Model snapshot changed")
    audit = read_pinned(root/"CATALOG_AUDIT.json", result["catalog_audit_sha256"])
    content_id = verify_catalog(root/"CATALOG", result["catalog_result_sha256"], audit)
    require(content_id == result["catalog_content_identity"] == task["catalog_content_identity"], "Catalog content identity changed")
    rows, seeds = [], []
    for declared_estimate, row in zip(ESTIMATES, result["estimates"], strict=True):
        counts, values = verify_estimate(root/f"ESTIMATE-{declared_estimate['index']:02d}", declared_estimate, row,
                                        task["ancestor"], result["catalog_result_sha256"])
        rows.append(counts); seeds.extend(values)
    require(len(seeds) == len(set(seeds)) and seeds == task["used_stream_seeds"] and task["native_counts"] == result["native_counts"]
            == total_counts(rows) and task["catalog_source_constructor_calls"] == task["public_tensor_constructor_calls"] == 240,
            "Original aggregate population or seed independence identity differs")
    coverage = [{key: row[key] for key in ("index","ambient_grad_enabled","outer_autograd_observed",
        "leaf_query_observed","mixed_posterior_leaf_queries_observed","cap_observed")} for row in result["estimates"]]
    require(coverage == task["observed_coverage"] == result["observed_coverage"], "Observed coverage was overstated")
    for name in ("image.png","audio.wav","video.apng","text.txt"):
        require(sum(PurePosixPath(n).name == name for n in actual) == task["native_counts"]["leaf_queries"], "Media count differs")
    require(sum(PurePosixPath(n).name == "TRANSITION.pt" for n in actual) == task["native_counts"]["content_proposals"]
            and sum(PurePosixPath(n).name == "POLICY.pt" for n in actual) == task["native_counts"]["actor_scored_decisions"]
            and sum(PurePosixPath(n).name == "ROOT.pt" for n in actual) == task["native_counts"]["encoded_initial_states"],
            "Recorded encoder/core/actor count differs")
    return task


def collect_profile(protocol_path, protocol_pin, tasks, output):
    protocol = read_protocol(protocol_path, protocol_pin)
    require(len(tasks) == 4, "All four newly executed original ancestors are required")
    rows = [verify_task(row["directory"],row["task_sha256"],protocol,protocol_pin) for row in tasks]
    seeds = [seed for row in rows for seed in row["used_stream_seeds"]]
    require({row["ancestor"] for row in rows} == set(ANCESTORS)
            and len({row["logical_task_id"] for row in rows}) == len({row["execution_key"] for row in rows}) == 4
            and len({row["catalog_content_identity"] for row in rows}) == 1 and len(seeds) == len(set(seeds)),
            "Repeated task, changed finite catalog, or reused innovation identity")
    root = Path(output).resolve()
    require(all(not root.is_relative_to(Path(row["directory"]).resolve()) for row in tasks), "Collector would alter original files")
    root.mkdir(parents=True,exist_ok=False)
    result = {"schema": PROFILE+".scientific-files", "status": "qualified_recorded_interfaces_pending_original_provider_ledger",
        "protocol_sha256": protocol_pin, "source_manifest_sha256": protocol["source_manifest_sha256"], "environment_sha256": ENVIRONMENT,
        "tasks": tasks, "native_counts": total_counts([row["native_counts"] for row in rows]),
        "complete_catalog_case_constructions": 960, "public_tensor_constructor_calls": 960, "completed_global_estimates": 8,
        "observed_coverage": {row["ancestor"]:row["observed_coverage"] for row in rows},
        "unobserved_branches_are_not_qualified_by_this_population": True, "optimizer_updates": 0, "TRAIN_DEV_TEST_opened": False,
        "overall_execution_qualification": False, "original_provider_ledger_verified_here": False,
        "proper_learning_or_native_unbiasedness_or_training_benefit_claimed": False,
        "collector_imported_Torch_or_executed_model": False, "collector_source_sha256": sha(__file__)}
    write_json(root/"SCIENTIFIC_FILES_QUALIFIED.json",result)
    return result
