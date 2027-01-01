"""Bind saved-byte collection receipt; no Torch import or remote operation."""
import hashlib
import json
import os
from pathlib import Path
import sys

BASE = Path(__file__).resolve().parent
ACTUAL = BASE.parent / "training_context_actual_v1"
OWNER_PIN = {"bytes": 17906, "sha256": "ef6bd00d1c174fdec4def1e558351200cd839d5a2f822e672e46ac93cbaaf54c"}
TEMPLATE_PIN = {"bytes": 41894, "sha256": "acd8b08a065719aee6e4a1b74175d18998a1ca8b0c02d5fd166794b6292afea0"}

def pin(data):
    return dict(bytes=len(data), sha256=hashlib.sha256(data).hexdigest())

def encode(obj):
    return (json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()

def read(path, maximum):
    if path.is_symlink() or not path.is_file() or path.stat().st_size > maximum:
        raise ValueError("bounded regular local source")
    return path.read_bytes()

def write(path, data):
    with path.open("xb") as out:
        if out.write(data) != len(data):
            raise OSError("short bound metadata write")
        out.flush()
        os.fsync(out.fileno())

owner_raw = read(BASE / "ASSEMBLE_ROUTE.py", 65536)
template_raw = read(BASE / "CONFIG.template.json", 262144)
assert pin(owner_raw) == OWNER_PIN and pin(template_raw) == TEMPLATE_PIN
config = json.loads(template_raw)
assert config["owner_source"].encode() == owner_raw and config["owner_identity"] == OWNER_PIN
assert config["collection_precondition"] is None
join_raw = read(ACTUAL / "PRIVATE_ARCHIVE_SAVED_JOIN.json", 1048576)
join = json.loads(join_raw)
assert join["schema"] == "hepta.r399.private-archive.saved-join.v1" and join["passed"] is True
assert join["archive"] == config["archive_identity"] and join["archive_version"] == config["archive_version"]
assert join["page_count"] == 333 and join["member_count"] == 29 and len(join["members"]) == 29
assert join["lane_a_pages"] == [0, 166] and join["lane_b_pages"] == [167, 332]
assert join["crc_verified"] is True and join["every_member_verified"] is True
assert join["model_loads"] == 0 and join["scientific_reexecution"] is False
archive_raw = read(ACTUAL / "training_private_results.zip", 33554432)
assert pin(archive_raw) == config["archive_identity"]
config["collection_precondition"] = dict(passed=True, archive=join["archive"],
    member_count=29, crc_verified=True, every_member_verified=True,
    source_manifest=join["source_manifest"], receipt_identity=pin(join_raw))
stdin = encode(config)
assert len(stdin) <= 262144
resource = json.loads(read(BASE / "RESOURCE_CONTRACT.json", 65536))
assert resource["H_timeout_seconds"] == 120 and resource["cpu_quota_percent"] == 100
assert resource["memory_max_bytes"] == 2147483648 and resource["fixed_remote_files"] == 6
request = dict(host="rog", executable=config["interpreter"], cwd="/home/qian-qi",
    args=["-I", "-B", "-c", owner_raw.decode(), str(len(stdin)), pin(stdin)["sha256"]],
    stdin=stdin.decode(), env=resource["env"], idempotency_key=resource["idempotency_key"],
    timeout_seconds=120, cpu_quota_percent=100, memory_max_bytes=2147483648, nice=15)
request_raw = encode(request)
receipt = dict(schema="hepta.saved-route-checkpoint.bound.v1", source=OWNER_PIN,
    template=TEMPLATE_PIN, collection_receipt=pin(join_raw), stdin=pin(stdin),
    H_request=pin(request_raw), resource=pin(read(BASE / "RESOURCE_CONTRACT.json", 65536)),
    candidate_executed=False, no_model_loads=True)
dest = BASE / "bound"
dest.mkdir(mode=0o700, exist_ok=False)
write(dest / "CONFIG.json", stdin)
write(dest / "H_REQUEST.ASSEMBLE.json", request_raw)
write(dest / "BOUND_RECEIPT.json", encode(receipt))
fd = os.open(dest, os.O_RDONLY | os.O_DIRECTORY)
try:
    os.fsync(fd)
finally:
    os.close(fd)
print(json.dumps(receipt, sort_keys=True))
