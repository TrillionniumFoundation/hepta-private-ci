"""Recover one literal byte artifact; never import or execute the producer."""
import ast
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SOURCE_BLOB = "6bbd83fd6db96a50ebfafdd043836b49782d670c"
RECORD_BLOB = "cf5ab5f4da62d65c0f2629a0b5583bb80a042047"


def git_blob(raw):
    return hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()


source = (ROOT/"ENVIRONMENT.frozen.py").read_bytes()
record_raw = (ROOT/"EXECUTE.stdout.original.json").read_bytes()
assert git_blob(source) == SOURCE_BLOB
assert git_blob(record_raw) == RECORD_BLOB
assert hashlib.sha256(source).hexdigest() == "87202044d809d715812799320e8fc0a7d2fc2e73d30ef239c41d043fb928be26"
tree = ast.parse(source)
values = [node.value for node in tree.body if isinstance(node, ast.Assign)
          and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name)
          and node.targets[0].id == "PROBE"]
assert len(values) == 1 and isinstance(values[0], ast.Constant)
literal = ast.literal_eval(values[0])
assert type(literal) is str
raw = literal.encode("utf-8")
record = json.loads(record_raw)["result"]
entry = record["artifact_manifest"]["admission_v1/PROBE_SOURCE.py"]
actual = hashlib.sha256(raw).hexdigest()
assert len(raw) == entry["size"] == 2415 and actual == entry["sha256"]
output = ROOT/"recovered_literal_v1"
output.mkdir(exist_ok=False)
with (output/"PROBE_SOURCE.py").open("xb") as stream:
    stream.write(raw)
report = {
    "schema": "manifest-verified-literal-byte-recovery-v1", "passed": True,
    "method": "AST Constant extraction from frozen source; no producer import or execution",
    "direct_cloud_artifact_download": False,
    "source_git_blob": SOURCE_BLOB, "terminal_record_git_blob": RECORD_BLOB,
    "artifact": "admission_v1/PROBE_SOURCE.py", "bytes": len(raw), "sha256": actual,
    "expected_terminal_manifest_sha256": entry["sha256"],
    "model_calls": 0, "scientific_cases": 0, "remote_requests": 0,
}
with (output/"RECOVERY.json").open("x", encoding="utf-8") as stream:
    stream.write(json.dumps(report, indent=2, sort_keys=True)+"\n")
print(json.dumps(report, sort_keys=True))
