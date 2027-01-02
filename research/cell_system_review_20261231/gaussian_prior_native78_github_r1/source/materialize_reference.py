"""Materialize the frozen finite recipe once; no HIA or native execution."""
from fractions import Fraction
import struct
import sys

import hashlib
import json
from pathlib import Path
import sys

_root = Path(sys.argv[1])
with (_root / "PROTOCOL_R1.private.json").open("rb") as _stream:
    _raw = _stream.read((4 << 20) + 1)
if len(_raw) > 4 << 20 or hashlib.sha256(_raw).hexdigest() != sys.argv[2]:
    raise ValueError("pinned protocol before helper import")
_meta = json.loads(_raw)
_helper = (_root / "source/stage_runtime.py").read_bytes()
_pin = _meta["files"]["source/stage_runtime.py"]
if len(_helper) != _pin["bytes"] or hashlib.sha256(_helper).hexdigest() != _pin["sha256"]:
    raise ValueError("pinned stage helper before import")
sys.path.insert(0, str(_root / "source"))

import stage_runtime as S


def fraction_record(value):
    return {"numerator_hex": hex(value.numerator),
            "denominator_hex": hex(value.denominator)}


def main():
    S.bootstrap("reference")
    C, root, output = S.C, S.ROOT, S.OUT / "raw"
    sys.path.insert(0, str(root / "prototype"))
    import abi
    import planned_cases
    import reference_words as R
    import oracle_lift
    inventory = C.strict_json(C.read_regular(root / "inputs/CALL_INVENTORY_R1.json"))
    cases = planned_cases.make_cases(root / "prototype/FIXTURE_SOURCE_R0.json")
    C.need([c["id"] for c in cases] == inventory["standard_ids"] and
           len(cases) == 51 and len(inventory["calls"]) == 78,
           "all original recipe identities and corrected total")
    generated = output / "GENERATED_INPUTS"
    generated.mkdir(mode=0o700)
    generated_rows = []
    for index, item in enumerate(cases):
        name = f"{index:03d}.bin"
        C.write_new(generated / name, item["source"])
        generated_rows.append({"ordinal": index, "id": item["id"], "path": name,
                               "source": C.pin(item["source"]),
                               "output_length": item["output_length"],
                               "workspace_length": item["workspace_length"]})
    C.save(output / "GENERATED_INPUT_MANIFEST.json", {"files": generated_rows})
    (output / "REFERENCE_RETURNS").mkdir(mode=0o700)
    C.fsync_directory(generated)
    lines, certificates = [], []
    entered, success, rejected = 0, 0, 0
    for ordinal, case in enumerate(cases):
        C.save(output / ("CASE_INTENT_" + str(ordinal) + ".json"), {
            "ordinal": ordinal, "id": case["id"], "source": C.pin(case["source"]),
            "output_length": case["output_length"],
            "workspace_length": case["workspace_length"]})
        expected = bytes([0xA5]) * case["output_length"]
        status, reason = None, None
        if (len(case["source"]) != abi.INPUT_BYTES or
                case["output_length"] != abi.OUTPUT_BYTES or case["workspace_length"] != 0):
            status, reason = abi.ABI_BAD_STRUCTURE, "exact three-buffer lengths"
        else:
            entered += 1
            try:
                expected = R.migrate_words(case["source"])
                status = abi.OUTPUT_BYTES
            except R.Rejected as error:
                status, reason = error.code, str(error)
        C.save(output / "REFERENCE_RETURNS" / (f"{ordinal:03d}.json"), {
            "ordinal": ordinal, "id": case["id"], "actual_return": status, "reason": reason,
            "actual_output_hex": expected.hex(), "input": C.pin(case["source"])})
        C.need(status == case["expected_status"], "frozen expected status: " + case["id"])
        if status == abi.OUTPUT_BYTES:
            success += 1
            C.need(len(expected) == abi.OUTPUT_BYTES, "full output word reference")
            certificate = oracle_lift.check(case["source"], expected)
            raw_lift = R.exact_raw_lift(case["source"])
            C.need(raw_lift == certificate.pop("exact_values"), "two exact raw-lift definitions")
            certificate.update(ordinal=ordinal, id=case["id"],
                               exact_raw=[fraction_record(x) for x in raw_lift])
            certificates.append(C.encode(certificate))
        else:
            rejected += 1
        row = {"ordinal": ordinal, "id": case["id"], "source_hex": case["source"].hex(),
               "output_before_hex": (bytes([0xA5]) * case["output_length"]).hex(),
               "workspace_before_hex": (bytes([0x5D]) * case["workspace_length"]).hex(),
               "output_after_hex": expected.hex(),
               "workspace_after_hex": (bytes([0x5D]) * case["workspace_length"]).hex(),
               "expected_return": status, "reason": reason,
               "frame_source": case["frame_source"]}
        lines.append(C.encode(row))
        C.need(sum(map(len, lines)) <= 8 << 20, "standard expectation corpus cap")
    C.need((entered, success, rejected) == (46, 13, 38), "original finite counts")
    C.write_new(output / "STANDARD_EXPECTED.jsonl", b"".join(lines))
    C.write_new(output / "INDEPENDENT_CERTIFICATES.jsonl", b"".join(certificates))
    C.write_new(output / "CALL_INVENTORY_R1.json",
                C.read_regular(root / "inputs/CALL_INVENTORY_R1.json"))
    artifacts = {name: C.file_pin(output / name) for name in
                 ("STANDARD_EXPECTED.jsonl", "INDEPENDENT_CERTIFICATES.jsonl",
                  "CALL_INVENTORY_R1.json")}
    C.save(output / "REFERENCE_BINDING.json", {
        "schema": "hepta.prior-migration.reference-binding.r1", "files": artifacts,
        "prototype_manifest": C.file_pin(root / "prototype/SOURCE_MANIFEST_R0.json"),
        "candidate": C.file_pin(root / "prototype/gaussian_prior_migration_words_r0.hepta"),
        "actual_native_calls": 0, "planned_native_calls": 78,
        "requires_independent_saved_review_before_native": True})
    S.finish({"standard_evaluations": 51, "word_operator_entries": entered,
              "success": success, "core_refusal": rejected, "exact_raw_lifts": 13,
              "independent_word_oracle_checks": 13, "native_calls": 0,
              "official_compiler_calls": 0, "reference_binding":
              C.file_pin(output / "REFERENCE_BINDING.json")})


if __name__ == "__main__":
    try:
        main()
    except BaseException as error:
        S.fail(error)
        raise SystemExit(1)
