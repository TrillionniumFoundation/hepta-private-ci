"""One bounded read-only extraction of four original NPZs; no numerical library."""
from fractions import Fraction
import hashlib
import io
import math
from pathlib import Path
import platform
import struct
import sys
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
import prep_common as common
from prep_common import require, identity, strict_json, bind_input, write_bytes, write_json

PINS = {
    "old_request": {"bytes": 8854, "sha256": "21e1643940d76fe5fd955b518a0cf184307ea70d8d81a0e14995e36b424e8dac"},
    "old_operator": {"bytes": 23573, "sha256": "fa14a7edc1d7b15a6f72d3cb7c736717abc94e308a217babfdbbcd684cd404c5"},
    "old_audit_public": {"bytes": 13693, "sha256": "67a60a41d731e1a87d797062356a58a404247ef90a5d3d4cc211f0e529c668ea"},
    "old_inputs": {"bytes": 12060, "sha256": "54ae17f938ad30bb7dbaf630d680457485346c86eb2d874d7efad2b7c10ea065"},
    "old_protocol": {"bytes": 4163, "sha256": "43e8b4de5ea5e2eb201ef0a5584ca8403bba39dbfade05ca9c2671a0b0150af0"},
    "old_software": {"bytes": 1399, "sha256": "834f679c544e2917d9ead0e729446678a81ede6f3f351493e9b9ceab35ef8836"},
    "old_archive": {"bytes": 23020326, "sha256": "d229f2aef6c4417fc213a426ccbe70aeae3494fc6c5068fb02470dc0e34f7484"},
}
BASE = "science/science/"
ROWS = (0, 2502, 4797)
V, D = 50304, 128
NPZ_NAMES = ("PARENT_TARGET.npz", "PARENT_PROTECT.npz", "CANDIDATE_TEACHER.npz", "CANDIDATE_PATCH.npz")


def outside_payload(raw, rows):
    require(type(rows) is tuple and list(rows) == sorted(set(rows)), "OUTSIDE_ROW_ORDER")
    pieces, start = [], 0
    for row in rows:
        require(type(row) is int and 0 <= row < len(raw)//4, "OUTSIDE_ROW_RANGE")
        pieces.append(bytes(raw[start:4*row]))
        start = 4*(row+1)
    pieces.append(bytes(raw[start:]))
    return b"".join(pieces)


def edited_payload(raw, rows):
    return b"".join(bytes(raw[4*j:4*(j+1)]) for j in rows)


def summarize_native_row(raw, rows, work, with_exp):
    """Generic tiny-fixture helper; production caller separately fixes V/ROWS."""
    require(len(raw) % 4 == 0 and 1 <= len(raw)//4 <= V, "ROW_BYTES")
    values = []
    selected = outside = None
    selected_value = outside_value = None
    row_set = set(rows)
    require(len(row_set) == len(rows) and 0 < len(rows) < len(raw)//4, "ROW_SET")
    for index, (value,) in enumerate(struct.iter_unpack("<f", raw)):
        work["native_f32_words_inspected"] += 1
        require(math.isfinite(value), "NONFINITE_NATIVE_ROW")
        values.append(value)
        if selected is None or value > selected_value:
            selected, selected_value = index, value
        if index not in row_set and (outside is None or value > outside_value):
            outside, outside_value = index, value
    require(outside is not None and all(type(j) is int and 0 <= j < len(values) for j in rows), "EDITED_NATIVE_INDEX")
    record = {"argmax": selected, "outside_argmax": outside,
              "outside_max_f32_hex": float(outside_value).hex(),
              "outside_sha256": hashlib.sha256(outside_payload(raw, rows)).hexdigest()}
    if not with_exp:
        return record
    exponentials = []
    for value in values:
        work["exp_attempted"] += 1
        require(work["exp_attempted"] <= common.PREPARATION_PROTOCOL["maximum_exp_calls"], "EXP_CALL_CAP")
        term = math.exp(value - selected_value)
        work["exp_returned"] += 1
        if term == 0:
            work["exp_zero_observed"] += 1
        require(math.isfinite(term) and term > 0, "EXP_NONFINITE_OR_UNDERFLOW")
        exponentials.append(term)
        work["exp_validated"] += 1
    work["fsum_attempted"] += 1
    require(work["fsum_attempted"] <= common.PREPARATION_PROTOCOL["maximum_fsum_calls"], "FSUM_CALL_CAP")
    total = math.fsum(value for index, value in enumerate(exponentials) if index not in row_set)
    work["fsum_returned"] += 1
    require(math.isfinite(total) and 0 < exponentials[outside] <= total, "OUTSIDE_SUM")
    work["fsum_validated"] += 1
    record["binary64_probability_summary"] = {
        "shift_hex": float(selected_value).hex(),
        "edited_unnormalized_hex": [exponentials[j].hex() for j in rows],
        "outside_unnormalized_hex": total.hex(),
        "outside_max_unnormalized_hex": exponentials[outside].hex(),
        "normalization": "not performed here; later exact Fraction normalization",
        "scope": "binary64 exp/fsum approximation, no enclosure of true softmax"}
    return record


def load_selected_members(raw, old_request, old_operator, work):
    expected = {r["name"]: r for r in old_request["artifact_inventory"]}
    require(len(expected) == len(old_request["artifact_inventory"]) == 21, "OLD_INVENTORY_ROSTER")
    contents = old_request["archive_contents"]
    require(contents["name"] == "ARCHIVE_CONTENTS.json", "OLD_CONTENTS_NAME")
    expected[contents["name"]] = contents
    require(old_operator["artifact_inventory"] == old_request["artifact_inventory"], "OLD_OPERATOR_INVENTORY")
    wanted = {"ARCHIVE_CONTENTS.json"} | {BASE+n for n in NPZ_NAMES} | {
        BASE+"RESULTS.json", BASE+"CANDIDATE_MANIFEST.json", BASE+"LOAD_SCHEMA.private.json", BASE+"OUTPUT_MANIFEST.json"}
    work["outer_archives_attempted"] += 1
    result = {}
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        entries = archive.infolist()
        require(len(entries) == 22 and {x.filename for x in entries} == set(expected), "OUTER_FULL_MEMBER_ROSTER")
        require(sum(x.file_size for x in entries) <= 32*1024**2, "OUTER_EXPANDED_CAP")
        for entry in entries:
            pin = expected[entry.filename]
            require(entry.file_size == pin["bytes"] and not entry.is_dir() and
                    not entry.flag_bits & 1 and entry.compress_type in (0, 8), "OUTER_MEMBER_FORMAT_SIZE")
            if entry.filename not in wanted:
                continue
            work["selected_members_attempted"] += 1
            data = archive.read(entry)
            work["selected_member_bytes_returned"] += len(data)
            require(identity(data) == {k: pin[k] for k in ("bytes", "sha256")}, "SELECTED_MEMBER_IDENTITY")
            result[entry.filename] = data
            work["selected_members_completed"] += 1
    require(set(result) == wanted, "SELECTED_MEMBER_COVERAGE")
    work["outer_archives_completed"] += 1
    require(strict_json(result["ARCHIVE_CONTENTS.json"]) == {
        "artifact_errors": [], "files": old_request["artifact_inventory"],
        "missing_science_is_not_zero_work": True}, "OLD_CONTENTS_BINDING")
    return result


def stage_panel(name, n, labels, scientific, members, reader, work):
    stage = name.removesuffix(".npz").lower()
    entry = scientific["native_stage_artifacts"][stage]
    require(entry["path"] == name and identity(members[BASE+name]) ==
            {k: entry[k] for k in ("bytes", "sha256")}, "STAGE_NPZ_IDENTITY")
    expected = {"call_ids": ([n], "int64", n*8), "hidden": ([n, D], "float32", n*D*4),
                "logits": ([n, V], "float32", n*V*4)}
    require(set(entry["arrays"]) == set(expected), "STAGE_ARRAY_ROSTER")
    for key, (shape, dtype, size) in expected.items():
        r = entry["arrays"][key]
        require(r["shape"] == shape and r["dtype"] == dtype and r["bytes"] == size, "STAGE_ARRAY_LAYOUT")
    panel = reader.npz(members[BASE+name], entry["arrays"], work)
    records = [r for r in scientific["forward_records"] if r["stage"] == stage]
    require(len(records) == n and panel["call_ids"].int64() == [r["call_id"] for r in records], "STAGE_CALL_IDS")
    for index, (record, label) in enumerate(zip(records, labels)):
        require(record["label"] == label["id"] and record["input_ids"] == label["input_ids"] and
                record["input_length"] == len(label["input_ids"]), "STAGE_PREFIX_LABEL_BINDING")
        require(record["completed"] is True and record["validated"] is True and
                record["model_invocation_attempted"] is True, "STAGE_COMPLETION_BINDING")
        require(identity(panel["hidden"].row(index))["sha256"] == record["hidden_sha256"] and
                identity(panel["logits"].row(index))["sha256"] == record["logits_sha256"], "INDIVIDUAL_CAPTURE_SHA")
    return panel, records


def new_work():
    return {key: 0 for key in (
        "outer_archives_attempted", "outer_archives_completed", "selected_members_attempted", "selected_members_completed",
        "selected_member_bytes_returned", "npz_archives_attempted", "npz_archives_completed", "npy_members_attempted",
        "npy_members_completed", "npy_member_bytes_read", "hidden_words_inspected", "native_f32_words_inspected",
        "exp_attempted", "exp_returned", "exp_validated", "exp_zero_observed", "fsum_attempted", "fsum_returned", "fsum_validated")}


def perform(request, protocol, out, result):
    require(type(request) is dict and set(request) == {"schema", "mode", "source_freeze_sha256", "inputs"}, "REQUEST_KEYS")
    require(request["schema"] == "pft.kl.preparation-request.v1" and request["mode"] == "capsule", "REQUEST_MODE")
    require(type(request["inputs"]) is dict and set(request["inputs"]) == set(PINS), "INPUT_ROLE_ROSTER")
    require(sys.byteorder == "little" and sys.float_info.mant_dig == 53 and sys.float_info.max_exp == 1024, "HOST_FLOAT64_FORMAT")
    work = new_work()
    result["capsule_work"] = work
    raw = {role: bind_input(role, request["inputs"][role], pin, result)
           for role, pin in PINS.items()}
    old_request, old_operator, old_audit, inputs, old_protocol, software = (
        strict_json(raw[k]) for k in ("old_request", "old_operator", "old_audit_public", "old_inputs", "old_protocol", "old_software"))
    require(old_request["archive"]["identity"] == PINS["old_archive"] and
            old_request["operator"]["identity"] == PINS["old_operator"], "ORIGINAL_REQUEST_BINDING")
    require(old_operator["status"] == "completed_passed" and old_operator["source_unchanged"] is True and
            old_operator["source_before"] == old_operator["source_after"] == old_request["scientific_sources"], "ORIGINAL_SOURCE_RESULT")
    require(old_audit["status"] == "passed" and old_audit["failed_checks"] == [] and
            old_audit["source_and_inputs_unchanged_after"] is True and
            old_audit["all_planned_actual_checks_completed"] is True, "ORIGINAL_INDEPENDENT_AUDIT")
    require(inputs["N"] == 12 and inputs["edited_token_ids"] == list(ROWS) and inputs["eos_id"] == 0 and
            len(inputs["target_prefixes"]) == 12 and len(inputs["protected_prefixes"]) == 32, "ORIGINAL_INPUT_GEOMETRY")
    require(len(inputs["targets"]) == 4 and all(r["K"] == 3 and len(r["target_ids"]) == 3 and
            r["target_ids"][-1] == 0 and all(t in ROWS and t != 0 for t in r["target_ids"][:-1])
            for r in inputs["targets"]), "ORIGINAL_GREEDY_EOS_GEOMETRY")
    require(all(r["target_id"] in ROWS for r in inputs["target_prefixes"]), "ORIGINAL_TARGET_ROW_IDS")
    labels = inputs["target_prefixes"] + inputs["protected_prefixes"]
    require(len({tuple(x["input_ids"]) for x in labels}) == 44 and
            all(x["input_ids"] and all(type(i) is int and 0 < i < V for i in x["input_ids"]) for x in labels), "ORIGINAL_PREFIX_DISJOINTNESS")
    members = load_selected_members(raw["old_archive"], old_request, old_operator, work)
    scientific = strict_json(members[BASE+"RESULTS.json"])
    manifest = strict_json(members[BASE+"CANDIDATE_MANIFEST.json"])
    loader = strict_json(members[BASE+"LOAD_SCHEMA.private.json"])
    output = strict_json(members[BASE+"OUTPUT_MANIFEST.json"])
    require(scientific["status"] == "completed_passed" and scientific["completed"] is True and
            scientific["software"] == software and scientific["protocol_sha256"] == PINS["old_protocol"]["sha256"] and
            scientific["candidate_manifest_sha256"] == identity(members[BASE+"CANDIDATE_MANIFEST.json"])["sha256"], "SCIENTIFIC_METADATA_BINDING")
    require(scientific["loader_schema"] == loader and loader["actual_output_parameter_key"] == "lm_head.weight" and
            scientific["parent_restored_bitwise"] is True and scientific["cleanup_errors"] == [] and
            scientific["parent_parameter_state"] == scientific["restored_parent_parameter_state"], "PARENT_ROLE_AND_RESTORATION")
    parent = scientific["parent_parameter_state"]
    require(len(parent) == 76 and parent["lm_head.weight"]["sha256"] == old_protocol["parent_f32_head_sha256"] and
            manifest["parent_head_sha256"] == old_protocol["parent_f32_head_sha256"] and
            manifest["model_sha256"] == old_protocol["model_sha256"], "PARENT_FIELD_BINDING")
    require(all(scientific["after_patch_parameter_state"][k] == v for k, v in parent.items() if k != "lm_head.weight"), "NONHEAD_75_UNCHANGED")
    require(output["completed"] is True and output["scientific_gates_passed"] is True, "OUTPUT_COMPLETED")
    inventory = {r["name"]: {k: r[k] for k in ("bytes", "sha256")} for r in old_request["artifact_inventory"]}
    require({BASE+r["path"]: {k: r[k] for k in ("bytes", "sha256")} for r in output["files"]} ==
            {n: r for n, r in inventory.items() if n.startswith(BASE) and n != BASE+"OUTPUT_MANIFEST.json"}, "OUTPUT_FULL_ROSTER")
    import f32_exact
    import npz_reader
    for module in (common, f32_exact, npz_reader):
        require(Path(module.__file__).resolve() == Path(__file__).with_name(module.__name__+".py").resolve(), "IMPORT_SOURCE_PATH")
    target, target_records = stage_panel("PARENT_TARGET.npz", 12, inputs["target_prefixes"], scientific, members, npz_reader, work)
    protect, protect_records = stage_panel("PARENT_PROTECT.npz", 32, inputs["protected_prefixes"], scientific, members, npz_reader, work)
    baseline, baseline_records = stage_panel("CANDIDATE_TEACHER.npz", 12, inputs["target_prefixes"], scientific, members, npz_reader, work)
    require(set(manifest["arrays"]) == {"row_ids", "rows", "original_rows"}, "PATCH_ARRAY_ROSTER")
    require(manifest["file"]["path"] == "CANDIDATE_PATCH.npz" and
            identity(members[BASE+"CANDIDATE_PATCH.npz"]) ==
            {k: manifest["file"][k] for k in ("bytes", "sha256")}, "PATCH_ARCHIVE_MANIFEST_BINDING")
    patch = npz_reader.npz(members[BASE+"CANDIDATE_PATCH.npz"], manifest["arrays"], work)
    require(patch["row_ids"].shape == (3,) and patch["row_ids"].int64() == list(ROWS) and
            all(patch[k].shape == (3, D) and patch[k].descr == "<f4" for k in ("rows", "original_rows")), "PATCH_GEOMETRY")
    for panel in (target, protect, baseline):
        f32_exact.finite_vector(panel["hidden"].payload, work)
    for key in ("rows", "original_rows"):
        f32_exact.finite_vector(patch[key].payload, work)
    target_meta, protect_meta, old_teacher_meta = [], [], []
    for i, label in enumerate(inputs["target_prefixes"]):
        a, b = target["logits"].row(i), baseline["logits"].row(i)
        require(bytes(target["hidden"].row(i)) == bytes(baseline["hidden"].row(i)) and
                outside_payload(a, ROWS) == outside_payload(b, ROWS), "BASELINE_HIDDEN_OR_OUTSIDE_CHANGED")
        target_meta.append({**label, "old_call_id": target_records[i]["call_id"],
                            "hidden_sha256": target_records[i]["hidden_sha256"],
                            "logits_sha256": target_records[i]["logits_sha256"],
                            **summarize_native_row(a, ROWS, work, True)})
        old_teacher_meta.append({"id": label["id"], "old_call_id": baseline_records[i]["call_id"],
                                 "logits_sha256": baseline_records[i]["logits_sha256"],
                                 **summarize_native_row(b, ROWS, work, False)})
    for i, label in enumerate(inputs["protected_prefixes"]):
        protect_meta.append({**label, "old_call_id": protect_records[i]["call_id"],
                             "hidden_sha256": protect_records[i]["hidden_sha256"],
                             "logits_sha256": protect_records[i]["logits_sha256"],
                             **summarize_native_row(protect["logits"].row(i), ROWS, work, False)})
    work["exp_attempted"] += 1
    alpha = math.exp(float(Fraction(5001, 5000)))
    work["exp_returned"] += 1
    require(math.isfinite(alpha) and alpha > 1, "ALPHA_FLOAT64")
    work["exp_validated"] += 1
    require(work["exp_attempted"] == work["exp_validated"] == 603649 and
            work["fsum_attempted"] == work["fsum_validated"] == 12 and
            work["npz_archives_attempted"] == work["npz_archives_completed"] == 4 and
            work["npy_members_attempted"] == work["npy_members_completed"] == 12, "PREDECLARED_WORK_COVERAGE")
    pieces = [
        ("row_ids", (3,), "int64", bytes(patch["row_ids"].payload)),
        ("target_hidden", (12, D), "float32", bytes(target["hidden"].payload)),
        ("protect_hidden", (32, D), "float32", bytes(protect["hidden"].payload)),
        ("parent_rows", (3, D), "float32", bytes(patch["original_rows"].payload)),
        ("v3_rows", (3, D), "float32", bytes(patch["rows"].payload)),
        ("target_native_edited", (12, 3), "float32", b"".join(edited_payload(target["logits"].row(i), ROWS) for i in range(12))),
        ("v3_teacher_edited", (12, 3), "float32", b"".join(edited_payload(baseline["logits"].row(i), ROWS) for i in range(12))),
        ("protect_native_edited", (32, 3), "float32", b"".join(edited_payload(protect["logits"].row(i), ROWS) for i in range(32))),
    ]
    arrays, offset = {}, 0
    for name, shape, dtype, data in pieces:
        arrays[name] = {"offset": offset, "shape": list(shape), "dtype": dtype, **identity(data)}
        offset += len(data)
    binary = b"".join(data for _, _, _, data in pieces)
    require(len(binary) == protocol["capsule_binary_bytes"] == 26296, "CAPSULE_BINARY_LENGTH")
    data_record = write_bytes(out / "CAPSULE_DATA.bin", binary, result["trace"], 26296)
    capsule = {"schema": "pft.pythia.kl-reuse-capsule.v1", "origin_pins": PINS,
               "source_before_after_original": old_operator["source_before"],
               "old_archive_inventory": old_request["artifact_inventory"],
               "old_scientific_protocol": old_protocol, "old_software_lock": software,
               "data": data_record, "arrays": arrays, "edited_rows": list(ROWS),
               "targets": inputs["targets"], "eos_id": inputs["eos_id"],
               "target_prefixes": target_meta, "protected_prefixes": protect_meta,
               "v3_teacher": old_teacher_meta, "parent_parameter_state": parent,
               "old_v3_parameter_state": scientific["after_patch_parameter_state"],
               "v3_update_norm_from_prior_independent_audit": old_audit["stored_update_rederived"],
               "gamma": "5001/5000", "alpha_binary64_hex": alpha.hex(),
               "probability_preparation": {
                   "python": platform.python_version(), "machine": platform.machine(),
                   "math_module_basename": Path(math.__file__).name if getattr(math, "__file__", None) else None,
                   "libm_binary_dependency_closure_verified": False,
                   "math_work": dict(work), "no_true_exp_log_error_enclosure": True},
               "scope": "known public checkpoint and public synthetic inputs; no new model or optimizer"}
    meta_record = write_json(out / "CAPSULE.json", capsule, result["trace"], protocol["capsule_metadata_cap_bytes"])
    result["capsule_math_environment"] = capsule["probability_preparation"]
    return [data_record, meta_record]


if __name__ == "__main__":
    raise SystemExit(common.run_cli(perform, "capsule"))
