"""Strict same-byte expected corpus binding, before compile and every call."""
from pathlib import Path
import io
import zipfile
import native_common as C


def read_reference(root, protocol):
    acceptance = protocol["reference_acceptance"]
    C.need(type(acceptance) is dict and acceptance["accepted"] is True and
           acceptance["actual_reference_native_calls"] == 0 and
           acceptance["actual_reference_standard_cases"] == 51 and
           acceptance["actual_planned_native_calls"] == 78,
           "separately reviewed materialized reference")
    path = Path(root) / "inputs/REFERENCE_ACCEPTED.zip"
    raw = C.read_regular(path, 66 << 20)
    C.need(C.pin(raw) == acceptance["archive"], "original accepted reference ZIP identity")
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        names = z.namelist()
        C.need(len(names) == len(set(names)) <= 512 and
               all(not i.is_dir() and i.file_size <= 8 << 20 and not i.flag_bits & 1
                   for i in z.infolist()) and
               sum(i.file_size for i in z.infolist()) <= 65 << 20 and z.testzip() is None,
               "bounded original reference namespace and CRC")
        manifest = C.strict_json(z.read("ARCHIVE_MANIFEST.json"))
        rows = manifest["files"]
        C.need(len(rows) + 1 == len(names) and
               {r["path"] for r in rows} | {"ARCHIVE_MANIFEST.json"} == set(names),
               "complete original reference manifest")
        for row in rows:
            C.relative_name(row["path"])
            C.need(C.pin(z.read(row["path"])) == {k: row[k] for k in ("bytes", "sha256")},
                   "complete reference archive member")
        result = C.strict_json(z.read("RESULT.json"))
        C.need(result["status"] == "passed" and result["stage"] == "reference" and
               result["standard_evaluations"] == 51 and result["success"] == 13 and
               result["core_refusal"] == 38 and result["native_calls"] == 0 and
               C.pin(z.read("RESULT.json")) == acceptance["result"],
               "original reference result bound to reviewed acceptance")
        binding_raw = z.read("REFERENCE_BINDING.json")
        C.need(C.pin(binding_raw) == acceptance["binding"], "original binding identity")
        binding = C.strict_json(binding_raw)
        need_names = {"STANDARD_EXPECTED.jsonl", "INDEPENDENT_CERTIFICATES.jsonl",
                      "CALL_INVENTORY_R1.json"}
        C.need(set(binding["files"]) == need_names, "all materialized corpus names")
        data = {name: z.read(name) for name in need_names}
        C.need(all(C.pin(data[name]) == binding["files"][name] for name in need_names),
               "exact materialized corpus bytes")
    C.need(binding["candidate"] == C.file_pin(Path(root) /
           "prototype/gaussian_prior_migration_words_r0.hepta") and
           binding["prototype_manifest"] == C.file_pin(Path(root) /
           "prototype/SOURCE_MANIFEST_R0.json"), "same reviewed prototype")
    C.need(data["CALL_INVENTORY_R1.json"] == C.read_regular(Path(root) /
           "inputs/CALL_INVENTORY_R1.json"), "same 78 unique call recipes")
    lines = data["STANDARD_EXPECTED.jsonl"].splitlines(keepends=True)
    cases = [C.strict_json(line) for line in lines]
    inventory = C.strict_json(data["CALL_INVENTORY_R1.json"])
    C.need(len(cases) == 51 and all(line.endswith(b"\n") for line in lines) and
           [r["ordinal"] for r in cases] == list(range(51)) and
           [r["id"] for r in cases] == inventory["standard_ids"] and
           [r["ordinal"] for r in inventory["calls"]] == list(range(78)) and
           len({r["id"] for r in inventory["calls"]}) == 78,
           "complete fixed standard and native order")
    return cases, inventory["calls"], data
