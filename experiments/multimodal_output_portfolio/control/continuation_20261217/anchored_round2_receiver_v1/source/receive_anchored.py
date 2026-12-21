"""Independent data reception of fresh anchored-feedback restoration endpoints.

All actual media is decoded afresh, including bytes equal to the baseline.
Only pinned standard-library data helpers are imported. No producer, Torch,
model, VJP, optimizer, new inverse search, subprocess or network is executed.
A scientific gate may fail while this data reception completes normally.
"""
import argparse
import hashlib
import importlib.util
import io
import json
import math
import os
from pathlib import Path
import resource
import signal
import stat
import struct
import sys
import time
import traceback
import zipfile
from fractions import Fraction as F

LABELS = ("lambda_1", "lambda_1_2", "lambda_1_4")
IDS = ("P06_02", "P09_01", "P14_03", "P08_25", "P15_11", "P16_02", "P12_05", "P22_105")
PRODUCER_SHA = "34dfd5e454ce5f058aff1b3e67d18ef6dc39b3773204c12ba8b078bf32ae67a9"
SCIENCE_INPUT_SHA = "c8631cca1d301d4ce1b4eab9b2fc94c0e75308630aff2c8dcec7c1a588ba468e"
ANCHOR_SHA = "d0827d711b067bc0cc24d3e9737487fc4688d916a6170c8d2736d92efc43544b"
BASELINE_SHA = "677ddee8fdf8751826202bf153a4b5ddf69e395777c13c0f4832d80aef360cb8"
BASELINE_ASSESSMENT_SHA = "df1315513267fef0f1a3eb2651e134d4c16b6f5379c8dbd1576edf6df442f4b0"
OLD_MANIFEST_SHA = "fe18c36851b20d97e39b3662a9e3ee6ce4934997bd5fb07470cb5bcc78a607ce"
BANK_SHA = "909d479dfe4b72615bbafa36ea5973dda1266cf816abdca74e978b0226fa644c"
DATA_MODULES = {
    "core": ("anchored_endpoint_data_core.py", 55816, "1f35fab9d6e31e9e0482f246833bcaffc90514e1057425408028bb70531d1c2d"),
    "identity": ("identity_data.py", 43860, "59dfa7e83e807a3bf886ad7742076f759134a6c5f6d707c7aa46eff67a37024e"),
    "rational": ("rational_data.py", 48958, "6900cb547f15c4ce06bfbd7adc7baba5ced5ce2d69e1a17694bb77f82e4506c4"),
    "media": ("media_data.py", 29802, "d4259b7d274fb58d50fd41fb324041f4186b3dd600928a0626a8f0594d621337"),
    "phase": ("anchored_phase_data.py", 20187, "280fc5ffa8d6186d95452c11b0db80a5772a7145eb51fe6d11c2261e62be6bd7"),
    "lp_model": ("anchored_model_data.py", 12561, "98e14ab5c90a31ef6b7207b49dda7b534f2c08a1a2475317ac255830f84d8c6c"),
}
START_CPU, START_WALL = time.process_time(), time.monotonic()
CHECKS, READ_BYTES = 0, 0
CORE, RAT, I, MEDIA, PHASE, LPDATA, SPEC = None, None, None, None, None, None, None
OBSERVATIONS, RUNTIME, READS, JSON_CACHE, PATH_READ_BYTES = {}, {}, {}, {}, {}
FILE_CAP, READ_CAP, CHECK_CAP = 8 << 20, 1 << 30, 64000000
SOURCE_CAP = 131072
PUBLICATION = []
PUBLICATION_BYTES = 0


def total_checks():
    return CHECKS + sum(module.CHECKS for module in (CORE, RAT, I, MEDIA, PHASE, LPDATA) if module is not None)


def check(_phase=None, _count=None):
    if (time.process_time() - START_CPU > 90 or time.monotonic() - START_WALL > 140
            or READ_BYTES > READ_CAP or total_checks() > CHECK_CAP):
        raise RuntimeError("fixed full anchored endpoint data reception work budget exceeded")
    if resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024 > 1 << 30:
        raise RuntimeError("observed receiver RSS exceeds one GiB")


def need(ok, why):
    global CHECKS
    CHECKS += 1
    if CHECKS % 1024 == 0:
        check()
    if not ok:
        raise ValueError(why)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True,
                       allow_nan=False) + "\n").encode("ascii")


def pairs(items):
    result = {}
    for key, value in items:
        need(key not in result, "duplicate JSON key")
        result[key] = value
    return result


def parse(raw):
    return json.loads(raw, object_pairs_hook=pairs,
                      parse_constant=lambda _: (_ for _ in ()).throw(ValueError("nonfinite JSON")))


def read(path, pin=None, cap=FILE_CAP):
    global READ_BYTES
    path = Path(path)
    need(path.is_absolute() and path.resolve() == path and 0 <= cap <= FILE_CAP,
         "canonical bounded input path")
    before = path.lstat()
    need(stat.S_ISREG(before.st_mode) and not path.is_symlink() and before.st_size <= cap,
         "ordinary complete input file")
    with path.open("rb") as handle:
        opened = os.fstat(handle.fileno())
        raw = handle.read(cap + 1)
        closed = os.fstat(handle.fileno())
    after = path.lstat()
    stamp = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
    need(stamp(before) == stamp(opened) == stamp(closed) == stamp(after)
         and len(raw) == before.st_size, "stable complete byte read")
    READ_BYTES += len(raw)
    PATH_READ_BYTES[str(path)] = PATH_READ_BYTES.get(str(path), 0) + len(raw)
    identity = {"bytes": len(raw), "sha256": sha(raw)}
    need(READS.setdefault(str(path), identity) == identity, "same input path has one complete identity")
    if pin is not None:
        need(len(raw) == pin["bytes"] and sha(raw) == pin["sha256"], "complete input size and SHA256")
    check()
    return raw


def read_pin(pin):
    need(type(pin) is dict and type(pin["bytes"]) is int and 0 <= pin["bytes"] <= FILE_CAP
         and type(pin["sha256"]) is str and len(pin["sha256"]) == 64, "complete bounded file pin")
    return read(pin["path"], pin, pin["bytes"])


def relative(name):
    need(type(name) is str and name and not name.startswith("/")
         and all(part not in ("", ".", "..") for part in name.split("/")), "canonical relative artifact name")
    return name


def import_data_module(name, pin, size, expected_sha):
    raw = read_pin(pin)
    need(len(raw) == size and sha(raw) == expected_sha, "unchanged reviewed data-only dependency")
    spec = importlib.util.spec_from_file_location(name, pin["path"])
    need(spec is not None and spec.loader is not None, "explicit pinned data module")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def load_json(files, name):
    pin = files[name]
    key = (pin["path"], pin["bytes"], pin["sha256"])
    if key not in JSON_CACHE:
        JSON_CACHE[key] = parse(read_pin(pin))
    return JSON_CACHE[key]


def same_record_pin(record, name, files):
    need(record == {"name": name, "bytes": files[name]["bytes"], "sha256": files[name]["sha256"]},
         "producer record binds complete original file")


def expected_names():
    names = ["FUNCTIONAL_ACCEPTANCE.json", "ADMISSION.json", "ORIGINAL_TRAIN_FLOORS.json",
             "BANK_TRAIN.json", "ANCHOR_ADMISSION.json", "RADIUS_ALLOWANCE.json",
             "CURRENT_ANCHOR_STATUS.json", "PRIOR_PARTIAL_REFERENCE.json",
             "TRAINABLE_SHARED_PARAMETERS.json", "NATIVE_ANCHORED_GRADIENTS.json",
             "FRESH_BASIS_AND_MATRIX.json", "ANCHORED_MODEL.json", "lp_request/INPUT.json",
             "lp_process/stdout.txt", "lp_process/stderr.txt", "LP_CHILD_PROCESS.json",
             "PARENT_EXACT_MODEL_CHECK.json", "DIRECTION.f64le", "ANCHORED_PROPOSAL.json",
             "CANDIDATES_FROZEN.json", "TRAIN_DECISION_FROZEN.json", "PRIOR_PARTIAL_COMPARISON.json",
             "INPUT_OUTPUT_POSTIMAGES.json", "PROGRESS_FINAL.json", "RUNTIME.json", "RESULT.json",
             "ARTIFACT_MANIFEST.json"]
    names += ["gradients/%02d.f32le" % i for i in range(48)]
    names += ["lp_child/" + name for name in ("ADMISSION.json", "LP_SYSTEM.json", "NUMERICAL.json",
              "CERTIFICATE.json", "COEFFICIENTS.f64le", "RESULT.json", "RUNTIME.json", "ARTIFACT_MANIFEST.json")]
    for label in LABELS:
        names += ["checkpoints/" + label + suffix for suffix in (".f32le", ".layout.json", ".edit.json")]
        names += ["trees/" + label + "/train/%02d.zip" % i for i in range(8)]
        names += ["structures/" + label + ".json", "assessments/" + label + "-train.json",
                  "endpoints/" + label + ".json"]
    need(len(names) == len(set(names)) == 125, "whole fixed fresh anchored artifact menu")
    return set(names)


def manifest_admission():
    pin = SPEC["producer"]["manifest"]
    obj = parse(read_pin(pin))
    need(obj["schema"] == "complete-normal-or-failure-prefix.v1"
         and obj["scientific_status"] == "COMPLETE_FIXED_FRESH_ANCHORED_PROXY_ONE_LP_THREE_ENDPOINTS"
         and obj["fixed_menu_completed"] is True and obj["publication_complete"] is True
         and obj["all_files_created_exclusively"] is True, "complete original LP-coefficient endpoint publication")
    root = Path(SPEC["producer"]["actual_root"])
    need(root.is_absolute() and root.resolve() == root
         and Path(pin["path"]) == root / "ARTIFACT_MANIFEST.json", "fixed actual data root")
    rows = obj["files"]
    need(len(rows) == len({r["name"] for r in rows}) == 124, "124 original nonmanifest files")
    files = {}
    for row in rows:
        name = relative(row["name"])
        need(type(row["bytes"]) is int and 0 <= row["bytes"] <= FILE_CAP, "original per-file bound")
        files[name] = {"path": str(root / name), "bytes": row["bytes"], "sha256": row["sha256"]}
    files["ARTIFACT_MANIFEST.json"] = pin
    need(set(files) == expected_names()
         and sum(r["bytes"] for r in rows) == obj["payload_bytes"]
         and sum(r["bytes"] for r in files.values()) == SPEC["producer"]["observed_total_bytes"],
         "exact externally bound normal original byte menu")
    observed = []
    for directory, directories, names in os.walk(root, followlinks=False):
        need(all(not (Path(directory) / name).is_symlink() for name in directories), "ordinary actual subdirectories")
        observed.extend((Path(directory) / name).relative_to(root).as_posix() for name in names)
    need(len(observed) == 125 and set(observed) == set(files), "dedicated original output inventory")
    need(sum(pin["bytes"] for pin in files.values()) <= 256 << 20, "fixed maximum unique producer bytes")
    for name in sorted(files):
        read_pin(files[name])
    return files, obj


def normal_terminal(raw, representation, expected_job):
    saved = parse(raw)
    if representation == "direct_native_status":
        terminal = saved
    elif representation == "original_MCP_text_wrapper":
        need(saved["isError"] is False and saved["structuredContent"] is None
             and len(saved["content"]) == 1 and saved["content"][0]["type"] == "text",
             "complete original explicitly declared MCP terminal representation")
        terminal = parse(saved["content"][0]["text"].encode("utf-8"))
    else:
        raise ValueError("unrecognized frozen terminal representation")
    need(terminal["job_id"] == expected_job and terminal["exit_code"] == 0
         and terminal["state"] == "succeeded" and terminal["terminal_publication_confirmed"] is True
         and terminal["output_complete"] is True and terminal["output_durable"] is True
         and terminal["cancelled"] is False and terminal["timed_out"] is False
         and terminal["automatic_retry"] is False
         and terminal["log_truncated"] == {"stdout": False, "stderr": False},
         "saved actual normal terminal; no replacement or new status query")
    return terminal


def source_admission(files):
    original = parse(read_pin(SPEC["producer"]["input"]))
    need(SPEC["producer"]["input"]["sha256"] == SCIENCE_INPUT_SHA
         and original["schema"] == "neural-media-full-theta-phase1-anchored-feedback-round2.v1"
         and original["sources"]["run_anchored_restoration.py"]["sha256"] == PRODUCER_SHA,
         "same complete fresh anchored source and input")
    need(original["train_ids"] == list(IDS) and original["eval_ids"] == []
         and original["menu"]["endpoint_labels"] == list(LABELS)
         and original["menu"]["quality_rows"] == 288
         and original["menu"]["new_quality_VJP_rows"] == 48
         and original["menu"]["reused_quality_VJP_rows"] == 0
         and original["menu"]["new_Gram_contractions"] == 2304
         and original["menu"]["new_exact_native_norms"] == 48
         and original["menu"]["new_norm_functional_fixtures"] == 8
         and original["menu"]["new_solver_calls"] == 1
         and original["menu"]["law_names"] == list(RAT.LAWS)
         and original["menu"]["profile_names"] == list(RAT.PROFILES)
         and original["budget"]["cpu_affinity"] == [5],
         "whole frozen current proxy and actual train menu; no old derivatives reused")
    need(set(SPEC["producer"]["sources"]) == set(original["sources"]) and len(original["sources"]) == 14,
         "complete fourteen-source closure, bytes only")
    for name, pin in SPEC["producer"]["sources"].items():
        old = original["sources"][name]
        need((pin["bytes"], pin["sha256"]) == (old["bytes"], old["sha256"]), "original source identity")
        read_pin(pin)
    observations = SPEC["producer"]["normal_observation_pins"]
    need(type(observations) is list and observations, "ROOT complete original observations")
    for pin in observations:
        read_pin(pin)
    normal_terminal(read_pin(SPEC["producer"]["terminal_observation"]),
                    SPEC["producer"]["terminal_representation"], SPEC["producer"]["original_job_id"])
    functional = original["functional_acceptance"]
    for role in ("result", "manifest", "external_terminal"):
        read_pin(functional[role])
    normal_terminal(read_pin(functional["external_terminal"]), "direct_native_status",
                    functional["normal_CPU5_job"])
    need(functional["normal_CPU5_job"] == "1a2971d9452-d253-2705"
         and functional["result"]["sha256"] == "f320ee2a51ed639efb2b0c3c8f3718a37b2ba4d41b3ad2a8bf57a677d96b22e6"
         and functional["ROOT_reception_sha256"] == "4138d80a0b5f76b14e8fa3b90fc052d1fae52b28c7cedcea1991e51393567a53"
         and functional["previous_failure_cause_inferred"] is False,
         "actual fixed functional provenance is not a fresh real-model VJP proof")
    saved_functional = load_json(files, "FUNCTIONAL_ACCEPTANCE.json")
    need(saved_functional == {"complete_pins": functional,
        "kernel_and_fourteen_request_identity_checked": True,
        "external_terminal_semantics_owned_by_ROOT_before_dispatch": True,
        "functional_reexecution": False, "actual_model_graph_prevalidated_by_toy_fixture_claimed": False},
        "original fixed synthetic evidence retained without inferring real-model correctness")
    result = load_json(files, "RESULT.json")
    need(result["schema"] == original["schema"]
         and result["status"] == "COMPLETE_FIXED_FRESH_ANCHORED_PROXY_ONE_LP_THREE_ENDPOINTS"
         and result["fixed_menu_completed"] is True and result["publication_complete"] is True
         and result["input_sha256"] == SCIENCE_INPUT_SHA,
         "same actual complete producer menu, no assumption that scientific gates pass")
    return original, result


def proposal_identity(files, original):
    frozen = load_json(files, "CANDIDATES_FROZEN.json")
    proposal = load_json(files, "ANCHORED_PROPOSAL.json")
    native = load_json(files, "NATIVE_ANCHORED_GRADIENTS.json")
    basis = load_json(files, "FRESH_BASIS_AND_MATRIX.json")
    need(frozen["schema"] == "three-anchored-LP-F32-endpoints-before-actual-selection.v1"
         and frozen["all_three_checkpoints_frozen_before_first_new_actual_tree"] is True
         and frozen["train_context_ids"] == list(IDS) and frozen["eval_loaded"] is False
         and frozen["automatic_additional_rounds"] == 0 and frozen["fixed_menu"] == original["menu"]
         and frozen["quality_targets"] == "original_kappa"
         and frozen["protected_parameter_names"] == list(CORE.PROTECTED_NAMES)
         and frozen["proxy_model_failure_does_not_skip_actual_endpoints"] is True,
         "same entire frozen endpoint family and physical gate definitions")
    need(frozen["original_theta0"] == proposal["original_theta0"] == original["checkpoint"]
         and frozen["proposal_anchor"] == proposal["anchor_checkpoint"] == original["anchor_checkpoint"]
         and frozen["anchor_assessment"] == original["anchor_assessment"]
         and original["checkpoint"]["sha256"] == BASELINE_SHA
         and original["anchor_checkpoint"]["sha256"] == ANCHOR_SHA,
         "update anchor and unchanged total-radius origin are distinct byte identities")
    for field, name in (("new_native_gradients", "NATIVE_ANCHORED_GRADIENTS.json"),
                        ("radius", "RADIUS_ALLOWANCE.json"), ("direction", "DIRECTION.f64le"),
                        ("proposal", "ANCHORED_PROPOSAL.json"),
                        ("prior_received_partial_reference", "PRIOR_PARTIAL_REFERENCE.json")):
        same_record_pin(frozen[field], name, files)
    for field, name in (("gradient_report", "NATIVE_ANCHORED_GRADIENTS.json"),
                        ("radius", "RADIUS_ALLOWANCE.json"), ("basis_report", "FRESH_BASIS_AND_MATRIX.json"),
                        ("current_model", "ANCHORED_MODEL.json"), ("direction", "DIRECTION.f64le"),
                        ("single_LP_request", "lp_request/INPUT.json"),
                        ("parent_exact_model_check", "PARENT_EXACT_MODEL_CHECK.json")):
        same_record_pin(proposal[field], name, files)
    need(set(frozen["candidates"]) == set(LABELS) and files["DIRECTION.f64le"]["bytes"] == 6616984,
         "complete checkpoints and represented direction")
    for label in LABELS:
        for key, suffix in (("checkpoint", ".f32le"), ("layout", ".layout.json"), ("edit_file", ".edit.json")):
            same_record_pin(frozen["candidates"][label][key], "checkpoints/" + label + suffix, files)
    need(proposal["schema"] == "fresh-anchored-single-LP-restoration-proposal.v1"
         and proposal["fresh_VJP_rows"] == 48 and proposal["all_new_Gram_entries"] == 2304
         and proposal["one_LP"] is True and proposal["proxy_certificate_does_not_replace_actual_endpoints"] is True
         and frozen["exact_model_check"] == load_json(files, "PARENT_EXACT_MODEL_CHECK.json"),
         "saved current model provenance; no claim of independent VJP or Gram verification")
    need(native["original_checkpoint_sha256"] == BASELINE_SHA
         and native["retained_checkpoint_sha256"] == ANCHOR_SHA
         and native["totals"] == {"initial": 8, "advance": 64, "policy": 72, "head": 608,
                                  "nontext_proxy": 456, "VJP_entered": 48, "VJP_returned": 48}
         and native["feedback_forward_calls"] == 48 and native["feedback_backward_calls"] == 288
         and native["full_theta_shared"] is True and native["foundation_encoder_calls"] == 0
         and native["original_theta0_radius_still_required"] is True
         and native["actual_science_acceptance_here"] is False
         and len(native["records"]) == 48 and len(native["contexts"]) == 8,
         "complete fresh derivative provenance, not a derivative correctness certificate")
    layout = CORE.layout()
    for ordinal, row in enumerate(native["records"]):
        need((row["ordinal"], row["context"], row["modality"], row["family"], row["video_id"])
             == (ordinal, ordinal//6, 1+(ordinal % 6)//2,
                 "continuous_q" if ordinal % 2 == 0 else "legacy_cell", IDS[ordinal//6])
             and row["dtype"] == "f32le" and row["parameter_words"] == 827123
             and row["native_before_any_F64_conversion"] is True
             and row["create_graph"] is False and row["allow_unused"] is True
             and len(row["blocks"]) == 16, "whole native row and explicit structural-zero semantics")
        same_record_pin(row["file"], "gradients/%02d.f32le" % ordinal, files)
        need(row["file"]["bytes"] == 3308492, "all native words preserved")
        offset = 0
        for block, expected in zip(row["blocks"], layout):
            need(block["name"] == expected["name"] and block["shape"] == expected["shape"]
                 and block["offset"] == offset and block["bytes"] == expected["bytes"]
                 and block["source"] in ("structurally_unused_zero", "returned_tensor")
                 and type(block["sha256"]) is str and len(block["sha256"]) == 64,
                 "complete saved native block layout; block values are not re-derived")
            offset += block["bytes"]
        need(offset == 3308492, "all sixteen native blocks without padding")
    names = ("ADMISSION.json", "LP_SYSTEM.json", "NUMERICAL.json", "CERTIFICATE.json",
             "COEFFICIENTS.f64le", "RESULT.json", "RUNTIME.json", "ARTIFACT_MANIFEST.json")
    need(set(proposal["single_LP_files"]) == set(names), "all eight original LP files linked")
    lp_raw = {name: read_pin(files["lp_child/" + name]) for name in names}
    lp = {name: parse(raw) for name, raw in lp_raw.items() if name.endswith(".json")}
    for name in names:
        same_record_pin(proposal["single_LP_files"][name], "lp_child/" + name, files)
    manifest = lp["ARTIFACT_MANIFEST.json"]
    entries = {row["name"]: row for row in manifest["files"]}
    need(manifest["schema"] == "single-highs-ds-fresh-anchored-kappa-child.v1.manifest"
         and manifest["publication_complete"] is True
         and len(entries) == len(manifest["files"]) == 7
         and set(entries) == set(names)-{"ARTIFACT_MANIFEST.json"}, "complete normal child publication")
    for name, item in entries.items():
        need(all(item[k] == v for k, v in LPDATA.digest(lp_raw[name]).items()), "original complete child bytes")
    need(sum(item["bytes"] for item in entries.values()) == manifest["payload_bytes"], "child byte total")
    request_raw = read_pin(files["lp_request/INPUT.json"])
    request = parse(request_raw)
    process = load_json(files, "LP_CHILD_PROCESS.json")
    need(process["schema"] == "one-isolated-LP-child-process-reception.v1"
         and process["dispatch_attempts"] == 1 and type(process["pid"]) is int and process["pid"] > 0
         and process["terminal_observed"] is True and process["returncode"] == 0
         and process["interruption"] is None
         and process["child_files_are_original_bytes_not_rewritten"] is True
         and process["normal_result_not_inferred_from_process_exit_alone"] is True,
         "complete recorded sole child terminal, not just parent success")
    need(request["schema"] == "single-highs-ds-fresh-anchored-kappa-child.v1.input"
         and request["task_root"] == original["task_root"] and request["cpu_affinity"] == [5]
         and request["method"] == "highs-ds" and request["required_scipy_version"] == "1.17.0"
         and request["options"] == original["lp_child"]["options"] and request["caps"] == original["lp_child"]["caps"]
         and request["future_actual_endpoint_lambdas"] == [["1", "1"], ["1", "2"], ["1", "4"]]
         and request["parent_cgroup_directory"] == process["same_parent_cgroup_directory"]
         == lp["ADMISSION.json"]["runtime"]["cgroup_directory"],
         "current child request, original CPU placement and common cgroup")
    wanted_argv = [original["lp_child"]["python_executable"], "-I", "-B",
                  original["sources"]["solve_anchored_lp.py"]["path"], "--input",
                  files["lp_request/INPUT.json"]["path"], "--input-sha256", sha(request_raw)]
    need(process["argv"] == wanted_argv, "one complete recorded child command")
    for row in process["stdout_stderr"] + process["actual_child_prefix_files"]:
        same_record_pin(row, row["name"], files)
        need(row["bytes"] <= 1 << 20, "complete terminal child/log file cap")
    need({r["name"] for r in process["stdout_stderr"]} == {"lp_process/stdout.txt", "lp_process/stderr.txt"}
         and {r["name"] for r in process["actual_child_prefix_files"]} == {"lp_child/"+n for n in names},
         "complete normal child and both terminal logs")
    before, after = process["before"], process["after"]
    need(type(before["cgroup"]["usage_usec"]) is int and type(after["cgroup"]["usage_usec"]) is int
         and 0 <= before["cgroup"]["usage_usec"] <= after["cgroup"]["usage_usec"]
         and process["cgroup_usage_delta_usec"] == after["cgroup"]["usage_usec"]-before["cgroup"]["usage_usec"]
         and after["whole_cpu_seconds"] >= before["whole_cpu_seconds"] >= 0
         and after["monotonic_seconds"] >= before["monotonic_seconds"] >= 0,
         "whole child terminal observation includes actual common-cgroup CPU delta")
    observed_runtime = load_json(files, "RUNTIME.json")
    need(request["parent_cgroup_directory"] == observed_runtime["cgroup"]["path"]
         and observed_runtime["cgroup"]["affinity"] == [5]
         and observed_runtime["cgroup"]["nice"] == 15
         and observed_runtime["cgroup"]["whole_cgroup_CPU_charged_without_subtraction"] is True
         and observed_runtime["cgroup"]["values"]["memory.max"] == str(1 << 30)
         and observed_runtime["cgroup"]["values"]["memory.swap.max"] == "0",
         "child actual terminal evidence linked to original whole scientific cgroup")
    for item in (before, after):
        cpu_raw = item["cgroup"]["raw"]
        need(type(cpu_raw) is str and len(cpu_raw) <= 4096, "complete bounded saved cpu.stat")
        values = {}
        for line in cpu_raw.splitlines():
            key, value = line.split()
            need(key not in values and value.isdecimal(), "canonical nonnegative cpu.stat record")
            values[key] = int(value)
        need(values["usage_usec"] == item["cgroup"]["usage_usec"], "reported CPU delta binds actual saved raw counter")
    model_raw = read_pin(files["ANCHORED_MODEL.json"])
    lp_inputs = {"model_raw": model_raw, "model": parse(model_raw), "request_raw": request_raw,
                 "request": request, "raw": lp_raw, "json": lp, "basis": basis,
                 "parent_primal": load_json(files, "PARENT_EXACT_MODEL_CHECK.json")}
    return frozen, proposal, native, lp_inputs, {
        "native_files": 48, "native_words_preserved": 39701904,
        "native_unique_bytes_hashed": 158807616, "complete_file_hash_passes_at_least": 2,
        "native_words_algebraically_reconstructed": 0, "native_block_bytes_rehashed_individually": False,
        "original_VJP_correctness_reproved": False, "fresh_Gram_entries_recomputed": 0,
        "fresh_basis_exact_norms_recomputed": 0, "new_LP_solver_calls_here": 0,
        "saved_direction_origin_is_bound_not_algebraically_reproved": True,
        "child_process_terminal_and_cgroup_records_bound_not_independently_observed_live": True,
        "complete_original_child_files_preserved": {name: files["lp_child/"+name] for name in names}}


def phase_observation_reception(files, original, original_result, proposal, native):
    progress = load_json(files, "PROGRESS_FINAL.json")
    runtime = load_json(files, "RUNTIME.json")
    # Preserve the original trace if any independent structural check fails.
    OBSERVATIONS["raw_phase_observations"] = progress["phase_observations"]
    report = PHASE.receive(proposal, native, load_json(files, "FRESH_BASIS_AND_MATRIX.json"),
                           progress, runtime, original_result, original["implementation"], check)
    report["original_progress"] = {key: files["PROGRESS_FINAL.json"][key] for key in ("path", "bytes", "sha256")}
    report["original_runtime"] = {key: files["RUNTIME.json"][key] for key in ("path", "bytes", "sha256")}
    report["complete_proposal"] = {key: files["ANCHORED_PROPOSAL.json"][key] for key in ("path", "bytes", "sha256")}
    return report


def media_members(raw):
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        items = archive.infolist()
        need(len(items) == len({i.filename for i in items}) == 78
             and sum(i.file_size for i in items) <= 2 << 20
             and all(i.compress_type == zipfile.ZIP_STORED and i.file_size == i.compress_size
                     for i in items), "bounded original stored ZIP container, not a codec call")
        names = archive.namelist()
        need(names[:2] == ["TREE.json", "CALLS.json"], "original archive header order")
        return [archive.read(name) for name in names[2:]]


def train_bank(original, files):
    ref = SPEC["references"]
    bank_raw = read_pin(ref["bank_manifest"])
    need(ref["bank_manifest"]["sha256"] == original["bank_manifest"]["sha256"] == BANK_SHA,
         "unchanged original bank manifest")
    bank = parse(bank_raw)
    need(bank["schema"] == "epic16-neural-media-bank-v1" and len(bank["packets"]) == 16
         and bank["model_parameters_changed"] is False
         and len({p["participant_id"] for p in bank["packets"]}) == 16,
         "original participant-disjoint bank metadata")
    packets = [p for p in bank["packets"] if p["split"] == "train"]
    need([p["video_id"] for p in packets] == list(IDS), "original eight train contexts in fixed order")
    bank_root = Path(ref["bank_root"])
    need(str(bank_root) == original["bank_root"] and bank_root.is_absolute()
         and bank_root.resolve() == bank_root, "original canonical bank root")
    identities, targets, text_targets, target_proof = {}, [], [], []
    for context, packet in enumerate(packets):
        need(packet["participant_id"] == packet["video_id"].split("_")[0]
             and packet["mask"] == [1, 1, 1, 1] and len(packet["targets"]) == len(packet["inputs"]) == 4,
             "complete original requested training modalities")
        decoded_targets = []
        for role, records in (("targets", packet["targets"]), ("inputs", packet["inputs"]),
                              ("embedding", [packet["embedding"]])):
            for mode, item in enumerate(records):
                need(set(item) == {"name", "bytes", "sha256"}, "complete original bank file record")
                name = relative(item["name"])
                need(name not in identities, "one distinct original train file per declared role")
                identities[name] = dict(item)
                pin = {"path": str(bank_root / name), "bytes": item["bytes"], "sha256": item["sha256"]}
                raw = read_pin(pin)
                need(len(raw) <= (12288 if role == "embedding" else 32768), "fixed original bank payload cap")
                if role == "targets":
                    decoded = MEDIA.decode(mode, raw)
                    MEDIA.WORK["bank_target_decodes"] += 1
                    need(decoded[0] is True, "original fixed target has a valid restricted codec")
                    decoded_targets.append(decoded)
                    if mode == 0:
                        text_targets.append(raw)
                    target_proof.append({"context": context, "video_id": packet["video_id"],
                        "split": "train", "mode": mode, "source": dict(item),
                        "decoded_values": len(decoded[1]), "valid": decoded[0], "status": decoded[2]})
        need(len(decoded_targets) == 4, "all four train targets decoded independently")
        targets.append(tuple(decoded_targets))
    need(len(identities) == 72 and len(text_targets) == 8
         and MEDIA.WORK["bank_target_decodes"] == 32, "full train bank identity and target menu; no eval payload")
    expected_summary = {
        "manifest_sha256": BANK_SHA,
        "derived_input_bytes": len(bank_raw) + sum(pin["bytes"] for pin in identities.values()),
        "packet_count": 8, "selected_split": "train", "train_count": 8, "eval_count": 0,
        "original_video_content_rechecked_here": False, "encoder_forward_reexecuted": False,
        "encoder_producer_authentication_established_here": False,
        "byte_binding_is_not_external_provenance_authentication": True}
    need(load_json(files, "BANK_TRAIN.json") == {
        "summary": expected_summary, "identities": identities, "ids": list(IDS),
        "actual_encoder_forwards": 0, "eval_loaded": False},
        "complete saved bank identity/summary; original input decodes are not replayed")
    return packets, targets, text_targets, target_proof, identities


def full_tree_data(raw, name, packet, targets, checkpoint_sha, shared_actor):
    check()
    identity = I.verify_tree(raw, name, packet, checkpoint_sha, shared_actor)
    codec = MEDIA.archive_quality(raw, name, packet, targets, checkpoint_sha)
    tree = RAT.tree_snapshot(raw, packet, checkpoint_sha)
    need(codec["qualities"] == [p["quality"] for p in tree["original_record"]["payloads"]]
         and codec["structural_complete"] == [p["structural_complete"] for p in tree["original_record"]["payloads"]],
         "independent full codec result binds exact rational tree input")
    OBSERVATIONS.setdefault("identity_trees", []).append(identity)
    OBSERVATIONS.setdefault("media_trees", []).append(codec)
    OBSERVATIONS.setdefault("leaf_inputs", []).append({
        "archive_name": name, "archive_bytes": len(raw), "archive_sha256": sha(raw),
        "video_id": packet["video_id"], "checkpoint_sha256": checkpoint_sha,
        "leaf_quality": [[RAT.pair(value) for value in leaf["quality"]] for leaf in tree["leaves"]],
        "leaf_probabilities": {law: None if values is None else [RAT.pair(value) for value in values]
                               for law, values in tree["laws"].items()},
        "leaf_order": "original physical catalog indices0..72",
        "media_quality_independently_redecoded": True,
        "probability_source": "exact represented saved F32 actor words and original allocation rules"})
    return tree, media_members(raw)


def baseline_inputs(original, packets, targets, text_targets):
    ref = SPEC["references"]
    old_manifest = parse(read_pin(ref["original_manifest"]))
    need(ref["original_manifest"]["sha256"] == OLD_MANIFEST_SHA
         and old_manifest["publication_complete"] is True
         and old_manifest["fixed_menu_completed"] is True,
         "previous full-theta publication supplies only the fixed baseline anchors")
    old_files = {row["name"]: row for row in old_manifest["files"]}
    checkpoint = read_pin(ref["baseline_checkpoint"])
    need(len(checkpoint) == 3308492 and sha(checkpoint) == BASELINE_SHA
         == original["checkpoint"]["sha256"], "complete original theta0 unchanged")
    saved = parse(read_pin(ref["baseline_assessment"]))
    need(ref["baseline_assessment"]["sha256"] == BASELINE_ASSESSMENT_SHA
         == original["baseline_assessment"]["sha256"], "original baseline assessment identity")
    need(len(ref["baseline_trees"]) == 8, "all eight baseline archives")
    trees, media = [], []
    shared_actor = {}
    for context, (packet, pin) in enumerate(zip(packets, ref["baseline_trees"])):
        name = "trees/baseline/train/%02d.zip" % context
        need((pin["bytes"], pin["sha256"]) ==
             (old_files[name]["bytes"], old_files[name]["sha256"]),
             "baseline archive binds the original full publication and frozen reference pin")
        tree, payloads = full_tree_data(read_pin(pin), name, packet, targets[context], BASELINE_SHA, shared_actor)
        need(all(raw == text_targets[context] for payload, raw in zip(tree["original_record"]["payloads"], payloads)
                 if payload["mode"] == "text"), "actual original baseline text equality")
        trees.append(tree)
        media.append(payloads)
    return checkpoint, trees, media, saved


def anchor_inputs(original, packets, targets, text_targets, origin):
    manifest = parse(read_pin(original["retained_manifest"]))
    need(original["retained_manifest"]["sha256"] ==
         "eb2b55e45439a989558cae4a66b6502ac8460db44192f4ff58e82f2f436c17f0"
         and manifest["publication_complete"] is True and manifest["fixed_menu_completed"] is True,
         "complete unchanged prior anchor publication")
    old_files = {row["name"]: row for row in manifest["files"]}
    mapping = {"anchor_checkpoint": "checkpoints/lambda_1_2.f32le",
               "anchor_layout": "checkpoints/lambda_1_2.layout.json",
               "anchor_assessment": "assessments/lambda_1_2-train.json"}
    for role, name in mapping.items():
        pin = original[role]
        need((pin["bytes"], pin["sha256"]) == (old_files[name]["bytes"], old_files[name]["sha256"]),
             "complete original anchor file identity")
    raw = read_pin(original["anchor_checkpoint"])
    need(sha(raw) == ANCHOR_SHA and len(raw) == 3308492, "complete historical update anchor")
    layout = parse(read_pin(original["anchor_layout"]))
    need(layout == {"layout": CORE.layout(), "parameters": 827123,
        "initial_fusion": "typed-text-image-audio-video-4x768-to-4x4-v2",
        "static_output_feedback": False, "sha256": ANCHOR_SHA}, "same full sixteen-block anchor layout")
    prior_parameters = parse(read_pin(original["retained_parameters"]))
    radius = CORE.receive_anchor_parameter_distance(
        origin, BASELINE_SHA, raw, ANCHOR_SHA, prior_parameters, check)
    n = radius["ceil_1024_times_norm"]
    producer_radius = {
        "schema": "received-original-theta0-radius-allowance.v1",
        "baseline_sha256": BASELINE_SHA, "anchor_sha256": ANCHOR_SHA,
        "received_exact_edit_l2_squared": radius["exact_edit_l2_squared"],
        "ceil_1024_times_norm": n, "anchor_norm_upper": RAT.pair(F(n, 1024)),
        "remaining_radius_numerator": 127-n, "nominal_combined_radius": ["127", "1024"],
        "positive_nominal_radius": 127-n > 0, "actual_final_radius_gate": ["1", "8"],
        "unused_nominal_total_radius_margin": ["1", "1024"],
        "F64_component_error_allowance": ["1", "1099511627776"],
        "final_F32_component_error_allowance": ["1", "8388608"],
        "protected_blocks": radius["protected_blocks"],
        "source_is_prior_exact_receipt_not_a_new_norm_reconstruction": True,
        "triangle_margin_does_not_replace_actual_endpoint_norm_check": True,
        "no_positive_allowance_does_not_prove_original_infeasibility": True}
    trees, media, shared_actor = [], [], {}
    need(len(original["anchor_trees"]) == 8, "all eight retained anchor archives")
    for context, (packet, pin) in enumerate(zip(packets, original["anchor_trees"])):
        old_name = "trees/lambda_1_2/train/%02d.zip" % context
        need((pin["bytes"], pin["sha256"]) ==
             (old_files[old_name]["bytes"], old_files[old_name]["sha256"]), "published anchor archive identity")
        tree, payloads = full_tree_data(read_pin(pin), "anchor/" + old_name,
            packet, targets[context], ANCHOR_SHA, shared_actor)
        need(all(raw == text_targets[context] for payload, raw in zip(tree["original_record"]["payloads"], payloads)
                 if payload["mode"] == "text"), "all actual anchor text payloads equal original targets")
        trees.append(tree); media.append(payloads)
    return raw, trees, media, parse(read_pin(original["anchor_assessment"])), radius, producer_radius


def text_and_media_comparison(label, context, tree, current, baseline_tree, previous, target_text):
    record, old = tree["original_record"], baseline_tree["original_record"]
    need(record["video_id"] == old["video_id"] and record["targets_sha256"] == old["targets_sha256"]
         and len(current) == len(previous) == 76, "same physical payload order/context/targets")
    changed = []
    by_mode = {mode: 0 for mode in MEDIA.NAMES}
    for index, (raw, before, payload) in enumerate(zip(current, previous, record["payloads"])):
        if raw != before:
            by_mode[payload["mode"]] += 1
            changed.append({"payload": index, "mode": payload["mode"],
                "baseline_bytes": len(before), "candidate_bytes": len(raw),
                "baseline_sha256": sha(before), "candidate_sha256": sha(raw)})
    OBSERVATIONS.setdefault("media_byte_comparisons", []).append({
        "label": label, "context": context, "compared_payloads": 76,
        "changed_payloads": changed, "changed_by_modality": by_mode,
        "all_76_payloads_independently_redecoded": True, "unchanged_payload_decodes_skipped": 0})
    text = []
    for index, (payload, raw) in enumerate(zip(record["payloads"], current)):
        if payload["mode"] == "text":
            text.append({"payload": index, "bytes": len(raw), "sha256": sha(raw),
                         "target_sha256": sha(target_text), "exact_target_bytes_equal": raw == target_text,
                         "exact_quality_one": RAT.rat(payload["quality"]) == 1,
                         "decoded_valid": payload["decoded_valid"]})
    need(len(text) == 19, "all actual nineteen text payloads, including invalid or unequal results")
    return text


def literal_partition(cohort, label):
    roots, children = {}, {}
    for context, tree in enumerate(cohort):
        roots.setdefault(tree["root"], []).append(context)
        for branch in tree["branches"]:
            children.setdefault(branch["key"], []).extend([[context, i] for i in branch["indices"]])
    root_groups, child_groups = sorted(roots.values()), sorted(children.values())
    owner = {c: index for index, group in enumerate(root_groups) for c in group}
    invalid = [{"members": group, "root_classes": sorted({owner[c] for c, _leaf in group})}
               for group in child_groups if len({owner[c] for c, _leaf in group}) != 1]
    # Preserve the WHOLE global child grouping before any nested representation.
    # A child alias spanning roots is never split to make an invalid filtration pass.
    OBSERVATIONS.setdefault("literal_partitions", {})[label] = {
        "root_classes": root_groups, "global_child_members": child_groups,
        "cross_root_child_aliases": invalid}
    need(not invalid, "global child alias crosses observable roots; nested-domain unavailable")
    nested = [{"contexts": group, "group_members": [members for members in child_groups
              if owner[members[0][0]] == index]} for index, group in enumerate(root_groups)]
    CORE.canonical_partition(nested)
    return {"roots": root_groups, "children": child_groups, "nested": nested,
            "counts": [[node["integer_counts"] for node in tree["original_record"]["policy_nodes"]]
                       for tree in cohort]}


def parameter_receipt(index, files, frozen, baseline, anchor, direction):
    label = LABELS[index]
    name = "checkpoints/" + label + ".f32le"
    candidate = read_pin(files[name])
    checkpoint_sha = files[name]["sha256"]
    layout = {"layout": CORE.layout(), "parameters": 827123,
              "initial_fusion": "typed-text-image-audio-video-4x768-to-4x4-v2",
              "static_output_feedback": False, "sha256": checkpoint_sha}
    need(load_json(files, "checkpoints/" + label + ".layout.json") == layout,
         "full original sixteen-block nonstatic layout")
    receipt = CORE.verify_anchored_endpoint(index, baseline, BASELINE_SHA, anchor, ANCHOR_SHA,
                                            direction, candidate, checkpoint_sha, check)
    saved = load_json(files, "checkpoints/" + label + ".edit.json")
    original = saved["edit"]
    need(saved["baseline_sha256"] == BASELINE_SHA and saved["proposal_anchor_sha256"] == ANCHOR_SHA
         and saved["candidate_sha256"] == checkpoint_sha
         and saved["lambda_f64_hex"] == receipt["lambda_f64_hex"]
         and original == frozen["candidates"][label]["edit"], "exact original edit report binding")
    need(CORE.fraction(original["actual_L2_squared"]) == CORE.fraction(receipt["edit_l2_squared"])
         and original["actual_L2_at_most_one_eighth"] is receipt["actual_L2_at_most_one_eighth"]
         and original["actual_post_F32_edit_checked"] is True
         and original["nominal_step_radius_is_pre_F32"] is True, "independent actual F32 L2 gate")
    need(original["protected_parameter_blocks_byte_identical"] is receipt["protected_parameter_blocks_byte_identical"]
         and original["protected_parameter_words"] == 291920 and original["free_parameter_words"] == 535203
         and saved["text_protection"] == CORE.protected_layout_record(), "all four protected original blocks")
    expected_protection = [{"name": row["name"], "offset_words": row["offset_words"],
                           "parameter_words": row["parameter_words"], "original_sha256": row["sha256"],
                           "byte_identical": row["original_bytes_preserved"]}
                          for row in receipt["protected_blocks"]]
    need(saved["protected_blocks"] == expected_protection, "full protected-block original SHA and byte-copy receipt")
    exact_units = CORE.fraction(receipt["edit_l2_squared"]) * (1 << 298)
    need(exact_units.denominator == 1 and str(exact_units.numerator) ==
         original["squared_edit_units_2pow_minus298"]
         and original["squared_edit_denominator"] == str(1 << 298)
         and original["changed_parameter_words"] == receipt["changed_bit_words"],
         "complete exact F32 edit statistics")
    need(len(original["blocks"]) == len(saved["arithmetic"]) == 16, "all original block records")
    for source, arithmetic, actual in zip(original["blocks"], saved["arithmetic"], receipt["blocks"]):
        square = CORE.fraction(actual["edit_l2_squared"]) * (1 << 298)
        need(square.denominator == 1 and source == {
            "name": actual["name"], "parameter_words": actual["bytes"] // 4,
            "changed_words": actual["changed_bit_words"],
            "squared_edit_units_2pow_minus298": str(square.numerator)}, "every original block edit")
        fixed = actual["protected_original_bytes"]
        need(arithmetic == {"name": actual["name"], "offset_words": actual["offset"] // 4,
            "parameter_words": actual["bytes"] // 4,
            "box_projected_coordinates": actual["clipped_before_RNE_words"],
            "protected_original_bytes": fixed,
            "separate_F64_multiply_add_then_box_then_F32_RNE": not fixed},
            "protected copy and free-word arithmetic are distinct")
    return receipt


def structure_record(cohort, baseline, original_partition, current_partition, text_checks):
    same_global = (original_partition["roots"] == current_partition["roots"]
                   and original_partition["children"] == current_partition["children"])
    contexts, same_cells, same_partitions = [], True, same_global
    for context, (tree, old) in enumerate(zip(cohort, baseline)):
        before_nodes, after_nodes = old["original_record"]["policy_nodes"], tree["original_record"]["policy_nodes"]
        changed = [{"node": index, "before": a["integer_counts"], "after": b["integer_counts"]}
                   for index, (a, b) in enumerate(zip(before_nodes, after_nodes))
                   if a["integer_counts"] != b["integer_counts"]]
        groups, before = {}, {}
        for branch in tree["branches"]:
            groups.setdefault(branch["key"], []).extend(branch["indices"])
        for branch in old["branches"]:
            before.setdefault(branch["key"], []).extend(branch["indices"])
        old_members = sorted(before.values(), key=lambda row: row[0])
        new_members = sorted(groups.values(), key=lambda row: row[0])
        equal = old_members == new_members
        same_cells, same_partitions = same_cells and not changed, same_partitions and equal
        text_bad = [i for i, leaf in enumerate(tree["leaves"]) if leaf["quality"][0] != 1]
        contexts.append({
            "context": context, "video_id": tree["video_id"],
            "all9_actual_Hamilton16_counts": [node["integer_counts"] for node in after_nodes],
            "all9_actual_fine64": [node["fine64"] for node in tree["audit"]],
            "changed_Hamilton16_nodes": changed, "legacy_cell_unchanged": not changed,
            "before_public_groups": old_members, "after_public_groups": new_members,
            "partition_membership_unchanged": equal,
            "actual_public_key_digests": [RAT.pub(key) for key in groups],
            "public_key_identity_not_required_to_equal_old_state": True,
            "text_quality_not_one_leaves": text_bad, "all73_actual_text_qualities_one": not text_bad,
            "actual19_text_payload_checks": text_checks[context],
            "all19_actual_text_bytes_equal": all(x["exact_target_bytes_equal"] for x in text_checks[context]),
            "all_five_actions": all(node["legal_actions"] == list(range(5)) for node in after_nodes),
            "domain_failures": tree["domain"], "incomplete_paths": tree["incomplete"],
        })
    return {"contexts": contexts, "legacy_cell_unchanged": same_cells,
            "before_root_context_classes": original_partition["roots"],
            "after_root_context_classes": current_partition["roots"],
            "root_public_alias_membership_unchanged": original_partition["roots"] == current_partition["roots"],
            "before_global_child_members": original_partition["children"],
            "after_global_child_members": current_partition["children"],
            "whole_cohort_public_partition_unchanged": same_global,
            "public_partition_membership_unchanged": same_partitions,
            "algorithm_cell_status": "UNCHANGED" if same_cells else "CELL_EXIT",
            "algorithm_partition_status": "UNCHANGED" if same_partitions else "PARTITION_CHANGED",
            "algorithm_fixed_cell_accept": same_cells and same_partitions,
            "fixed_fine64_cell_assumed": False, "scientific_gates_independent_of_cell_status": True,
            "complete_actual_rows_saved_before_profile_availability_is_considered": True}


def quality_rows(assessment):
    result, available = [], {}
    for law in RAT.LAWS:
        record = assessment["laws"][law]
        available[law] = record["available"]
        if record["available"]:
            need(len(record["quality"]) == 32, "all exact original quality coordinates")
            result.extend({"law": law, **row} for row in record["quality"])
        else:
            need(record["quality"] == [], "unavailable law is not a partial quality average")
            result.extend({"law": law, "context": c, "modality": m, "expected": None}
                          for c in range(8) for m in range(4))
    return result, available


def quality_status(classification):
    rows = []
    for item in classification["rows"]:
        row = {"law": item["law"], "context": item["context"], "modality": item["modality"],
               "available": item["available"]}
        if item["available"]:
            row.update(q0=item["baseline_quality"], quality=item["actual_quality"],
                       kappa=item["original_kappa"], target=item["quality_target"],
                       kappa_margin=item["original_kappa_margin"],
                       baseline_nonregression_margin=item["baseline_nonregression_margin"],
                       target_margin=item["original_kappa_margin"], deficit=item["deficit"],
                       original_kappa_pass=item["original_kappa_pass"],
                       baseline_nonregression_pass=item["baseline_nonregression_pass"])
        rows.append(row)
    available = all(classification["law_available"].values())
    return {"rows": rows, "all_laws_available": available,
            "max_deficit": classification["quality_max_deficit"],
            "sum_deficit": classification["quality_total_deficit"],
            "all96_original_kappa_pass": classification["all_original_96_quality_gates_pass"],
            "all96_baseline_nonregression_pass": classification["all_96_baseline_nonregression_diagnostic"],
            "all96_target_pass": available and RAT.rat(classification["quality_max_deficit"]) == 0,
            "quality_anchor_is_original_theta0": True,
            "nonregression_is_explicit_additional_PhaseI_requirement": False,
            "nonregression_is_reported_diagnostic_only": True,
            "target_is_original_kappa_not_max_with_baseline": True}


def decision_record(baseline_status, endpoints, classifications, parameters, files, model_check):
    need(all(p["generation_anchor_sha256"] == c["filter_reference_checkpoint_sha256"] == ANCHOR_SHA
             and p["baseline_sha256"] == BASELINE_SHA for p, c in zip(parameters, classifications))
         and len(parameters) == len(classifications) == 3, "all parameter and filter identities use the same actual anchor")
    selection = CORE.choose_restoration(classifications, parameters)
    start = (RAT.rat(baseline_status["max_deficit"]), RAT.rat(baseline_status["sum_deficit"]))
    need(start[0] > 0 and not baseline_status["all96_original_kappa_pass"], "same current historical infeasible anchor")
    h_bound, s_bound = F(15, 16) * start[0], start[1] - start[0] / 16
    rows, eligible, feasible, inside = [], [], [], []
    for index, label in enumerate(LABELS):
        item, classification, words_record = endpoints[label], classifications[index], parameters[index]
        status, structure = item["quality"], item["structure"]
        full_domain = item["comparison"]["complete_candidate"] and item["comparison"]["domain_valid_candidate"]
        all_text = all(c["all73_actual_text_qualities_one"] and c["all19_actual_text_bytes_equal"]
                       for c in structure["contexts"])
        all_actions = all(c["all_five_actions"] for c in structure["contexts"])
        norm = words_record["actual_L2_at_most_one_eighth"]
        protected = words_record["protected_parameter_blocks_byte_identical"]
        value = (RAT.rat(status["max_deficit"]), RAT.rat(status["sum_deficit"])) if status["all_laws_available"] else None
        descent = value is not None and value < start
        h_not_increased = value is not None and value[0] <= start[0]
        h_reduced = value is not None and value[0] <= h_bound
        s_reduced = value is not None and value[1] <= s_bound
        filter_pass = h_not_increased and (h_reduced or s_reduced)
        actual_valid = full_domain and all_text and all_actions and norm and protected
        common_quality = status["all96_original_kappa_pass"] and actual_valid
        accepted = actual_valid and filter_pass
        need(filter_pass == classification["fixed_exact_filter_pass"]
             and accepted == (classification["eligible_filter_progress_before_parameter_gates"] and norm and protected),
             "independent exact finite filter and full actual parameter/physical gates agree")
        primary = item["comparison"]["laws"]["continuous_q"]["profiles"]["implicit_cubic_q8over9"]
        original_gate = status["all96_original_kappa_pass"] and full_domain and primary.get("strict_unquantized_improvement", False)
        rows.append({"label": label, "checkpoint": item["checkpoint"], "layout": item["layout"],
            "quality_residual": None if value is None else [RAT.pair(x) for x in value],
            "strict_actual_lexicographic_residual_descent": descent,
            "fixed_exact_filter_pass": filter_pass, "filter_H_not_increased": h_not_increased,
            "filter_H_fraction_reduction": h_reduced, "filter_S_absolute_reduction": s_reduced,
            "all96_baseline_nonregression_diagnostic": status["all96_baseline_nonregression_pass"],
            "actual_domain_and_complete": full_domain, "all_actual_text_equalities": all_text,
            "all_five_actions": all_actions, "actual_F32_edit_L2_pass": norm,
            "protected_four_blocks_byte_identical": protected, "original_training_gate_pass": original_gate,
            "new_PhaseI_common_original_kappa_gate_pass": common_quality,
            "local_fixed_cell_accept": structure["algorithm_fixed_cell_accept"],
            "algorithm_cell_status": structure["algorithm_cell_status"],
            "algorithm_partition_status": structure["algorithm_partition_status"],
            "eligible_actual_restoration_point": accepted})
        if common_quality:
            feasible.append(label)
        if accepted:
            need(descent, "fixed filter strictly reduces original-kappa residual")
            eligible.append((value[0], value[1], RAT.rat(words_record["edit_l2_squared"]), index, label))
            if structure["algorithm_fixed_cell_accept"]:
                inside.append(label)
    selected_index = selection["accepted_progress_index"]
    selected = None if selected_index is None else LABELS[selected_index]
    feasible_selected = selected is not None and endpoints[selected]["quality"]["all96_original_kappa_pass"]
    state = ("COMMON_FEASIBLE_CHECKPOINT_PENDING_ROOT_RECEPTION" if feasible_selected else
             "PARTIAL_RESTORATION" if selected is not None else "NO_ACCEPTED_RESTORATION_DIRECTION")
    need(selected == (min(eligible)[-1] if eligible else None), "complete train-only finite filter selection")
    return {"schema": "actual-train-only-current-anchor-kappa-filter-decision.v1",
            "filter_reference_checkpoint_sha256": ANCHOR_SHA, "norm_reference_checkpoint_sha256": BASELINE_SHA,
            "anchor_residual": [RAT.pair(x) for x in start], "candidates": rows,
            "filter_fraction": ["1", "16"], "filter_H_bound": RAT.pair(h_bound), "filter_S_bound": RAT.pair(s_bound),
            "eligible_labels": [row[-1] for row in sorted(eligible)],
            "eligible_labels_inside_old_cell": inside,
            "all_scientifically_common_original_kappa_feasible_labels": feasible,
            "selected_restoration_label": selected, "thetaF_label": selected if feasible_selected else None,
            "restoration_status": state, "automatic_adoption": False,
            "proxy_exact_rhs_original_t_bound_pass": model_check["exact_rhs_candidate_satisfies_original_t_bound"],
            "proxy_upper_F64_rhs_original_t_bound_pass": model_check["upper_F64_rhs_candidate_satisfies_original_t_bound"],
            "proxy_checks_are_separate_from_actual_filter_and_thetaF": True,
            "actual_endpoints_and_selection_not_short_circuited_by_proxy_failure": True,
            "original_training_gate_not_substituted_by_PhaseI_feasibility": True,
            "NDU_not_used_to_rank_restoration_points": True, "baseline_nonregression_is_diagnostic_only": True,
            "eval_used": False, "objective_arms_started": 0, "cold_reloads_performed": 0,
            "fixed_cell_exit_is_reported_not_relabelled_as_scientific_failure": True,
            "new_contract_allows_actual_validated_cross_cell_retention": True,
            "no_positive_real_common_feasible_point_claimed_before_actual_assessment": True,
            "all_candidates_frozen": {"name": "CANDIDATES_FROZEN.json",
                "bytes": files["CANDIDATES_FROZEN.json"]["bytes"], "sha256": files["CANDIDATES_FROZEN.json"]["sha256"]}}


def receive_historical_reference(original, baseline_status, files, endpoints, decision):
    """Re-link the received round-one half; keep original theta0 and old filter distinct."""
    pins = original["previous_partial"]
    need(set(pins) == {"result", "rational", "structure"}, "three pinned prior data reports")
    prior = {key: parse(read_pin(pin)) for key, pin in pins.items()}
    result, rational, structure = prior["result"], prior["rational"], prior["structure"]
    need(result["schema"] == "phase-I-anchored-three-endpoint-independent-data-reception.v1"
         and result["normal"] is True and result["independent_checks"] == 30126092
         and result["selected_restoration_label"] == "lambda_1_2" and result["thetaF_label"] is None
         and result["restoration_status"] == "PARTIAL_RESTORATION"
         and result["historically_retained_progress_origin"] == "new_anchored_proxy_round"
         and result["historically_retained_label"] == "lambda_1_2",
         "prior normal received half retained as partial progress")
    need(result["receiver_source"]["bytes"] == 99771
         and result["receiver_source"]["sha256"] ==
         "f3f451c7a433e140294da22f6c6020e7715d5f8a419d82260549164573a69ab2"
         and result["input_sha256"] ==
         "e1b40c727ee007483c9110b2b1325257672a026e3afa3825ea57cceec0495f6d"
         and result["original_manifest"]["sha256"] ==
         "eb2b55e45439a989558cae4a66b6502ac8460db44192f4ff58e82f2f436c17f0",
         "exact earlier independent receiver and complete original producer identity")
    detail = {row["name"]: row for row in result["complete_detail_reports"]}
    for key, filename in (("rational", "RATIONAL_AND_QUALITY.json"),
                          ("structure", "STRUCTURE_AND_DECISION.json")):
        need(detail[filename]["bytes"] == pins[key]["bytes"]
             and detail[filename]["sha256"] == pins[key]["sha256"], "whole prior detail identity")
    need(rational["schema"] == "anchored-feedback-restoration-full-rational-reception.v1"
         and structure["schema"] == "anchored-feedback-restoration-structure-and-selection-reception.v1"
         and rational["normal"] is True and structure["normal"] is True
         and len(rational["classifications"]) == 3, "complete prior fixed family")
    old = rational["classifications"][1]
    old_decision = structure["training_decision"]
    need(len(old_decision["candidates"]) == 3, "complete prior candidate menu")
    accepted = old_decision["candidates"][1]
    old_filter = "0f54dab2f46a6f386d1c4677597f4b9d30647c7b054f55596fb65222cdac08f2"
    need(old["index"] == 1 and accepted["label"] == "lambda_1_2"
         and old["checkpoint_sha256"] == accepted["checkpoint"]["sha256"] == ANCHOR_SHA
         and old_decision["selected_restoration_label"] == "lambda_1_2"
         and old_decision["thetaF_label"] is None
         and old_decision["filter_reference_checkpoint_sha256"] == old_filter
         and old_decision["norm_reference_checkpoint_sha256"] == BASELINE_SHA
         and old["filter_reference_checkpoint_sha256"] == old_filter
         and old_decision["anchor_residual"] ==
             [rational["anchor_quality"]["max_deficit"], rational["anchor_quality"]["sum_deficit"]],
         "prior old-filter anchor, new generation anchor and original radius are distinct")
    fields = ("actual_F32_edit_L2_pass", "actual_domain_and_complete", "all_actual_text_equalities",
              "all_five_actions", "protected_four_blocks_byte_identical",
              "eligible_actual_restoration_point", "fixed_exact_filter_pass")
    need(all(accepted[key] is True for key in fields), "prior received actual execution gates")
    need(len(old["rows"]) == len(baseline_status["rows"]) == 96, "whole prior quality menu")
    old_deficits, pass_count = [], 0
    for index in range(96):
        row, base = old["rows"][index], baseline_status["rows"][index]
        need(row["available"] is True
             and (row["law"], row["context"], row["modality"]) ==
                 (base["law"], base["context"], base["modality"]), "prior coordinate correspondence")
        q, target, q0 = RAT.rat(row["actual_quality"]), RAT.rat(base["kappa"]), RAT.rat(base["quality"])
        need(RAT.rat(row["original_kappa"]) == target
             and RAT.rat(row["baseline_quality"]) == q0, "original threshold and reference quality")
        delta = max(F(0), target-q)
        need(row["deficit"] == RAT.pair(delta), "prior exact positive-part deficit")
        old_deficits.append(delta)
        pass_count += int(q >= target)
    before = (max(old_deficits), sum(old_deficits, F(0)))
    before_pair = [RAT.pair(value) for value in before]
    need(pass_count == 79 and accepted["quality_residual"] == before_pair
         and old["quality_max_deficit"] == before_pair[0]
         and old["quality_total_deficit"] == before_pair[1], "whole prior exact H,S and pass count")
    reference = {"schema": "prior-received-anchored-half-train-reference.v1",
        "source_records": pins, "checkpoint": accepted["checkpoint"], "layout": accepted["layout"],
        "received_index": 1, "received_label": "lambda_1_2",
        "prior_filter_reference_checkpoint_sha256": old_filter,
        "new_filter_reference_checkpoint_sha256": ANCHOR_SHA,
        "quality_residual": before_pair, "original_kappa_pass_count": pass_count,
        "thetaF": None, "actual_reference_gates_received": True,
        "old_models_or_media_reexecuted": False, "new_baseline_or_new_radius_origin": False}
    need(reference == load_json(files, "PRIOR_PARTIAL_REFERENCE.json"), "complete independent prior reference")
    current_gates = {row["label"]: row["eligible_actual_restoration_point"] for row in decision["candidates"]}
    comparisons = []
    for label in LABELS:
        q = endpoints[label]["quality"]
        if not q["all_laws_available"]:
            comparisons.append({"label": label, "all_laws_available": False, "comparison": None})
        else:
            current = (RAT.rat(q["max_deficit"]), RAT.rat(q["sum_deficit"]))
            comparisons.append({"label": label, "all_laws_available": True,
                "new_minus_old_H": RAT.pair(current[0]-before[0]),
                "new_minus_old_S": RAT.pair(current[1]-before[1]),
                "strict_lexicographic_H_S_improvement": current < before,
                "actual_filter_and_execution_gates_pass": current_gates[label],
                "new_original_kappa_pass_count": sum(row["original_kappa_pass"] for row in q["rows"])})
    chosen = decision["selected_restoration_label"]
    keep_new = chosen is not None and (
        RAT.rat(endpoints[chosen]["quality"]["max_deficit"]),
        RAT.rat(endpoints[chosen]["quality"]["sum_deficit"])) < before
    history = {"schema": "same-theta0-round2-endpoints-vs-prior-anchored-half.v1",
        "reference": reference, "all_three_new_comparisons": comparisons,
        "new_round_selected_restoration_label": chosen,
        "historically_retained_progress_origin": "new_anchored_proxy_round2" if keep_new else "previous_anchored_proxy_round",
        "historically_retained_label": chosen if keep_new else "lambda_1_2",
        "tie_rule_for_historical_progress": "equal exact H,S retains the old point",
        "formula_unchanged_and_filter_referenced_to_current_anchor": True,
        "old_decision_modified": False, "old_media_replayed": False,
        "NDU_or_heldout_used_to_rank": False, "automatic_adoption": False}
    need(history == load_json(files, "PRIOR_PARTIAL_COMPARISON.json"),
         "all new-vs-prior comparisons retain the separate original new-round decision")
    return {"normal": True, "prior_coordinates": 96, "new_comparisons": 3,
            "reference": reference, "comparison": history,
            "prior_model_replayed": False, "anchor_media_independently_redecoded_in_this_receiver": True,
            "prior_received_data_claims_relinked": True}


def run():
    files, manifest = manifest_admission()
    original, original_result = source_admission(files)
    frozen, proposal, native, lp_inputs, native_scope = proposal_identity(files, original)
    phase_report = phase_observation_reception(files, original, original_result, proposal, native)
    packets, targets, text_targets, target_proof, train_identities = train_bank(original, files)
    baseline, old_trees, old_media, old_assessment = baseline_inputs(
        original, packets, targets, text_targets)
    bundle = read_pin(SPEC["references"]["original_bundle"])
    need(sha(bundle) == original["original_bundle"]["sha256"], "original quality-threshold bundle unchanged")
    floors, _old_catalog = RAT.original_floors(
        bundle, list(IDS), load_json(files, "ORIGINAL_TRAIN_FLOORS.json"))
    floors_pairs = [[RAT.pair(x) for x in row] for row in floors]
    original_partition = literal_partition(old_trees, "baseline")
    need(original_partition["roots"] == [[i] for i in range(8)], "original distinct-root baseline")
    old_assessment = RAT.assessment(old_trees, floors, old_assessment)
    anchors, old_available = quality_rows(old_assessment)
    need(all(old_available.values()) and not old_assessment["domain_failures"]
         and not old_assessment["incomplete_paths"], "fixed original baseline has complete legal objective domains")
    old_classification = CORE.classify_actual_endpoint(
        0, BASELINE_SHA, anchors, floors_pairs, anchors, old_available,
        True, True, True, True, original_partition["counts"], original_partition["counts"],
        original_partition["nested"], original_partition["nested"],
        "original-kappa-exact-filter-with-cell-changes-reported-v1")
    baseline_status = quality_status(old_classification)
    anchor, anchor_trees, anchor_media, anchor_assessment, parameter_radius, radius_record = anchor_inputs(
        original, packets, targets, text_targets, baseline)
    need(radius_record == load_json(files, "RADIUS_ALLOWANCE.json"),
         "entire frozen nominal-radius rule independently rebuilt from actual original and anchor bytes")
    anchor_partition = literal_partition(anchor_trees, "anchor")
    need(anchor_partition["roots"] == [[i] for i in range(8)], "current fixed anchor distinct public roots")
    anchor_assessment = RAT.assessment(anchor_trees, floors, anchor_assessment)
    anchor_rows, anchor_available = quality_rows(anchor_assessment)
    need(all(anchor_available.values()) and not anchor_assessment["domain_failures"]
         and not anchor_assessment["incomplete_paths"], "complete current anchor values and original domains")
    anchor_classification = CORE.classify_actual_endpoint(
        0, ANCHOR_SHA, anchors, floors_pairs, anchor_rows, anchor_available,
        True, True, True, True, anchor_partition["counts"], anchor_partition["counts"],
        anchor_partition["nested"], anchor_partition["nested"],
        "original-kappa-exact-filter-with-cell-changes-reported-v1")
    anchor_status = quality_status(anchor_classification)
    current_record = load_json(files, "CURRENT_ANCHOR_STATUS.json")
    need(current_record["checkpoint"] == original["anchor_checkpoint"]
         and current_record["original_theta0"] == original["checkpoint"]
         and current_record["actual_quality"] == anchor_status
         and current_record["all96_original_kappa_feasible"] is False and current_record["thetaF"] is None
         and current_record["new_quality_proxy_anchor_is_this_point"] is True
         and current_record["total_distance_origin_changed"] is False,
         "all actual anchor quantities independently rebuilt without presupposing new candidate feasibility")
    same_record_pin(current_record["radius"], "RADIUS_ALLOWANCE.json", files)
    baseline_work = dict(RAT.WORK)
    need(lp_inputs["model"]["anchor_checkpoint_sha256"] == ANCHOR_SHA
         and lp_inputs["model"]["original_theta0_sha256"] == BASELINE_SHA
         and lp_inputs["model"]["radius"] == radius_record
         and lp_inputs["model"]["current_anchor_is_shared_across_all_rows"] is True
         and lp_inputs["model"]["no_added_baseline_nonregression_rows"] is True
         and lp_inputs["model"]["actual_hard_quality_gradient_claimed"] is False,
         "same independently checked anchor, original radius and scientific row meaning")
    model_receipt = LPDATA.receive(lp_inputs["model_raw"], lp_inputs["model"],
        lp_inputs["request_raw"], lp_inputs["request"], lp_inputs["raw"], lp_inputs["json"],
        proposal, lp_inputs["basis"], lp_inputs["parent_primal"], native, anchor_rows, floors_pairs,
        radius_record, check)
    model_check = model_receipt["exact_model_check"]
    need(model_check == frozen["exact_model_check"], "same complete checked primal in frozen family")
    direction = read_pin(files["DIRECTION.f64le"])
    endpoints, classifications, parameters, summaries, comparisons = {}, [], [], [], []
    available_candidate_positions = 0
    for index, label in enumerate(LABELS):
        check()
        parameter = parameter_receipt(index, files, frozen, baseline, anchor, direction)
        parameters.append(parameter)
        checkpoint_sha = files["checkpoints/" + label + ".f32le"]["sha256"]
        cohort, text_checks = [], []
        # Sharing is enforced within one theta, never across different checkpoints.
        shared_actor = {}
        for context, packet in enumerate(packets):
            name = "trees/" + label + "/train/%02d.zip" % context
            tree, payloads = full_tree_data(
                read_pin(files[name]), name, packet, targets[context], checkpoint_sha, shared_actor)
            text_checks.append(text_and_media_comparison(
                label, context, tree, payloads, anchor_trees[context], anchor_media[context], text_targets[context]))
            cohort.append(tree)
        current_partition = literal_partition(cohort, label)
        structure = structure_record(cohort, anchor_trees, anchor_partition, current_partition, text_checks)
        saved_structure = load_json(files, "structures/" + label + ".json")
        OBSERVATIONS.setdefault("saved_partition_diagnostics", {})[label] = {
            key: saved_structure[key] for key in ("before_root_context_classes", "after_root_context_classes",
                                                  "before_global_child_members", "after_global_child_members")}
        need(structure == saved_structure,
             "all actor cells, global root/child memberships and text fields independently reconstructed")
        checked = RAT.assessment(cohort, floors, load_json(files, "assessments/" + label + "-train.json"))
        actual, available = quality_rows(checked)
        available_candidate_positions += sum(32 for law in RAT.LAWS if available[law])
        text_equal = all(row["exact_target_bytes_equal"] for context in text_checks for row in context)
        classification = CORE.classify_anchored_endpoint(
            index, checkpoint_sha, anchors, anchor_rows, ANCHOR_SHA, floors_pairs, actual, available,
            not checked["incomplete_paths"], not checked["domain_failures"], text_equal,
            all(node["legal_actions"] == list(range(5)) for tree in cohort for node in tree["original_record"]["policy_nodes"]),
            anchor_partition["counts"], current_partition["counts"],
            anchor_partition["nested"], current_partition["nested"],
            "original-kappa-exact-filter-with-cell-changes-reported-v1")
        classifications.append(classification)
        quality = quality_status(classification)
        comparison = RAT.compare(old_assessment, checked)
        anchor_comparison = RAT.compare(anchor_assessment, checked)
        archives = [{"name": "trees/" + label + "/train/%02d.zip" % context,
                     "bytes": files["trees/" + label + "/train/%02d.zip" % context]["bytes"],
                     "sha256": files["trees/" + label + "/train/%02d.zip" % context]["sha256"]}
                    for context in range(8)]
        structure_name = "structures/" + label + ".json"
        endpoint = {"checkpoint": frozen["candidates"][label]["checkpoint"],
                    "layout": frozen["candidates"][label]["layout"],
                    "edit": frozen["candidates"][label]["edit"],
                    "quality": quality, "structure": structure, "comparison": comparison,
                    "comparison_to_current_anchor": anchor_comparison, "archives": archives, "structure_file": {"name": structure_name,
                    "bytes": files[structure_name]["bytes"], "sha256": files[structure_name]["sha256"]}}
        need(endpoint == load_json(files, "endpoints/" + label + ".json"),
             "complete original endpoint, including every failed or unavailable coordinate/profile")
        endpoints[label] = endpoint
        summaries.append(RAT.summarize(label, "train", checked))
        comparisons.append({"label": label, "comparison": comparison,
            "comparison_to_current_anchor": anchor_comparison,
            "all_96_exact_expected_qualities_equal_baseline": all(
                a["expected"] == b["expected"] for a, b in zip(anchors, actual)),
            "leaf_law_equality": {law: all(tree["laws"][law] == old["laws"][law]
                for tree, old in zip(cohort, old_trees)) for law in RAT.LAWS},
            "policy_F32_node_bytes_equal": sum(a["policy_f32_hex"] == b["policy_f32_hex"]
                for tree, old in zip(cohort, old_trees)
                for a, b in zip(tree["original_record"]["policy_nodes"], old["original_record"]["policy_nodes"])),
            "policy_nodes_compared": 72,
            "CELL_EXIT": classification["algorithm_guards"]["CELL_EXIT"],
            "PARTITION_CHANGED": classification["algorithm_guards"]["PARTITION_CHANGED"]})
        del cohort, checked
    need(CORE.WORK["protected_endpoint_words"] == 875760
         and CORE.WORK["free_endpoint_RNE_words"] == 1605609
         and CORE.WORK["all_endpoint_words"] == 2481369,
         "all three protected-byte and free-RNE checkpoint menus completed")
    decision = decision_record(anchor_status, endpoints, classifications, parameters, files, model_check)
    need(decision == load_json(files, "TRAIN_DECISION_FROZEN.json"),
         "entire original train-only selection independently reconstructed")
    history = receive_historical_reference(original, baseline_status, files, endpoints, decision)
    need(current_record["previous_received_reference"] == history["reference"]
         and [anchor_status["max_deficit"], anchor_status["sum_deficit"]] == history["reference"]["quality_residual"]
         and all(old["actual_quality"] == new["expected"] for old, new in zip(
             parse(read_pin(original["previous_partial"]["rational"]))["classifications"][1]["rows"], anchor_rows)),
         "full newly decoded anchor agrees with independently received historical coordinates")
    need(history["comparison"]["historically_retained_progress_origin"] ==
         original_result["historically_retained_progress_origin"]
         and history["comparison"]["historically_retained_label"] == original_result["historically_retained_label"],
         "historical progress retention is independently linked, never a changed actual gate")
    same_record_pin(original_result["prior_partial_reference"], "PRIOR_PARTIAL_REFERENCE.json", files)
    same_record_pin(original_result["prior_partial_comparison"], "PRIOR_PARTIAL_COMPARISON.json", files)
    need(decision["restoration_status"] == original_result["restoration_status"]
         and decision["selected_restoration_label"] == original_result["selected_restoration_label"]
         and decision["thetaF_label"] == original_result["thetaF_label"],
         "normal reception accepts the recomputed outcome without assuming positive or negative results")
    need(original_result["objective_arms_started"] == original_result["heldout_contexts_loaded"]
         == original_result["cold_reloads_performed"] == original_result["actual_sampling_calls"] == 0
         and original_result["new_VJP_calls"] == 48 and original_result["reused_native_rows"] == 0
         and original_result["new_exact_native_norm_calls"] == 48
         and original_result["new_Gram_contractions"] == 2304 and original_result["new_solver_calls"] == 1
         and original_result["new_shared_proxy_graphs"] == 8
         and original_result["feedback_forward_calls"] == 48 and original_result["feedback_backward_calls"] == 288
         and original_result["original_theta0_and_total_actual_F32_radius_remain_unchanged"] is True
         and original_result["encoder_forward_or_training"] is False
         and original_result["global_optimality_claimed"] is False and original_result["deployment_accepted"] is False,
         "actual fresh derivative provenance kept separate from original gates and no heldout/adoption claim")
    original_counts = original_result["counters"]
    need(original_result["all_quality_gate_positions"] == 288
         and original_result["exact_available_quality_positions"] == available_candidate_positions
         and original_counts["exact_quality_rows"] == available_candidate_positions,
         "all original quality positions, without fabricating unavailable values")
    need(RAT.WORK["hot_trees"] == 40 and RAT.WORK["policy_nodes"] == 360
         and RAT.WORK["quality_rows"] == 192 + available_candidate_positions
         and RAT.WORK["legacy_inputs_bound"] == 5,
         "complete origin, historical anchor and three endpoint rational tree menu")
    need(RAT.WORK["local_certificates"] <= 3360 and RAT.WORK["implicit_certificates"] <= 1200
         and RAT.WORK["local_certificates"] - baseline_work["local_certificates"] == original_counts["local_evaluations"]
         and RAT.WORK["implicit_certificates"] - baseline_work["implicit_certificates"] == original_counts["inverse_calls"]
         and original_counts["inverse_comparisons"] == 80 * original_counts["inverse_calls"]
         and RAT.WORK["endpoint_polynomial_evaluations"] == 2 * RAT.WORK["implicit_certificates"],
         "every available saved cubic endpoint checked, with no new root search")
    need(len(OBSERVATIONS["identity_trees"]) == len(OBSERVATIONS["media_trees"]) == 40
         and len(OBSERVATIONS["media_byte_comparisons"]) == 24
         and MEDIA.WORK["bank_target_decodes"] == 32
         and MEDIA.WORK["actual_hot_payload_decodes"] == MEDIA.WORK["exact_quality_recomputations"]
             == MEDIA.WORK["feedback_recomputations"] == 3040
         and MEDIA.WORK["feedback_words_checked"] == 48640
         and MEDIA.WORK["hot_archives"] == 40
         and MEDIA.WORK["cold_full_archive_equalities"] == 0
         and MEDIA.WORK["cold_payload_results_inherited_by_exact_bytes"] == 0
         and MEDIA.WORK["numeric_quality_elements"] <= 23833600
         and MEDIA.WORK["feedback_value_terms"] <= 23881480
         and MEDIA.WORK["text_edit_cells"] <= 3016440,
         "complete fixed fresh-decoding menu, with no unchanged-media shortcut")
    for kind, expected in (("initial", 24), ("advance", 192), ("policy", 216), ("head", 1824)):
        need(original_counts["model_" + kind + "_entered"] ==
             original_counts["model_" + kind + "_returned"] == expected, "actual saved complete model-call observations")
    for kind in ("emit", "decode", "feedback", "quality"):
        need(original_counts["codec_" + kind + "_entered"] ==
             original_counts["codec_" + kind + "_returned"] == 1824, "actual saved complete codec-call observations")
    prefix_end = next(i for i, row in enumerate(manifest["files"]) if row["name"] == "INPUT_OUTPUT_POSTIMAGES.json")
    postimages = load_json(files, "INPUT_OUTPUT_POSTIMAGES.json")
    need(postimages["prior_scientific_output_files"] == manifest["files"][:prefix_end]
         and postimages["all_readback_equal"] is True and postimages["baseline_unchanged"] is True
         and postimages["bank_train_files"] == train_identities
         and postimages["bank_train_file_count"] == 72,
         "whole original postimage receipt and full train identity scope")
    need(postimages["received_anchor_unchanged"] is True, "producer preserved original anchor bytes")
    need(CORE.WORK["anchor_parameter_words"] == 827123 and CORE.WORK["filter_reference_rows"] == 288,
         "whole original-to-anchor parameter distance and three complete anchor filter menus")
    before_postimage = dict(READS)
    producer_paths = {pin["path"] for pin in files.values()}
    external_unique = sum(pin["bytes"] for path, pin in before_postimage.items() if path not in producer_paths)
    need(external_unique <= 128 << 20, "fixed unique external input bound")
    for path, pin in sorted(before_postimage.items()):
        read(path, pin, pin["bytes"])
    input_read_ledger = {
        "producer_unique_bytes": sum(pin["bytes"] for pin in files.values()),
        "external_unique_bytes": external_unique,
        "producer_total_read_bytes": sum(value for path, value in PATH_READ_BYTES.items() if path in producer_paths),
        "external_total_read_bytes": sum(value for path, value in PATH_READ_BYTES.items() if path not in producer_paths)}
    need(input_read_ledger["producer_total_read_bytes"] <= 768 << 20
         and input_read_ledger["external_total_read_bytes"] <= 256 << 20
         and sum(PATH_READ_BYTES.values()) == READ_BYTES, "whole distinct read-ledger allowances and total")
    check()
    admission = {"schema": "anchored-feedback-round2-restoration-independent-data-admission.v1", "normal": True,
        "original_manifest": SPEC["producer"]["manifest"], "original_files": 125,
        "original_total_bytes": sum(pin["bytes"] for pin in files.values()),
        "original_input": SPEC["producer"]["input"], "original_job_id": SPEC["producer"]["original_job_id"],
        "persisted_original_terminal": SPEC["producer"]["terminal_observation"],
        "all125_original_files_full_hash_passes_at_least": 2,
        "complete_dependency_postimages": len(before_postimage),
        "native_provenance_scope": native_scope, "input_read_ledger": input_read_ledger,
        "actor_sharing": "one dictionary per checkpoint, across all eight contexts of that checkpoint"}
    media_report = {"schema": "anchored-feedback-round2-restoration-complete-media-reception.v1", "normal": True,
        "targets": target_proof, "archives": OBSERVATIONS["media_trees"],
        "byte_comparisons": OBSERVATIONS["media_byte_comparisons"], "work": dict(MEDIA.WORK),
        "raw_input_media_decodes": 0, "eval_payload_decodes": 0,
        "all_media_redecoded_even_if_equal": True, "semantics": "original byte-edit and sample-MSE quality",
        "feedback_arithmetic": "explicit original CPython3.12.3 compensated-sum order",
        "raw_head_tensors_or_encoder_features_recomputed": False}
    rational_report = {"schema": "anchored-feedback-round2-restoration-full-rational-reception.v1", "normal": True,
        "baseline_quality": baseline_status, "baseline_profiles": RAT.summarize("baseline", "train", old_assessment),
        "anchor_quality": anchor_status, "anchor_profiles": RAT.summarize("anchor", "train", anchor_assessment),
        "candidate_profiles": summaries, "classifications": classifications,
        "comparisons": comparisons, "work": dict(RAT.WORK),
        "complete_leaf_inputs": OBSERVATIONS["leaf_inputs"],
        "all96_positions_per_endpoint_retained": True,
        "new_inverse_searches": 0, "strict_entropic_exp_log_recomputations": 0,
        "legacy_comparison_conditions_on_original_saved_entropic_certificate": True}
    structures = {"schema": "anchored-feedback-round2-restoration-structure-and-selection-reception.v1", "normal": True,
        "literal_partitions": OBSERVATIONS["literal_partitions"],
        "identity_trees": OBSERVATIONS["identity_trees"],
        "structures": {label: endpoints[label]["structure"] for label in LABELS},
        "training_decision": decision, "scientific_gates_are_separate_from_algorithm_cell_status": True,
         "prior_partial_reference_and_history": history}
    result = {"schema": "phase-I-anchored-round2-three-endpoint-independent-data-reception.v1", "normal": True,
        "original_manifest": SPEC["producer"]["manifest"],
        "restoration_status": decision["restoration_status"],
        "selected_restoration_label": decision["selected_restoration_label"], "thetaF_label": decision["thetaF_label"],
        "original_producer_counters_retained": original_counts,
         "endpoint_data_work": dict(CORE.WORK), "LP_model_data_work": dict(LPDATA.WORK),
          "phase_data_work": dict(PHASE.WORK),
          "historically_retained_progress_origin": history["comparison"]["historically_retained_progress_origin"],
          "historically_retained_label": history["comparison"]["historically_retained_label"],
          "prior_independent_quality_coordinates_relinked": 96,
         "proxy_exact_rhs_original_t_bound_pass": model_check["exact_rhs_candidate_satisfies_original_t_bound"],
         "proxy_upper_F64_rhs_original_t_bound_pass": model_check["upper_F64_rhs_candidate_satisfies_original_t_bound"],
         "original_nonregression_requirement_reintroduced": False,
        "scope": {"model_or_producer_imports": 0, "Torch_imports": 0, "new_model_or_VJP_calls": 0,
            "optimizer_or_Hildreth_calls": 0, "LP_solver_calls": 0, "new_NDU_inverse_solves": 0,
            "new_inverse_search_iterations": 0, "strict_entropic_exp_log_recomputations": 0,
            "all_media_decoded_and_scored_independently": True,
            "complete_native_gradient_contraction_reconstructed": False,
            "new_Gram_entrywise_reconstruction": False, "new_basis_exact_norm_reconstruction": False,
            "original_VJP_correctness_reproved": False, "saved_direction_algebraically_reconstructed": False,
            "actual_F32_updates_and_norms_independently_checked": True,
             "protected_words_compared_as_original_bytes_including_signed_zero": True,
             "represented_signed_model_primal_rebuilt_from_saved_A": True,
              "LP_weak_dual_reproved_here": False,
              "prior_partial_reference_model_replayed": False,
              "historical_anchor_media_independently_redecoded": True,
             "two_proxy_flags_independent_of_actual_filter": True,
             "phase_observation_complete_normal_schedule_checked": True,
             "native_norm_kernel_or_functional_fixture_executions": 0,
            "decoder_raw_head_tensor_or_neural_forward_recomputed": False,
            "external_process_terminal_independently_observed_here": False,
            "heldout_used_for_reception_or_selection": False, "deployment_accepted": False}}
    return {"ADMISSION.json": admission, "PARAMETERS.json": {"normal": True, "endpoints": parameters,
                "original_to_anchor": parameter_radius, "nominal_radius_record": radius_record},
            "MEDIA.json": media_report, "RATIONAL_AND_QUALITY.json": rational_report,
            "STRUCTURE_AND_DECISION.json": structures,
            "REPRESENTED_MODEL.json": model_receipt, "PHASE_OBSERVATIONS.json": phase_report}, result


def carrier_admission():
    expected = SPEC["runtime"]
    need(sys.version_info[:3] == tuple(expected["python_version"])
         and str(Path(sys.executable)) == expected["python_executable"],
         "fixed ROOT-reviewed data interpreter identity")
    with Path("/proc/self/cgroup").open("r") as handle:
        membership = handle.read(8193)
    need(len(membership) <= 8192, "bounded actual cgroup observation")
    rows = [line[3:] for line in membership.splitlines() if line.startswith("0::")]
    need(len(rows) == 1 and rows[0].startswith("/"), "actual cgroup-v2 membership")
    directory = Path("/sys/fs/cgroup") / rows[0].lstrip("/")
    values = {}
    for name in ("memory.max", "memory.swap.max", "cpu.max"):
        with (directory / name).open("r") as handle:
            value = handle.read(1025)
        need(len(value) <= 1024, "bounded cgroup resource observation")
        values[name] = value.strip()
    quota, period = values["cpu.max"].split()
    need(values["memory.max"] == str(1 << 30) and values["memory.swap.max"] == "0"
         and quota != "max" and int(quota) == int(period), "actual one-GiB/no-swap/one-CPU carrier")
    need(os.sched_getaffinity(0) == {5} and os.getpriority(os.PRIO_PROCESS, 0) == 15,
         "actual frozen CPU5/nice15 carrier")
    RUNTIME.update(python_version=sys.version, python_executable=sys.executable,
                   cgroup_directory=str(directory), cgroup_values=values, affinity=[5], nice=15)


def limit_signal(number, _frame):
    raise RuntimeError("fixed data reception resource signal " + str(number))


def write_exclusive(output, name, raw):
    global PUBLICATION_BYTES
    if time.process_time() - START_CPU >= 99 or time.monotonic() - START_WALL >= 150:
        raise RuntimeError("fixed receiver publication reserve exhausted")
    allowed = ("ADMISSION.json", "PARAMETERS.json", "MEDIA.json", "RATIONAL_AND_QUALITY.json",
               "STRUCTURE_AND_DECISION.json", "REPRESENTED_MODEL.json", "PHASE_OBSERVATIONS.json",
               "RESULT.json", "FAILURE.json", "MANIFEST.json")
    if name not in allowed or len(raw) > 8 << 20 or PUBLICATION_BYTES + len(raw) > 32 << 20:
        raise ValueError("fixed bounded receiver output")
    path = output / name
    with path.open("xb") as handle:
        if handle.write(raw) != len(raw):
            raise OSError("incomplete exclusive receiver write")
        handle.flush()
        os.fsync(handle.fileno())
    with path.open("rb") as handle:
        if handle.read(len(raw) + 1) != raw:
            raise OSError("complete own output readback differs")
    pin = {"name": name, "bytes": len(raw), "sha256": sha(raw)}
    PUBLICATION_BYTES += len(raw)
    PUBLICATION.append(pin)
    return pin


def main():
    global CORE, RAT, I, MEDIA, PHASE, LPDATA, SPEC
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True)
    parser.add_argument("--input-sha256", required=True)
    args = parser.parse_args()
    signal.signal(signal.SIGALRM, limit_signal)
    signal.signal(signal.SIGXCPU, limit_signal)
    resource.setrlimit(resource.RLIMIT_CPU, (99, 100))
    signal.setitimer(signal.ITIMER_REAL, max(0.001, 150 - (time.monotonic() - START_WALL)))
    raw = read(args.input, cap=65536)
    need(sha(raw) == args.input_sha256, "ROOT-fixed complete receiver input SHA256")
    SPEC = parse(raw)
    need(SPEC["schema"] == "phase-I-anchored-round2-three-endpoint-data-input.v1"
         and SPEC["execution_authority"] == "ROOT-only-reviewed-data-reception"
         and SPEC["original_science_reexecution_authorized"] is False,
         "new fixed data receiver with no authority to rerun science")
    need(sys.implementation.name == "cpython" and sys.version_info >= (3, 11)
         and sys.float_info.radix == 2 and sys.float_info.mant_dig == 53 and sys.float_info.rounds == 1,
         "CPython and binary64 round-to-nearest primitives")
    need(Path(SPEC["receiver_source"]["path"]) == Path(__file__).resolve(), "executing pinned receiver")
    need(SPEC["source_file_cap_bytes"] == SOURCE_CAP
         and 0 < SPEC["receiver_source"]["bytes"] <= SOURCE_CAP, "complete source fits new receiver cap")
    read_pin(SPEC["receiver_source"])
    output = Path(SPEC["output_root"])
    need(output.is_absolute() and output.resolve() == output, "canonical new output root")
    output.mkdir(parents=True, exist_ok=False)
    try:
        carrier_admission()
        menu = parse(read_pin(SPEC["fixed_menu"]))
        budget = parse(read_pin(SPEC["work_budget"]))
        need(menu["cohorts"] == ["baseline", "anchor"] + list(LABELS)
             and menu["train_archives"] == 40 and menu["train_target_payload_decodes"] == 32
             and menu["actual_payload_decodes"] == 3040 and menu["actual_checkpoint_updates"] == 3
             and menu["actual_parameter_words_reconstructed"] == 2481369
             and menu["original_to_anchor_parameter_words"] == 827123
             and menu["current_anchor_filter_reference_rows"] == 288
             and menu["all_media_redecoded_even_if_bytes_equal_baseline"] is True
             and menu["eval_contexts"] == 0 and menu["new_model_forwards"] == 0
             and menu["protected_endpoint_words"] == 875760 and menu["free_endpoint_RNE_words"] == 1605609
             and menu["represented_quality_rows"] == 96 and menu["represented_coefficient_columns"] == 48
             and menu["model_primal_products"] == 4608 and menu["weak_dual_recomputed"] is False
             and menu["phase_observation_scopes"] == 215 and menu["phase_observation_boundaries"] == 430
             and menu["phase_observation_snapshots"] == 432 and menu["norm_bin_shape_values"] == 83720
              and menu["prior_quality_coordinates"] == 96
             and menu["original_quality_gates_per_candidate"] == 96
             and menu["additional_baseline_nonregression_gates_per_candidate"] == 0,
             "unchanged complete fixed reception menu")
        need(budget["work_cpu_seconds"] == 90 and budget["work_wall_seconds"] == 140
             and budget["publication_cpu_soft_seconds"] == 99 and budget["publication_cpu_hard_seconds"] == 100
             and budget["publication_wall_seconds"] == 150
             and budget["service_timeout_seconds"] == 155
             and budget["source_file_cap_bytes"] == SOURCE_CAP
             and budget["total_input_read_cap_bytes"] == READ_CAP
             and budget["aggregate_check_cap"] == CHECK_CAP
             and budget["output_file_cap_bytes"] == 8 << 20
             and budget["total_output_cap_bytes"] == 32 << 20
             and budget["normal_output_files_max"] == 9,
             "unchanged fixed work/publication limits")
        sys.dont_write_bytecode = True
        need(set(SPEC["data_modules"]) == set(DATA_MODULES), "six data-only dependency closure")
        loaded = {}
        for role, (name, size, expected_sha) in DATA_MODULES.items():
            pin = SPEC["data_modules"][role]
            need(Path(pin["path"]).name == name and 0 < size <= SOURCE_CAP, "reviewed bounded data-helper source")
            loaded[role] = import_data_module("LP_endpoint_data_" + role, pin, size, expected_sha)
        CORE, I, RAT, MEDIA, PHASE, LPDATA = (loaded[key] for key in
            ("core", "identity", "rational", "media", "phase", "lp_model"))
        need(CORE.CHECKS == 0 and all(value == 0 for value in CORE.WORK.values())
             and PHASE.CHECKS == 0 and all(value == 0 for value in PHASE.WORK.values())
              and LPDATA.CHECKS == 0 and all(value == 0 for value in LPDATA.WORK.values()),
             "fresh single-use data helpers; no earlier receiver work inherited")
        need(menu["laws"] == list(RAT.LAWS) and menu["profiles"] == list(RAT.PROFILES),
             "all three original laws and objective profiles")
        need(menu["expected_phase_entries"] == PHASE.EXPECTED,
             "same complete sixteen-kind observation schedule")
        need(not any(name == "torch" or name.startswith("torch.") or name == "numpy"
                     or name.startswith("scipy") for name in sys.modules),
             "no neural or numerical-solver package imported")
        reports, result = run()
        result.update(input_sha256=args.input_sha256, receiver_source=SPEC["receiver_source"],
                      data_dependencies=SPEC["data_modules"], fixed_menu=SPEC["fixed_menu"],
                      work_budget=SPEC["work_budget"], actual_runtime=dict(RUNTIME),
                      root_original_observation_pins=SPEC["producer"]["normal_observation_pins"],
                      independent_checks=total_checks(),
                      check_components={"wrapper": CHECKS, "endpoint": CORE.CHECKS,
                          "identity": I.CHECKS, "rational": RAT.CHECKS, "media": MEDIA.CHECKS,
                           "phase": PHASE.CHECKS, "LP_model": LPDATA.CHECKS},
                      input_bytes_read=READ_BYTES, cpu_seconds=time.process_time() - START_CPU,
                      wall_seconds=time.monotonic() - START_WALL,
                      peak_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024)
        check()
        report_pins = [write_exclusive(output, name, canonical(value)) for name, value in reports.items()]
        result["complete_detail_reports"] = report_pins
        result_pin = write_exclusive(output, "RESULT.json", canonical(result))
        manifest_pin = write_exclusive(output, "MANIFEST.json", canonical({
            "schema": "bounded-anchored-round2-data-reception-publication.v1", "normal": True,
            "input_sha256": args.input_sha256, "files": list(PUBLICATION), "publication_complete": True}))
        print(canonical({"normal": True, "result": result_pin, "manifest": manifest_pin,
                         "independent_checks": result["independent_checks"],
                         "scientific_status": result["restoration_status"]}).decode("ascii"), end="", flush=True)
        return 0
    except BaseException as error:
        failure = {"schema": "phase-I-anchored-round2-three-endpoint-data-failure.v1", "normal": False,
            "input_sha256": args.input_sha256, "error_type": type(error).__name__, "error": str(error),
            "traceback": traceback.format_exc(limit=12), "observations": OBSERVATIONS,
            "wrapper_checks": CHECKS, "endpoint_checks": CORE.CHECKS if CORE else 0,
            "identity_checks": I.CHECKS if I else 0, "rational_checks": RAT.CHECKS if RAT else 0,
            "media_checks": MEDIA.CHECKS if MEDIA else 0,
            "phase_checks": PHASE.CHECKS if PHASE else 0,
             "LP_model_checks": LPDATA.CHECKS if LPDATA else 0,
             "LP_model_work": dict(LPDATA.WORK) if LPDATA else None,
            "phase_work": dict(PHASE.WORK) if PHASE else None,
            "endpoint_work": dict(CORE.WORK) if CORE else None,
            "rational_work": dict(RAT.WORK) if RAT else None,
            "media_work": dict(MEDIA.WORK) if MEDIA else None, "input_bytes_read": READ_BYTES,
            "already_published": list(PUBLICATION), "science_reexecuted": False,
            "failure_does_not_reclassify_original_science": True}
        try:
            pin = write_exclusive(output, "FAILURE.json", canonical(failure))
            manifest_pin = write_exclusive(output, "MANIFEST.json", canonical({
                "schema": "bounded-anchored-round2-data-reception-publication.v1", "normal": False,
                "input_sha256": args.input_sha256, "files": list(PUBLICATION), "publication_complete": True}))
            print(canonical({"normal": False, "failure": pin, "manifest": manifest_pin}).decode("ascii"), end="", flush=True)
        except BaseException as publication_error:
            print(canonical({"normal": False, "publication_complete": False,
                             "error": str(error), "publication_error": str(publication_error),
                             "known_files": PUBLICATION}).decode("ascii"), end="", flush=True)
        return 1
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)


if __name__ == "__main__":
    raise SystemExit(main())
