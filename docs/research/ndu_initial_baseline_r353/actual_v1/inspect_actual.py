"""Recover and bind original R353 artifacts; no candidate imports or science."""
import base64
import gzip
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import tarfile

ROOT = Path("/tmp/ndu_r353_actual_282018_v1")
def pin(data):
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}
def unique(pairs):
    out = {}
    for key, value in pairs:
        if key in out:
            raise ValueError("duplicate JSON key")
        out[key] = value
    return out
def decode(data):
    return json.loads(data, object_pairs_hook=unique)
def save(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as stream:
        stream.write(data)
    if path.read_bytes() != data:
        raise ValueError("local artifact full readback")
raw = (ROOT / "TRANSFER.original.json").read_bytes()
assert pin(raw) == {"bytes": 557836, "sha256": "fa3d5fa463dd3e33d1f20eadf0cc3fa9268faa0aba8ca831ecf81b41fc9b0570"}
transfer = decode(raw)
info = transfer["archive_info"]
parts, cursor = [], 0
for row in transfer["archive_chunks"]:
    data = base64.b64decode(row["data_base64"], validate=True)
    assert row["offset"] == cursor and row["next_offset"] == cursor + len(data)
    assert row["version"] == info["version"] and row["path"] == info["path"]
    assert hashlib.sha256(data).hexdigest() == row["chunk_sha256"]
    parts.append(data)
    cursor += len(data)
archive_bytes = b"".join(parts)
assert pin(archive_bytes) == {"bytes": 364939, "sha256": "a1ef391d349334736f3dc7220d0fba2c301253f55bf3754e030a62e30f265c51"}
save(ROOT / "R353_EVIDENCE.original.tar.gz", archive_bytes)
with gzip.GzipFile(fileobj=io.BytesIO(archive_bytes)) as stream:
    expanded = stream.read(40 * 1024 * 1024 + 1)
assert len(expanded) <= 40 * 1024 * 1024
members = {}
end = 0
with tarfile.open(fileobj=io.BytesIO(expanded), mode="r:") as archive:
    for entry in archive:
        name = entry.name
        path = PurePosixPath(name)
        assert not path.is_absolute() and all(p not in ("", ".", "..") for p in name.split("/"))
        assert "\\" not in name and name not in members and entry.isfile()
        assert not entry.issparse() and not entry.pax_headers and entry.size <= 2 * 1024 * 1024
        with archive.extractfile(entry) as stream:
            data = stream.read(entry.size + 1)
        assert len(data) == entry.size
        data.decode("utf-8")
        members[name] = data
        end = max(end, entry.offset_data + ((entry.size + 511) // 512) * 512)
assert len(members) == 56 and sum(map(len, members.values())) == 1911003
assert not any(expanded[end:])
index = decode(members["ARCHIVE_INDEX.json"])
assert index["schema"] == "hepta.r353.archive-index.v1"
assert index["index_excludes_itself"] and index["no_scientific_replay"] and index["missing_attempts"] == []
assert len(index["files"]) == 55 and {r["name"] for r in index["files"]} == set(members) - {"ARCHIVE_INDEX.json"}
for row in index["files"]:
    assert row["producer_complete"] is True
    assert pin(members[row["name"]]) == row["expected"] == {k: row[k] for k in ("bytes", "sha256")}
files = []
for name, data in sorted(members.items()):
    save(ROOT / "members" / name, data)
    files.append({"name": "archive/" + name, "encoding": "utf-8", **pin(data), "content": data.decode()})
small = {}
for row in transfer["small_outputs"]:
    data = row["text"].encode()
    assert row["eof"] and pin(data) == {"bytes": row["size"], "sha256": row["sha256"]}
    name = Path(row["path"]).name
    name = {"stdout.log": "stdout.original.txt", "stderr.log": "stderr.original.txt"}.get(name, name)
    assert name not in small
    small[name] = data
    save(ROOT / "provider" / name, data)
    files.append({"name": "provider/" + name, "encoding": "utf-8", **pin(data), "content": data.decode()})
summary = decode(small["stdout.original.txt"])
result = decode(members["output/RESULT.json"])
assert summary["complete"] and summary["scientific_menu_complete"] and summary["first_error"] is None and summary["late_errors"] == []
assert pin(members["output/RESULT.json"]) == {k: summary["result"][k] for k in ("bytes", "sha256")}
assert pin(members["ARCHIVE_INDEX.json"]) == summary["artifact"]["index"]
assert result["complete"] and result["scientific_menu_complete"] and result["source_unchanged"]
assert result["first_error"] is None and result["late_errors"] == [] and result["source_before"] == result["source_after"]
assert result["adopt"] is False and result["adoption_performed"] is False
assert result["work"] == summary["work"] and result["progress"]["actual_calls"] == summary["actual_calls"]
assert result["progress"]["aggregate"] == summary["aggregate"] and summary["work"]["total_parent_hit_calls"] == 548741
for label in ("plan", "execution", "inspection", "collection"):
    text = transfer["router_" + label]
    obj = decode(text)
    assert obj["ok"] is True and obj["result"]["request_id"] == "ndu-initial-baseline-r353-282018-v1"
    assert obj["result"]["digest"] == "068d83a7a9460758485084c9ebcfcb1f585653dd57c26efc308c66963cd7219c"
    data = text.encode()
    save(ROOT / "provider" / ("router_" + label + ".original.json"), data)
    files.append({"name": "provider/router_" + label + ".original.json", "encoding": "utf-8", **pin(data), "content": text})
collection = decode(transfer["router_collection"])["result"]
assert collection["state"] == "COLLECTED" and collection["receipts"]["release"]["phase"] == "released"
assert collection["outputs"]["missing_expected_artifacts"] == []
attestation = decode(small["hepta-input-attestation.json"])
assert attestation["all_file_bytes_unchanged_after_child"] and attestation["all_file_bytes_verified_before_child"]
assert attestation["job_id"] == collection["adapter_job_id"] == "3201315a-f187-4a47-8d3d-dc1dc02bc5c0"
for item in collection["outputs"]["files"]:
    if item["name"] in small:
        assert pin(small[item["name"]]) == {k: item[k] for k in ("bytes", "sha256")}
files.append({"name": "R353_EVIDENCE.original.tar.gz", "encoding": "base64", **pin(archive_bytes), "content": base64.b64encode(archive_bytes).decode()})
files.append({"name": "TRANSFER.original.json", "encoding": "utf-8", **pin(raw), "content": raw.decode()})
bundle = {"schema": "hepta.r353.complete-original-actual.v1", "scientific_replays": 0,
          "source_bundle": "8b751a0ae2f314c1f2d8dae80ded13b9dd837362",
          "provider_job": collection["adapter_job_id"], "files": files,
          "archive_members": len(members), "root_admission": {
              "all_original_archive_pins": True, "summary_result_lifecycle_join": True,
              "resources_released": True, "numerical_peer_review_pending": True}}
data = (json.dumps(bundle, ensure_ascii=True, sort_keys=True, separators=(",", ":")) + "\n").encode()
save(ROOT / "ACTUAL_BUNDLE.original.json", data)
report = {"complete": True, "bundle": pin(data), "files": len(files), "archive_members": len(members),
          "source_unchanged": True, "calls": summary["actual_calls"], "aggregate": summary["aggregate"],
          "elapsed_seconds": summary["elapsed_seconds"], "total_work": summary["work"]["total_parent_hit_calls"],
          "runtime": result["bootstrap"]["runtime"], "comparison_keys": list(result["progress"]["comparisons"][0]),
          "first_context": result["progress"]["comparisons"][0]["contexts"][0],
          "result": pin(members["output/RESULT.json"]), "new_scientific_entries": 0}
save(ROOT / "ROOT_ARCHIVE_ADMISSION.json", (json.dumps(report, ensure_ascii=True, sort_keys=True, indent=2) + "\n").encode())
print(json.dumps(report, ensure_ascii=True, sort_keys=True))
