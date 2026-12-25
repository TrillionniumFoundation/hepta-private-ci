"""One bounded byte-only admission of the completed common Q147 output.
Source preparation only until the exact protocol, original upstream terminal,
all inputs and request are reviewed. No float, Fraction, NumPy, compiler, model,
solver, oracle, ELF loading, candidate creation, or native entry is used here.
"""
from pathlib import Path
import ast
import hashlib
import importlib
import io
import json
import os
import resource
import stat
import struct
import sys
import time
import traceback
import zipfile

KEY = "wsp601614-q147-shared-native-metadata-20261220-v2"
COMMON_KEY = "wsp601614-q147-same939b-common-20261220-v1"
CPU0, WALL0 = time.process_time(), time.monotonic()
COUNTS = {"shared_decodes_started": 0, "shared_decodes_returned": 0,
          "dense_NPZ_files_checked": 0, "dense_rows_checked": 0,
          "dense_A_words_bound": 0, "source_imports": 0,
          "common_compiler_model_solver_native_calls": 0}
ROOT = Path(__file__).resolve().parent
OUT = None
LAST = "module_loaded"
EVENT_FAILED = False
PINS = {}
DENIALS = []
GATE = None

def need(ok, why):
    if not ok:
        raise ValueError(why)

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def pin(raw):
    return {"bytes": len(raw), "sha256": sha(raw)}

def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"),
                       allow_nan=False) + "\n").encode()

def parse(raw):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            need(key not in result, "unique JSON key")
            result[key] = value
        return result
    def nonfinite(_):
        raise ValueError("nonfinite JSON number")
    return json.loads(raw, object_pairs_hook=unique, parse_constant=nonfinite)

def stable_read(path, maximum):
    p = Path(path)
    need(p.is_absolute() and p.resolve() == p, "canonical absolute pinned path")
    fd = os.open(p, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW)
    try:
        before = os.fstat(fd)
        need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
             and 0 <= before.st_size <= maximum, "bounded single-link regular input")
        chunks = []
        remaining = before.st_size
        while remaining:
            b = os.read(fd, min(remaining, 1 << 20))
            need(b, "complete pinned input")
            chunks.append(b)
            remaining -= len(b)
        need(os.read(fd, 1) == b"", "no trailing bytes")
        after, current = os.fstat(fd), p.lstat()
        fields = ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns",
                  "st_nlink", "st_mode")
        need(all(getattr(before, n) == getattr(after, n) == getattr(current, n)
                 for n in fields), "input stable through whole read")
        return b"".join(chunks)
    finally:
        os.close(fd)

def pinned(item, maximum):
    need(set(item) == {"path", "bytes", "sha256"}
         and type(item["bytes"]) is int and 0 <= item["bytes"] <= maximum,
         "exact bounded original-file pin")
    b = stable_read(item["path"], maximum)
    need(pin(b) == {k: item[k] for k in ("bytes", "sha256")}, "pinned complete file")
    return b

def new_file(path, raw, limit=1 << 20):
    need(len(raw) <= limit, "bounded metadata output")
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        offset = 0
        while offset < len(raw):
            n = os.write(fd, raw[offset:])
            need(n > 0, "complete metadata write")
            offset += n
        os.fsync(fd)
    finally:
        os.close(fd)
    directory = os.open(Path(path).parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(directory)
    finally:
        os.close(directory)
    return pin(raw)

def event(stage, detail=None):
    global LAST, EVENT_FAILED
    LAST = stage
    if OUT is None:
        return
    need(not EVENT_FAILED, "no append after uncertain metadata write")
    raw = canonical({"stage": stage, "detail": detail, "counts": dict(COUNTS)})
    fd = None
    try:
        p = OUT / "EVENTS.jsonl"
        current_size = p.stat().st_size if p.exists() else 0
        need(current_size + len(raw) <= 65536, "complete bounded event log")
        fd = os.open(p, os.O_WRONLY | os.O_CREAT | os.O_APPEND | os.O_NOFOLLOW, 0o600)
        offset = 0
        while offset < len(raw):
            n = os.write(fd, raw[offset:])
            need(n > 0, "complete event append")
            offset += n
        os.fsync(fd)
    except BaseException:
        EVENT_FAILED = True
        raise
    finally:
        if fd is not None:
            try:
                os.close(fd)
            except BaseException:
                EVENT_FAILED = True
                raise

def budget(stage):
    event(stage)
    need(time.process_time() - CPU0 < 18
         and time.monotonic() - WALL0 < 25, "fixed byte-gate CPU18/wall25 limit")

def forbid_extra_work():
    forbidden = {"numpy", "scipy", "torch", "jax", "tensorflow", "ctypes",
                 "compile_same_q147_rows", "shared_q147_codec", "fractions",
                 "native_sweep", "dual_reference", "functional_cases"}
    need(not any(n.split(".", 1)[0] in forbidden for n in sys.modules),
         "no numerical, native or compiler module inherited")
    def audit(name, args):
        if name.startswith(("socket.", "ctypes.")) or name in {
                "subprocess.Popen", "os.system", "os.fork", "os.forkpty",
                "os.posix_spawn", "os.exec", "pty.spawn"}:
            DENIALS.append(name)
            raise PermissionError("byte admission forbids process/network/native")
        if name == "import" and args and str(args[0]).split(".", 1)[0] in forbidden:
            DENIALS.append("import:" + str(args[0]))
            raise PermissionError("no numerical/compiler/native import")
    sys.addaudithook(audit)

def npy_payload(raw, dtype, shape):
    need(raw[:6] == b"\x93NUMPY" and raw[6:8] in (b"\x01\x00", b"\x02\x00"),
         "original bounded NPY format")
    version = raw[6]
    header_size = 2 if version == 1 else 4
    need(len(raw) >= 8 + header_size, "complete NPY header length")
    n = int.from_bytes(raw[8:8 + header_size], "little")
    start, end = 8 + header_size, 8 + header_size + n
    need(0 < n <= 65536 and end <= len(raw), "bounded complete original NPY header")
    header = ast.literal_eval(raw[start:end].decode("latin1"))
    need(type(header) is dict and set(header) == {"descr", "fortran_order", "shape"},
         "exact original NPY header fields")
    need(header["descr"] == dtype and header["fortran_order"] is False
         and header["shape"] == tuple(shape), "unchanged shape/dtype/row-major order")
    size = 8 if dtype == "<f8" else 4
    for dimension in shape:
        need(type(dimension) is int and dimension >= 0, "finite array shape")
        size *= dimension
    need(len(raw) - end == size, "complete raw array extent")
    return raw[end:]

def bind_dense_blocks(raw, manifest, report):
    need(manifest["complete"] is True and manifest["row_count"] == 13165
         and manifest["same_rows_for_future_native"] is True
         and len(manifest["blocks"]) == 7, "complete seven dense blocks")
    A_sha, rhs_sha, ids_sha = hashlib.sha256(), hashlib.sha256(), hashlib.sha256()
    all_ids = bytearray()
    for k, block in enumerate(manifest["blocks"]):
        budget("dense_original_block_" + str(k))
        lo, hi = 2048 * k, min(2048 * (k + 1), 13165)
        n = hi - lo
        key = "matrix_" + str(k)
        packed = raw[key]
        need(block["path"] == "MATRIX_%d.npz" % k
             and block["first_row"] == lo and block["end_row"] == hi
             and pin(packed) == {a: block[a] for a in ("bytes", "sha256")},
             "same original dense block pin and complete row partition")
        with zipfile.ZipFile(io.BytesIO(packed), "r") as z:
            info = z.infolist()
            need(len(info) == 3 and {x.filename for x in info} == {
                    "A.npy", "rhs.npy", "identities.npy"},
                 "complete unique original dense block members")
            arrays = {}
            for name, dtype, shape in (("A.npy", "<f8", [n, 147]),
                                       ("rhs.npy", "<f8", [n]),
                                       ("identities.npy", "<i4", [n, 5])):
                item = z.getinfo(name)
                maximum = n * (147 * 8 if name == "A.npy" else
                               8 if name == "rhs.npy" else 20) + 65548
                need(not item.is_dir() and not (item.flag_bits & 1)
                     and item.file_size <= maximum, "bounded original NPY member")
                arrays[name] = npy_payload(z.read(item), dtype, shape)
        for name, payload, shape in (("A", arrays["A.npy"], [n, 147]),
                                      ("rhs", arrays["rhs.npy"], [n])):
            need(block[name] == {"dtype": "<f8", "shape": shape, **pin(payload)},
                 "independent original dense-array payload pin")
        A_sha.update(arrays["A.npy"])
        rhs_sha.update(arrays["rhs.npy"])
        ids_sha.update(arrays["identities.npy"])
        all_ids.extend(arrays["identities.npy"])
        COUNTS["dense_NPZ_files_checked"] += 1
        COUNTS["dense_rows_checked"] += n
        COUNTS["dense_A_words_bound"] += n * 147
    need(report["A"] == {"dtype": "<f8", "shape": [13165, 147],
                        "bytes": 13165 * 147 * 8, "sha256": A_sha.hexdigest()}
         and report["rhs"] == {"dtype": "<f8", "shape": [13165],
                              "bytes": 13165 * 8, "sha256": rhs_sha.hexdigest()},
         "entire original dense A and directed RHS commitments")
    need(bytes(all_ids) == raw["identities"]
         and rhs_sha.hexdigest() == sha(raw["rhs"]),
         "shared row identity and RHS bytes equal complete original dense outputs")
    return {"dense_A_sha256": A_sha.hexdigest(),
            "dense_rhs_sha256": rhs_sha.hexdigest(),
            "dense_identity_words_sha256": ids_sha.hexdigest(),
            "rows": 13165, "complete_original_blocks": 7}

def assert_criteria(documents, criteria):
    need(type(criteria) is list and 2 <= len(criteria) <= 16,
         "explicit reviewed official completion and collection criteria")
    roles = set()
    for item in criteria:
        need(set(item) == {"role", "json_path", "equals"}
             and item["role"] in ("official_terminal", "collection_receipt"),
             "original official completion role")
        path = item["json_path"]
        need(type(path) is list and 1 <= len(path) <= 8
             and all(type(k) in (str, int) for k in path),
             "fixed original JSON field path")
        value = documents[item["role"]]
        for key in path:
            value = value[key]
        need(type(value) is type(item["equals"]) and value == item["equals"],
             "actual original completion criterion")
        roles.add(item["role"])
    need(roles == {"official_terminal", "collection_receipt"},
         "both official terminal and full collection bound")

def local_archive_completion(raw, p, original, result, retained):
    need(p["upstream_evidence_kind"] == "current_session_local_process_and_outputs_archive",
         "explicit local venue; legacy role names do not assert cloud attestation")
    terminal = parse(raw["official_terminal"])
    need(terminal["scientific_key"] == COMMON_KEY
         and terminal["official_Colab_attestation_claimed"] is False
         and terminal["cloud_identity_replayed"] is False
         and terminal["original_cloud_business_state_modified"] is False
         and terminal["automatic_retry"] is False and terminal["launch_error"] is None
         and "error" not in terminal and "cleanup_error_type" not in terminal
         and terminal["envelope_sha256"] == p["upstream_local_envelope_sha256"],
         "original local terminal and unchanged cloud unknown state")
    expected = p["local_outputs_archive_members"]
    need(type(expected) is dict and len(expected) == 10,
         "ten original metadata archive members")
    with zipfile.ZipFile(io.BytesIO(raw["collection_receipt"])) as z:
        infos = z.infolist()
        need(len(infos) == len(expected) and {i.filename for i in infos} == set(expected)
             and sum(i.file_size for i in infos) <= 262144,
             "complete bounded original local outputs archive")
        members = {}
        for info in infos:
            need(Path(info.filename).name == info.filename and not info.is_dir()
                 and not info.flag_bits & 1 and info.file_size <= 65536
                 and info.compress_type in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED),
                 "safe original metadata member")
            members[info.filename] = z.read(info)
            need(pin(members[info.filename]) == expected[info.filename],
                 "entire actual archive member pin")
    entry = parse(members["ENTRY_RESULT.json"])
    manifest = parse(members["ARCHIVE_MANIFEST.json"])
    need(members["RESULT.json"] == raw["common_result"]
         and members["COMMON_COMPILE_RESULT.json"] == raw["common_report"]
         and members["COMMON_MATRIX_BLOCKS.json"] == raw["matrix_manifest"]
         and members["DOWNSTREAM_PRIVATE_INPUT_ACCOUNT.json"] == raw["downstream_account"]
         and entry["worker_result"] == pin(raw["common_result"])
         and entry["last_known_worker_counts"] == result["counts"]
         and entry["automatic_retry"] is False,
         "original archive ENTRY_RESULT and exact scientific RESULT chain")
    need(manifest["scientific_key"] == COMMON_KEY
         and manifest["RESULT_flags_required_before_any_scientific_claim"] is True,
         "archive manifest scope")
    archived = {x["path"]: {k: x[k] for k in ("bytes", "sha256")}
                for x in manifest["files"]}
    need(len(archived) == len(manifest["files"]) == 9
         and set(archived) == set(members) - {"ARCHIVE_MANIFEST.json"}
         and all(archived[n] == pin(members[n]) for n in archived),
         "complete original metadata archive inventory")
    matrix_names = ["MATRIX_%d.npz" % k for k in range(7)]
    shared_names = ["SHARED_H_OLD.f64le", "SHARED_H_NEW.f64le",
                    "SHARED_NEW_GROUP_IDS.i32le", "SHARED_ROW_IDENTITIES.i32le",
                    "SHARED_RHS.f64le", "SHARED_PARAMETERS.f64le",
                    "SHARED_R3_MODEL.json.gz", "SHARED_EXACT_CONTRACT.zip"]
    by_name = {name: "matrix_" + str(k) for k, name in enumerate(matrix_names)}
    by_name.update(zip(shared_names, ("old_H49", "fresh_H49", "fresh_gids",
                   "identities", "rhs", "fixed_words", "R3_model", "exact_contract")))
    for group, names in (("matrix_files", matrix_names), ("shared_files", shared_names)):
        items = entry[group]
        need(items == manifest[group + "_separately_collected"]
             and [x["path"] for x in items] == names,
             "same exact complete matrix/shared order in entry and archive")
        for item in items:
            need(set(item) == {"path", "bytes", "sha256", "unavailable_placeholder"}
                 and item["unavailable_placeholder"] is False
                 and {k: item[k] for k in ("bytes", "sha256")} == pin(raw[by_name[item["path"]]]),
                 "complete real original output, never unavailable placeholder")
    all_outputs = {name: pin(raw[role]) for name, role in by_name.items()}
    all_outputs.update({name: pin(value) for name, value in members.items()
                        if name not in {"ARCHIVE_MANIFEST.json", "ENTRY_RESULT.json", "RESULT.json"}})
    need(retained == all_outputs, "all22 scientific retained outputs bound")
    local_raw = p["original_local_manifest_utf8"].encode("utf-8")
    need(pin(local_raw) == p["original_local_manifest_pin"],
         "unchanged original local manifest embedded in frozen protocol")
    local = parse(local_raw)
    need(local["schema"] == "hepta.local-retained-artifacts.v1"
         and local["official_provider_manifest"] is False
         and local["presence_is_not_scientific_success"] is True,
         "local collection scope is explicit")
    slots = {COMMON_KEY + "/OUTPUTS.zip": pin(raw["collection_receipt"])}
    slots.update({COMMON_KEY + "/scientific/" + name: pin(raw[role])
                  for name, role in by_name.items()})
    actual = {item["path"]: {k: item[k] for k in ("bytes", "sha256")}
              for item in local["files"] if item["present"] is True}
    need(len(actual) == len(local["files"]) == 16 and actual == slots
         and set(original["artifact_names"]) == set(slots)
         and len(original["artifact_names"]) == 16
         and terminal["declared_artifacts_present"] == 16
         and local["total_bytes"] == terminal["retained_declared_artifact_bytes"]
             == sum(item["bytes"] for item in slots.values()),
         "all16 declared local outputs including original archive bound")
    assert_criteria({"official_terminal": terminal, "collection_receipt": entry},
                    p["official_completion_criteria"])

def validate_common(raw, p):
    original = parse(raw["common_protocol"])
    result = parse(raw["common_result"])
    report = parse(raw["common_report"])
    manifest = parse(raw["matrix_manifest"])
    account = parse(raw["downstream_account"])
    need(original["scientific_key"] == COMMON_KEY
         and original["mode"] == "common_compile_only"
         and original["maximum_common_compilations"] == 1,
         "same uniquely admitted upstream compilation")
    need(result["key"] == COMMON_KEY and result["scientific_completed"] is True
         and result["status"] == "COMMON_PROBLEM_AND_LOSSLESS_CODEC_VERIFIED"
         and result["exit_code"] == 0 and result["input_source_pins_unchanged"] is True
         and result["common_report"] == report
         and result["Python_denial_attempts"] == p["upstream_recorded_denial_attempts"],
         "actual complete upstream result; original denied attempts preserved")
    counts = result["counts"]
    required = {"common_compile_started": 1, "common_compile_completed": 1,
                "old_comparison_rows_compiled": 19959, "new_comparison_rows_bound": 10322,
                "fixed_belief_trust_checks": 16404, "old_exact_constant_comparisons": 11094,
                "new_exact_constant_comparisons": 6022,
                "coefficient_codec_roundtrip_rows": 13165,
                "rational_codec_values_roundtripped": 38483,
                "complete_common_matrix_blocks_retained": 7}
    need(all(type(counts[k]) is int and counts[k] == v for k, v in required.items()),
         "complete original compilation and byte-codec counts")
    for key in ("training_calls_started", "training_updates", "solver_calls", "Actor_calls",
                "body_H_recomputations", "new_labels", "belief_clip_sigmoid_calls", "DP_calls",
                "witness_selection_calls", "candidate_checkpoints_created",
                "numerical_matrix_dot_products"):
        need(type(counts[key]) is int and counts[key] == 0, "upstream zero count: " + key)
    expected_counts = {"old_comparisons": 19959, "old_active": 8865, "old_constants": 11094,
                       "new_comparisons": 10322, "new_active": 4300, "new_constants": 6022,
                       "all_comparisons": 30281, "all_active": 13165, "all_constants": 17116,
                       "fixed_B_trust_checks": 16404}
    need(all(type(report[k]) is int and report[k] == v for k, v in expected_counts.items()),
         "all original active, constant and B-trust rows")
    need(report["same_original_C_Q_words_sha256"] ==
         "c735eb651e4b44ed0d8f17b3b70a82da2868b60aca6280c7abae3743f20e4a56"
         and report["witness_selection_calls"] == 0
         and report["new_interval_log_tanh_exp_calls"] == 0
         and report["saved_RN_bound_values_recomputed"] is False
         and report["actual_Actor_or_value_qualification"] is False,
         "original independent coefficient SHA and unchanged research scope")
    retained = {item["path"]: {k: item[k] for k in ("bytes", "sha256")}
                for item in result["retained_outputs"]}
    need(len(retained) == len(result["retained_outputs"]), "unique upstream retained outputs")
    roles = {"common_report": "COMMON_COMPILE_RESULT.json",
             "matrix_manifest": "COMMON_MATRIX_BLOCKS.json",
             "downstream_account": "DOWNSTREAM_PRIVATE_INPUT_ACCOUNT.json",
             "old_H49": "SHARED_H_OLD.f64le", "fresh_H49": "SHARED_H_NEW.f64le",
             "fresh_gids": "SHARED_NEW_GROUP_IDS.i32le",
             "identities": "SHARED_ROW_IDENTITIES.i32le", "rhs": "SHARED_RHS.f64le",
             "fixed_words": "SHARED_PARAMETERS.f64le", "R3_model": "SHARED_R3_MODEL.json.gz",
             "exact_contract": "SHARED_EXACT_CONTRACT.zip"}
    roles.update({"matrix_" + str(k): "MATRIX_%d.npz" % k for k in range(7)})
    need(all(retained[name] == pin(raw[role]) for role, name in roles.items()),
         "all downstream bytes belong to actual upstream retained-output inventory")
    local_archive_completion(raw, p, original, result, retained)
    return original, result, report, manifest, account

def bind_shared_source(raw, original, account, report):
    names = {
        "old_H49": "SHARED_H_OLD.f64le",
        "fresh_H49": "SHARED_H_NEW.f64le",
        "fresh_gids": "SHARED_NEW_GROUP_IDS.i32le",
        "identities": "SHARED_ROW_IDENTITIES.i32le",
        "rhs": "SHARED_RHS.f64le",
        "fixed_words": "SHARED_PARAMETERS.f64le",
        "R3_model": "SHARED_R3_MODEL.json.gz",
        "exact_contract": "SHARED_EXACT_CONTRACT.zip",
    }
    need(account["schema"] == "hepta.q147.downstream-private-input-account.v1"
         and account["data_file_count"] == 8
         and account["raw_A_not_duplicated_in_next_input_package"] is True
         and account["original_eleven_data_not_duplicated_in_next_input_package"] is True,
         "original complete shared input account")
    expected_pins = [{"path": names[role], **pin(raw[role])} for role in names]
    need(account["data_files"] == expected_pins
         and account["data_bytes"] == sum(x["bytes"] for x in expected_pins),
         "entire actual eight-file shared codec account")
    originals = {item["name"]: item for item in original["data_inputs"]}
    need(len(originals) == 11, "all original common data commitments")
    for role, name in (("R3_model", "R3_MODEL.json.gz"),
                       ("forced_target", "NEW_FIXED_TARGET.private.json")):
        need(pin(raw[role]) == {k: originals[name][k] for k in ("bytes", "sha256")},
             "unchanged original model and forced-five target")
    with zipfile.ZipFile(io.BytesIO(raw["exact_contract"]), "r") as z:
        info = z.infolist()
        wanted = {"EXACT_VALUES.rationals", "CONTRACT.json", "OLD_GROUP_CHOICES.json",
                  "COMMON_COMPILE_RESULT.json", "NEW_WITNESSES_BEFORE_LP.private.json.gz",
                  "NEW_FIXED_TARGET.private.json", "OLD_SELECTED_TARGET.json"}
        need(len(info) == 7 and {i.filename for i in info} == wanted
             and all(not i.is_dir() and not (i.flag_bits & 1) for i in info),
             "whole original seven-member exact contract archive")
        need(sum(i.file_size for i in info) <= 32 << 20, "bounded retained exact archive")
        need(z.getinfo("CONTRACT.json").file_size <= 1 << 20
             and z.getinfo("COMMON_COMPILE_RESULT.json").file_size <= 1 << 20
             and z.getinfo("NEW_FIXED_TARGET.private.json").file_size <= 65536,
             "bounded metadata members")
        contract_raw = z.read("CONTRACT.json")
        contract = parse(contract_raw)
        need(z.read("COMMON_COMPILE_RESULT.json") == raw["common_report"]
             and z.read("NEW_FIXED_TARGET.private.json") == raw["forced_target"],
             "same original report and frozen target inside complete exact archive")
    need(contract["schema"] == "hepta.q147.compiled-exact-contract.v1"
         and contract["matrix_A_sha256"] == report["A"]["sha256"]
         and contract["matrix_rhs_sha256"] == report["rhs"]["sha256"]
         and contract["identity_rows"] == 13165
         and contract["old_source_pins"] == original["data_inputs"]
         and contract["source_files"] == original["source_files"]
         and contract["all_constant_and_trust_rows_checked_before_any_optimizer"] is True
         and contract["fixed_B_trust_reuse_requires_original_H_source_and_all49_B_words"] is True
         and contract["head_radius_squared_exact"] == "16",
         "complete fixed-B, all-constant and unchanged mathematical domain binding")
    need(contract["parameter_layout_f64_words"] == {
        "q0": [0, 147], "lower": [147, 294], "upper": [294, 441],
        "B49": [441, 490], "parent196": [490, 686]},
        "original686-word layout")
    fixed = raw["fixed_words"]
    need(len(fixed) == 5488, "all686 frozen source words")
    fixed_parts = {"q0": fixed[:1176], "lower": fixed[1176:2352],
                   "upper": fixed[2352:3528], "B49": fixed[3528:3920],
                   "parent196": fixed[3920:5488]}
    for role in ("q0", "lower", "upper"):
        need(report[role] == {"dtype": "<f8", "shape": [147], **pin(fixed_parts[role])},
             "original complete frozen vector: " + role)
    expectations = {
        "components": {role: pin(raw[role]) for role in (
            "old_H49", "fresh_H49", "fresh_gids", "identities", "rhs", "fixed_words")},
        "fixed_components": {role: pin(b) for role, b in fixed_parts.items()},
        "dense_A_sha256": report["A"]["sha256"],
        "dense_rhs_sha256": report["rhs"]["sha256"],
        "identities_canonical_sha256": report["identities_sha256"],
    }
    return names, expectations, pin(contract_raw)

def run_admission(raw, p):
    original, result, report, manifest, account = validate_common(raw, p)
    dense = bind_dense_blocks(raw, manifest, report)
    names, expectations, contract_meta_pin = bind_shared_source(raw, original, account, report)
    need(pin(raw["kernel"]) == {"bytes": 75352,
         "sha256": "47f4415cf7a44cf34f2a255f756f1c805c3f281c76178e453983f5ff9d950f28"},
         "original qualified ELF bytes retained without loading")
    for item in p["upstream_source_files"]:
        b = pinned(item, 262144)
        leaf = Path(item["path"]).name
        source_pin = next(x for x in original["source_files"] if x["name"] == leaf)
        need(pin(b) == {k: source_pin[k] for k in ("bytes", "sha256")},
             "original reviewed common-source closure")
    need(len(p["upstream_source_files"]) == len(original["source_files"])
         and {Path(x["path"]).name for x in p["upstream_source_files"]} ==
             {x["name"] for x in original["source_files"]},
         "all original source files exactly once")
    budget("before_one_shared_native_byte_decode")
    module_name = "shared_rows"
    need(module_name not in sys.modules, "fresh exact decoder module")
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(ROOT))
    decoder = importlib.import_module(module_name)
    COUNTS["source_imports"] += 1
    need(Path(decoder.__file__).resolve() == ROOT / "shared_rows.py", "actual decoder origin")
    need(pin(stable_read(ROOT / "shared_rows.py", 262144)) == p["decoder_pin"],
         "actual exact decoder bytes before call")
    need(sys.getprofile() is None, "no inherited call profiler")
    entry_count = 0
    def decode_once():
        nonlocal entry_count
        need(entry_count == 0, "single explicit byte decoder wrapper invocation")
        entry_count += 1
        COUNTS["shared_decodes_started"] += 1
        event("decoder_call_intent", {"wrapper_invocations": entry_count})
        value = decoder.decode_shared_rows(
            {name: raw[name] for name in decoder.SIZES}, expectations, target="native")
        COUNTS["shared_decodes_returned"] += 1
        event("decoder_call_returned", {"wrapper_invocations": entry_count})
        return value
    decoded = decode_once()
    need(entry_count == 1, "one explicit wrapper and returned decoder call")
    metadata = decoded["metadata"]
    need(metadata["total_rows"] == 13459 and metadata["dimension"] == 147
         and metadata["active_rows"] == 13165 and metadata["box_rows"] == 294
         and metadata["native_matrix_bytes"] == 15935456
         and metadata["native_row_ids_bytes"] == 269180
         and sha(decoded["matrix"]) == metadata["native_matrix_sha256"]
         and sha(decoded["row_identity_words"]) == metadata["native_row_ids_sha256"],
         "whole exact native matrix and row identity output")
    need(metadata["dense_A_sha256"] == dense["dense_A_sha256"]
         and metadata["dense_rhs_sha256"] == dense["dense_rhs_sha256"],
         "same complete original dense coefficients and bounds")
    problem = {
        "schema": "hepta.q147.native-fixed-linear-domain.v1",
        "original_common_protocol": pin(raw["common_protocol"]),
        "original_common_report": pin(raw["common_report"]),
        "complete_exact_contract": pin(raw["exact_contract"]),
        "original_R3_model": pin(raw["R3_model"]),
        "original_forced_five_target": pin(raw["forced_target"]),
        "all_shared_codec_components": expectations["components"],
        "all_fixed_source_components": expectations["fixed_components"],
        "source_identity_canonical_sha256": report["identities_sha256"],
        "native_ordered_matrix": pin(decoded["matrix"]),
        "native_ordered_row_identities": pin(decoded["row_identity_words"]),
        "fixed_constant_comparisons": 17116, "fixed_B_trust_rows": 16404,
        "full196_radius_squared": "16",
        "objective": "min0.5||Q147-original_R3_Q147||^2",
        "historical_Linf_objective_equivalence": False,
        "global_NDU_optimization_or_deployment_qualification": False,
    }
    admission = {
        "schema": "hepta.q147.common-rows.native-consumption-admission.v1",
        "key": KEY, "complete_shared_compilation_succeeded": True,
        "lossless_native_row_metadata_admission_passed": True,
        "common_compile_report": pin(raw["common_report"]),
        "R3_model": pin(raw["R3_model"]), "forced_target": pin(raw["forced_target"]),
        "decode_expectations": expectations, "native_metadata": metadata,
        "exact_problem_sha256": sha(canonical(problem)),
        "exact_problem_binding": problem,
        "upstream_actual_result": pin(raw["common_result"]),
        "upstream_official_terminal": pin(raw["official_terminal"]),
        "upstream_collection_receipt": pin(raw["collection_receipt"]),
        "upstream_official_criteria": p["official_completion_criteria"],
        "upstream_evidence_kind": p["upstream_evidence_kind"],
        "upstream_original_local_manifest": p["original_local_manifest_pin"],
        "upstream_recorded_denial_attempts": p["upstream_recorded_denial_attempts"],
        "official_cloud_attestation_claimed": False,
        "prior_byte_admission_attempt": p["prior_attempt"],
        "original_dense_files_byte_verified": dense,
        "complete_exact_archive_metadata": contract_meta_pin,
        "decoder_pin": p["decoder_pin"],
        "metadata_program_pin": p["worker_pin"],
        "metadata_protocol_sha256": p["_sha256"],
        "actual_native_kernel_loaded_or_called": False,
        "new_common_compiler_numeric_Bdot_bounds_or_targets": False,
        "new_candidate_training_Actor_DP_or_solver": False,
        "one_sweep_or_actual_quality_admission_granted": False,
    }
    budget("after_one_shared_native_byte_decode")
    return admission, names

def input_inventory(p):
    roles = {"old_H49", "fresh_H49", "fresh_gids", "identities", "rhs", "fixed_words",
             "R3_model", "exact_contract", "forced_target", "kernel",
             "common_protocol", "common_result", "common_report", "matrix_manifest",
             "downstream_account", "official_terminal", "collection_receipt"}
    roles.update("matrix_" + str(k) for k in range(7))
    need(set(p["inputs"]) == roles, "closed24 original evidence roles")
    need(len({x["path"] for x in p["inputs"].values()}) == len(roles),
         "no duplicated input path roles")
    need(sum(x["bytes"] for x in p["inputs"].values()) <= 40 << 20,
         "complete metadata-gate input budget40MiB")
    result = {}
    for name, item in sorted(p["inputs"].items()):
        budget("read_" + name)
        result[name] = pinned(item, 4 << 20)
        PINS[name] = pin(result[name])
    return result

def final_private_account(admission_raw, raw, names):
    files = [{"role": role, "name": name, **pin(raw[role])}
             for role, name in names.items()]
    files.extend([
        {"role": "forced_target", "name": "NEW_FIXED_TARGET.private.json", **pin(raw["forced_target"])},
        {"role": "common_compile_report", "name": "COMMON_COMPILE_RESULT.json", **pin(raw["common_report"])},
        {"role": "retained_common_result", "name": "ORIGINAL_COMMON_RESULT.json", **pin(raw["common_result"])},
        {"role": "kernel", "name": "dual_coordinate_block.so", **pin(raw["kernel"])},
        {"role": "shared_admission", "name": "NATIVE_SHARED_ADMISSION.json", **pin(admission_raw)},
    ])
    need(len(files) == 13 and len({x["name"] for x in files}) == 13,
         "complete13 native private-input proposal")
    total = sum(x["bytes"] for x in files)
    fits = total <= 8 << 20 and all(x["bytes"] <= 4 << 20 for x in files)
    return {"schema": "hepta.q147.native-next-private-input-account.v1",
            "files": files, "file_count": len(files), "total_bytes": total,
            "per_file_cap": 4 << 20, "total_cap": 8 << 20, "file_count_cap": 16,
            "fits_standard_private_limits": fits, "remaining_bytes": (8 << 20) - total,
            "source_protocol_carrier_is_separately_metered": True,
            "future_inline_source_max_bytes": 262144,
            "final_actual_source_body_request_route_and_root_review_pending": True,
            "native_execution_authorized": False}

def main():
    global OUT, GATE
    need(len(sys.argv) == 3 and sys.argv[1] == "--protocol",
         "one frozen protocol argument")
    protocol_path = Path(sys.argv[2])
    protocol_raw = stable_read(protocol_path, 262144)
    p = parse(protocol_raw)
    need(p["schema"] == "hepta.q147.native-shared-metadata.protocol.v1"
         and p["key"] == KEY and p["new_scientific_native_calls"] == 0
         and p["maximum_shared_byte_decodes"] == 1
         and p["automatic_retry"] is False,
         "one frozen byte-only metadata admission")
    need(sys.flags.isolated == 1, "isolated standard-library interpreter")
    need(pin(stable_read(Path(__file__).resolve(), 262144)) == p["worker_pin"]
         and pin(stable_read(ROOT / "shared_rows.py", 262144)) == p["decoder_pin"],
         "complete reviewed byte-gate source closure")
    need(pin(stable_read(Path(sys.executable).resolve(), 32 << 20)) == p["python_pin"],
         "actual pinned metadata interpreter")
    need(p["prior_attempt"]["key"] == "wsp601614-q147-shared-native-metadata-20261220-v1"
         and p["prior_attempt"]["exit_code"] == 152
         and p["prior_attempt"]["decoder_entries_lower_upper"] == [0, 1]
         and p["prior_attempt"]["decoder_returns_lower_upper"] == [0, 1]
         and p["prior_attempt"]["cumulative_decoder_entries_upper_including_this_attempt"] == 2,
         "prior unknown decoder completion preserved; this version adds at most one")
    for item in p["prior_attempt"]["original_evidence"]:
        pinned(item, 262144)
    p["_sha256"] = sha(protocol_raw)
    claim, output = Path(p["claim_root"]), Path(p["output_root"])
    need(claim.is_absolute() and output.is_absolute()
         and claim.parent.resolve() == claim.parent and output.parent.resolve() == output.parent
         and not claim.exists() and not output.exists(),
         "fresh exact persistent claim and output roots")
    claim.mkdir(mode=0o700)
    new_file(claim / "CLAIM.json", canonical({
        "key": KEY, "protocol_sha256": sha(protocol_raw),
        "worker_pin": p["worker_pin"], "decoder_pin": p["decoder_pin"],
        "all_unknown_outcomes_require_same_identity_readonly_reconciliation": True,
        "original_source_and_scientific_inputs_mutated": False,
        "starting_counts": dict(COUNTS)}))
    owned = False
    status, exit_code, error = "FAILED_WITH_RETAINED_PREFIX", 2, None
    private_account = None
    try:
        output.mkdir(mode=0o700)
        OUT, owned = output, True
        for kind, limits in ((resource.RLIMIT_CPU, (20, 21)),
                             (resource.RLIMIT_AS, (512 << 20, 512 << 20)),
                             (resource.RLIMIT_FSIZE, (1 << 20, 1 << 20)),
                             (resource.RLIMIT_NOFILE, (64, 64)),
                             (resource.RLIMIT_CORE, (0, 0))):
            resource.setrlimit(kind, limits)
        need(len(list(Path("/proc/self/task").iterdir())) == 1, "one metadata thread")
        import signal
        def timeout(_signum, _frame):
            raise TimeoutError("metadata gate outer alarm28s")
        signal.signal(signal.SIGALRM, timeout)
        signal.alarm(28)
        forbid_extra_work()
        event("byte_admission_begin")
        raw = input_inventory(p)
        admission, names = run_admission(raw, p)
        for role, item in p["inputs"].items():
            need(pin(pinned(item, 4 << 20)) == PINS[role], "original input unchanged")
        for item in p["prior_attempt"]["original_evidence"]:
            pinned(item, 262144)
        need(pin(stable_read(Path(__file__).resolve(), 262144)) == p["worker_pin"]
             and pin(stable_read(ROOT / "shared_rows.py", 262144)) == p["decoder_pin"],
             "source unchanged after byte decoding")
        need(COUNTS == {"shared_decodes_started": 1, "shared_decodes_returned": 1,
              "dense_NPZ_files_checked": 7, "dense_rows_checked": 13165,
              "dense_A_words_bound": 1935255, "source_imports": 1,
              "common_compiler_model_solver_native_calls": 0},
             "complete actual byte-admission work")
        need(DENIALS == [], "no prohibited operation attempted")
        admission_raw = canonical(admission)
        private_account = final_private_account(admission_raw, raw, names)
        need(private_account["fits_standard_private_limits"] is True,
             "actual complete13 input byte account fits normal limits")
        budget("before_metadata_publication")
        new_file(output / "NATIVE_SHARED_ADMISSION.json", admission_raw, 131072)
        new_file(output / "PRIVATE_INPUT_ACCOUNT.json", canonical(private_account), 65536)
        new_file(output / "ORIGINAL_INPUT_BINDINGS.json", canonical(PINS), 65536)
        event("complete_byte_admission")
        signal.alarm(0)
        status, exit_code = "LOSSLESS_NATIVE_INPUT_METADATA_ADMITTED", 0
    except BaseException as exc:
        error = {"type": type(exc).__name__, "message": str(exc),
                 "traceback": traceback.format_exc()}

    finally:
        result = {"schema": "hepta.q147.native-shared-metadata.result.v1",
                  "key": KEY, "status": status, "exit_code": exit_code,
                  "counts": dict(COUNTS), "last_stage": LAST, "error": error,
                  "event_tail_may_be_partial": EVENT_FAILED,
                  "prohibited_operation_attempts": DENIALS,
                  "process_CPU_seconds": time.process_time(),
                  "worker_CPU_seconds": time.process_time() - CPU0,
                  "wall_seconds": time.monotonic() - WALL0,
                  "maxrss_KiB": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                  "cost_scope": "snapshot through terminal construction; not final process wait4",
                  "no_new_numeric_compilation_model_solver_Actor_DP_native": True,
                  "subsequent_native_sweep_authorized": False, "automatic_retry": False}
        result["prior_byte_admission_attempt"] = p["prior_attempt"]
        receipt = canonical(result)
        if owned:
            new_file(output / "RESULT.json", receipt, 65536)
        new_file(claim / "RESULT.json", receipt, 65536)
        print(receipt.decode(), end="", flush=True)
    return exit_code

if __name__ == "__main__":
    raise SystemExit(main())

