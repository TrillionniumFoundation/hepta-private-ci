"""Verify already saved original transport receipts; no remote or tokenizer calls."""
import base64
import hashlib
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent / "actual_stage"


def h(b):
    return hashlib.sha256(b).hexdigest()


def read(name):
    return json.loads((ROOT / name).read_bytes())


def response(obj):
    assert obj["status"] == "fulfilled"
    raw = obj["value"]
    assert raw.get("isError") is False
    assert len(raw["content"]) == 1 and raw["content"][0]["type"] == "text"
    return json.loads(raw["content"][0]["text"])


manifest = read("STAGE_MANIFEST.private.json")
assert h((ROOT / "STAGE_MANIFEST.private.json").read_bytes()) == "80f2b15779b631bfce496cd0004faa5e3f1912dcd86793488ea6de6c02b5123f"
authorization = read("INTENT.json")
assert authorization["finite_qualification_completed"] is True
assert h((ROOT.parent / "actual_guard_qualification_r2/ACTUAL_ACCEPTANCE.json").read_bytes()) == authorization["guard_fixture_acceptance_sha256"]
rows = manifest["uploads"]
assert len(rows) == 8 and len({x["remote_path"] for x in rows}) == 8
status = response(read("CREATE_DIRECTORY_STATUS.json"))
assert status["state"] == "succeeded" and status["exit_code"] == 0
assert status["output_complete"] and status["output_durable"] and status["terminal_publication_confirmed"]
streams = response(read("CREATE_DIRECTORY_READ.json"))
for name in ("stdout", "stderr"):
    s = streams[name]
    b = bytes.fromhex(s["bytes_hex"])
    assert s["eof"] and s["offset"] == 0 and s["next_offset"] == s["size"] == len(b)
    assert b == s["text"].encode()
assert streams["stderr"]["size"] == 0
created = json.loads(streams["stdout"]["text"])
assert created["created"] and created["root"] == manifest["stage_root"]
commits = [response(x) for k in range(2) for x in read(f"COMMIT_BATCH_{k:02d}_RESPONSES.json")]
acks = [response(x) for k in range(2) for x in read(f"UPLOAD_BATCH_{k:02d}_RESPONSES.json")]
assert len(commits) == len(acks) == 8
for i, row in enumerate(rows):
    c, a = commits[i], acks[i]
    q = read(f"UPLOAD_{i:02d}_COMMIT.private.json")
    assert c["committed"] and c["reused"] is False and c["mode"] == 0o600
    assert c["size"] == row["bytes"] and c["sha256"] == row["sha256"]
    assert a["visible"] is False and a["next_offset"] == row["bytes"] and a["upload_id"] == q["upload_id"]
    assert q["expected_version"] == "absent" and q["path"] == row["remote_path"]
replies = [response(x) for x in read("READBACK_RESPONSES.private.json")]
multi = replies[0]
assert multi["truncated"] is False and multi["encoding"] == "utf-8"
assert multi["snapshot_scope"] == "independent_file" and len(multi["files"]) == 7
by_path = {x["path"]: x for x in multi["files"]}
assert len(by_path) == 7
evidence = []
for i, row in enumerate(rows):
    original = Path(row["local_path"]).read_bytes()
    assert len(original) == row["bytes"] and h(original) == row["sha256"]
    if i != 6:
        v = by_path[row["remote_path"]]
        assert v["eof"] and v["version"] == commits[i]["version"]
        assert v["size"] == row["bytes"] and v["sha256"] == row["sha256"]
        observed = v["text"].encode()
    else:
        pieces = []
        offset = 0
        for j, v in enumerate(replies[1:]):
            piece = base64.b64decode(v["data_base64"], validate=True)
            assert h(piece) == v["chunk_sha256"] and v["path"] == row["remote_path"]
            assert v["version"] == commits[i]["version"] and v["size"] == row["bytes"]
            assert v["offset"] == offset and v["next_offset"] == offset + len(piece)
            assert v["eof"] is (j == 1)
            pieces.append(piece)
            offset += len(piece)
        observed = b"".join(pieces)
    assert observed == original
    evidence.append({"relative_path": row["relative_path"], "bytes": len(observed),
                     "sha256": h(observed), "version": commits[i]["version"], "exact_bytes": True})
result = {"schema": "new32-source-stage-full-byte-acceptance-v1", "completed": True,
          "root_review_sha256": authorization["root_review_sha256"], "files": evidence,
          "file_count": 8, "total_bytes": sum(x["bytes"] for x in evidence),
          "directory_controller_exit_code": 0, "new_source_commits": 8,
          "guard_fixture_acceptance_sha256": authorization["guard_fixture_acceptance_sha256"],
          "tokenizer_model_editor_training_calls": 0,
          "readback_snapshot_scope": "independent_file_versions_equal_create_only_commit_versions",
          "raw_readback_receipt_sha256": h((ROOT / "READBACK_RESPONSES.private.json").read_bytes())}
b = (json.dumps(result, sort_keys=True, indent=2) + "\n").encode()
with (ROOT / "ACTUAL_STAGE_ACCEPTANCE.json").open("xb") as f:
    f.write(b)
    f.flush()
    os.fsync(f.fileno())
print(json.dumps({"completed": True, "files": 8, "bytes": result["total_bytes"],
                  "acceptance_bytes": len(b), "acceptance_sha256": h(b)}, sort_keys=True))
