"""Reassemble immutable pages; verify and retain original activation-menu bytes."""
import base64, hashlib, io, json, os, resource, signal, zipfile
from pathlib import Path
ROOT = Path("/home/agent/ndu-r399-recovery/activation_frontier_v1/actual")
resource.setrlimit(resource.RLIMIT_CPU, (20, 25))
resource.setrlimit(resource.RLIMIT_AS, (384 << 20, 384 << 20))
resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
signal.alarm(30)
def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
def native(result):
    if result.get("isError"):
        raise ValueError("native failure cannot be decoded as success")
    blocks = [x["text"] for x in result["content"] if x["type"] == "text"]
    if len(blocks) != 1:
        raise ValueError("one complete native original")
    return json.loads(blocks[0])
def write(name, raw):
    with (ROOT / name).open("xb") as target:
        target.write(raw)
        target.flush()
        os.fsync(target.fileno())
    if (ROOT / name).read_bytes() != raw:
        raise ValueError("local complete readback " + name)
raw = (ROOT / "TRANSPORT_COMPLETE.original.json").read_bytes()
if pin(raw) != {"bytes": 3019783, "sha256": "fa94132b813261133fdb26945d1c4c6821b586fda87db4564122cfb696a88d1e"}:
    raise ValueError("frozen original transport")
packet = json.loads(raw)
info = packet["expected_archive"]
parts, offset = [], 0
for index, item in enumerate(packet["pages"]):
    part = native(item["response"])
    data = base64.b64decode(part["data_base64"], validate=True)
    if (item["index"] != index or part["offset"] != offset
            or part["next_offset"] != offset + len(data)
            or part["version"] != info["version"] or part["size"] != info["size"]
            or part["path"] != info["path"] or len(data) > 65536
            or hashlib.sha256(data).hexdigest() != part["chunk_sha256"]
            or part["eof"] != (part["next_offset"] == info["size"])):
        raise ValueError("immutable complete page " + str(index))
    parts.append(data)
    offset += len(data)
archive_raw = b"".join(parts)
expected = {"bytes": info["size"], "sha256": info["sha256"]}
if pin(archive_raw) != expected or len(parts) != 32:
    raise ValueError("complete ZIP identity")
originals = packet["originals"]
state = native(originals["r399_activation_rog_reconcile_2_status"])
logs = native(originals["r399_activation_rog_reconcile_2_read"])
if not (state["exit_code"] == 0 and state["output_complete"] and state["output_durable"]
        and not state["timed_out"] and logs["stdout"]["eof"] and logs["stderr"]["eof"]
        and not any(state["log_truncated"].values()) and not any(state["log_errors"].values())):
    raise ValueError("complete original process")
for stream in ("stdout", "stderr"):
    data = bytes.fromhex(logs[stream]["bytes_hex"])
    if data != logs[stream]["text"].encode() or len(data) != logs[stream]["next_offset"] or len(data) != logs[stream]["size"]:
        raise ValueError("complete original stream")
small = native(originals["r399_activation_actual_small"])
small_files = {}
for item in small["files"]:
    data = item["text"].encode()
    if not item["eof"] or pin(data) != {"bytes": item["size"], "sha256": item["sha256"]}:
        raise ValueError("complete small file")
    name = Path(item["path"]).name
    small_files[name] = data
status = json.loads(small_files["FRONTIER_STATUS.json"])
owner = json.loads(small_files["OWNER_RESULT.json"])
if not (owner["passed"] and owner["source_calls"] == owner["source_returns"] == 1
        and owner["before"] == owner["after"] and owner["first_error"] is None
        and not owner["secondary_errors"] and owner["science_status"] == status):
    raise ValueError("one unchanged successful source execution")
if status["artifacts"]["FRONTIER_ACTUAL.zip"] != expected or status["artifacts"]["MODE_QUALITY.json"] != pin(small_files["MODE_QUALITY.json"]):
    raise ValueError("science artifact identity")
with zipfile.ZipFile(io.BytesIO(archive_raw)) as archive:
    if sorted(archive.namelist()) != ["FULL_ACTUAL.json", "SOURCE_CONFIG.json"] or archive.testzip() is not None:
        raise ValueError("exact two-member ZIP with complete CRC")
    members = {name: archive.read(name) for name in archive.namelist()}
if pin(members["FULL_ACTUAL.json"]) != status["full_actual"]:
    raise ValueError("complete original mathematical journal")
full = json.loads(members["FULL_ACTUAL.json"])
config = json.loads(members["SOURCE_CONFIG.json"])
write("FRONTIER_ACTUAL.zip", archive_raw)
for name, data in dict(members, **small_files).items():
    write(name, data)
summary = {"schema": "hepta.activation-frontier.full-transfer-join.v1", "passed": True,
    "archive": expected, "full_actual": status["full_actual"],
    "members": {name: pin(data) for name, data in members.items()},
    "small_files": {name: pin(data) for name, data in small_files.items()},
    "original_H_exit": state["exit_code"], "dual_eof": True, "pages": len(parts),
    "source_calls": owner["source_calls"], "source_returns": owner["source_returns"],
    "source_input_count_unchanged": len(owner["before"]), "science_status": status,
    "full_keys": list(full), "source_config_keys": list(config),
    "new_model_calls": 0, "new_optimizations": 0}
write("TRANSFER_JOIN.json", (json.dumps(summary, sort_keys=True, indent=2) + "\n").encode())
print(json.dumps(summary, sort_keys=True))
