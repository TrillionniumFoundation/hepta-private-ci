"""Decode retained tool bytes only; never import a candidate or an array library."""
import argparse
import base64
import hashlib
import io
import json
from pathlib import Path
import signal
import time
import zipfile

START = time.monotonic()
def alarm(*unused):
    raise TimeoutError("WIRE_READBACK_TWENTY_SECONDS")
signal.signal(signal.SIGALRM, alarm)
signal.alarm(20)


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def require(value, code):
    if not value:
        raise ValueError(code)


parser = argparse.ArgumentParser()
parser.add_argument("--wire", required=True)
parser.add_argument("--output", required=True)
args = parser.parse_args()
source = Path(args.wire)
raw = source.read_bytes()
require(0 < len(raw) <= 196608 and raw.endswith(b"\n"), "BOUNDED_COMPLETE_WIRE")
lines = raw.decode("ascii").splitlines()
require(lines[0].startswith("RESIDUAL15_BEGIN ") and lines[-1].startswith("RESIDUAL15_END "),
        "ONE_COMPLETE_FRAME")
begin = json.loads(lines[0][len("RESIDUAL15_BEGIN "):])
end = json.loads(lines[-1][len("RESIDUAL15_END "):])
require(begin["schema"] == "hepta.residual15.archive-wire.v1", "WIRE_SCHEMA")
count = begin["chunks"]
require(type(count) is int and 0 < count <= 44 and len(lines) == count + 2, "CHUNK_COUNT")
parts = []
for i, line in enumerate(lines[1:-1]):
    prefix = "RESIDUAL15_DATA " + str(i) + " "
    require(line.startswith(prefix), "EXACT_CHUNK_ORDER")
    part = line[len(prefix):]
    require(0 < len(part) <= 4096, "CHUNK_WIDTH")
    parts.append(part)
encoded = "".join(parts)
archive = base64.b64decode(encoded, validate=True)
require(base64.b64encode(archive).decode("ascii") == encoded, "CANONICAL_BASE64")
require(pin(archive) == begin["archive"] == end["archive"]
        and end["chunks"] == count and len(archive) <= 131072, "ARCHIVE_IDENTITY")
receipt = base64.b64decode(begin["receipt_base64"], validate=True)
require(pin(receipt) == {k: begin["receipt"][k] for k in ("bytes", "sha256")},
        "RECEIPT_RAW_IDENTITY")
r = json.loads(receipt)
require({k: r["archive"][k] for k in ("bytes", "sha256")} == pin(archive),
        "RECEIPT_ARCHIVE_BINDING")
payload = {}
with zipfile.ZipFile(io.BytesIO(archive)) as z:
    infos = z.infolist()
    require(len(infos) == r["members"] <= 1030 and len({i.filename for i in infos}) == len(infos),
            "ZIP_MEMBER_COUNT")
    require(sum(i.file_size for i in infos) == r["member_bytes"] <= 20971520, "ZIP_TOTAL")
    for info in infos:
        name = info.filename
        require(name.isascii() and not name.startswith("/")
                and all(p not in ("", ".", "..") for p in name.split("/"))
                and not info.is_dir() and 0 <= info.file_size <= 2097152,
                "ZIP_SAFE_NAME_AND_SIZE")
        data = z.read(info)
        require(len(data) == info.file_size, "ZIP_MEMBER_BYTES")
        payload[name] = data
    require(z.testzip() is None, "ALL_CRC")
m = json.loads(payload["capture/ARCHIVE_MANIFEST_V1.json"])
names = {row["path"] for row in m["originals"]}
require(len(names) == len(m["originals"]), "ORIGINAL_DUPLICATES")
for row in m["originals"]:
    require(pin(payload[row["path"]]) == {k: row[k] for k in ("bytes", "sha256")},
            "ORIGINAL_SHA256")
require(set(payload) == names | {"capture/ARCHIVE_MANIFEST_V1.json",
        "capture/STATIC_SOURCE_IDENTITIES_V1.json", "capture/SOURCE_FREEZE_V3.json"},
        "EXACT_MANIFEST_MEMBER_SET")
require(m["cohort"] == 2 and m["prior_observed_scientific_executions"] == 1
        and m["maximum_scientific_executions_all_routes"] == 2, "COHORT_HISTORY")
out = Path(args.output)
out.mkdir(mode=0o700, exist_ok=False)
(out / "RESIDUAL15_COHORT2_COMPLETE_ORIGINALS_V1.zip").write_bytes(archive)
(out / "ARCHIVE_RECEIPT_V1.json").write_bytes(receipt)
for name, data in payload.items():
    path = out / "originals" / name
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with path.open("xb") as stream:
        stream.write(data)
    require(path.read_bytes() == data, "EXTRACTED_EXACT_BYTES")
summary = {"schema": "hepta.residual15.wire-readback.v1", "passed": True,
           "archive": pin(archive), "wire": pin(raw), "receipt": pin(receipt),
           "members": len(payload), "all_crc_and_original_sha256_verified": True,
           "inner_launcher_exit_code": r["inner_launcher_exit_code"],
           "cohort": 2, "new_scientific_calls": 0, "array_deserializations": 0,
           "elapsed_seconds": time.monotonic() - START}
(out / "WIRE_READBACK_V1.json").write_text(json.dumps(summary, sort_keys=True, indent=2) + "\n")
print(json.dumps(summary, sort_keys=True), flush=True)
require(time.monotonic() - START < 20, "FINAL_DEADLINE")
signal.alarm(0)
