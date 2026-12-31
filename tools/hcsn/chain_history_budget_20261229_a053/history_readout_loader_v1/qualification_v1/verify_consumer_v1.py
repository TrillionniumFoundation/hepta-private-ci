"""Independent saved-artifact reconciliation; no candidate or numpy import."""
from pathlib import Path
from fractions import Fraction
import gzip
import hashlib
import io
import json
import math
import os
import struct
import traceback
import zipfile

ROOT = Path(__file__).resolve().parent
ACTUAL = ROOT / "actual-v1/consume"
OUT = ROOT / "actual-v1/verify"
PINS = {}
CHECKS = 0


def need(condition, message):
    global CHECKS
    CHECKS += 1
    if not bool(condition):
        raise ValueError(message)


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def read(path, expected=None):
    path = Path(path)
    need(path.is_file() and not path.is_symlink(), "ordinary artifact")
    need(path.stat().st_size <= 16 * 1024**2, "bounded artifact")
    raw = path.read_bytes()
    value = pin(raw)
    if expected is not None:
        need(value == expected, "complete artifact identity: " + str(path))
    key = str(path)
    need(key not in PINS or PINS[key] == value, "artifact changed between reads")
    PINS[key] = value
    return raw


def retain(name, value):
    raw = (json.dumps(value, indent=2, allow_nan=False) + "\n").encode()
    with (OUT / name).open("xb") as handle:
        handle.write(raw)
        handle.flush()
        os.fsync(handle.fileno())


def main():
    plan_raw = read(ROOT / "RUN_PLAN_V1.json")
    plan = json.loads(plan_raw)
    need(plan["scope"] == "one fixed readonly historical consumer and independent reconciliation"
         and plan["retained_rows"] == 1536
         and plan["numerical_consumer_calls"] == 1, "fixed one-batch scope")
    for item in plan["inputs"]:
        read(ROOT / item["path"], item["pin"])
    terminal = json.loads(read(ACTUAL / "TERMINAL.json"))
    need(terminal["schema"] == "a053.readonly-consumer.bounded-actual.v1"
         and terminal["phase"] == "consume"
         and terminal["execution_complete"] is True and terminal["exit_code"] == 0
         and terminal["direct_child_reaped"] is True and terminal["group_empty"] is True
         and terminal["timed_out"] is False
         and terminal["signals"] == [] and terminal["errors"] == [], "original complete child lifecycle")
    expected_guards = {item["path"]: item["pin"] for item in plan["inputs"]}
    expected_guards["RUN_PLAN_V1.json"] = pin(plan_raw)
    guards = terminal["input_checks"]
    need(len(guards) == len(expected_guards)
         and len({item["path"] for item in guards}) == len(guards), "exact unique guard count")
    for item in guards:
        need(item["path"] in expected_guards and item["unchanged"] is True
             and item["before"] == item["after"] == expected_guards[item["path"]],
             "all source and input guards unchanged")

    expected_outputs = {"DISPATCH_INTENT.json", "PLAN.original.json", "STARTED.json",
                        "consumption.json", "stderr.log", "stdout.log"}
    outputs = terminal["outputs_before_terminal"]
    need(len(outputs) == len(expected_outputs)
         and {item["path"] for item in outputs} == expected_outputs, "closed consume output set")
    for item in outputs:
        read(ACTUAL / item["path"], item["pin"])
    need(read(ACTUAL / "PLAN.original.json") == plan_raw, "dispatched original plan")
    need(read(ACTUAL / "stderr.log") == b"", "empty successful stderr")
    intent = json.loads(read(ACTUAL / "DISPATCH_INTENT.json"))
    need(intent["argv"] == plan["phases"]["consume"]["argv"]
         and intent["cwd"] == str(ROOT), "exact actual consumer command")
    need(intent["child_wall_timeout_seconds"] == 60
         and intent["cpu_soft_hard_seconds"] == [40, 45]
         and intent["child_address_space_bytes"] == 1024**3
         and intent["blas_threads"] == 1 and intent["one_cpu_affinity"] is True,
         "actual child resource contract")
    started = json.loads(read(ACTUAL / "STARTED.json"))
    need(type(started["pid"]) is int and started["pid"] > 0
         and started["process_group"] == started["pid"]
         and started["retry"] is False, "original owned process identity")
    consumption_raw = read(ACTUAL / "consumption.json")
    value = json.loads(consumption_raw)
    stdout = json.loads(read(ACTUAL / "stdout.log"))
    need(stdout == {"output": str(ACTUAL / "consumption.json"),
                    **pin(consumption_raw), "rows": 1536,
                    "reference_match": True, "automatic_adoption": False},
         "stdout binds the complete actual output")
    need(value["schema"] == "a053.readonly-history-field-consumption.v1"
         and value["consumer_version"] == "a053.readonly-history-field-consumer.v1",
         "closed consumer report version")
    need(value["row_count"] == len(value["rows"]) == 1536
         and value["independent_historical_pairs"] == 768
         and value["numerical_readout_calls"] == 1, "one retained batch")
    false_fields = ("source_binding_is_execution_attestation", "selection_changed",
                    "online_state_generated", "automatic_adoption", "population_risk_guarantee",
                    "new_unseen_evidence", "class_labels_are_Stem_actions", "accuracy_computed")
    for name in false_fields:
        need(value[name] is False, "preserved boundary: " + name)
    for name in ("new_trajectories", "new_seeds", "observer_calls", "Stem_steps",
                 "Owner_calls", "training_calls", "solver_calls"):
        need(type(value[name]) is int and value[name] == 0, "zero forbidden call: " + name)
    need(value["score_semantics"] == "binary margin; not an asserted true posterior"
         and value["reference_scope"] == "known historical records only"
         and value["reference_score_bits_match"] is True
         and value["reference_predictions_match"] is True
         and value["original_inputs_unchanged"] is True, "precise report interpretation")

    candidate = ROOT / "candidate/tools/hcsn/chain_history_budget_20261229_a053/history_readout_loader_v1"
    role_paths = {"task_archive": ROOT / "inputs/TASK_EDIT_RESULTS.zip",
                  "field_archive": ROOT / "inputs/V32_FIELDS.npz",
                  "selection": ROOT / "inputs/V34_SELECTION.json",
                  "reference": ROOT / "inputs/V36_ROWS.published.json.gz",
                  "binding": candidate / "BINDING_V1.json", "loader": candidate / "history_readout.py"}
    need(set(value["inputs"]) == set(role_paths), "exact six consumer input roles")
    for role, path in role_paths.items():
        need(value["inputs"][role] == {"path": str(path), **pin(read(path))},
             "consumer original input role: " + role)
    need(value["consumer_source_sha256"] == pin(read(candidate / "consume_saved_history.py"))["sha256"],
         "exact original consumer bytes")
    plain = read(ROOT / "inputs/V36_ROWS.json", {
        "bytes": 2417078, "sha256": "9e4c908d02ff4025b078e23309c83935140e870419cf1771de09e52298e4f0b1"})
    compressed = read(role_paths["reference"], {
        "bytes": 377260, "sha256": "983a5fa91e179ef9244f9c80f70d697d27d84216f4558c4b4ee20d7c57a66561"})
    with gzip.GzipFile(fileobj=io.BytesIO(compressed)) as handle:
        need(handle.read(len(plain) + 1) == plain, "published gzip is exactly the original plain reference")
    reference = json.loads(plain)
    need(reference["schema"] == value["reference_schema"] == "a053.v36.heldout-row-readouts"
         and reference["representation"] == "hcsn" and reference["row_count"] == 1536
         and reference["independent_pairs"] == 768 and len(reference["rows"]) == 1536,
         "fixed original reference panel")
    need(reference["feature_order"] == ["original_24_hcsn", "unknown_bayes",
                                       "clock_gate", "majority", "last"], "original feature-order record")
    task = read(role_paths["task_archive"], {
        "bytes": 1369222, "sha256": "7d03df964ae56ff132114e5fba45355f45c3fed0d90791f373cd9bb21486f5c9"})
    member = "results/HELDOUT_EPISODES.jsonl.gz"
    with zipfile.ZipFile(io.BytesIO(task)) as archive:
        need(archive.namelist().count(member) == 1, "one original stored panel member")
        body = archive.read(member)
    need(pin(body) == {"bytes": 955493,
        "sha256": "7ffee9fb8b6c34433463f349540976c58af7e8ed6c09539ea59fcdfd41ea0cf4"},
         "original retained compressed member")
    with gzip.GzipFile(fileobj=io.BytesIO(body)) as handle:
        decoded = handle.read(32 * 1024**2 + 1)
    need(len(decoded) <= 32 * 1024**2, "bounded original panel decoding")
    records = [json.loads(line) for line in decoded.splitlines()]
    need(len(records) == len({row["row_id"] for row in records}) == 1536,
         "1536 unique original row IDs")

    scenarios = ("static_iid", "markov_iid", "forced_iid",
                 "static_long_shift", "markov_high_hazard", "double_switch")
    extras = ("unknown_bayes", "clock_gate", "majority", "last")
    feature_bytes = bytearray()
    score_bytes = bytearray()
    prediction_bytes = bytearray()
    metadata = ("row_id", "scenario", "seed", "pair", "mirror")
    for index, (row, old, observed) in enumerate(zip(records, reference["rows"], value["rows"])):
        scenario, within = divmod(index, 256)
        pair, side = divmod(within, 2)
        seed = 14010000 + 100000 * scenario + pair
        need(row["split"] == "heldout" and row["scenario"] == scenarios[scenario]
             and row["seed"] == seed and row["pair"] == pair
             and row["mirror"] == (1 if side == 0 else -1)
             and row["row_id"] == 2 * seed + side and old["row_index"] == index,
             "exact original row order and identity")
        need(all(row[key] == old[key] == observed[key] for key in metadata),
             "three-way original metadata correspondence")
        need(set(observed) == {*metadata, "score", "prediction_minus_plus"},
             "closed report row structure")
        core = row["features"]["hcsn"]
        need(len(core) == 24, "24 original coordinates")
        coordinates = [*core, *(row["scores"][name] for name in extras)]
        need(len(coordinates) == 28 and all(math.isfinite(float(x)) for x in coordinates),
             "28 finite original coordinates")
        feature_bytes.extend(struct.pack("<28d", *coordinates))
        expected_score = struct.pack("<d", old["observed_score"])
        need(struct.pack("<d", observed["score"]) == expected_score,
             "reported score preserves every original F64 bit")
        need(type(observed["prediction_minus_plus"]) is int
             and observed["prediction_minus_plus"] == old["prediction"]
             and old["prediction"] in (-1, 1), "original binary prediction")
        exact = Fraction(old["exact_score"])
        error = abs(Fraction.from_float(observed["score"]) - exact)
        need(str(error) == old["observed_absolute_error_exact"]
             and error <= Fraction(old["error_bound_exact"]),
             "unchanged original exact margin error certificate")
        need((1 if exact > 0 else -1) == observed["prediction_minus_plus"]
             and old["sign_resolved"] is True, "same resolved original sign certificate")
        score_bytes.extend(expected_score)
        prediction_bytes.extend(struct.pack("<b", old["prediction"]))
    feature_sha = hashlib.sha256(feature_bytes).hexdigest()
    need(feature_sha == value["feature_bytes_sha256"]
         == "10744d9064dc51590bc06e8a1f371dd3a5f6b077bd9379789fea2750e9c5eeff",
         "independently reconstructed original F64 feature bytes")
    need(value["scores_f64le_hex"] == score_bytes.hex()
         and value["predictions_i8_hex"] == prediction_bytes.hex(), "complete ordered raw outputs")
    prior = json.loads(read(ROOT / "prior-loader-evidence/LOADER_RESULTS.original.json", {
        "bytes": 5409, "sha256": "bd8191652e68ec259a91388ba8c7a61ca5d4052810eb0f0ad9b49fb0bfd6b2c1"}))
    need(prior["qualification_pass"] is True and prior["retained_row_interoperability_pass"] is True,
         "existing complete loader qualification")
    for key in ("field_identity", "feature_identity", "runtime_binding"):
        need(value[key] == prior[key], "unchanged qualified runtime and object binding: " + key)

    controls_root = ROOT / "actual-v1/controls"
    controls_terminal = json.loads(read(controls_root / "TERMINAL.json"))
    need(controls_terminal["schema"] == "a053.readonly-consumer.bounded-actual.v1"
         and controls_terminal["phase"] == "controls"
         and controls_terminal["execution_complete"] is True
         and controls_terminal["exit_code"] == 0 and controls_terminal["direct_child_reaped"] is True
         and controls_terminal["group_empty"] is True and controls_terminal["timed_out"] is False
         and controls_terminal["signals"] == [] and controls_terminal["errors"] == [],
         "original controls child completely finished")
    control_guards = controls_terminal["input_checks"]
    need(len(control_guards) == len(expected_guards)
         and {item["path"] for item in control_guards} == set(expected_guards),
         "complete controls original input guards")
    for item in control_guards:
        need(item["unchanged"] is True
             and item["before"] == item["after"] == expected_guards[item["path"]],
             "controls source and inputs unchanged")
    wrong_roles = ("task_archive", "field_archive", "selection", "reference_plain", "reference_gzip")
    controls_files = {"DISPATCH_INTENT.json", "PLAN.original.json", "STARTED.json",
                      "RESULTS.json", "stderr.log", "stdout.log",
                      "fixtures/existing_output_not_overwritten.output"}
    controls_files |= {"fixtures/" + name + "_wrong_identity.input" for name in wrong_roles}
    original_control_outputs = controls_terminal["outputs_before_terminal"]
    need(len(original_control_outputs) == len(controls_files)
         and {item["path"] for item in original_control_outputs} == controls_files,
         "closed original controls output set")
    for item in original_control_outputs:
        read(controls_root / item["path"], item["pin"])
    need(read(controls_root / "PLAN.original.json") == plan_raw
         and read(controls_root / "stderr.log") == b"", "original complete controls streams")
    control_intent = json.loads(read(controls_root / "DISPATCH_INTENT.json"))
    need(control_intent["argv"] == plan["phases"]["controls"]["argv"]
         and control_intent["cwd"] == str(ROOT), "exact controls command")
    controls = json.loads(read(controls_root / "RESULTS.json"))
    need(controls["schema"] == "a053.readonly-consumer.pre-numerical-controls.v1"
         and controls["qualification_pass"] is True
         and controls["software_controls"] == len(controls["controls"]) == 8
         and controls["accepted_reference_controls"] == 2 and controls["entry_rejections"] == 6
         and controls["loader_load_calls"] == controls["numerical_readout_calls"] == 0
         and controls["originals_unchanged"] is True, "fixed non-numerical controls")
    need(json.loads(read(controls_root / "stdout.log")) == {
        "qualification_pass": True, "software_controls": 8, "numerical_readout_calls": 0},
         "original controls stdout")

    reference_roles = {"reference_plain": ROOT / "inputs/V36_ROWS.json",
                       "reference_gzip": ROOT / "inputs/V36_ROWS.published.json.gz"}
    for index, name in enumerate(("reference_plain", "reference_gzip")):
        need(controls["controls"][index] == {
            "name": name + "_accepted", "accepted": True,
            "source_pin": pin(read(reference_roles[name])), "rows": 1536,
            "loader_load_calls": 0, "numerical_readout_calls": 0},
             "both formal reference encodings accepted without numerical calls")
    expected_reads = (1, 2, 3, 4, 4)
    for index, (name, count) in enumerate(zip(wrong_roles, expected_reads), start=2):
        item = controls["controls"][index]
        original_path = reference_roles[name] if name in reference_roles else role_paths[name]
        original = read(original_path)
        mutated = bytes((original[0] ^ 1,)) + original[1:]
        fixture = read(controls_root / ("fixtures/" + name + "_wrong_identity.input"))
        need(fixture == mutated and len(fixture) == len(original),
             "exact same-length negative fixture derived from its original")
        need(item == {
            "name": name + "_wrong_identity", "accepted": False,
            "expected_error": "unsupported original input identity",
            "observed_error": "unsupported original input identity",
            "counters": {"read_original": count, "decode_reference": 0,
                         "stored_features": 0, "load_fixed_module": 0},
            "fixture_pin": pin(mutated), "output_untouched": True,
            "numerical_readout_calls": 0}, "fixed pre-decoding wrong-identity rejection")
    sentinel = b"a053 existing output: must stay byte-identical\n"
    need(read(controls_root / "fixtures/existing_output_not_overwritten.output") == sentinel,
         "existing sentinel output preserved byte-for-byte")
    need(controls["controls"][7] == {
        "name": "existing_output_not_overwritten", "accepted": False,
        "expected_error": "output must be new; no implicit retry or overwrite",
        "observed_error": "output must be new; no implicit retry or overwrite",
        "counters": {"read_original": 0, "decode_reference": 0,
                     "stored_features": 0, "load_fixed_module": 0},
        "fixture_pin": None, "output_untouched": True, "numerical_readout_calls": 0},
         "existing output rejected before any input read")
    prior_terminal = json.loads(read(ROOT / "prior-loader-evidence/LOADER_TERMINAL.original.json", {
        "bytes": 9194, "sha256": "d61ff697f1e40194551c5daa143e721371449269a197e066b505c37ce3a81c8b"}))
    need(prior_terminal["execution_complete"] is True and prior_terminal["exit_code"] == 0
         and prior_terminal["direct_child_reaped"] is True
         and prior_terminal["group_empty"] is True, "original loader qualification complete")
    for path, expected in list(PINS.items()):
        need(pin(Path(path).read_bytes()) == expected, "all read originals remain unchanged")
    result = {
        "schema": "a053.readonly-consumer.independent-reconciliation.v1",
        "qualification_pass": True, "independent_verifier_uses_numpy": False,
        "independent_verifier_imports_candidate": False,
        "retained_rows": 1536, "retained_pairs": 768, "software_controls": 8,
        "consumer_numerical_readouts": 1, "controls_numerical_readouts": 0,
        "verifier_numerical_readouts": 0, "feature_bytes_sha256": feature_sha,
        "all_original_score_bits_match": True, "all_original_predictions_match": True,
        "original_exact_margin_certificates_preserved": True,
        "both_reference_encodings_bound": True, "existing_output_preserved": True,
        "predicate_count": CHECKS, "predicate_count_is_not_experiment_count": True,
        "accuracy_recomputed": False, "new_trajectories": 0, "new_seeds": 0,
        "online_history_qualified": False, "Stem_ACT_qualified": False,
        "Owner_integration_qualified": False, "population_risk_guarantee": False,
        "automatic_adoption": False, "automatic_retry": False,
        "read_original_pins": PINS, "originals_unchanged": True,
    }
    retain("RESULTS.json", result)
    print(json.dumps({"qualification_pass": True, "rows": 1536,
                      "predicate_count": CHECKS, "numerical_readouts": 0}), flush=True)


if __name__ == "__main__":
    try:
        main()
    except BaseException as error:
        retain("FAILURE.json", {"type": type(error).__name__, "error": str(error),
                               "traceback": traceback.format_exc(), "automatic_retry": False})
        raise
