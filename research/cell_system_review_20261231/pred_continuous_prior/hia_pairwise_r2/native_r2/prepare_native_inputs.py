"""Freeze original rule bytes and R2 model identity; does not execute a filter."""
import ast
import hashlib
import json
from pathlib import Path
import runpy
import shutil
import sys
import zipfile


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def main():
    root, task = map(Path, sys.argv[1:])
    data = json.load(sys.stdin)
    task.mkdir(exist_ok=False)
    for name, text in data["sources"].items():
        if "/" in name or ".." in name:
            raise ValueError("flat source names required")
        (task / name).write_text(text, encoding="utf-8")
        if name.endswith(".py"):
            ast.parse(text)
    assert json.loads((task / "NATIVE_PROTOCOL_R2.json").read_bytes()) == data["protocol"]
    source_rules = root / "native_r2_inputs"
    archive = source_rules / "GAUSSIAN_NODE_SIX_ORIGINAL_RULES_R0.zip"
    assert sha(archive.read_bytes()) == "fd7cb86d15c26c88ca71bd8b8f5ec3bc21207cf6aba0be264dab29b6fdad87a2"
    raw_manifest = (source_rules / "RULE_INPUT_MANIFEST.json").read_bytes()
    assert sha(raw_manifest) == "b6727d31e01d2230ceb8167f5391188c3ce418758c0a2d98e7e22561bb70c1bb"
    (task / "RULE_INPUT_MANIFEST.json").write_bytes(raw_manifest)
    rules = task / "rules"
    rules.mkdir()
    rule_manifest = json.loads(raw_manifest)
    with zipfile.ZipFile(archive) as saved:
        assert saved.testzip() is None
        assert len(saved.namelist()) == len(set(saved.namelist()))
        for row in rule_manifest["entries"]:
            raw = saved.read(row["path"])
            assert len(raw) == row["bytes"] and sha(raw) == row["sha256"]
            assert hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest() == row["git_blob"]
            (rules / row["path"]).write_bytes(raw)
    old = runpy.run_path(str(task / "PACK_MODEL_R1_ORIGINAL.py"), run_name="r1_pack_only")
    new = runpy.run_path(str(task / "pack_model.py"), run_name="r2_pack_only")
    helper = runpy.run_path(str(task / "r2_qualification_support.py"), run_name="r2_fixtures_only")
    assert old["PROFILE"] == "gaussian33-pairwise-rne-r1"
    assert new["PROFILE"] == "gaussian33-pairwise-rne-r2"
    assert new["SOURCE_SHA256"] == helper["SOURCE_SHA"]
    models = task / "models"
    models.mkdir()
    prepared = []
    for index, pair in enumerate(helper["PAIRS"]):
        arguments = [(rules / name).read_bytes() for name in pair]
        r1, identity1 = old["pack_model"](*arguments)
        r2, identity2 = new["pack_model"](*arguments)
        assert r1[:32] == r2[:32] and r1[64:] == r2[64:] and r1[32:64] != r2[32:64]
        assert len(r2) == helper["MODEL_BYTES"]
        (models / (str(index) + ".bin")).write_bytes(r2)
        prepared.append({"index": index, "rules": list(pair), "r1": identity1, "r2": identity2,
                         "only_model_identity_bytes_changed": True})
    preparation = {"schema": "hepta.gaussian-r2.input-preparation.v1", "models": prepared,
                   "old_packer_calls": 3, "r2_packer_calls": 3, "rule_constructor_calls": 0,
                   "filter_calls": 0, "vm_calls": 0, "native_calls": 0, "owner": 0,
                   "old_unknown_cloud_job_repeated": False,
                   "rules_source_commit": "3f0a37f05ceb6ed5f5e95aae0551450eb965054c",
                   "rules_delivery_sha256": sha(archive.read_bytes())}
    (task / "INPUT_PREPARATION.json").write_text(json.dumps(preparation, sort_keys=True, indent=2) + "\n")
    for src, dest in ((root / "gate1/output/program.so", "program.so"),
                      (root / "gate1/output/core.json", "core.json"),
                      (root / "gate1/R2_MANIFEST.json", "COMPILER_MANIFEST.json"),
                      (root / "gate1/RUN_COMPILER_ONLY_R2.py", "COMPILER_RUNNER.py")):
        shutil.copyfile(src, task / dest)
    assert sha((task / "program.so").read_bytes()) == helper["ARTIFACT_SHA"]
    manifest = {"schema": "hepta.gaussian-r2.native-vm.frozen-input.v1",
                "compiler_ref": "4959d90065628ef211531e7272e74d4f980d11b3",
                "compiler_manifest": str(task / "COMPILER_MANIFEST.json"),
                "compiler_runner": str(task / "COMPILER_RUNNER.py"),
                "core": str(task / "core.json"), "artifact": str(task / "program.so"),
                "python_sha256": sha(Path(sys.executable).resolve().read_bytes()),
                "inputs": [{"path": str(p.relative_to(task)), "bytes": p.stat().st_size,
                            "sha256": sha(p.read_bytes())} for p in sorted(task.rglob("*")) if p.is_file()],
                "protocol": data["protocol"]}
    raw = (json.dumps(manifest, sort_keys=True, indent=2) + "\n").encode()
    (task / "NATIVE_MANIFEST.json").write_bytes(raw)
    print(json.dumps({"prepared": True, "task": str(task), "inputs": len(manifest["inputs"]),
                      "manifest_bytes": len(raw), "manifest_sha256": sha(raw),
                      "model_sha256": [row["r2"]["model_bytes_sha256"] for row in prepared],
                      "new_rule_constructions": 0, "filter_calls": 0, "native_calls": 0, "vm_calls": 0}, sort_keys=True))


if __name__ == "__main__":
    main()
