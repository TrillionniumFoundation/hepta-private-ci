"""After ECHILD: original metadata, seals and work links only; never call science."""
from pathlib import PurePosixPath
from actions_io import inventory, raw_json, put
from case_checks import check_cases, equal_pin, integer
from evidence_view import DiskView, View
from transport_binding import require
from transport_limits import CAPS, CASE_IDS, FREEZE_SHA, declared_science

CONTROL_CAP = 524288
CHECKERS = {"q_reader", "q_decode", "q_math", "q_anchors", "q_relations", "q_fixed_inputs"}


def control_put(root, name, record):
    raw = raw_json(record)
    require(len(raw) <= CONTROL_CAP, "CONTROL_FILE_CAP")
    rows, total = inventory(root)
    require(len(rows) + 1 <= CAPS["actual_files"]
            and total + len(raw) <= CAPS["actual_bytes"], "CONTROL_INCLUSIVE_CAP")
    return put(root, name, record, CONTROL_CAP)


def sealed(view, items, names, *, path_parts=False):
    expected = (sorted(names, key=lambda name: PurePosixPath(name).parts)
                if path_parts else sorted(names))
    require(type(items) is list and [r["path"] for r in items] == expected, "SEALED_EXACT_NAMES")
    for item in items:
        equal_pin(item, view.identity(item["path"]))


def module_rows(rows, originals):
    require(type(rows) is list and len(rows) <= 32, "MODULE_ROW_BOUND")
    names = [row["module"] for row in rows]
    require(names == sorted(set(names)), "MODULE_NAMES")
    required = {"f64_residual_fixed_cases_v1", "f64_moment_residual_v1"}
    required |= {"f64_moment_residual_v1." + n for n in
                 ("contract", "arithmetic", "f64_words", "residual", "transcendental", "wire")}
    require(required <= set(names), "CORE_MODULES")
    for row in rows:
        name, path = row["module"], row["path"]
        require(path in originals and row["sha256"] == originals[path]["sha256"], "MODULE_PIN")
        if name == "f64_residual_fixed_cases_v1":
            expected = "core/fixtures/fixed_cases.py"
        else:
            prefix = "core/science_repo/" if name.startswith("f64_moment_residual_v1") else "science_repo/"
            stem = prefix + name.replace(".", "/")
            expected = stem + ".py" if stem + ".py" in originals else stem + "/__init__.py"
        require(expected == path and row["function_code_files_checked"] ==
                sorted(set(row["function_code_files_checked"])), "MODULE_CODE_ORIGIN_RECORD")
    return set(names)


def validate_completed(root, run, scientific_exit_code, scientific_leader_pid):
    view = root if isinstance(root, View) else DiskView(root)
    caps, normal = declared_science()
    actual = view.rows
    require(set(actual) == set(normal) and len(actual) == 153
            and run["normal_science_paths"] == normal and run["science_file_caps"] == caps,
            "EXACT_153_SCIENCE_FILES")
    total = sum(r["bytes"] for r in actual.values())
    require(total <= CAPS["science_bytes"] and all(row["bytes"] <= caps[name]
            for name, row in actual.items()), "SCIENCE_CAPS")
    read = view.json
    q = read("QUALIFICATION.json")
    require(q["schema"] == "hepta.f64-residual-qualification.result.v1"
            and q["status"] == "PASSED_FIXED_QUALIFICATION" and q["scientific_passed"] is True
            and type(scientific_exit_code) is int and scientific_exit_code == 0, "Q_AND_ACTUAL_EXIT")
    counts = {"candidate_calls": 32, "positive_returns": 10, "expected_refusals": 22,
              "fixture_factory_calls": 2, "typed_input_snapshots": 96,
              "extra_root_solver_calls": 0, "native_calls": 0, "neural_calls": 0, "candidate_retries": 0}
    require(all(type(q[k]) is int and q[k] == n for k, n in counts.items()), "Q_EXACT_COUNTS")
    require(q["scope"] == "synthetic supplied F64-word real problems only"
            and q["P10_anchor"] == "coarse sign/scale; not high-precision independent oracle"
            and q["execution_authority"] == "DENY_ALL" and q["candidate_kernel_used_by_reader"] is False
            and all(q[k] is None for k in ("native_origin", "physical_cost", "model_error",
                                         "probability_projection_error")), "Q_NULLS_AND_SCOPE")
    require(q["sealed_candidate"]["path"] == "CANDIDATE_SEAL.json", "Q_SEAL_PATH")
    equal_pin(q["sealed_candidate"], actual["CANDIDATE_SEAL.json"])
    equal_pin(q["reader_report"], actual["READER_REPORT.json"])
    seal, inputs, report = [read(name) for name in
                           ("CANDIDATE_SEAL.json", "INPUT_SEAL.json", "READER_REPORT.json")]
    case_names = {name for name in normal if name.startswith("cases/")}
    require(len(case_names) == 138, "CASE_ORIGINAL_COUNT")
    sealed(view, seal["members"], case_names)
    require(seal["schema"] == "hepta.f64-residual-qualification.candidate-seal.v1"
            and seal["case_order"] == list(CASE_IDS)
            and seal["attempted_calls"] == 32 and seal["returned_calls"] == 10
            and seal["exception_calls"] == 22 and seal["fixture_factory_calls"] == 2
            and seal["reader_loaded"] is False and seal["source_before_after_exact"] is True
            and seal["module_before_after_exact"] is True, "SEALED_BOUNDARY")
    equal_pin(seal["source_freeze"], run["science_freeze"])
    require(inputs["schema"] == "hepta.f64-residual-qualification.input-seal.v1"
            and inputs["candidate_calls"] == 0 and inputs["fixture_factory_calls"] == 2
            and inputs["all_originals_before_first_candidate"] is True
            and inputs["source"] == "actual_complete_typed_bytes", "INPUT_SEAL")
    require(len(seal["input_after"]) == 32, "INPUT_AFTER_COUNT")
    for cid, row in zip(CASE_IDS, seal["input_after"]):
        require(row["case_id"] == cid and row["unchanged"] is True, "INPUT_AFTER_ORDER")
        equal_pin(row, actual["cases/" + cid + "/INPUT.json"])
    require(report["schema"] == "hepta.f64-residual-qualification.independent-readback.v1"
            and report["passed"] is True and report["candidate_reinvocations"] == 0
            and report["sqrt_log_root_calls"] == 0 and report["input_blueprint_builds"] == 32
            and report["scope"] == "canonical bytes, exact rational identities, fixed manual anchors; P10 coarse only",
            "ORIGINAL_READER_SCOPE")
    require(integer(report["reader_import_monotonic_ns"], 1) >= integer(seal["monotonic_ns"], 1),
            "READER_IMPORT_AFTER_SEAL")
    cases = check_cases(view, seal, report, inputs)
    require(integer(q["actual_attempts"], 1, 131104) == report["actual_candidate_attempts"]
            == cases["candidate_attempts"], "ATTEMPT_CROSSLINK")
    work = report["reader_work"]
    require(work == q["reader_work"] and work["limit"] == 40000 and work["integer_bits_cap"] == 4194304
            and work["count_scope"] == "source-level bounded reader operations; not CPU or core work",
            "READER_WORK_SCOPE")
    integer(work["attempts"], 1, 40000)
    integer(work["max_observed_integer_bits"], 0, 4194304)
    integer(work["checks"], cases["last_reader_check"], 40000)
    require(type(work["by_kind"]) is dict and len(work["by_kind"]) <= 32
            and all(type(k) is str and type(v) is int and 0 < v <= 40000
                    for k, v in work["by_kind"].items())
            and sum(work["by_kind"].values()) == work["attempts"]
            and work["by_kind"].get("check") == work["checks"], "READER_WORK_SUM")
    before, middle, after = [read(name) for name in
        ("SOURCE_BEFORE.json", "CANDIDATE_SOURCE_AFTER.json", "SOURCE_AFTER.json")]
    originals = run["source_originals"]
    wanted = [{"path": name, **value} for name, value in sorted(originals.items())]
    require(before["source_freeze_sha256"] == FREEZE_SHA and len(wanted) == 57
            and before["files"] == middle["files"] == after["files"] == wanted
            and middle["unchanged"] is after["unchanged"] is True, "FULL_SOURCE_BEFORE_AFTER")
    mb, mc, ma = [read(name) for name in
        ("MODULES_BEFORE.json", "MODULES_AFTER_CANDIDATES.json", "MODULES_AFTER_READER.json")]
    require(mb == mc and mb["reader_loaded"] is False and ma["prior_modules_exact"] is True,
            "MODULE_PHASE_BOUNDARY")
    prior = module_rows(mb["modules"], originals)
    later = module_rows(ma["modules"], originals)
    checkers = {"f64_residual_qualification_v1." + n for n in CHECKERS}
    require(not prior.intersection(checkers) and checkers <= later
            and all(row in ma["modules"] for row in mb["modules"]), "MODULE_SEAL_ORDER_AND_IDENTITY")
    for name in ("RESOURCE_BEFORE.json", "RESOURCE_AFTER.json"):
        resource = read(name)
        require(resource["affinity"] == [run["selected_cpu"]]
                and resource["rlimit_as"] == [536870912] * 2
                and resource["rlimit_fsize"] == [4194304] * 2
                and resource["pid"] == scientific_leader_pid
                and resource["python"].startswith("3.12.")
                and resource["executable"] == run["python_binary"]["path"]
                and resource["aggregate_memory_verified"] is False
                and resource["host_work"] is resource["physical_calibration"] is None, "SCIENCE_RESOURCES")
    integer(scientific_leader_pid, 1)
    terminal, entry = read("TERMINAL_GATE.json"), read("ENTRY_RECEIPT.json")
    require(terminal["status_before_final_flush"] == entry["status_before_final_flush"] == q["status"]
            and terminal["candidate_calls"] == 32 and terminal["actual_attempts"] == q["actual_attempts"]
            and terminal["persistent_expired"] is False and entry["primary_error"] is None
            and entry["scientific_passed_before_final_flush"] is True
            and entry["phase_ns_cap"] == 180000000000
            and entry["tree_seconds_cap"] == 240 and entry["outer_seconds_cap"] == 300
            and entry["aggregate_memory_verified"] is False
            and terminal["phase_deadline_ns"] - terminal["phase_started_ns"] == 180000000000
            and terminal["requires_complete_manifest_and_no_failure_file"] is True
            and terminal["process_tree_quiescence"] is None
            and terminal["ECHILD_authority"] == "external supervisor only"
            and terminal["final_acceptance_requires_exit_zero"] is
                entry["final_acceptance_requires_exit_zero"] is True, "TERMINAL_GATES")
    for row in (terminal, entry):
        integer(row["observed_elapsed_ns"], 0, 179999999999)
    require(terminal["phase_started_ns"] <= seal["monotonic_ns"]
            <= report["reader_import_monotonic_ns"]
            <= terminal["phase_started_ns"] + terminal["observed_elapsed_ns"], "PHASE_SEAL_TIME")
    manifest = read("SCIENCE_MANIFEST.json")
    require(manifest["schema"] == "hepta.f64-residual-qualification.manifest.v1"
            and manifest["status_before_final_flush"] == q["status"]
            and manifest["inclusive_files"] == 153 and manifest["inclusive_bytes"] == total
            and manifest["self_bytes"] == actual["SCIENCE_MANIFEST.json"]["bytes"]
            and manifest["self_sha256"] is None
            and manifest["self_digest_authority"] == "external collector after ECHILD"
            and manifest["final_acceptance_requires_exit_zero"] is True, "INCLUSIVE_SCIENCE_MANIFEST")
    sealed(view, manifest["members"], set(normal) - {"SCIENCE_MANIFEST.json"})
    if isinstance(view, DiskView):
        view.unchanged()
    return {"retention_validated": True, "scientific_passed": True, "files": 153, "bytes": total,
            "candidate_calls": 32, "positive_returns": 10, "expected_refusals": 22,
            "candidate_attempts": cases["candidate_attempts"], "reader_work": work,
            "qualification": {"path": "QUALIFICATION.json", **actual["QUALIFICATION.json"]},
            "candidate_seal": {"path": "CANDIDATE_SEAL.json", **actual["CANDIDATE_SEAL.json"]},
            "binary_originals_deserialized": False, "scientific_function_calls": 0,
            "candidate_or_reader_imports": 0, "P10_high_precision_oracle": False}

def retain_manifest(root, failure, scientific, quiescent, started, elapsed):
    rows, total = inventory(root)
    record = {'schema': 'hepta.f64-residual32.artifact-manifest.v1',
              'files_excluding_self': rows, 'files_including_self': len(rows) + 1,
              'bytes_excluding_self': total, 'bytes_including_self': 0,
              'host_text_reserved_bytes': CAPS['host_text_bytes'],
              'actual_host_text_requires_external_readback': True,
              'static_source_reserved_bytes': CAPS['static_bytes'],
              'maximum_actual_bytes': CAPS['actual_bytes'], 'maximum_file_bytes': CAPS['science_file_bytes'],
              'maximum_actual_files': CAPS['actual_files'], 'complete_tree_quiescent': quiescent,
              'scientific_passed': scientific, 'passed_before_final_exit': failure.primary is None
              and scientific is True and quiescent, 'final_exit_and_exact_readback_required': True,
              'outer_started_monotonic': started, 'elapsed_before_manifest': elapsed, **failure.record()}
    for _ in range(10):
        size = total + len(raw_json(record))
        if record['bytes_including_self'] == size:
            break
        record['bytes_including_self'] = size
    else:
        raise ValueError('MANIFEST_SIZE_FIXPOINT')
    result = control_put(root, 'ARTIFACT_MANIFEST.json', record)
    final_rows, final_bytes = inventory(root)
    require(len(final_rows) == len(rows) + 1 and final_bytes == size, 'MANIFEST_INCLUSIVE_READBACK')
    return result

