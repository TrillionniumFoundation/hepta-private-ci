"""Independently inspect saved Native176 bytes; never import or run the model."""
import ast
import base64
from fractions import Fraction as F
import hashlib
import json
import math
from pathlib import Path
import resource
import struct
import time
import zipfile

ROOT = Path(__file__).resolve().parent
SCI = ROOT / "science_archive/native/science"
EDITABLE = (0, 2502, 4797)
checks = []
started, cpu = time.monotonic(), time.process_time()


def check(label, condition):
    checks.append({"label": label, "passed": bool(condition)})
    if not condition:
        raise AssertionError(label)


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def rat(record):
    return F(int(record["numerator"]), int(record["denominator"]))


def f32(word):
    magnitude = word & 0x7fffffff
    exponent, mantissa = magnitude >> 23, magnitude & 0x7fffff
    if exponent == 255:
        raise ValueError("nonfinite saved float32")
    n = mantissa if exponent == 0 else mantissa + (1 << 23)
    power = -149 if exponent == 0 else exponent - 150
    value = F(n << power) if power >= 0 else F(n, 1 << -power)
    return -value if word & 0x80000000 else value


def read_npy(z, name, dtype, shape):
    raw = z.read(name)
    check(name + ":magic", raw[:6] == b"\x93NUMPY" and raw[6:8] in (b"\x01\x00", b"\x02\x00"))
    width = 2 if raw[6] == 1 else 4
    size = int.from_bytes(raw[8:8 + width], "little")
    end = 8 + width + size
    header = ast.literal_eval(raw[8 + width:end].decode("latin1"))
    check(name + ":layout", header == {"descr": dtype, "fortran_order": False, "shape": shape})
    data = raw[end:]
    check(name + ":extent", len(data) == math.prod(shape) * (8 if dtype == "<i8" else 4))
    return data


def capture(name, rows):
    with zipfile.ZipFile(SCI / name) as z:
        check(name + ":members", set(z.namelist()) == {"call_ids.npy", "hidden.npy", "logits.npy"})
        ids = struct.unpack("<" + "q" * rows, read_npy(z, "call_ids.npy", "<i8", (rows,)))
        hidden = read_npy(z, "hidden.npy", "<f4", (rows, 128))
        logits = read_npy(z, "logits.npy", "<f4", (rows, 50304))
    return {ids[i]: (hidden[512*i:512*(i+1)], logits[201216*i:201216*(i+1)]) for i in range(rows)}


def scores(raw):
    values = struct.unpack("<50304f", raw)
    if not all(math.isfinite(v) for v in values):
        raise ValueError("nonfinite retained vocabulary")
    return values


def nearest_even_witness(ideal, word):
    value = f32(word)
    if word in (0, 0x80000000):
        before, after = f32(0x80000001), f32(1)
    elif word & 0x80000000:
        before, after = f32(word + 1), f32(word - 1)
    else:
        before, after = f32(word - 1), f32(word + 1)
    low, high = (before + value) / 2, (value + after) / 2
    return low < ideal < high or (ideal in (low, high) and not word & 1)


result = json.loads((SCI / "MATCHED_NATIVE_RESULTS.json").read_bytes())
construction = json.loads((SCI / "ROBUST_CONSTRUCTION.json").read_bytes())
outer = json.loads((ROOT / "science_archive/native/OUTER_RECEIPT.json").read_bytes())
owner = json.loads((ROOT / "raw/RUN_RECEIPT.json").read_bytes())
manifest = json.loads((ROOT / "DOWNLOAD_READBACK.json").read_bytes())
check("download.complete", manifest["all_complete"] is True)
for name, wanted in outer["artifacts"].items():
    check("outer.member:" + name, identity((ROOT / "science_archive/native" / name).read_bytes()) == wanted)
check("outer.stdout_identity", (ROOT / "raw/logs/science.stdout").read_bytes() == (ROOT / "science_archive/native/OUTER_RECEIPT.json").read_bytes())
check("provider.inner_identity", identity((ROOT / "raw/NATIVE_RESULTS_ARCHIVE.zip").read_bytes()) == owner["archive"]["archive_identity"])
check("known_science_terminal", outer["child_exit_code"] == 0 and outer["complete_child_cost_available"] and not outer["terminal_unknown"] and not outer["errors"])
check("all_eight_matched_gates", len(result["matched_scientific_gates"]) == 8 and all(result["matched_scientific_gates"].values()))
check("historical_failure_preserved", result["historical_gates_passed"] is False and result["combined_gates_passed"] is False and owner["scientific_gates_passed"] is False)
check("no_extra_training", result["optimizer_or_backprop_calls"] == result["solver_calls"] == result["HIA_calls"] == 0)

captures = {}
for stem, count in (("TEACHER", 12), ("PROTECT", 32), ("NEW32", 32), ("FREE", 12)):
    for prefix in ("", "PARENT_"):
        rows = capture(prefix + "KL_" + stem + ".npz", count)
        check(prefix + stem + ":distinct_ids", not (set(rows) & set(captures)))
        captures.update(rows)
check("all176_raw_calls", set(captures) == set(range(1, 177)))
events = [json.loads(line) for line in (SCI / "FORWARD_EVENTS.jsonl").read_text().splitlines()]
check("forward_event_roster", len(events) == 352)
positions = 0
for i in range(176):
    begin, end = events[2*i:2*i+2]
    cid = i + 1
    check(str(cid) + ":start_return_pair", begin["event"] == "started" and end["event"] == "returned" and begin["call_id"] == end["call_id"] == cid)
    check(str(cid) + ":invocation_and_validation", begin["invocation_attempted"] is False and end["invocation_attempted"] is True and end["returned"] is True and end["validated"] is True)
    check(str(cid) + ":input_and_raw_result", begin["input_ids"] == end["input_ids"] and begin["input_length"] == end["input_length"] == len(end["input_ids"]) and identity(captures[cid][0])["sha256"] == end["hidden_sha256"] and identity(captures[cid][1])["sha256"] == end["logits_sha256"])
    positions += end["input_length"]
check("2272_positions_once_per_return", positions == 2272)

teacher = {x["call_id"]: x for x in result["teacher"]}
free = {x["call_id"]: x for row in result["free"] for x in row["steps"]}
check("twelve_teacher_and_twelve_recursive_steps", len(teacher) == len(free) == 12)
protected = {x["call_id"]: x for x in result["exposed64_protection"]}
check("all64_protected_rows", len(protected) == 64)
margins = []
for pair in result["matched_pairs"]:
    cid, pid = pair["candidate_call_id"], pair["parent_call_id"]
    ch, cl = captures[cid]
    ph, pl = captures[pid]
    check(str(cid) + ":same_hidden_full_bytes", ch == ph)
    check(str(cid) + ":raw_hidden_identities", identity(ch)["sha256"] == pair["hidden"]["after_sha256"] and identity(ph)["sha256"] == pair["hidden"]["before_sha256"])
    check(str(cid) + ":raw_logit_identities", identity(cl)["sha256"] == pair["logits"]["after_sha256"] and identity(pl)["sha256"] == pair["logits"]["before_sha256"])
    if cid in protected:
        p = protected[cid]
        check(str(cid) + ":all50304_words_identical", cl == pl and p["route"] == 0)
        check(str(cid) + ":strict_zero_difference", rat(p["max_abs_difference_exact"]) == 0 and p["exact_max_was_computed"])
        values = scores(cl)
        argmax = max(range(50304), key=values.__getitem__)
        check(str(cid) + ":full_argmax", argmax == p["before_argmax"] == p["after_argmax"])
    else:
        t = teacher.get(cid, free.get(cid))
        check(str(cid) + ":declared_target_record", t is not None)
        target = t["target"]
        at = 4 * target
        check(str(cid) + ":all50303_unmodified_words", cl[:at] == pl[:at] and cl[at+4:] == pl[at+4:])
        values = scores(cl)
        competitor = max((i for i in range(50304) if i != target), key=values.__getitem__)
        margin = F(values[target]) - F(values[competitor])
        check(str(cid) + ":exact_full_vocabulary_margin", margin == rat(t["margin_exact"]) and margin >= 1)
        check(str(cid) + ":argmax_and_competitor", max(range(50304), key=values.__getitem__) == target and competitor == t["competitor"])
        margins.append({"call_id": cid, "target": target, "numerator": str(margin.numerator), "denominator": str(margin.denominator)})
check("all88_pairs", len(result["matched_pairs"]) == 88)
for row in result["free"]:
    check(row["id"] + ":exact_eos", row["generated_ids"] == row["target_ids"] and row["generated_ids"][-1] == 0 and row["stopped_on_eos"] and row["forward_calls"] == 3)

candidate = base64.b64decode(construction["candidate_base64"], validate=True)
check("frozen_candidate18432", identity(candidate) == construction["candidate"] == result["candidate_rows_identity"] and len(candidate) == 18432)
parent_parts = []
for index, token in enumerate(EDITABLE):
    cell = next(x for x in construction["cells"] if x["target"] != token)
    offset = cell["cell"] * 1536 + index * 512
    parent_parts.append(candidate[offset:offset+512])
parent_rows = b"".join(parent_parts)
check("copied_parent1536_identity", identity(parent_rows) == construction["parent_rows"])
rne_words = 0
for cell in construction["cells"]:
    number, target = cell["cell"], cell["target"]
    patch = candidate[number*1536:(number+1)*1536]
    check(str(number) + ":patch_identity", identity(patch) == cell["absolute_patch"])
    hi, lo = captures[cell["parent_call_id"]]
    check(str(number) + ":anchor_identity", identity(hi) == cell["anchor_hidden"] and identity(lo) == cell["parent_native_logits"])
    h = [f32(x) for x in struct.unpack("<128I", hi)]
    target_row = EDITABLE.index(target)
    original = [f32(x) for x in struct.unpack("<128I", parent_parts[target_row])]
    check(str(number) + ":norm_and_coefficient", sum(x*x for x in h) == rat(cell["anchor_norm_squared"]) and rat(cell["rank_one_coefficient"]) * rat(cell["anchor_norm_squared"]) == rat(cell["delta"]))
    for j, token in enumerate(EDITABLE):
        if token != target:
            check(str(number) + ":unchanged_row:" + str(token), patch[j*512:(j+1)*512] == parent_parts[j])
    words = struct.unpack("<128I", patch[target_row*512:(target_row+1)*512])
    check(str(number) + ":128_rounding_records", len(cell["rounding_records"]) == 128)
    for j, record in enumerate(cell["rounding_records"]):
        word = words[j]
        ideal, value = rat(record["ideal"]), f32(word)
        check(f"{number}:{j}:stored_word_and_exact_value", record["coordinate"] == j and int(record["word_hex"], 16) == word and rat(record["value"]) == value)
        check(f"{number}:{j}:rank_one_equation", ideal == original[j] + rat(cell["rank_one_coefficient"]) * h[j])
        check(f"{number}:{j}:exact_rounding_error", rat(record["error"]) == value - ideal)
        check(f"{number}:{j}:nearest_even_interval", nearest_even_witness(ideal, word))
        rne_words += 1
    stored = [f32(word) for word in words]
    score = sum(x*y for x,y in zip(stored, h))
    absolute = sum(abs(x*y) for x,y in zip(stored, h))
    error = rat(construction["gamma"]) * absolute + rat(construction["beta"])
    check(str(number) + ":saved_stored_dot_and_abs", score == rat(cell["stored_target_exact_dot"]) and absolute == rat(cell["stored_absolute_products"]))
    ideal_score = sum(x*y for x,y in zip(original, h)) + rat(cell["delta"])
    storage_error = abs(score-ideal_score)
    lower = ideal_score-storage_error-error
    check(str(number) + ":exact_storage_error_relation", ideal_score == rat(cell["ideal_target_score"]) and storage_error == rat(cell["storage_error_exact"]))
    check(str(number) + ":conditional_error_relation", error == rat(cell["conditional_native_error_bound"]) and lower == rat(cell["conditional_target_lower"]) and lower <= score-error)
    check(str(number) + ":conditional_lower_margin", lower >= rat(cell["parent_competitor_native_exact"]) + 1 + F(1,64))
check("all1536_stored_RNE_witnesses", rne_words == 1536)
check("parent_state_fully_restored", result["parent_parameter_state"] == result["restored_parent_state"] and len(result["parent_parameter_state"]) == 76 and result["parent_restored_bitwise"])
check("seven_complete_state_observations", len(result["parameter_state_observations"]) == 7 and all(x["completed"] == 1 and x["fields"] == 76 for x in result["parameter_state_observations"]))
record = {
    "schema": "pft.native176.saved-byte-numeric-review.v1r2", "all_passed": True,
    "checks": checks, "check_count": len(checks), "retained_pairs": 88,
    "protected_full_vocabulary_rows": 64, "teacher_and_recursive_margins": margins,
    "stored_rne_words_checked_by_adjacent_value_intervals": rne_words,
    "model_solver_constructor_RNE_API_calls": 0, "historical_gate_remains_failed": True,
    "native_arithmetic_graph_formal_proof_claimed": False,
    "earlier_audit_failures_retained": ["FAILED_REVIEW_V1_EVENT_ROSTER.json", "FAILED_REVIEW_V1R1_CONSERVATIVE_BOUND.json"],
    "audit_cost_scope": "Only this completed saved-record review; earlier metadata-review costs were not measured. Scientific experiment was not repeated.",
    "verification_cost_before_output": {"cpu_seconds": time.process_time()-cpu,
        "wall_seconds": time.monotonic()-started, "peak_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss},
    "scope": "Saved NPZ bytes and exact rational witness relations only; no new candidate, model, constructor, benchmark or scientific replay. Historical old arrays were not newly fetched or recomputed.",
}
with (ROOT / "ROOT_SAVED_NATIVE_CHECK_V1R2.json").open("x") as output:
    json.dump(record, output, ensure_ascii=False, indent=2)
    output.write("\n")
print(json.dumps({k:record[k] for k in ("all_passed", "check_count", "retained_pairs", "protected_full_vocabulary_rows", "stored_rne_words_checked_by_adjacent_value_intervals", "verification_cost_before_output")}))
