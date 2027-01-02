"""Inspect original bytes only: never import or call the scientific implementation."""
import base64
from collections import Counter
from fractions import Fraction
import hashlib
import json
import math
from pathlib import Path
import zipfile

ROOT = Path(__file__).resolve().parent
EXPECTED_ZIP = "5d0c20c5b20bc4ae4ccf0efb8c9a97c34fe50ebf737c4f9ffff8dea8251761a2"
EXPECTED_SOURCE = "35d66e05eb55a7e1d226bda11d16b0b9d46617b9cb8a16f9c169a719d9a31433"
EXPECTED_OBSERVER = "131e807dcf8b87e2e5f9459be4b92061763a4a97bb913ef0e657884ba4cd137d"
EXPECTED_RUN = "pft-finite-interval-colab-20270102-05110-v1"
checks = []


def check(condition, name):
    if condition is not True:
        raise AssertionError(name)
    checks.append(name)


def decode(value):
    if type(value) in (str, bool) or value is None:
        return value
    check(type(value) is dict and "$" in value, "typed capture node")
    tag = value["$"]
    if tag == "int":
        return int(value["hex"], 16)
    if tag == "float":
        return float.fromhex(value["hex"])
    if tag == "Fraction":
        n, d = int(value["n_hex"], 16), int(value["d_hex"], 16)
        check(d > 0 and math.gcd(n, d) == 1, "canonical captured Fraction")
        return Fraction(n, d)
    if tag == "bytes":
        data = base64.b64decode(value["base64"], validate=True)
        check(len(data) == value["length"], "complete captured bytes length")
        return data
    if tag in ("tuple", "list"):
        items = [decode(item) for item in value["items"]]
        return tuple(items) if tag == "tuple" else items
    if tag == "dict":
        pairs = [(decode(k), decode(v)) for k, v in value["items"]]
        result = dict(pairs)
        check(len(result) == len(pairs), "captured mapping has unique keys")
        return result
    if tag == "Budget":
        return {"_budget_id": value["id"], "attributes": decode(value["attributes"])}
    if tag == "dataclass":
        return {"_class": value["module"] + "." + value["class"],
                "fields": {key: decode(item) for key, item in value["fields"].items()}}
    raise AssertionError("unsupported capture tag: " + str(tag))


def without_budget(value):
    if type(value) is dict:
        if "_budget_id" in value:
            return {"_budget_id": value["_budget_id"]}
        return {key: without_budget(item) for key, item in value.items()}
    if type(value) in (tuple, list):
        return tuple(without_budget(item) for item in value)
    return value


def fraction_text(value):
    return str(value.numerator) + "/" + str(value.denominator) if type(value) is Fraction else value


raw_zip = (ROOT / "pft_finite_interval_v1_05110_artifacts.zip").read_bytes()
check(len(raw_zip) == 693393 and hashlib.sha256(raw_zip).hexdigest() == EXPECTED_ZIP,
      "original provider ZIP exact identity")
with zipfile.ZipFile(ROOT / "pft_finite_interval_v1_05110_artifacts.zip") as archive:
    names = archive.namelist()
    check(len(names) == len(set(names)) == 512, "all 512 members unique")
    check(all(not Path(name).is_absolute() and ".." not in Path(name).parts and "\\" not in name
              for name in names), "all original member paths relative")
    content = {name: archive.read(name) for name in names}
manifest = json.loads(content["MANIFEST.json"])
check(set(names) - {"MANIFEST.json"} == {row["path"] for row in manifest["files"]},
      "manifest covers every other original member")
for row in manifest["files"]:
    data = content[row["path"]]
    check(len(data) == row["bytes"] and hashlib.sha256(data).hexdigest() == row["sha256"],
          "manifest member identity: " + row["path"])
check(sum(len(content[row["path"]]) for row in manifest["files"]) == manifest["bytes"],
      "manifest total bytes")
check(hashlib.sha256(content["sources/SOURCE_FREEZE.json"]).hexdigest() == EXPECTED_SOURCE,
      "predeclared scientific source freeze")
check(hashlib.sha256(content["finite_once_observer.py"]).hexdigest() == EXPECTED_OBSERVER,
      "independently reviewed observer exact bytes")
freeze = json.loads(content["sources/SOURCE_FREEZE.json"])
for row in freeze["files"]:
    data = content["sources/" + row["path"]]
    check(len(data) == row["bytes"] and hashlib.sha256(data).hexdigest() == row["sha256"],
          "frozen scientific member identity: " + row["path"])
report = json.loads(content["RESULT.json"])
ledger = json.loads(content["CALL_LEDGER.json"])
checkpoint = json.loads(content["CHECKPOINT.json"])
stdout_raw = (ROOT / "original_stdout.log").read_bytes()
check(hashlib.sha256(stdout_raw).hexdigest() == "8155862ced8e539c16a95afb54b922e60ef514879d08ef9791eb44d1b4c77cf9",
      "original provider stdout exact identity")
stdout = json.loads(stdout_raw)
check(report["run_id"] == stdout["run_id"] == checkpoint["run_id"] == EXPECTED_RUN,
      "original run identities agree")
check(report["tests"] == checkpoint["tests"] and checkpoint["phase"] == "terminal",
      "terminal checkpoint equals final test records")
check([row["method"] for row in report["tests"]] == freeze["test_order"],
      "exact seven predeclared groups in order")
check(all(row["status"] == "passed" for row in report["tests"]), "all original groups passed")
check(report["qualified_functional_result"] is True and report["evidence_failure"] is None
      and report["fatal"] is None and report["unknown_uncheckpointed_suffix"] is False,
      "original terminal qualification complete")
check(report["observer_totals"] == ledger["totals"] == stdout["observer_totals"],
      "three original observer counter views agree")
calls, events = ledger["calls"], ledger["events"]
check([call["id"] for call in calls] == list(range(237)), "all call IDs exact and contiguous")
check([event["sequence"] for event in events] == list(range(948)), "all event IDs exact and contiguous")
captures = {row["path"]: row for row in ledger["captures"]}
check(len(captures) == len(ledger["captures"]) == 474, "all 474 complete captures unique")
check(sum(row["bytes"] for row in captures.values()) == report["capture_bytes"] == 6072109,
      "original complete capture byte total")
for row in captures.values():
    data = content[row["path"]]
    check(len(data) == row["bytes"] and hashlib.sha256(data).hexdigest() == row["sha256"],
          "capture identity: " + row["path"])
stack = []
event_counts = Counter()
for event in events:
    call = calls[event["call_id"]]
    kind = event["kind"]
    event_counts[kind] += 1
    if kind == "invoked":
        check(call["parent"] == (stack[-1] if stack else None), "actual nested call parent")
        stack.append(call["id"])
    elif kind in ("original_return", "original_raise"):
        check(bool(stack) and stack.pop() == call["id"], "actual nested call completion")
check(not stack, "no unfinished invocation suffix")
outcomes = Counter(call["original_outcome"] for call in calls)
check(outcomes == {"return": 222, "raise": 15}, "actual original outcomes")
check(event_counts == {"attempt": 237, "invoked": 237, "original_return": 222,
                        "original_raise": 15, "delivered_return": 222, "delivered_raise": 15},
      "actual complete event census")
training, original_exceptions = [], []
oversized_capture_count = 0
for call in calls:
    check(call["invoked"] is True and call["delivered"] is True and call["evidence_complete"] is True,
          "actual invocation/delivery/evidence complete")
    check(call["before"] == captures[call["before"]["path"]]
          and call["after"] == captures[call["after"]["path"]], "call capture refs exact")
    before = decode(json.loads(content[call["before"]["path"]]))
    after = decode(json.loads(content[call["after"]["path"]]))
    check(without_budget(before) == without_budget({"args": after["args"], "kwargs": after["kwargs"]}),
          "non-budget original arguments unchanged")
    if call["name"] == "finite_storage.read_field_bytes" and len(before["args"][0]) == 1048577:
        check(before["args"][0] == after["args"][0] == b"x" * 1048577,
              "largest negative bytes fully retained twice")
        oversized_capture_count += 1
    if call["original_outcome"] == "raise":
        exc = after["exception"]
        original_exceptions.append({"call": call["id"], "api": call["name"],
                                    "type": exc["type"], "args": list(exc["args"])})
    if call["name"] == "finite_training.train_once" and call["original_outcome"] == "return":
        original = after["return"]
        for io_row in original["io_log"]:
            check(io_row["status"] == "completed", "actual training IO completed")
            relative = io_row["path"].split("/pft_finite_interval_v1_05110_once/", 1)[1]
            check(relative.startswith("training/") and content[relative] == io_row["data"],
                  "actual archived training bytes equal original IO capture")
            check(hashlib.sha256(io_row["data"]).hexdigest() == io_row["sha256"], "original training IO identity")
        last = original["last_reader_or_refusal"]
        merit = last.get("merit") if type(last) is dict else None
        a_hi = merit["A"]["fields"]["hi"] if merit is not None else None
        selected = original["selected"]
        training.append({"call_id": call["id"], "output_directory": original["output_directory"],
                         "status": original["status"], "reason": original["reason"],
                         "accepted_updates": original["accepted_updates"],
                         "parent_checks": original["parent_checks"],
                         "theoretical_Nmax": original["theoretical_Nmax"],
                         "fresh_reader_A_upper": fraction_text(a_hi),
                         "selected_B": [[fraction_text(v) for v in row] for row in selected["fields"]["B"]],
                         "writes": sum(row["operation"] == "write" for row in original["io_log"]),
                         "reads": sum(row["operation"] == "read" for row in original["io_log"]),
                         "budget_admitted": original["budget"]["admitted"],
                         "history_gain_lower": [fraction_text(row["gain_lower"]) for row in original["history"]]})
check(oversized_capture_count == 1, "one original oversized bytes negative test")
budgets = [decode(value) for value in ledger["budgets"]]
check(len({b["_budget_id"] for b in budgets}) == len(budgets) == 14, "14 distinct Budget objects")
for budget in budgets:
    b = budget["attributes"]
    check(b["attempts"] >= b["admitted"] >= b["computed"] >= b["returned"] and b["admitted"] <= b["limit"],
          "unique Budget cumulative work accounting")
    check(b["bytes_completed"] <= b["bytes_admitted"], "unique Budget byte accounting")
    for total, category in (("attempts", "attempted"), ("admitted", "admitted"), ("computed", "computed"), ("returned", "returned")):
        check(sum(row[category] for row in b["categories"].values()) == b[total], "Budget category total: " + total)
summary = {"format": "finite-interval-original-metadata-review-v1", "status": "passed",
           "scientific_modules_imported": 0, "scientific_functions_executed": 0,
           "method": "original ZIP, manifest, source, typed captures, IO bytes, events and counters only",
           "checks": len(checks), "zip_sha256": EXPECTED_ZIP, "zip_members": len(names),
           "calls": len(calls), "captures": len(captures), "events": len(events),
           "test_groups": len(report["tests"]), "training_returns": training,
           "original_exceptions": original_exceptions,
           "unique_budget_admitted_total": sum(b["attributes"]["admitted"] for b in budgets),
           "unique_budget_refusals_total": sum(b["attributes"]["refusals"] for b in budgets),
           "peak_observed_fraction_bits": max(b["attributes"]["peak_bits"] for b in budgets),
           "original_overall_wall_seconds": stdout["overall_wall_seconds"],
           "original_overall_cpu_seconds": stdout["overall_cpu_seconds"],
           "original_archive_wall_seconds": stdout["archive_wall_seconds"],
           "original_archive_cpu_seconds": stdout["archive_cpu_seconds"]}
(ROOT / "METADATA_REVIEW.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n")
print(json.dumps(summary, ensure_ascii=False))
