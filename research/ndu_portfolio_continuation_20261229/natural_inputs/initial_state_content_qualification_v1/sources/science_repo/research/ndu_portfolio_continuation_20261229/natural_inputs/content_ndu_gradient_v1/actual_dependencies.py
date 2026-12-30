"""Exact original scalar V3 qualification prerequisites; no roots or Torch calls."""
import hashlib
import json
from pathlib import Path

CORE_SHA = "74919dc251b441193f877a6b427ad8e4fbe705b445126327033c7d9b87f52535"
FREEZE_SHA = "05897b266551f644742b2bd8fa36ef3d8cc7d8363d1f8b6f117c04183f12b6da"
PINS = {
    "implicit_qualification": (191377, "b580de4e265756a287c263e58bf8a8599ccf1e3bb7c4550acae0c0e8e5d1c3b4"),
    "implicit_run": (7245, "c3571021019a4d99f84dcf6e011f45f1df64c49692f4ec746e752209a675bb0b"),
    "implicit_gates": (246, "3be8f7f4bee518531ec4f513a4d8c580d1c6827661a831d10a313cb32713bcd3"),
    "implicit_source_freeze": (928, FREEZE_SHA),
    "implicit_environment": (2106, "292aac786e46a9339296cfdbb2588c531deb7fea17bd4c68bd6fb7980a5b1cef"),
    "implicit_independent_review": (6179, "39a30bc3fce097e018e400b47a02313e35bdf4fbae133f2b1239e780bf4f4b72"),
}


def snapshot(manifest_path, expected_sha256):
    path = Path(manifest_path)
    if path.is_symlink() or not path.is_file() or path.stat().st_size > 16384:
        raise ValueError("bounded actual-dependency manifest required")
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected_sha256:
        raise ValueError("actual-dependency manifest identity")
    manifest = json.loads(raw)
    if (set(manifest) != {"schema", "files"} or
            manifest["schema"] != "hepta.content-gradient-actual-dependencies.v1" or
            set(manifest["files"]) != set(PINS)):
        raise ValueError("six exact scalar prerequisite roles required")
    records, identities = {}, {}
    for role, (size, digest) in PINS.items():
        declaration = manifest["files"][role]
        if set(declaration) != {"path", "bytes", "sha256"}:
            raise ValueError("dependency path and exact identity required")
        if declaration["bytes"] != size or declaration["sha256"] != digest:
            raise ValueError("predeclared scalar prerequisite changed")
        item = Path(declaration["path"])
        if not item.is_absolute() or item.is_symlink() or not item.is_file() or item.stat().st_size != size:
            raise ValueError("exact original prerequisite file required")
        data = item.read_bytes()
        if hashlib.sha256(data).hexdigest() != digest:
            raise ValueError("actual scalar prerequisite bytes changed")
        records[role], identities[role] = json.loads(data), dict(declaration)
    q, run = records["implicit_qualification"], records["implicit_run"]
    if (q["schema"] != "hepta.ndu-implicit-autograd-qualification.v3" or
            q["passed"] is not True or q["sources_unchanged"] is not True or
            q["source_freeze_sha256"] != FREEZE_SHA or
            (q["model_calls"], q["native_calls"], q["parameter_updates"]) != (0, 0, 0)):
        raise ValueError("qualified scalar V3 evidence required")
    if (run["passed"] is not True or run["scientific_passed"] is not True or
            run["sources_unchanged"] is not True or run["scientific_execution_attempts"] != 1 or
            run["whole_tree_quiescent_before_artifact_io"] is not True):
        raise ValueError("original scalar execution receipt")
    if records["implicit_source_freeze"]["files"]["implicit_ndu.py"] != dict(bytes=6398, sha256=CORE_SHA):
        raise ValueError("actual scalar source binding")
    review = records["implicit_independent_review"]
    if review["passed"] is not True or review["checks"] != 2314 or review["new_scientific_runs"] != 0:
        raise ValueError("original independent actual review")
    return dict(manifest=dict(bytes=len(raw), sha256=expected_sha256), files=identities,
                actual_scalar_core_sha256=CORE_SHA, prerequisite_check_is_readonly=True)
