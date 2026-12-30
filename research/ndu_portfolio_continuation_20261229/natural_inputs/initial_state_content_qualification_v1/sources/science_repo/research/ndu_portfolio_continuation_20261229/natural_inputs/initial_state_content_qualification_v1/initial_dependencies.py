"""Read-only bindings to the completed content and scalar qualifications."""
import hashlib
import json
from pathlib import Path
from actual_dependencies import snapshot as scalar_snapshot

CONTENT_PINS = {
    "content_qualification": (67358,"f353c465399270c6466348a18eb3d23d6b2f5fd6516d7ffd5155e5ffc49c5dc9"),
    "content_run": (21190,"a7d8f4e98ad393cfa5c55276eb7eadaf9c7ab4aa9aeb46080a294bd6121e9d13"),
    "content_public_review": (9421,"ccf1d7cce26fd2de8bd044dbc9fabd8255140d8f26ea07a1be7bae9df19008ae"),
    "content_tensor_review": (288539,"8287be695944970d501e69701384667410c8d5679c266d4806d799251d4ae9e2"),
}
ORIGINAL_FREEZE = "c1f49eea407b7da4b44d3ce1bf57f8ca247a9c938f3b00a1762178b73ae86761"
INPUT_SHA = "3e555ab3b57b123e918a5c1f2b06b1c407fbe97aec383adddc525f208dc08b6b"


def snapshot(manifest_path, expected_sha256):
    path = Path(manifest_path)
    if path.is_symlink() or not path.is_file() or path.stat().st_size > 16384:
        raise ValueError("bounded new initial-state prerequisite manifest")
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=expected_sha256:
        raise ValueError("initial-state actual prerequisite manifest identity")
    data = json.loads(raw)
    if (set(data)!={"schema","scalar_manifest","content_files"} or
            data["schema"]!="hepta.initial-content-actual-prerequisites.v1" or
            set(data["content_files"])!=set(CONTENT_PINS)):
        raise ValueError("exact content and scalar prerequisite declarations")
    scalar = data["scalar_manifest"]
    if set(scalar)!={"path","bytes","sha256"}:
        raise ValueError("scalar manifest declaration")
    scalar_path = Path(scalar["path"])
    if not scalar_path.is_absolute() or scalar_path.stat().st_size!=scalar["bytes"]:
        raise ValueError("exact absolute scalar prerequisite manifest")
    scalar_result = scalar_snapshot(scalar_path,scalar["sha256"])
    records,identities = {},{}
    for role,(size,digest) in CONTENT_PINS.items():
        row = data["content_files"][role]
        if set(row)!={"path","bytes","sha256"} or row["bytes"]!=size or row["sha256"]!=digest:
            raise ValueError("exact original content prerequisite identity")
        item = Path(row["path"])
        if not item.is_absolute() or item.is_symlink() or not item.is_file() or item.stat().st_size!=size:
            raise ValueError("bounded original content prerequisite file")
        value = item.read_bytes()
        if hashlib.sha256(value).hexdigest()!=digest:
            raise ValueError("original content prerequisite bytes changed")
        records[role],identities[role] = json.loads(value),dict(row)
    q,run = records["content_qualification"],records["content_run"]
    if (q["schema"]!="hepta.real-content-implicit-ndu-gradient-qualification.v1"
            or q["passed"] is not True or q["model_forwards"]!=28 or q["training_updates"]!=0
            or q["native_calls"]!=0 or q["input_manifest_sha256"]!=INPUT_SHA
            or q["source_freeze_sha256"]!=ORIGINAL_FREEZE):
        raise ValueError("completed original twenty-eight-forward evidence")
    if (run["passed"] is not True or run["scientific_passed"] is not True
            or run["scientific_execution_attempts"]!=1 or run["sources_unchanged"] is not True
            or run["inputs_unchanged"] is not True
            or run["whole_tree_quiescent_before_artifact_io"] is not True):
        raise ValueError("original content execution receipt")
    public,tensors = records["content_public_review"],records["content_tensor_review"]
    if public["passed"] is not True or public["check_count"]!=994:
        raise ValueError("independent public evidence review")
    if (tensors["passed"] is not True or tensors["checks"]!=3331
            or any(tensors[k]!=0 for k in ("new_model_calls","new_backwards","new_implicit_root_calls","new_training_updates"))):
        raise ValueError("independent saved-tensor review without scientific replay")
    return dict(manifest=dict(bytes=len(raw),sha256=expected_sha256),
        scalar=scalar_result,content_files=identities,prerequisite_check_is_readonly=True)
