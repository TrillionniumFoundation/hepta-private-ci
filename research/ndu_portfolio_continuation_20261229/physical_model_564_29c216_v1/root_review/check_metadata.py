from pathlib import Path
import ast
import hashlib
import json
import zipfile

SRC = Path("/workspace/library-files/hepta_private_ci_29c21622_work/repo_audit/four_coordinate_physical_model_v1")
DELIVERY = SRC.with_name(SRC.name + "_delivery")
OUT = Path("/workspace/library-files/hepta_private_ci_29c216_restored/physical_primitive_root_review_v1")
OUT.mkdir(parents=True, exist_ok=True)

def sha(data):
    return hashlib.sha256(data).hexdigest()

def gitsha(data):
    return hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()

def token(path):
    s = path.stat()
    return [str(x) for x in (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns, s.st_nlink)]

mf_bytes = (SRC / "SOURCE_MANIFEST.json").read_bytes()
assert sha(mf_bytes) == "3d477e16ae8261a53f49a5b3281acbce60d112ad261742ab3c7a738ce25a0fc8"
assert gitsha(mf_bytes) == "b6551d3c91913b8da8757ea6660620548d5cdb91"
mf = json.loads(mf_bytes)
assert mf["source_only"] is True and mf["actual"] is None
assert len(mf["payload"]) == mf["payload_count"] == 14
expected = {"SOURCE_MANIFEST.json"}
rows = []
for row in mf["payload"]:
    name = row["path"]
    assert name not in expected
    expected.add(name)
    path = SRC / name
    before = token(path)
    data = path.read_bytes()
    assert len(data) == row["bytes"]
    assert sha(data) == row["sha256"]
    assert gitsha(data) == row["git_blob_sha"]
    assert token(path) == before
    rows.append({**row, "stable_token": before, "whole_bytes_read": True})
assert {str(p.relative_to(SRC)) for p in SRC.rglob("*") if p.is_file()} == expected

module = (SRC / "source/physical_model.py").read_bytes()
tree = ast.parse(module.decode("utf-8"))
imports = []
for node in ast.walk(tree):
    if isinstance(node, ast.Import):
        imports.extend(x.name for x in node.names)
    elif isinstance(node, ast.ImportFrom):
        imports.append(node.module)
assert sorted(imports) == ["fractions", "json"]
functions = [n.name for n in tree.body if isinstance(n, ast.FunctionDef)]
assert functions == ["_check_fraction", "_check_theta", "_check_vector", "_check_jvp",
                     "_origin", "_exposure", "_law", "_transition", "_quality",
                     "_clock", "_fixed_choice", "_action_id", "_require_state",
                     "build_graph", "graph_to_wire", "canonical_graph_bytes"]
wire = json.loads((SRC / "INTERFACE.json").read_bytes())
fixed = json.loads((SRC / "FIXED_INPUTS.json").read_bytes())
assert wire["fixed_inputs_sha256"] == sha((SRC / "FIXED_INPUTS.json").read_bytes())
assert len(fixed["theta_registry"]) == wire["registered_theta_graph_count"] == 13
assert wire["jvp"]["no_double_physical_chain_accumulation"] is True
assert wire["actual"] is None and wire["root_source_admission"] is False

zip_path = DELIVERY / "SOURCE_ORIGINALS.zip"
zip_token = token(zip_path)
zip_bytes = zip_path.read_bytes()
assert len(zip_bytes) == 191808
assert sha(zip_bytes) == "d7f532639e5c3d61a796f0b4db204f1bdd0f0d8a50cb3cb2fe79855baa6a1032"
assert gitsha(zip_bytes) == "c0af1043296f31e63ef8ac822946fcceea06a785"
members = []
with zipfile.ZipFile(zip_path) as z:
    infos = z.infolist()
    assert len(infos) == len(expected) == 15
    assert len({i.filename for i in infos}) == len(infos)
    assert {i.filename for i in infos} == expected
    for item in infos:
        data = z.read(item)
        assert data == (SRC / item.filename).read_bytes()
        members.append({"name": item.filename, "bytes": len(data), "sha256": sha(data), "crc32": str(item.CRC)})
    assert z.testzip() is None
assert token(zip_path) == zip_token
for row in rows:
    assert token(SRC / row["path"]) == row["stable_token"]

result = {
    "schema": "ndu.physical-primitive.root-metadata-review.v1",
    "source_manifest_sha256": sha(mf_bytes),
    "source_manifest_git": gitsha(mf_bytes),
    "source_payload": rows,
    "source_payload_count": len(rows),
    "source_python_ast_count": 1,
    "source_imports": imports,
    "source_functions": functions,
    "registered_theta_count": 13,
    "complete_zip": {"bytes": len(zip_bytes), "sha256": sha(zip_bytes),
                     "git_blob_sha": gitsha(zip_bytes), "members": members,
                     "whole_member_crc_sha_eof_checked": True},
    "candidate_imports": 0,
    "candidate_function_calls": 0,
    "mathematical_execution": False,
    "source_or_originals_modified": False,
    "metadata_passed": True,
}
data = (json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode()
(OUT / "ROOT_METADATA.json").write_bytes(data)
print(json.dumps({"metadata_passed": True, "root_metadata_bytes": len(data),
                  "root_metadata_sha256": sha(data), "root_metadata_git": gitsha(data),
                  "payload_count": len(rows), "zip_members": len(members),
                  "candidate_imports": 0, "candidate_function_calls": 0}, sort_keys=True))

