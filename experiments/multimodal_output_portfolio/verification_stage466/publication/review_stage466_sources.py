"""Read-only validation of actual static preparation and numerical source package."""
from pathlib import Path
import ast
import hashlib
import json
import zipfile

B = Path(__file__).resolve().parent

def pin(b):
    return {"bytes": len(b), "sha256": hashlib.sha256(b).hexdigest()}

def load(p):
    return json.loads(Path(p).read_bytes())

def tool(p):
    r = load(p)
    assert r.get("isError") is not True
    s = r.get("structuredContent")
    if s:
        return json.loads(s["content"]) if isinstance(s.get("content"), str) else s
    blocks = [c["text"] for c in r["content"] if c["type"] == "text"]
    assert len(blocks) == 1
    return json.loads(blocks[0])

def save(p, v):
    data = (json.dumps(v, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode()
    with Path(p).open("xb") as f:
        f.write(data)
    assert Path(p).read_bytes() == data

def main():
    r = B / "root_mm4_fragmentation_actual_v1"
    status = tool(r / "STATIC_STATUS.tool.json")
    assert status["job_id"] == "1a2b6b9d475-d253-3c2bd"
    assert status["state"] == "succeeded" and status["exit_code"] == 0
    assert status["output_complete"] and status["output_durable"]
    assert not status["timed_out"] and not status["cancelled"]
    logs = tool(r / "STATIC_READ.tool.json")
    for name, count in (("stdout", 280), ("stderr", 0)):
        s = logs[name]
        assert s["offset"] == 0 and s["next_offset"] == s["size"] == count and s["eof"]
        assert len(bytes.fromhex(s["bytes_hex"])) == count
        assert status["log_bytes"][name] == {"seen": count, "stored": count}
        assert status["log_synced"][name] and not status["log_truncated"][name]
    returned = json.loads(bytes.fromhex(logs["stdout"]["bytes_hex"]))
    assert returned["passed"] and returned["AST"] == 14 and returned["error"] is None
    got = tool(r / "STATIC_ACTUAL_FILES.tool.json")
    assert not got["truncated"] and len(got["files"]) == 3
    for row in got["files"]:
        raw = row["text"].encode()
        assert row["eof"] and pin(raw) == {"bytes": row["size"], "sha256": row["sha256"]}
        dest = r / Path(row["path"]).name
        if dest.exists():
            assert dest.read_bytes() == raw
        else:
            with dest.open("xb") as f:
                f.write(raw)
    result = load(r / "STATIC_RESULT.json")
    receipt = load(r / "STATIC_RECEIPT.json")
    readback = load(r / "STATIC_SOURCE_READBACK.json")
    source = B / "runtime_hia_multimodal_retention_v1/frozen_source"
    expected = {p.relative_to(source).as_posix(): pin(p.read_bytes()) for p in source.rglob("*") if p.is_file()}
    assert len(expected) == 20 and readback["unchanged"] and readback["files"] == expected
    assert result["passed_before_archive"] and result["error"] is None
    assert result["normal_job_id"] == status["job_id"]
    assert result["candidate_imports"] == result["fixture_or_science_execution"] == 0
    assert len(result["AST_compile_only"]) == 14
    for row in result["AST_compile_only"]:
        assert expected[row["name"]] == {k: row[k] for k in ("bytes", "sha256")}
    assert receipt["passed"] and receipt["error"] is None and not receipt["finalization_errors"]
    assert receipt["candidate_imports"] == receipt["fixture_science_executions"] == 0
    arc = receipt["archive"]
    info = tool(r / "STATIC_ARCHIVE_INFO.tool.json")
    assert info["path"] == arc["path"] and info["size"] == arc["bytes"] and info["sha256"] == arc["sha256"]
    assert returned["archive"] == {k: arc[k] for k in ("path", "bytes", "sha256")}
    assert arc["full_SHA_CRC_EOF"] and len(arc["members"]) == 25
    for name, identity in expected.items():
        assert arc["members"]["source/" + name] == identity
    for name in ("STATIC_RESULT.json", "STATIC_SOURCE_READBACK.json"):
        assert arc["members"][name] == pin((r / name).read_bytes())
    peer = B / "repo_audit_modal4_retention_peer_v1/REVIEW.json"
    assert pin(peer.read_bytes())["sha256"] == "aa48ecfd10c1ddad589afdbbb1b6e4836471dffc2b6c63d5bd81ec5003a92c53"
    save(r / "ROOT_STATIC_ACTUAL_REVIEW.json", {
        "schema": "ndu.modal4.static-actual-root-review.v1", "passed": True,
        "normal_job_id": status["job_id"], "complete_logs_bytes": [280, 0],
        "source_files_exact": 20, "AST_compile_only": 14,
        "three_original_files_complete_UTF8_SHA_readback": True,
        "archive_current_H_file_info": {"bytes": info["size"], "sha256": info["sha256"]},
        "archive_full_members_verified_by_pinned_preparer": True,
        "root_downloaded_full_static_archive": False,
        "independent_source_peer": pin(peer.read_bytes()),
        "actual_fixture_or_science_executions": 0,
        "remaining": "Publish exact source, then first fixed pure8 normal; AST is not a fixture pass."})
    n = B / "runtime_hia_multinoise_numeric_review_v1"
    handoff = load(n / "HANDOFF.json")
    for key in ("candidate_source", "original_source", "diff", "analysis", "review", "static", "packet", "archive", "source_manifest", "proposed_normal_request"):
        row = handoff[key]
        assert pin(Path(row["path"]).read_bytes()) == {k: row[k] for k in ("bytes", "sha256")}, key
    packet = load(n / "SOURCE_REVIEW_PACKET.json")
    for name, row in packet["files"].items():
        raw = row["text"].encode()
        assert raw == (n / name).read_bytes()
        assert pin(raw) == {k: row[k] for k in ("bytes", "sha256")}
    with zipfile.ZipFile(n / "SOURCE_REVIEW_PACKAGE_V1.zip") as z:
        assert len(z.namelist()) == len(set(z.namelist())) == 13 and z.testzip() is None
        for name in z.namelist():
            assert z.read(name) == (n / name).read_bytes(), name
    old = n / "original/numerical_study.py"
    candidate = n / "candidate/numerical_study.py"
    assert old.read_bytes() == (B / "root_ndu_multinoise_numeric_v1/source/numerical_study.py").read_bytes()
    for p in (old, candidate):
        compile(ast.parse(p.read_text(), filename=str(p)), str(p), "exec")
    d = B / "root_ndu_multinoise_source_admission_v2"
    d.mkdir(exist_ok=True)
    save(d / "ROOT_SOURCE_REVIEW.json", {
        "schema": "ndu.multinoise.numeric-root-source-review.v2", "passed": True,
        "candidate": pin(candidate.read_bytes()), "original": pin(old.read_bytes()),
        "review_packet_files": len(packet["files"]), "complete_ZIP_members": 13,
        "root_full_source_and_diff_read": True, "AST_compile_only": 2,
        "mathematical_scope": "Two manufactured bounded periodic HJB problems with known action 0 value; positive interpolation, fixed 2-noise stencil, joint space/time refinement.",
        "risk_forcings_are_different_problems": True,
        "F64_residual_not_directed_real_enclosure": True,
        "actual_numerical_executions": 0,
        "model_target_encoder_native_calls": 0,
        "next": "Published v2 source, source-bound first bounded normal. The v1 path is a directory already prepared; it does not imply use of v1 numerical source."})
    print(json.dumps({"static_actual_passed": True, "source_review_passed": True, "numeric_runs": 0}))

if __name__ == "__main__":
    main()
