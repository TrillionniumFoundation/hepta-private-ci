"""Fixed saved PEN backoff inputs; no filesystem, model, native, fit or exp call.
Caller owns Reader/Epoch and the accepted read-only reconciliation of one failed H.
The failed scientific H and negative QUALITY are never reclassified as success.
"""
import hashlib
import json
from fractions import Fraction
from types import SimpleNamespace
import pen_pair_critic as critic
from pen_pair_data import canonical_bytes, ARCHIVE_SHA256
from pen_pair_verify import footer

ROOT = "/home/qian-qi/.cache/ndu-pen-pair-task-critic-282018167c22-v1"
ROOTS = {"data": ROOT+"/data_run_v1", "science": ROOT+"/science_numpy_v1",
         "reconciliation": ROOT+"/receipt_reconciliation_v1"}
PARENT_FREEZE = dict(bytes=3375,
    sha256="b4f02b0a14b4f713d2644601a4d805cc6d400fa4c0ae086b077aa99d797c21cf")
KNOWN_ENTRY_ERROR = dict(message="actual_Owner_receipt_full_join",
    stage="Owner_output_inventory", type="ValueError")
ROW_BYTES = 16384
META_CAPS = {
    "reconciliation/RESULT.json": 1048576,
    "reconciliation/MANIFEST.json": 65536,
    "data/DATA_MANIFEST.json": 65536,
    "data/INFERENCE.json": 262144, "data/LABELS.json": 16384,
    "data/DATA_RECEIPT.json": 1048576, "data/DATA_RESULT.json": 1048576,
    "science/MANIFEST.json": 65536, "science/RESULT.json": 6*1048576,
    "science/FIT.json": 1048576, "science/QUALITY.json": 1048576,
    "science/critic.bin": 7776, "science/DATA_RECEIPT.json": 1048576,
}
CAPS = dict(META_CAPS)
CAPS.update({f"science/teacher_{i:02}.jsonl": 80*ROW_BYTES for i in range(16)})
CAPS.update({f"science/test_{i:02}.jsonl": 128*ROW_BYTES for i in range(8)})
PAYLOAD_BYTES_CAP = 52*1048576
EXP_COUNTS = dict(ratio_calls=1, exp_interval_calls=1, integer_divide_calls=49,
    interval_multiply_calls=58, interval_add_calls=49,
    exp_nonconstant_terms=48, exp_squarings=10)
need = critic.need

def pin(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())

def loads(raw):
    def pairs(items):
        out = {}
        for key, value in items:
            need(key not in out, "unique_saved_JSON_keys")
            out[key] = value
        return out
    def bad(_):
        raise ValueError("finite_saved_JSON_numbers")
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=bad)

def exact(value):
    if type(value) is Fraction:
        return dict(numerator=str(value.numerator), denominator=str(value.denominator))
    if type(value) is dict:
        return {k: exact(v) for k, v in value.items()}
    if type(value) in (list, tuple):
        return [exact(v) for v in value]
    return value

class SavedInputs:
    """37 fixed logical reads, each at most once. Reader keeps actual syscall/EOF
    charges; these counters count payloads, not syscalls. Callback returns
    (whole_bytes, original observation with path/pin/nine-field metadata).
    """
    def __init__(self, pins, read_saved, checkpoint, work):
        need(type(work) is dict and not work and callable(read_saved)
             and callable(checkpoint), "fresh_saved_input_account")
        need(type(pins) is dict and set(pins) == set(CAPS), "all_37_fixed_actual_pins")
        expected = {}
        for name, cap in CAPS.items():
            p = pins[name]
            need(type(p) is dict and set(p) == {"bytes", "sha256"}
                 and type(p["bytes"]) is int and 0 < p["bytes"] <= cap
                 and type(p["sha256"]) is str and len(p["sha256"]) == 64
                 and all(c in "0123456789abcdef" for c in p["sha256"])
                 and int(p["sha256"], 16) != 0, "complete_actual_input_pin:"+name)
            expected[name] = dict(p)
        need(sum(p["bytes"] for p in expected.values()) <= PAYLOAD_BYTES_CAP,
             "all_payload_pins_fit_fixed_cap")
        self.expected, self.read_saved, self.checkpoint = expected, read_saved, checkpoint
        self.work = work
        work.update(attempts=[], returned=0, expected_bytes_reserved=0,
            returned_payload_bytes=0, teacher_rows=0, test_rows=0, JSON_documents=0)

    def read(self, name):
        need(name in CAPS and len(self.work["attempts"]) < 37
             and all(a["name"] != name for a in self.work["attempts"]),
             "fixed_nonreplayed_saved_input")
        expected = self.expected[name]
        need(self.work["expected_bytes_reserved"]+expected["bytes"] <= PAYLOAD_BYTES_CAP,
             "saved_payload_cap_before_callback")
        self.checkpoint()
        item = dict(name=name, pin=dict(expected), complete=False, observation=None)
        self.work["attempts"].append(item)
        self.work["expected_bytes_reserved"] += expected["bytes"]
        raw, observation = self.read_saved(name, dict(expected), CAPS[name])
        need(type(raw) is bytes and len(raw) == expected["bytes"]
             and pin(raw) == expected, "whole_saved_payload_pin:"+name)
        part, member = name.split("/", 1)
        need(type(observation) is dict and set(observation) == {"path", "pin", "metadata"}
             and observation["path"] == ROOTS[part]+"/"+member
             and observation["pin"] == expected
             and type(observation["metadata"]) in (tuple, list)
             and len(observation["metadata"]) == 9
             and all(type(v) is int for v in observation["metadata"]),
             "original_Reader_observation:"+name)
        item.update(complete=True, observation=observation)
        self.work["returned"] += 1
        self.work["returned_payload_bytes"] += len(raw)
        self.checkpoint()
        return raw

    def json(self, name):
        raw = self.read(name)
        self.work["JSON_documents"] += 1
        return loads(raw), raw

def metadata(reader, accepted_reconciliation):
    """Caller authenticates the exact new reconciliation H/Root acceptance and
    the original source/Epoch/interval provenance. The old H remains exit 1.
    """
    values, originals = {}, {}
    for name in META_CAPS:
        if name.endswith(".bin"):
            originals[name] = reader.read(name)
        else:
            values[name], originals[name] = reader.json(name)
    dm, sm = values["data/DATA_MANIFEST.json"], values["science/MANIFEST.json"]
    data_members = {"INFERENCE.json", "LABELS.json", "DATA_RECEIPT.json", "DATA_RESULT.json"}
    science_members = {n.split("/",1)[1] for n in CAPS if n.startswith("science/")}
    science_members.remove("MANIFEST.json")
    need(dm["schema"] == "hepta.pen-pair.data-manifest.v1"
         and set(dm["files"]) == data_members
         and dm["archive"] == dict(bytes=1668118,sha256=ARCHIVE_SHA256)
         and dm["model_sha256"] == critic.MODEL_SHA, "fixed_parent_data_manifest")
    need(sm["schema"] == "hepta.pen-pair.science-manifest.v1"
         and set(sm["files"]) == science_members and sm["completed"] is False
         and sm["quality_passed"] is False and sm["command_files"] == {},
         "exact_original_failed_science_manifest")
    for prefix, manifest in (("data",dm),("science",sm)):
        for member, p in manifest["files"].items():
            need(p == reader.expected[prefix+"/"+member], "manifest_to_actual_pin")
    result, fit, quality = (values["science/"+name] for name in
                            ("RESULT.json","FIT.json","QUALITY.json"))
    need(result["schema"] == "hepta.pen-pair.science-result.v1"
         and result["completed"] is False and result["first_error"] is None
         and result["cleanup_errors"] == [] and result["byte_cleanup"] == []
         and result["quality_passed"] is False and result["all_fixed_work_returned"] is True
         and result["entry"]["source_freeze"] == PARENT_FREEZE
         and result["entry"]["entry_error"] is None
         and result["entry"]["entry_cleanup"] == [KNOWN_ENTRY_ERROR]
         and result["numerical_epoch"]["snapshots"]["before"]["complete"] is True
         and result["numerical_epoch"]["snapshots"]["after"]["complete"] is True,
         "exact_known_failure_with_all_scientific_work_returned")
    check_reconciliation(values, reader, result, accepted_reconciliation)
    need(result["fit"] == reader.expected["science/FIT.json"]
         and result["quality"] == reader.expected["science/QUALITY.json"]
         and sm["quality_passed"] == result["quality_passed"] == quality["quality_passed"],
         "parent_reports_join_without_requiring_quality_gain")
    data, labels = values["data/INFERENCE.json"], values["data/LABELS.json"]
    receipt = values["data/DATA_RECEIPT.json"]
    data_sha = pin(originals["data/DATA_RECEIPT.json"])["sha256"]
    need(originals["science/DATA_RECEIPT.json"] == originals["data/DATA_RECEIPT.json"]
         and values["data/DATA_RESULT.json"]["passed"] is True
         and receipt["schema"] == "hepta.pen-pair.fixed-data.v1"
         and receipt["archive_sha256"] == ARCHIVE_SHA256
         and receipt["model_sha256"] == critic.MODEL_SHA
         and receipt["selection_uses_labels"] is False
         and receipt["fresh_independent_test"] is False, "original_data_identity_and_exposure")
    seen = set()
    for split,n in (("critic_fit",512),("baseline_calibration",128),("exposed_test",256)):
        x,y = data[split],labels[split]
        need(type(x) is list and type(y) is list and len(x) == len(y) == n,
             "fixed_data_pair_count")
        for pair,truth in zip(x,y):
            need(type(pair) is list and len(pair)==2 and type(truth) is list and len(truth)==2
                 and all(type(v) is int and 0<=v<=9 for v in truth), "two_true_digit_labels")
            for raw in pair:
                need(type(raw) is list and len(raw)==16 and
                     all(type(v) is int and 0<=v<=100 for v in raw), "raw16_input_range")
                b=bytes(raw)
                need(b not in seen, "original_selected_raw_input_disjointness")
                seen.add(b)
        ids = receipt["selections"][split]
        need(ids["pair_count"]==n
             and pin(canonical_bytes(x))["sha256"]==ids["input_sha256"]
             and pin(canonical_bytes(y))["sha256"]==ids["labels_sha256"],
             "exact_raw_inputs_and_ground_truth_binding")
