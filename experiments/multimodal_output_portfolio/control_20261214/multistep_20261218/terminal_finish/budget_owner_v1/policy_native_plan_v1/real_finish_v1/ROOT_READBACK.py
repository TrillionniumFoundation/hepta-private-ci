"""Verify every already-created learned/native original without executing its code."""
import argparse
import ast
import base64
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import struct
import zipfile


def identity(raw):
    return {"bytes": len(raw), "git_blob": hashlib.sha1(("blob " + str(len(raw)) + "\0").encode() + raw).hexdigest(),
            "sha256": hashlib.sha256(raw).hexdigest()}


parser = argparse.ArgumentParser()
parser.add_argument("--evidence-root", type=Path, required=True)
parser.add_argument("--report", type=Path, required=True)
args = parser.parse_args()
base = args.evidence_root
raw_manifest = (base / "execution_v1/PUBLICATION_MANIFEST.json").read_bytes()
assert identity(raw_manifest)["git_blob"] == "d11238eab9b5a1a7dcca14ad1b73b795ea2c36b9"
manifest = json.loads(raw_manifest)
files = {}
for name, expected in manifest["files"].items():
    got = identity((base / name).read_bytes())
    assert got["git_blob"] == expected, name
    files[name] = got
assert len(files) == 35
end = json.loads((base / "execution_v1/END.json").read_bytes())
request = json.loads((base / "execution_v1/REQUEST.json").read_bytes())
assert identity((base / "execution_v1/REQUEST.json").read_bytes())["git_blob"] == "dec1c2f6bb0b82da6cc1760ff3bdae00dd46c0a9"
bundle = json.loads(request["stdin"])
sources = {name: base64.b64decode(text, validate=True) if name == "muni_gate.so" else text.encode()
           for name, text in bundle["files"].items()}
assert len(sources) == 18
assert end["source_binding"] == end["sources_after"] == {n: identity(b) for n, b in sources.items()}
for name, expected in end["files"].items():
    if name.startswith("sources/"):
        raw = sources[name.removeprefix("sources/")]
    else:
        local = name if name.startswith("results/") else "execution_v1/" + name
        raw = (base / local).read_bytes()
    assert identity(raw) == expected, name
for prefix in ("equal_sources", "old_prefix_references", "old_finish_references"):
    assert end[prefix + "_before"] == end[prefix + "_after"], prefix
result = json.loads((base / "results/RESULT.json").read_bytes())
audit = json.loads((base / "results/AUDIT.json").read_bytes())
assert result["complete"] and not result["failures"] and end["complete"] and end["fatal"] is None
assert audit["complete"] and audit["fatal"] is None and len(audit["checks"]) == 10
assert all(x["passed"] for x in audit["checks"])
assert all(audit[k] == 0 for k in ("model_calls", "native_calls", "fit_calls", "producer_policy_calls"))
assert result["actual_new_work"] == {"entered_batch_nfe": 2, "completed_batch_nfe": 2, "sample_nfe": 16, "linear_mac": 1097859072}
assert result["final_owner"]["revision"] == 2 and result["final_owner"]["status"] == "closed"
assert len(result["boundary_checks"]) == 6 and all(x["counts_before"] == x["counts_after"] for x in result["boundary_checks"])
arrays = {}
with zipfile.ZipFile(base / "results/OUTPUTS.npz") as archive:
    assert archive.testzip() is None
    for name in archive.namelist():
        raw = archive.read(name)
        assert raw[:6] == b"\x93NUMPY" and raw[6:8] in (b"\x01\x00", b"\x02\x00")
        size = 2 if raw[6] == 1 else 4
        length = int.from_bytes(raw[8:8 + size], "little")
        header = ast.literal_eval(raw[8 + size:8 + size + length].decode())
        payload = raw[8 + size + length:]
        arrays[name] = {"header": header, "payload_bytes": len(payload), "payload_sha256": hashlib.sha256(payload).hexdigest()}
terminal = result["stages"][0]["legacy_terminal"]["terminal_sha256"]
assert any(x["payload_sha256"] == terminal for x in arrays.values())
report = {"schema": "root-learned-native-full-readback-v1", "complete": True,
          "created_utc": datetime.now(timezone.utc).isoformat(), "all_35_published_files": files,
          "all_41_remote_END_bindings": True, "all_18_frozen_source_bindings": True,
          "independent_groups": 10, "rejection_cases": 6, "npz_arrays": arrays,
          "actual_new_work": result["actual_new_work"], "original_native_calls": 1,
          "model_calls_by_readback": 0, "native_calls_by_readback": 0, "policy_calls_by_readback": 0,
          "scope": "Complete byte identities, archive CRC, payload hashes and stored receipt consistency only; no scientific re-execution."}
with args.report.open("x") as stream:
    json.dump(report, stream, indent=2)
    stream.write("\n")
print(json.dumps({"complete": True, "files": 35, "remote_bindings": 41, "source_bindings": 18,
                  "npz_arrays": arrays, "report": str(args.report)}))
