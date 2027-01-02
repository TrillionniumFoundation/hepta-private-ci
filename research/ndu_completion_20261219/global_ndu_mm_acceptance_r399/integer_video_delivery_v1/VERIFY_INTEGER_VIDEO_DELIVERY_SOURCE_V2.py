"""Verify retained input identities and the source-only integer delivery bundle."""
import ast
import hashlib
import json
from pathlib import Path
import zipfile
ROOT = Path("/home/agent/ndu-r399-root-v14")
SRC = Path("/home/agent/ndu-r399-integer-video-driver-source-v1")
DATA = Path("/home/agent/ndu-r399-integer-video-inputs-v1")
sha = lambda raw: hashlib.sha256(raw).hexdigest()
raw = (SRC / "SOURCE_ONLY.packet.json").read_bytes()
assert len(raw) == 117688 and sha(raw) == "2c129a8926c4bd12ee0175675a9cb135d627c42228b008d778dbb9753a5cf6df"
packet = json.loads(raw)
members = {}
for item in packet["files"]:
    name, body = item["path"], item["content"].encode()
    assert name not in members and len(body) == item["bytes"] and sha(body) == item["sha256"]
    assert body == (SRC / name).read_bytes()
    members[name] = body
assert len(members) == 10
tree = ast.parse(members["SOURCE_LITERALS.py"])
assert len(tree.body) == 3 and isinstance(tree.body[0], ast.Expr)
assignment = tree.body[1]
assert isinstance(assignment, ast.Assign) and len(assignment.targets) == 1
assert isinstance(assignment.targets[0], ast.Name) and assignment.targets[0].id == "SOURCE_MEMBERS"
literals = ast.literal_eval(assignment.value)
assert set(literals) == {"integer_fp32_dyadic_mix.py", "integer_video_transport.py", "integer_video_delivery.py"}
for name, value in literals.items():
    assert value.encode() == members[name]
pins_assignment = tree.body[2]
assert isinstance(pins_assignment, ast.Assign) and len(pins_assignment.targets) == 1
assert isinstance(pins_assignment.targets[0], ast.Name) and pins_assignment.targets[0].id == "SOURCE_PINS"
pins = ast.literal_eval(pins_assignment.value)
assert pins == {name: {"bytes": len(members[name]), "sha256": sha(members[name])} for name in literals}
archive_path = Path("/home/agent/Integer_Video_Input_Export_R399_v1.zip")
archive_bytes = archive_path.read_bytes()
assert len(archive_bytes) == 4064668 and sha(archive_bytes) == "a1dee20d0b33d5c099da8bba97e0db010187d57a14cd1796663c85c3265d8d5d"
with zipfile.ZipFile(archive_path) as archive:
    names = archive.namelist()
    assert len(names) == len(set(names)) == 29
    rows = json.loads(archive.read("MANIFEST.json"))
    assert {row["name"] for row in rows} == set(names) - {"MANIFEST.json"}
    for row in rows:
        body = archive.read(row["name"])
        assert len(body) == row["bytes"] and sha(body) == row["sha256"]
    index = json.loads(archive.read("source/ACTUAL_COMPLETE_INDEX.json"))
    assert index["status"] == "PASS" and index["child_exit"] == index["outer_exit"] == 0
    assert index["loader_calls"] == 1 and index["numerical_calls"] == 0
    total = 0
    for row in index["inputs"]:
        body = archive.read("actual/" + row["name"])
        assert body == (DATA / row["name"]).read_bytes()
        assert len(body) == row["bytes"] and sha(body) == row["sha256"]
        total += len(body)
    assert total == index["actual_input_bytes"] == 7962416 and len(index["inputs"]) == 10
    parent = json.loads(archive.read("actual/PARENT_RESULT.json"))
    receipt = json.loads(archive.read("actual/EXPORT_RECEIPT.json"))
    for report in (parent, receipt):
        assert report["status"] == "PASS" and report["first_error"] is None
        assert report["secondary_errors"] == [] and report["signals"] == []
        assert set(report["before"]) == set(report["after"]) and len(report["before"]) == 9
        for key in report["before"]:
            before, after = report["before"][key], report["after"][key]
            assert before["status"] == after["status"] == "COMPLETE"
            assert before["before"] == before["after_fd"] == before["after_path"] == after["before"] == after["after_fd"] == after["after_path"]
            assert before["sha256"] == after["sha256"] and before["bytes_read"] == after["bytes_read"]
    assert parent["spawn_attempts"] == parent["handles_received"] == 1
    assert parent["child_exit"] == 0 and parent["child_reaped"] and not parent["child_terminated"]
    for stream in ("stdout", "stderr"):
        body = archive.read("actual/" + stream + ".bin")
        assert parent[stream]["complete"] and len(body) == parent[stream]["bytes"]
        assert sha(body) == parent[stream]["sha256"]
    assert receipt["loader_entered"] == receipt["loader_returned"] == 1
    assert all(receipt[k] == 0 for k in ("model_calls", "optimizer_calls", "reducer_calls", "pixel_kernel_calls"))
    for name, out in receipt["payload_outputs"].items():
        body = archive.read("actual/" + name)
        assert out["status"] == "DURABLE_COMPLETE" and out["prefix_readback_complete"]
        assert out["file_closed"] and out["file_fsynced"] and out["parent_fsynced"]
        assert len(body) == out["observed_bytes"] == out["bytes_written"]
        assert sha(body) == out["observed_sha256"] == out["prefix_sha256"]
result = {
    "schema": "hepta.integer-video-delivery-root-source-review.v1",
    "status": "SOURCE_REVIEWED_BULK_UNRUN",
    "source_packet_blob": "d0e14e1d195a706415b1c393cada1a0d22a690c7",
    "source_members_verified": 10, "source_literal_roundtrip": True, "source_pin_literal_roundtrip": True,
    "export_packet_blob": "20da48e43b6b6c95a9f4b81c8749f34d09b223ac",
    "complete_original_export_members": 29, "private_input_bytes": total,
    "input_cap_remaining": 8388608 - total,
    "original_export_loader_calls": 1, "original_export_numerical_calls": 0,
    "root_candidate_imports": 0, "root_kernel_calls": 0, "root_bulk_calls": 0,
    "root_optimizer_calls": 0, "root_isqrt_calls": 0,
    "new_root_static_literal_ast_parses": 1,
    "prior_root_verifier_shape_assertion_failed": True,
    "prior_read_only_ast_shape_diagnostic": True,
    "full_transport_and_delivery_source_reviewed": True,
    "physical_owner_and_request_still_to_freeze": True,
    "proposed_invocation": json.loads(members["INVOCATION_CONTRACT.json"])}
with (ROOT / "R399_INTEGER_VIDEO_DELIVERY_ROOT_REVIEW.json").open("x") as out:
    json.dump(result, out, ensure_ascii=False, indent=2)
    out.write("\n")
print(json.dumps({k: v for k, v in result.items() if k != "proposed_invocation"}))
