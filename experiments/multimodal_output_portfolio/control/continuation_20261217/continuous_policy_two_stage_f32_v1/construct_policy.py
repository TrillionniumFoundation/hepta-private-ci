"""Fixed index-3 two-stage real witness to an explicit 115-word F32 proposal.

This program constructs a policy slice. It does not run a model or certify its law.
"""
import hashlib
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
import zipfile
from fractions import Fraction

START = time.monotonic()
ZIP_SHA = "74b542c371f1ad3b367ecf6a993ad31f0dea77da588ce4361e94298ad9cef88d"
SELECTED_SHA = "44b0108d7d47f8b6e39765926ba87043f003f3cd4ca09c35e33d0e3848770bb0"
BASE_SHA = "677ddee8fdf8751826202bf153a4b5ddf69e395777c13c0f4832d80aef360cb8"
POLICY_SHA = "dc100bc72193e2615e83e28b01e9ea1767b5ca745df17eab45087453cc52965d"
POLICY_LAYOUT = [
    {"bytes": 440, "name": "policy_w", "offset": 57088, "shape": [5, 22]},
    {"bytes": 20, "name": "policy_b", "offset": 57528, "shape": [5]},
]
COUNTS = {"checks": 0, "log_entered": 0, "log_returned": 0,
          "atanh_entered": 0, "atanh_returned": 0, "RNE64to32_calls": 0}
PINS = []
FILES = []
UNSEALED = False


class Invalid(Exception):
    pass


class Limited(Exception):
    pass


def need(ok, label):
    COUNTS["checks"] += 1
    if not ok:
        raise Invalid(label)


def clock(seal=False):
    if time.process_time() > (7 if seal else 5):
        raise Limited("CPU_work_or_publication_limit")
    if time.monotonic() - START > (12 if seal else 10):
        raise Limited("wall_work_or_publication_limit")


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"),
                       allow_nan=False) + "\n").encode()


def decode(raw):
    def reject(value):
        raise Invalid("nonfinite_JSON_constant:" + value)
    return json.loads(raw, parse_constant=reject)


def fraction(raw):
    need(type(raw) is list and len(raw) == 2, "rational_pair")
    need(all(type(x) is str and 0 < len(x) <= 320 for x in raw), "rational_lexemes")
    numerator, denominator = map(int, raw)
    need(str(numerator) == raw[0] and str(denominator) == raw[1], "canonical_integers")
    need(denominator > 0 and max(abs(numerator).bit_length(), denominator.bit_length()) <= 1024,
         "rational_domain")
    value = Fraction(numerator, denominator)
    need(value.numerator == numerator and value.denominator == denominator, "reduced_fraction")
    return value


def read(pin):
    clock()
    need(type(pin) is dict and set(pin) == {"path", "bytes", "sha256"}, "pin_shape")
    need(type(pin["path"]) is str and Path(pin["path"]).is_absolute(), "absolute_input")
    need(type(pin["bytes"]) is int and 0 < pin["bytes"] <= 1048576, "input_size_cap")
    need(type(pin["sha256"]) is str and len(pin["sha256"]) == 64, "input_SHA_shape")
    path = Path(pin["path"])
    before = path.lstat()
    need(stat.S_ISREG(before.st_mode) and before.st_size == pin["bytes"], "regular_input_size")
    with path.open("rb") as handle:
        data = handle.read(pin["bytes"] + 1)
    after = path.lstat()
    fields = ("st_dev", "st_ino", "st_size", "st_mtime_ns")
    need(all(getattr(before, x) == getattr(after, x) for x in fields), "stable_input_read")
    need(len(data) == pin["bytes"] and hashlib.sha256(data).hexdigest() == pin["sha256"],
         "input_bytes_SHA")
    PINS.append(dict(pin))
    return data


def rne_power_two(integer, shift):
    if shift >= 0:
        return integer << shift
    quotient, remainder = divmod(integer, 1 << -shift)
    half = 1 << (-shift - 1)
    return quotient + int(remainder > half or (remainder == half and quotient & 1))


def f32_word(value):
    """Exact integer RNE narrowing of the supplied finite binary64 value."""
    need(type(value) is float and math.isfinite(value) and abs(value) <= 4, "F32_proposal_domain")
    COUNTS["RNE64to32_calls"] += 1
    need(COUNTS["RNE64to32_calls"] <= 10, "F32_round_call_cap")
    bits = struct.unpack("<Q", struct.pack("<d", value))[0]
    sign, exponent, mantissa = bits >> 63, (bits >> 52) & 2047, bits & ((1 << 52) - 1)
    if exponent == 0:
        significand, power = mantissa, -1074
    else:
        significand, power = (1 << 52) + mantissa, exponent - 1075
    if significand == 0:
        return sign << 31
    leading = significand.bit_length() - 1 + power
    if leading < -126:
        rounded = rne_power_two(significand, power + 149)
        need(0 <= rounded <= 1 << 23, "subnormal_RNE_range")
        return (sign << 31) | rounded
    rounded = rne_power_two(significand, power - leading + 23)
    if rounded == 1 << 24:
        rounded >>= 1
        leading += 1
    need((1 << 23) <= rounded < (1 << 24) and -126 <= leading <= 2, "normal_RNE_range")
    return (sign << 31) | ((leading + 127) << 23) | (rounded - (1 << 23))


def f64_hex(value):
    need(type(value) is float and math.isfinite(value), "finite_binary64_trace")
    return struct.pack("<d", value).hex()


def stage_proposal(exact_p):
    need(len(exact_p) == 5 and sum(exact_p) == 1 and min(exact_p) > 0
         and max(exact_p) <= 15 * min(exact_p), "exact_stage_P15")
    converted = [float(x) for x in exact_p]
    logs = []
    for value in converted:
        clock()
        COUNTS["log_entered"] += 1
        need(COUNTS["log_entered"] <= 10 and value > 0, "log_call_cap_and_domain")
        logs.append(math.log(value))
        COUNTS["log_returned"] += 1
    center = (max(logs) + min(logs)) / 2
    logits = [x - center for x in logs]
    preactivation = []
    for value in logits:
        clock()
        argument = value / 1.5
        need(math.isfinite(argument) and abs(argument) < 1, "atanh_domain")
        COUNTS["atanh_entered"] += 1
        need(COUNTS["atanh_entered"] <= 10, "atanh_call_cap")
        answer = math.atanh(argument)
        COUNTS["atanh_returned"] += 1
        need(math.isfinite(answer) and abs(answer) < 2, "numeric_preactivation_bound")
        preactivation.append(answer)
    trace = {"p_converted_f64_le_hex": [f64_hex(x) for x in converted],
             "log_p_f64_le_hex": [f64_hex(x) for x in logs],
             "center_f64_le_hex": f64_hex(center),
             "logits_f64_le_hex": [f64_hex(x) for x in logits],
             "preactivation_f64_le_hex": [f64_hex(x) for x in preactivation]}
    return preactivation, trace


def admit(request):
    roles = {"source", "selected_results", "check_report", "check_final",
             "check_manifest", "check_normal", "original_zip"}
    need(type(request) is dict and set(request) == roles | {"schema", "output", "selected_index"},
         "request_shape")
    need(request["schema"] == "hepta.two-stage-policy-f32.request.v1"
         and type(request["selected_index"]) is int and request["selected_index"] == 3,
         "fixed_selected_index")
    need(request["source"]["path"] == str(Path(__file__).resolve()), "source_path")
    need(request["selected_results"]["sha256"] == SELECTED_SHA
         and request["original_zip"]["sha256"] == ZIP_SHA, "frozen_originals")
    raw = {role: read(request[role]) for role in sorted(roles)}
    need(sum(p["bytes"] for p in PINS) <= 2 * 1048576, "joint_input_cap")
    saved, report, final, manifest, normal = [decode(raw[role]) for role in
        ("selected_results", "check_report", "check_final", "check_manifest", "check_normal")]
    need(saved["schema"] == "hepta.two-stage-head-search.candidates.v1"
         and len(saved["records"]) == 6, "six_fixed_original_records")
    selected = saved["records"][3]
    need(report["schema"] == "hepta.two-stage-head-independent-audit.report.v1"
         and report["selected_index"] == 3 and len(report["candidates"]) == 6,
         "independent_report_schema")
    need(final["schema"] == "hepta.two-stage-head-independent-audit.final.v1"
         and final["passed"] is True and final["exit_code"] == 0
         and final["status"] == "SAVED_TWO_STAGE_HEAD_WITNESSES_VERIFIED", "independent_final")
    need(manifest["schema"] == "hepta.two-stage-head-independent-audit.manifest.v1"
         and manifest["manifest_excludes_itself"] is True and len(manifest["files"]) == 2,
         "independent_manifest")
    expected = {"REPORT.json": "check_report", "FINAL.json": "check_final"}
    need({item["name"] for item in manifest["files"]} == set(expected), "manifest_names")
    for item in manifest["files"]:
        content = raw[expected[item["name"]]]
        git = hashlib.sha1(b"blob " + str(len(content)).encode() + b"\0" + content).hexdigest()
        need(item["bytes"] == len(content) and item["sha256"] == hashlib.sha256(content).hexdigest()
             and item["git_blob"] == git, "independent_manifest_full_bytes")
    need(normal["terminal"]["exit_code"] == 0, "independent_normal_terminal")
    terminal = decode(normal["terminal"]["output"])
    need(terminal["exit_code"] == 0 and terminal["publication_complete"] is True
         and terminal["files"] == 3 and terminal["primary"]["exit_code"] == 0,
         "independent_complete_publication")
    need(request["selected_results"] in report["input_pins"], "report_binds_original_candidates")
    checked = report["candidates"][3]
    need(checked["index"] == 3 and checked["name"] == selected["name"], "selected_record_identity")
    for key in ("root_q", "child_q", "tau", "original_floor_feasible", "exact_binary64_margin_feasible"):
        need(checked[key] == selected[key], "selected_report_field:" + key)
    need(checked["quality_margins"] == selected["all_32_original_quality_margins"],
         "all_32_original_margins_bound")
    need(selected["original_floor_feasible"] is True
         and selected["exact_binary64_margin_feasible"] is True
         and report["P15_implies_real_R_C_each_abs_less_than_2"] is True
         and report["W16_R_minus_C_W17_opposite_b_C_box4"] is True, "real_witness_passed")
    margins = [fraction(x) for x in selected["all_32_original_quality_margins"]]
    need(len(margins) == 32 and min(margins) >= 0 and fraction(selected["tau"]) > 0,
         "saved_exact_margin_signs")
    for stage in ("root", "child"):
        q = [fraction(x) for x in selected[stage + "_q"]]
        p = [fraction(x) for x in selected[stage + "_p"]]
        need(len(q) == len(p) == 5 and sum(q) == sum(p) == 1, "stage_probability_shape_mass")
        need(min(p) > 0 and max(p) <= 15 * min(p), "stage_ratio15")
        need(all(q[i] == (1 + 11 * p[i]) / 16 for i in range(5)), "stage_q_p_identity")
    with zipfile.ZipFile(io.BytesIO(raw["original_zip"])) as archive:
        members = archive.infolist()
        need(len(members) == 16 and len({item.filename for item in members}) == 16,
             "fixed_archive_members")
        need(not any(item.is_dir() for item in members)
             and sum(item.file_size for item in members) == 2903455, "fixed_expansion_size")
        need(all(item.file_size <= 2 * 1048576 for item in members), "member_size_cap")
        need(archive.getinfo("checkpoint.layout.json").file_size == 1234
             and archive.getinfo("policy_original.f32le").file_size == 460, "two_selected_member_sizes")
        layout = decode(archive.read("checkpoint.layout.json"))
        original_policy = archive.read("policy_original.f32le")
    need(layout["parameters"] == 827123 and layout["sha256"] == BASE_SHA,
         "expected_full_checkpoint_metadata")
    need([entry for entry in layout["layout"] if entry["name"] in {"policy_w", "policy_b"}]
         == POLICY_LAYOUT, "exact_policy_layout")
    need(hashlib.sha256(original_policy).hexdigest() == POLICY_SHA, "original_policy_slice")
    return selected, original_policy


def construct(selected, original_policy):
    root, root_trace = stage_proposal([fraction(x) for x in selected["root_p"]])
    child, child_trace = stage_proposal([fraction(x) for x in selected["child_p"]])
    words = [0] * 115
    differences = []
    for action in range(5):
        difference = root[action] - child[action]
        need(math.isfinite(difference) and abs(difference) < 4, "numeric_stage_difference_bound")
        differences.append(f64_hex(difference))
        word = f32_word(difference)
        words[22 * action + 16] = word
        words[22 * action + 17] = word ^ 0x80000000
        words[110 + action] = f32_word(child[action])
    binary = b"".join(struct.pack("<I", word) for word in words)
    need(len(binary) == 460, "complete_115_word_slice")
    decoded = struct.unpack("<115f", binary)
    need(all(math.isfinite(value) and abs(value) <= 4 for value in decoded), "finite_F32_box4")
    for action in range(5):
        need(words[22 * action + 17] == (words[22 * action + 16] ^ 0x80000000),
             "exact_sign_flipped_stage_pair")
        need(all(words[22 * action + j] == 0 for j in range(22) if j not in {16, 17}),
             "all_other_policy_weights_positive_zero")
    need(all(COUNTS[key] == 10 for key in ("log_entered", "log_returned", "atanh_entered",
             "atanh_returned", "RNE64to32_calls")), "fixed_transcendental_and_round_counts")
    changed = [i for i in range(115) if binary[4*i:4*i+4] != original_policy[4*i:4*i+4]]
    candidate = {
        "schema": "hepta.two-stage-policy-f32.candidate.v1", "selected_index": 3,
        "selected_name": selected["name"], "base_checkpoint_sha256": BASE_SHA,
        "base_checkpoint_fully_read_by_this_program": False,
        "policy_f32le_sha256": hashlib.sha256(binary).hexdigest(), "policy_f32le_bytes": 460,
        "policy_layout": POLICY_LAYOUT, "policy_word_order": "policy_w row-major 5x22 then policy_b[5]",
        "words_le_hex": [binary[4*i:4*i+4].hex() for i in range(115)],
        "word_encoding": "each string is four little-endian binary32 bytes",
        "root_q": selected["root_q"], "child_q": selected["child_q"],
        "root_p": selected["root_p"], "child_p": selected["child_p"], "selected_tau": selected["tau"],
        "origin_candidates_sha256": SELECTED_SHA, "original_zip_sha256": ZIP_SHA,
        "original_policy_f32le_sha256": POLICY_SHA, "changed_policy_word_indices": changed,
        "construction": "R64,C64 from centered libm log(p) and atanh(logit/1.5); W16=RNE32(R64-C64), W17=signflip(W16), b=RNE32(C64); other weights +0",
        "root_binary64_trace": root_trace, "child_binary64_trace": child_trace,
        "difference_binary64_le_hex": differences,
        "transcendental_status": "binary64 libm proposal, no certified real-error bound",
        "RNE_status": "exact integer rounding of each supplied binary64 value to binary32, ties to even",
        "mathematical_real_box4_witness_verified_separately": True,
        "full_checkpoint_created": False, "full_candidate_checkpoint_sha256": None,
        "actual_Torch_policy_words": None, "actual_continuous_or_fine64_floor_passed": None,
        "actual_Hamilton16_floor_passed": None, "actual_recursive_NDU_improvement": None,
        "fine64_followup_definition": "normalize actual softmax F32 words exactly to p; largest remainder of 2^60*p gives w; q64_i=(2^60+11*w_i)/2^64",
        "caller_must_bind_original_checkpoint_and_all_nonpolicy_bytes": True,
        "counts": dict(COUNTS),
    }
    return binary, candidate


def publish(directory, name, value, binary=False):
    global UNSEALED
    clock(seal=True)
    content = value if binary else canonical(value)
    need(type(content) is bytes and 0 < len(content) <= 1048576, "single_output_cap")
    need(len(FILES) < 5 and sum(item["bytes"] for item in FILES) + len(content) <= 2097152,
         "complete_output_budget")
    need(name in {"ADMISSION.json", "POLICY_CANDIDATE.f32le", "CANDIDATE.json",
                  "RECEIPT.json", "MANIFEST.json"}, "output_name")
    path = directory / name
    UNSEALED = True
    with path.open("xb") as handle:
        written = handle.write(content)
        need(written == len(content), "complete_output_write")
        handle.flush()
        os.fsync(handle.fileno())
    st = path.lstat()
    need(stat.S_ISREG(st.st_mode) and st.st_size == len(content), "output_regular_size")
    with path.open("rb") as handle:
        actual = handle.read(len(content) + 1)
    need(actual == content, "full_output_readback")
    FILES.append({"name": name, "bytes": len(content), "sha256": hashlib.sha256(content).hexdigest(),
                  "git_blob": hashlib.sha1(b"blob " + str(len(content)).encode() + b"\0" + content).hexdigest()})
    UNSEALED = False


def limits():
    need(sys.platform == "linux" and sys.implementation.name == "cpython"
         and sys.version_info[:3] == (3, 12, 16) and sys.flags.isolated
         and sys.flags.no_site and sys.dont_write_bytecode, "frozen_stdlib_Python")
    observed = {}
    for label, kind, soft, hard in (
            ("CPU", resource.RLIMIT_CPU, 8, 9),
            ("AS", resource.RLIMIT_AS, 268435456, 268435456),
            ("FSIZE", resource.RLIMIT_FSIZE, 1048576, 1048576),
            ("NOFILE", resource.RLIMIT_NOFILE, 64, 64)):
        inherited = resource.getrlimit(kind)
        hard = hard if inherited[1] == resource.RLIM_INFINITY else min(hard, inherited[1])
        soft = min(soft, hard) if inherited[0] == resource.RLIM_INFINITY else min(soft, hard, inherited[0])
        resource.setrlimit(kind, (soft, hard))
        observed[label] = {"inherited": inherited, "effective": resource.getrlimit(kind)}
    affinity = os.sched_getaffinity(0)
    need(bool(affinity), "nonempty_affinity")
    os.sched_setaffinity(0, {min(affinity)})
    current_nice = os.getpriority(os.PRIO_PROCESS, 0)
    if current_nice < 15:
        os.nice(15 - current_nice)
    signal.signal(signal.SIGALRM, signal.SIG_DFL)
    signal.alarm(15)
    return {"python": sys.version, "executable": sys.executable, "limits": observed,
            "affinity": sorted(os.sched_getaffinity(0)), "nice": os.getpriority(os.PRIO_PROCESS, 0),
            "cgroup": False, "external_watchdog": False, "alarm_seconds": 15,
            "wall_clock_begins_at_START_after_stdlib_imports": True}


def main():
    directory, owned, environment = None, False, None
    status, reason, exit_code = "UNKNOWN_PREFIX", None, 1
    try:
        environment = limits()
        request_bytes = sys.stdin.buffer.read(16385)
        need(len(request_bytes) <= 16384, "request_cap")
        request = decode(request_bytes)
        need(type(request) is dict and type(request.get("output")) is str, "request_output_shape")
        directory = Path(request["output"])
        need(directory.is_absolute() and not directory.exists() and not directory.is_symlink(),
             "new_exclusive_output_directory")
        directory.mkdir(mode=0o700)
        owned = True
        selected, original_policy = admit(request)
        publish(directory, "ADMISSION.json", {
            "schema": "hepta.two-stage-policy-f32.admission.v1", "selected_index": 3,
            "input_pins": PINS, "expected_full_checkpoint_sha256": BASE_SHA,
            "only_layout_and_460byte_policy_member_decompressed": True,
            "full_checkpoint_read": False, "independent_real_witness_complete": True,
            "source_zip_code_imported": False, "resources": environment,
            "actual_Torch_law_or_quality": None,
        })
        binary, candidate = construct(selected, original_policy)
        for pin in PINS:
            clock()
            path = Path(pin["path"])
            st = path.lstat()
            need(stat.S_ISREG(st.st_mode) and st.st_size == pin["bytes"], "input_after_regular_size")
            with path.open("rb") as handle:
                content = handle.read(pin["bytes"] + 1)
            need(len(content) == pin["bytes"] and hashlib.sha256(content).hexdigest() == pin["sha256"],
                 "whole_run_input_after_SHA")
        candidate["input_pins"] = PINS
        candidate["counts"] = dict(COUNTS)
        publish(directory, "POLICY_CANDIDATE.f32le", binary, binary=True)
        publish(directory, "CANDIDATE.json", candidate)
        status, exit_code = "FIXED_INDEX3_F32_POLICY_SLICE_CONSTRUCTED", 0
    except Invalid as exc:
        status, reason = "REJECTED_INPUT_OR_CONSTRUCTION", str(exc)
    except (Limited, MemoryError) as exc:
        status, reason = "UNKNOWN_RESOURCE_LIMIT", type(exc).__name__ + ":" + str(exc)
    except OSError as exc:
        status, reason = "UNKNOWN_IO", type(exc).__name__ + ":" + str(exc)
    except Exception as exc:
        status, reason = "UNKNOWN_IMPLEMENTATION", type(exc).__name__ + ":" + str(exc)
    primary = {"status": status, "reason": reason, "exit_code": exit_code, "counts": dict(COUNTS)}
    complete = False
    try:
        if not owned or UNSEALED:
            raise Limited("publication_not_sealable")
        publish(directory, "RECEIPT.json", {
            "schema": "hepta.two-stage-policy-f32.receipt.v1", **primary,
            "CPU_seconds": time.process_time(), "wall_seconds": time.monotonic() - START,
            "resources": environment, "input_postimages_checked": exit_code == 0,
            "new_solver_calls": 0, "new_model_calls": 0, "new_exp_calls": 0,
            "new_random_or_entropy_calls": 0, "scientific_source_imports": 0,
            "full_checkpoint_created": False, "actual_policy_law_verified": False,
            "normal_exit0_and_full_five_files_required": True,
        })
        publish(directory, "MANIFEST.json", {
            "schema": "hepta.two-stage-policy-f32.manifest.v1",
            "files": list(FILES), "manifest_excludes_itself": True,
        })
        need({path.name for path in directory.iterdir()} == {item["name"] for item in FILES},
             "final_exact_output_namespace")
        need(exit_code != 0 or len(FILES) == 5, "five_complete_success_outputs")
        complete = True
    except Exception as exc:
        status, reason, exit_code = "UNKNOWN_PUBLICATION_PREFIX", type(exc).__name__ + ":" + str(exc), 1
    signal.alarm(0)
    print(json.dumps({"status": status, "reason": reason, "primary": primary, "exit_code": exit_code,
                      "publication_complete": complete, "files": len(FILES),
                      "bytes": sum(item["bytes"] for item in FILES)}, sort_keys=True))
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
