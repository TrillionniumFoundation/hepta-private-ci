"""Metadata/AST only. Never imports any candidate module."""
import ast
import hashlib
import json
from pathlib import Path
import sys

root = Path(sys.argv[1]).resolve()
runtime = ("finite_joint_kernel.py", "interval_h.py", "finite_backup.py",
           "simplex_reference.py", "finite_fixture.py", "run_reference.py")
parsed = []
for name in runtime:
    raw = (root/name).read_bytes()
    ast.parse(raw.decode("utf-8"), filename=name)
    parsed.append({"path": name, "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()})
dependency = (root/"simplex_reference.py").read_bytes()
assert len(dependency) == 8690
assert hashlib.sha256(dependency).hexdigest() == "0045a3b3df2e31ba2161b18caf85257308f825071db402f16f82e67ac876838a"
theory = (root/"DYNAMIC_JOINT_FEEDBACK_ZH.md").read_bytes()
assert len(theory) == 20150
assert hashlib.sha256(theory).hexdigest() == "0cb765442453dd2e0787fa15a704096084af8ad9e2bb0eaa8c0c74de2a715776"
archive = json.loads((root/"SOURCE_ARCHIVE.json").read_text("utf-8"))
originals = []
for item in archive["files"]:
    raw = item["content"].encode("utf-8")
    oid = hashlib.sha1(b"blob "+str(len(raw)).encode("ascii")+b"\0"+raw).hexdigest()
    assert len(raw) == item["bytes"], item["path"]
    assert hashlib.sha256(raw).hexdigest() == item["sha256"], item["path"]
    assert oid == item["git_blob"], item["path"]
    originals.append({k: item[k] for k in ("path", "git_blob", "bytes", "sha256", "ref")})
assert len(originals) == 8
menu = json.loads((root/"FIXED_MENU.json").read_text("utf-8"))
assert [x["id"] for x in menu["cases"]] == ["direct_stop", "two_tick_joint_feedback"]
assert menu["runtime_expectations"]["full_state_rows"] == 192
assert menu["retention"]["data_reserved_max_bytes"]+menu["retention"]["result_reserved_max_bytes"] == 24*(1 << 20)
before = {}
for path in sorted(root.iterdir()):
    if path.name in ("STATIC_ONLY_RESULT.json", "SOURCE_FREEZE.json"):
        continue
    assert path.is_file() and not path.is_symlink()
    raw = path.read_bytes()
    assert len(raw) <= 1 << 20
    before[path.name] = {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
report = {"schema": "ndu.dynamic-joint.static-only.v1", "status": "STATIC_METADATA_AND_AST_COMPLETE",
          "runtime_python_ast": parsed, "original_full_text_identities": originals,
          "main_theory_original_bytes_unchanged": True, "dependency_original_bytes_unchanged": True,
          "source_files_before": before,
          "candidate_imports": 0, "candidate_calls": 0, "risk_calls": 0, "isqrt_calls": 0,
          "h_inverse_calls": 0, "native_calls": 0, "model_calls": 0, "provider_calls": 0}
payload = (json.dumps(report, ensure_ascii=False, sort_keys=True, separators=(",", ":"))+"\n").encode("utf-8")
with (root/"STATIC_ONLY_RESULT.json").open("xb") as output:
    assert output.write(payload) == len(payload)
assert (root/"STATIC_ONLY_RESULT.json").read_bytes() == payload
print(json.dumps({"bytes": len(payload), "sha256": hashlib.sha256(payload).hexdigest(),
                  "runtime_asts": len(parsed), "originals": len(originals),
                  "candidate_imports": 0, "candidate_calls": 0}, sort_keys=True))
