"""Two fixed B1 admission groups; artificial fixtures, never a study.

No candidate module is imported until run_admission_qualification is called.
The outer runner must first capture and bind the real original runtime samples.
This helper does not call science_gate, a curator, A2, a model, or a subprocess.
"""
import copy
import hashlib
import json
import pathlib
import sys
import time
import traceback
import types

CASES_SHA256 = "90bc6a7dd65373839a7b5075971ca3a3caa94d5eb92f264952c5061b26b00723"
EXPECTED = {
    "SOURCE_MANIFEST_B1.json": (
        12319, "f9d7b1ee3f7adb6a2e0323ec96bde0205f0e314c0b7b38603f0f3e950d1219d5"),
    "protocol/ACCOUNTING_B1.json": (
        4202, "1f868313858517a9da221cc2442ff7be367107a3fe83ec547579119f7736d168"),
    "source/bindings.py": (
        4144, "ce14baab3dcb30962123ee8001324ea17b4808ac9c7c66ce72f2a9beb62f5210"),
    "source/prospective_accounting.py": (
        9536, "b1a20519fa6f42f75a79d81d87c73f1face963c4384a412f4f808efcbb924d72"),
}
GROUPS = ("original_runtime_origin", "history_and_asset_admission")


def _require(condition, message):
    if not condition:
        raise AssertionError(message)


def _path(value):
    result = pathlib.Path(value)
    _require(result.is_absolute() and ".." not in result.parts, "normalized absolute path")
    for item in (result, *result.parents):
        _require(not item.is_symlink(), "no symlink component")
    return result


def _module(name, path, raw):
    """Only the trusted wrapper's already loaded same-path module may be reused."""
    if name in sys.modules:
        module = sys.modules[name]
        _require(pathlib.Path(getattr(module, "__file__", "")) == path,
                 "no foreign preloaded module: " + name)
        return module
    module = types.ModuleType(name)
    module.__file__ = str(path)
    module.__package__ = ""
    sys.modules[name] = module
    try:
        exec(compile(raw, str(path), "exec"), module.__dict__)
    except BaseException:
        del sys.modules[name]
        raise
    return module


def _helpers():
    path = _path(pathlib.Path(__file__).parent / "qualification_admission_cases.py")
    raw = path.read_bytes()
    _require(len(raw) == 9700 and hashlib.sha256(raw).hexdigest() == CASES_SHA256,
             "the frozen artificial fixture helper")
    return _module("_hepta_b1_admission_cases_v1", path, raw)


def _source_guard(cases, source_root):
    pins = []
    for relative, (size, sha256) in EXPECTED.items():
        path = _path(source_root / relative)
        actual = cases.file_pin(path)
        cases.require(actual["bytes"] == size and actual["sha256"] == sha256,
                      "exact B1 target/input source: " + relative)
        pins.append(actual)
    pins.append(cases.file_pin(_path(__file__)))
    pins.append(cases.file_pin(_path(pathlib.Path(__file__).parent /
                                   "qualification_admission_cases.py")))
    return pins


def _production(cases, source_root):
    folder = source_root / "source"
    bindings = _module("bindings", folder / "bindings.py",
                       cases.raw_bytes(folder / "bindings.py"))
    production = _module("prospective_accounting", folder / "prospective_accounting.py",
                         cases.raw_bytes(folder / "prospective_accounting.py"))
    for name in ("initial_shared", "assets"):
        cases.require(getattr(production, name).__code__.co_filename ==
                      str(folder / "prospective_accounting.py"),
                      "actual frozen production function: " + name)
    cases.require(production.require is bindings.require and
                  production.MODE == cases.MODE, "one frozen production dependency")
    return production


def _invoke(cases, root, name, function_name, inputs, function, records,
            *, expected_exception=None):
    """Persist the exact input and BEGIN before the one actual target call."""
    folder = cases.make_dir(root / name)
    input_pin = cases.write_json(folder / "INPUT.json", inputs)
    begin_pin = cases.write_json(folder / "CALL_BEGIN.json", {
        "schema": "hepta.learn.har.a4-b1-admission-call.begin.v1",
        "case": name, "target": function_name, "input": input_pin,
        "fixture_scope": cases.FIXTURE,
        "expected_exception": None if expected_exception is None else expected_exception.__name__,
        "monotonic_ns": time.monotonic_ns(),
    })
    try:
        value = function()
    except BaseException as error:
        observation = {
            "schema": "hepta.learn.har.a4-b1-admission-call.exception.v1",
            "case": name, "target": function_name, "begin": begin_pin,
            "monotonic_ns": time.monotonic_ns(),
            "exception_type": type(error).__module__ + "." + type(error).__name__,
            "message": str(error), "traceback": traceback.format_exc(),
        }
        actual_pin = cases.write_json(folder / "CALL_EXCEPTION.json", observation)
        records.append({"case": name, "target": function_name, "input": input_pin,
                        "begin": begin_pin, "observation": actual_pin,
                        "returned": False, "actual_exception": observation["exception_type"]})
        if expected_exception is None or type(error) is not expected_exception:
            raise
        return None, folder
    actual_pin = cases.write_json(folder / "CALL_RETURN.json", {
        "schema": "hepta.learn.har.a4-b1-admission-call.return.v1",
        "case": name, "target": function_name, "begin": begin_pin,
        "monotonic_ns": time.monotonic_ns(), "value": value,
    })
    records.append({"case": name, "target": function_name, "input": input_pin,
                    "begin": begin_pin, "observation": actual_pin, "returned": True})
    cases.require(expected_exception is None, "expected rejection instead returned: " + name)
    return value, folder


def _post(cases, folder, value):
    return cases.write_json(folder / "POSTCONDITIONS.json", {
        "status": "PASS", "fixture_scope": cases.FIXTURE, **value,
    })


def _origin_group(cases, production, root, source_root, origin, after, records):
    group = cases.make_dir(root / GROUPS[0])
    history = cases.create_history(group / "artificial_history")
    config = cases.origin_config(source_root, history)
    cases_root = cases.make_dir(group / "cases")
    inputs = {"config": copy.deepcopy(config), "source_root": str(source_root),
              "origin": copy.deepcopy(origin), "after": copy.deepcopy(after)}
    actual, folder = _invoke(
        cases, cases_root, "actual_origin_interval", "initial_shared", inputs,
        lambda: production.initial_shared(inputs["config"], source_root,
                                          inputs["origin"], inputs["after"]), records)
    cases.require(actual["status"] == "COMPLETE_OBSERVED_INTERVAL" and
                  actual["accounting_mode"] == cases.MODE, "the actual accepted interval")
    cases.require(actual["active_ns"] == after["clock"]["monotonic_ns"] - origin["monotonic_ns"]
                  and actual["active_ns"] >= 0, "independent original clock subtraction")
    cases.require(actual["cpu_ns"] == after["cpu_usage_ns"] - origin["cpu_usage_ns"]
                  and actual["cpu_ns"] >= 0, "independent original cgroup CPU subtraction")
    cases.require(actual["original_before"] == origin and actual["actual_after"] == after,
                  "unmodified supplied original samples")
    cases.require(actual["history"]["historical_total_active_ns"] is None and
                  actual["history"]["raw_to_result_complete"] is False and
                  actual["history"]["not_projected_into_complete_cost_rows"] is True and
                  actual["not_historical_prior_work"] is True and
                  actual["records"] == [], "unknown history is not a zero COMPLETE cost row")
    _post(cases, folder, {"active_ns": actual["active_ns"], "cpu_ns": actual["cpu_ns"],
                         "history_total_active_ns": None, "real_runtime_samples": True,
                         "history_is_explicit_artificial_metadata": True,
                         "not_the_full_qualification_timer": True})
    for name in cases.ORIGIN_REJECTIONS:
        variant_root = cases.make_dir(group / ("variant_" + name))
        conf, first, last = cases.origin_variant(name, variant_root, config, origin, after, history)
        negative = {"config": conf, "source_root": str(source_root), "origin": first, "after": last}
        _, folder = _invoke(
            cases, cases_root, name, "initial_shared", negative,
            lambda c=conf, f=first, a=last: production.initial_shared(c, source_root, f, a),
            records, expected_exception=ValueError)
        cases.immutable_check(history["originals"])
        _post(cases, folder, {"accepted_interval": False, "original_history_unchanged": True,
                             "subsequent_consumer_calls_for_this_rejected_input": 0})
    return {"group": GROUPS[0], "status": "PASS", "positive_calls": 1, "rejected_calls": 9,
            "cases": ["actual_origin_interval", *cases.ORIGIN_REJECTIONS],
            "legacy_mode_scope": "initial_shared -> contract, not science_gate.admit_study",
            "historical_total_active_ns": None}


def _deferred_absent(cases, fixture):
    for original in fixture["deferred"].values():
        cases.require(not pathlib.Path(original["path"]).exists(),
                      "the nonexistent synthetic E payload remains absent")


def _asset_group(cases, production, root, source_root, records):
    group = cases.make_dir(root / GROUPS[1])
    calls = cases.make_dir(group / "cases")
    fixture = cases.create_asset_fixture(group / "positive_fixture", source_root)
    _deferred_absent(cases, fixture)
    receipt, folder = _invoke(
        cases, calls, "artificial_copy", "assets",
        {"root": str(fixture["receiver"]), "config": fixture["config"],
         "manifest": fixture["manifest_value"], "fixture_scope": cases.FIXTURE},
        lambda: production.assets(fixture["receiver"], fixture["config"]), records)
    actual = cases.read_json(receipt)
    copied = cases.file_pin(fixture["destination"]["path"])
    cases.require(copied == fixture["destination"] and
                  cases.raw_bytes(copied["path"]) == cases.raw_bytes(fixture["origin"]["path"]),
                  "real destination bytes equal original inert bytes")
    cases.require(actual["schema"] == "hepta.learn.har.a4-asset-admission.b1" and
                  actual["accounting_mode"] == cases.MODE and
                  actual["original_manifest"] == fixture["config"]["frozen_asset_manifest"],
                  "actual production receipt bound to its original input")
    cases.require(actual["materializations"] == [{
        "role": "a2_binary", "origin": fixture["origin"], "actual_destination": copied}],
        "actual one copy provenance")
    cases.require(actual["verified_non_payload_roles"] == fixture["manifest_value"]["role_pins"]
                  and actual["original_deferred_payload_pins"] == fixture["deferred"],
                  "complete non-payload frontier and deferred metadata")
    cases.require(actual["official_feature_or_label_payloads_opened_here"] == 0 and
                  actual["normalizer_refits"] == 0 and actual["numeric_models_or_training"] == 0,
                  "no scientific producer was called")
    cases.immutable_check(fixture["originals"])
    _deferred_absent(cases, fixture)
    _post(cases, folder, {"actual_receipt": receipt, "actual_copied_pin": copied,
                         "originals_unchanged": True, "synthetic_E_still_nonexistent": True,
                         "inert_binary_never_executed": True, "actual_A2_PASS_claimed": False})
    _, folder = _invoke(
        cases, calls, "create_only_repeat", "assets",
        {"root": str(fixture["receiver"]), "config": fixture["config"],
         "existing_copy": copied, "existing_receipt": receipt},
        lambda: production.assets(fixture["receiver"], fixture["config"]), records,
        expected_exception=FileExistsError)
    cases.immutable_check([*fixture["originals"], copied, receipt])
    _deferred_absent(cases, fixture)
    _post(cases, folder, {"existing_copy_and_receipt_unchanged": True,
                         "subsequent_consumer_calls_for_this_rejected_input": 0})

    wrong = cases.create_asset_fixture(group / "wrong_origin_fixture", source_root)
    raw = cases.raw_bytes(wrong["origin"]["path"])
    replacement = b"?" if raw[-1:] != b"?" else b"!"
    wrong_actual = cases.write_bytes(wrong["root"] / "CORRUPTED_INERT_ORIGIN.fixture",
                                    raw[:-1] + replacement)
    wrong["originals"].append(wrong_actual)
    value = copy.deepcopy(wrong["manifest_value"])
    # Internal bytes/hash equality still holds. The real pinned() check must
    # read these retained wrong bytes and reject their claimed original digest.
    value["materializations"][0]["origin"] = {**wrong["origin"], "path": wrong_actual["path"]}
    wrong_manifest = cases.write_json(wrong["root"] / "WRONG_ORIGIN_MANIFEST.json", value)
    wrong["originals"].append(wrong_manifest)
    bad_config = {**wrong["config"], "frozen_asset_manifest": wrong_manifest}
    _, folder = _invoke(
        cases, calls, "wrong_origin_digest", "assets",
        {"root": str(wrong["receiver"]), "config": bad_config, "manifest": value,
         "wrong_origin_actual_pin": wrong_actual, "valid_original_pin": wrong["origin"]},
        lambda: production.assets(wrong["receiver"], bad_config), records,
        expected_exception=ValueError)
    cases.require(not pathlib.Path(wrong["destination"]["path"]).exists() and
                  not (wrong["receiver"] / "FIXED_ASSET_ADMISSION.json").exists(),
                  "rejected wrong bytes create no usable destination/admission")
    cases.immutable_check(wrong["originals"])
    cases.immutable_check([*fixture["originals"], copied, receipt])
    _deferred_absent(cases, wrong)
    _post(cases, folder, {"usable_destination_exists": False, "admission_receipt_exists": False,
                         "originals_and_earlier_positive_output_unchanged": True,
                         "assets_directory_may_exist": True,
                         "subsequent_consumer_calls_for_this_rejected_input": 0})
    return {"group": GROUPS[1], "status": "PASS", "positive_calls": 1, "rejected_calls": 2,
            "cases": list(cases.ASSET_CASES), "actual_A2_PASS_claimed": False,
            "formal_payloads_created_or_opened": 0}


def _retained_inventory(cases, root):
    retained = []
    for path in sorted(root.rglob("*")):
        cases.require(not path.is_symlink(), "no evidence symlink")
        if path.is_file():
            retained.append({"relative_path": str(path.relative_to(root)),
                             **cases.file_pin(path)})
    return retained


def run_admission_qualification(output_root, *, source_root, origin, after):
    """Called once by a separately authorized first-probe wrapper, never on import."""
    if not __debug__:
        raise RuntimeError("Python optimization is forbidden for this qualification")
    cases = _helpers()
    root, source_root = _path(output_root), _path(source_root)
    cases.require(type(origin) is dict and type(after) is dict, "original supplied sample objects")
    cases.require(root.parent.is_dir(), "wrapper pre-creates only the qualification parent")
    cases.make_dir(root)
    records, groups = [], []
    original_samples = copy.deepcopy({"origin": origin, "after": after})
    stage = "admission_source_guard"
    try:
        cases.write_json(root / "ORIGINAL_RUNTIME_SAMPLES.json", original_samples)
        source_before = _source_guard(cases, source_root)
        cases.write_json(root / "SOURCE_BEFORE.json", source_before)
        production = _production(cases, source_root)
        stage = GROUPS[0]
        groups.append(_origin_group(cases, production, root, source_root, origin, after, records))
        stage = GROUPS[1]
        groups.append(_asset_group(cases, production, root, source_root, records))
        cases.require({"origin": origin, "after": after} == original_samples,
                      "helper never mutates the actual original runtime samples")
        cases.immutable_check(source_before)
        cases.require([x["group"] for x in groups] == list(GROUPS) and
                      len(records) == 13 and sum(x["returned"] for x in records) == 2 and
                      sum(x["target"] == "initial_shared" for x in records) == 10 and
                      sum(x["target"] == "assets" for x in records) == 3, "fixed two-group roster")
        cases.write_json(root / "SOURCE_AFTER.json", _source_guard(cases, source_root))
        inventory = cases.write_json(root / "RETAINED_INPUTS_AND_OBSERVATIONS.json",
                                     _retained_inventory(cases, root))
        return cases.write_json(root / "RESULT.json", {
            "schema": "hepta.learn.har.a4-b1-admission-qualification.v1", "status": "PASS",
            "fixture_scope": cases.FIXTURE, "groups": groups,
            "groups_passed": 2, "groups_total": 2,
            "production_function_calls": {"initial_shared": 10, "assets": 3},
            "expected_rejections": 11, "calls": records, "retained_inventory": inventory,
            "actual_A2_PASS_claimed": False, "science_gate_calls": 0,
            "curator_calls": 0, "model_calls": 0, "Reader_calls": 0, "native_calls": 0,
            "formal_feature_or_label_payload_reads": 0, "old_20_or_gross_2_reruns": 0,
            "history_scope": "explicit artificial metadata; no actual historical cost coverage",
            "filesystem_scope": "create-only process-failure evidence; not a crash-atomic tree",
            "source_guard_scope": "used production modules and contracts; wrapper guards full bundle",
        })
    except BaseException as error:
        # A torn/failed evidence write cannot manufacture a PASS. Earlier inputs,
        # BEGIN, originals, and any returned bytes remain in this exact directory.
        try:
            cases.write_json(root / "FAILURE.json", {
                "schema": "hepta.learn.har.a4-b1-admission-qualification.failure.v1",
                "status": "STOPPED_NO_RETRY", "stage": stage, "groups_completed": groups,
                "calls_observed": records, "exception_type": type(error).__name__,
                "message": str(error), "traceback": traceback.format_exc(),
                "retained": _retained_inventory(cases, root),
                "remaining_cases_executed": False, "model_calls": 0,
            })
        except BaseException:
            pass
        raise
