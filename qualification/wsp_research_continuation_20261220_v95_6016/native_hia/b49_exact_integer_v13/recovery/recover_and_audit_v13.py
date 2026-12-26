"""After-only byte recovery and saved-result audit; no runtime/model import."""
from pathlib import Path
import base64, hashlib, json, os, zipfile

HERE = Path(__file__).resolve().parent
VERSION = "66306:42864401:660936:1797962630691326434:1797962630691326434"
ARCHIVE_SHA = "0006fb3343f2c2d78a52b179ca939d5292f80c617082afa37c5832610695d0af"
RESULT_SHA = "d36ea1ed943c2b12cd0142a8da4496e7c702defb4aeb835c714e33ae5b392e62"
QUAL_SHA = "330d3a5766a10a4bfca59953c225026f009e3ac5298c1c867b8eac83217df31e"


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def response(path):
    outer = json.loads(path.read_bytes())
    return outer.get("structuredContent") or json.loads(next(
        item["text"] for item in outer["content"] if item["type"] == "text"))


def save(path, raw):
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())


def main():
    parts, receipt_pins, position = [], [], 0
    for index in range(11):
        path = HERE / f"chunk_{index:03d}.RPC.private.json"
        row = response(path)
        raw = base64.b64decode(row["data_base64"], validate=True)
        assert row["version"] == VERSION and row["size"] == 660936
        assert row["offset"] == position and row["next_offset"] == position + len(raw)
        assert hashlib.sha256(raw).hexdigest() == row["chunk_sha256"]
        assert row["eof"] == (index == 10)
        position += len(raw)
        parts.append(raw)
        receipt_pins.append({"name": path.name, **pin(path.read_bytes())})
    archive_bytes = b"".join(parts)
    assert pin(archive_bytes) == {"bytes": 660936, "sha256": ARCHIVE_SHA}
    archive_path = HERE / "RETAINED_B49_PREFLIGHT_EVIDENCE_V13.private.zip"
    save(archive_path, archive_bytes)
    index_reply = response(HERE / "INDEX_RPC.private.json")
    index_bytes = base64.b64decode(index_reply["data_base64"], validate=True)
    assert index_reply["eof"] and pin(index_bytes) == {
        "bytes": 24952, "sha256": "c0cfcaffcad965cef37f1d460b79d337c74f5ef61fdadb2262b885e92667527b"}
    save(HERE / "RETAINED_PREFLIGHT_INDEX_V13.json", index_bytes)
    index = json.loads(index_bytes)
    with zipfile.ZipFile(archive_path) as archive:
        assert archive.testzip() is None and len(archive.namelist()) == 143
        manifest = json.loads(archive.read("EXPORT_MANIFEST.json"))
        assert manifest["records"] == index["records"]
        assert manifest["original_count"] == 142 and manifest["original_bytes"] == 4115641
        assert manifest["original_result_sha256"] == RESULT_SHA
        assert set(archive.namelist()) == {"EXPORT_MANIFEST.json"} | {r["path"] for r in manifest["records"]}
        for row in manifest["records"]:
            assert pin(archive.read(row["path"])) == {k: row[k] for k in ("bytes", "sha256")}
        result_raw, qual_raw = archive.read("RESULT.json"), archive.read("ACTUAL_CASE_QUALIFICATION.json")
        assert hashlib.sha256(result_raw).hexdigest() == RESULT_SHA
        assert hashlib.sha256(qual_raw).hexdigest() == QUAL_SHA
        assert result_raw == (HERE.parent / "actual_execute_v1/RESULT.json").read_bytes()
        assert qual_raw == (HERE.parent / "actual_execute_v1/ACTUAL_CASE_QUALIFICATION.json").read_bytes()
        result, qualification = json.loads(result_raw), json.loads(qual_raw)
        protocol = json.loads((HERE.parent / "frozen_v1/staged/PROTOCOL.json").read_bytes())
        assert result["completed"] is True and result["passed"] is True
        assert result["VM_cases_confirmed"] == result["native_calls_confirmed"] == 26
        assert qualification["completed"] and qualification["full_certificate_oracle_matches"] == 52
        assert qualification["full_640_byte_certificate_matches"] == 52
        assert qualification["intentional_639_byte_extent_case_matches"] == 0
        rows = qualification["rows"]
        assert len(rows) == 26
        steps = []
        for role in ("baseline", "candidate"):
            group = [row for row in rows if row["role"] == role]
            assert [row["index"] for row in group] == list(range(13))
            assert [row["name"] for row in group] == protocol["case_names"]
            for row, status in zip(group, protocol["expected_statuses"]):
                vm, native = row["VM"], row["native"]
                assert vm["status"] == native["status"] == status
                for field in ("actual_input_sha256", "actual_complete_certificate_sha256", "actual_work_sha256"):
                    assert vm[field] == native[field]
                assert 0 < vm["actual_VM_steps"] <= protocol["source_derived_VM_tick_upper_bound"] <= 10000000
                assert native["actual_VM_steps"] is None
                steps.append(vm["actual_VM_steps"])
        assert all(result[name] == 0 for name in ("Actor_calls", "PMF_calls", "solver_calls", "parameter_transactions"))
        assert result["source_and_retained_inputs_unchanged"] is True
        checks = result["actual_selection_checks"]
        assert len(checks) == 16
        assert all(row["selected_byte_wrapper_owner"] is None and row["active_byte_wrapper_owner"] is None
                   and row["reference_wrapper_actually_selected"] is True and row["selectors_modified"] is False
                   for row in checks)
        ledger = result["actual_cost_ledger"]
        assert not ledger["full_search_cost_complete"] and not ledger["net_optimization_benefit_proved"]
        assert 0 < int(ledger["native_child_wall_ns"]) <= 20000000000
        observation = json.loads(archive.read("MEASUREMENTS.json"))
        print("observed_buffer_example", json.dumps(observation["native_runs"]["baseline"]["normal"]["report"]["observations"][0]["buffers"]))
        print("observed_VM_buffer_example", json.dumps(observation["reference_runs"]["baseline"]["report"]["observations"][0]["buffers"]))
    summary = {"schema": "hepta.wsp.b49-afteronly-full-byte-audit.v13", "completed": True,
        "archive": pin(archive_bytes), "fixed_version": VERSION, "blocks_verified": 11,
        "original_count": 142, "original_bytes": 4115641, "archive_members_including_index": 143,
        "full_CRC_and_all_member_hashes_passed": True, "uncompressed_tree_not_extracted": True,
        "original_result": pin(result_raw), "original_qualification": pin(qual_raw),
        "saved_cases_per_role": 13, "VM_calls": 26, "native_calls": 26,
        "full640B_comparisons": 52, "intentional639B_comparisons": 0,
        "maximum_actual_VM_steps": max(steps), "source_step_bound": 833365,
        "actual_native_child_wall_ns": ledger["native_child_wall_ns"],
        "full_historical_cost_complete": False, "new_HIA_VM_native_Actor_PMF_calls": 0,
        "new_parameter_transactions": 0, "chunk_RPC_pins": receipt_pins}
    save(HERE / "RECOVERY_RESULT.json", (json.dumps(summary, sort_keys=True, indent=2) + "\n").encode())
    print(json.dumps({k:v for k,v in summary.items() if k != "chunk_RPC_pins"}, sort_keys=True))


if __name__ == "__main__":
    main()

