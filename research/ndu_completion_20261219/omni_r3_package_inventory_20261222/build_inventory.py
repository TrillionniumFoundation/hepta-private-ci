"""Byte-only preparation of the bounded R3 package-name diagnostic."""
import ast
import base64
import csv
import hashlib
import io
import json
from pathlib import Path
import zlib

ROOT = Path(__file__).parent
RECORD = Path("/home/qian-qi/.cache/ndu-omni-fulltext-282018167c22-v2/torch_source_review/official_wheel_metadata/05_torch-2.14.1+cu130.dist-info__RECORD")
raw = RECORD.read_bytes()
assert len(raw) == 1308978 and hashlib.sha256(raw).hexdigest() == "7da81e0dac13efa936761e3570473be06203c4ac5c59eea74cd3c91c07c4a39d"
rows = list(csv.reader(io.StringIO(raw.decode(), newline="")))
assert len(rows) == 12261 and all(len(row) == 3 for row in rows)
names = sorted(row[0] for row in rows if row[0].split("/")[0] != "torch-2.14.1+cu130.dist-info")
assert len(names) == len(set(names)) == 12171
body = (json.dumps(names, separators=(",", ":")) + "\n").encode()
table_sha = hashlib.sha256(body).hexdigest()
source = (ROOT / "inventory_template.py").read_text()
ast.parse(source)
code = source.replace("__EXPECTED_PACKED__", base64.b64encode(zlib.compress(body, 9)).decode())
code = code.replace("__EXPECTED_NAMES_SHA256__", table_sha)
ast.parse(code)
assert len(code.encode()) <= 262144 and "__EXPECTED_" not in code
with (ROOT / "inventory.py").open("x") as handle:
    handle.write(code)
files = {}
for name in ("inventory.py", "inventory_template.py", "build_inventory.py", "PROTOCOL_ZH.md"):
    data = (ROOT / name).read_bytes()
    if name.endswith(".py"):
        ast.parse(data)
    files[name] = {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest(), "lines": len(data.splitlines())}
result = {"schema": "hepta.omni.r3.inventory-candidate.v1", "files": files,
          "official_record": {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()},
          "official_package_names": {"count": len(names), "sha256": table_sha, "bytes": len(body)},
          "candidate_imports": 0, "provider_calls": 0, "native_calls": 0, "model_calls": 0}
with (ROOT / "CANDIDATE_MANIFEST.json").open("x") as handle:
    json.dump(result, handle, sort_keys=True, separators=(",", ":"))
    handle.write("\n")
print(json.dumps(result, sort_keys=True))
