"""Package the already completed fixed profile and its independent artifact audit."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import time
import zipfile

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "evidence_v1"
PARENT = ROOT.parent
START_CPU, START_WALL = time.process_time(), time.monotonic()


def digest(data):
    return hashlib.sha256(data).hexdigest()


def save(path, value):
    data = (json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n").encode()
    with path.open("xb") as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())
    assert path.read_bytes() == data
    return {"bytes": len(data), "sha256": digest(data)}


def main():
    assert shutil.disk_usage(ROOT).free > 1073741824
    result = json.loads((ROOT / "execution_v1/RESULT.json").read_text())
    assert result["status"] == "DISCLOSED_DEVELOPMENT_COMPLETE"
    assert result["summary"]["selected_k"] == 5
    audit_path = ROOT / "INDEPENDENT_ARTIFACT_AUDIT.neuron_recovery.json"
    audit = json.loads(audit_path.read_text())
    assert audit["status"] == "INDEPENDENT_ARTIFACT_AUDIT_PASS"
    assert audit["new_model_forward_calls"] == audit["new_fit_or_gradient_calls"] == 0
    audit_source = ROOT / "INDEPENDENT_ARTIFACT_AUDIT.neuron_recovery.py"
    assert digest(audit_source.read_bytes()) == audit["auditor_source_sha256"]
    frozen = json.loads((ROOT / "SOURCE_FREEZE.json").read_text())
    parent = json.loads((PARENT / "DIAGNOSTIC_PROTOCOL.json").read_text())
    complete = json.loads((ROOT / "execution_v1/COMPLETE.json").read_text())
    raw_manifest = (ROOT / "execution_v1/MANIFEST.json").read_bytes()
    assert digest(raw_manifest) == complete["manifest"]["sha256"]
    execution = json.loads(raw_manifest)
    members = {}

    def add(name, path, expected=None):
        assert name not in members and not name.startswith("/") and ".." not in Path(name).parts
        assert path.is_file() and not path.is_symlink()
        data = path.read_bytes()
        if expected is not None:
            assert digest(data) == expected, name
        members[name] = data

    for name, pin in frozen["files"].items():
        add("source/" + name, ROOT / name, pin)
    add("source/SOURCE_FREEZE.json", ROOT / "SOURCE_FREEZE.json")
    add("source/pack_evidence.py", Path(__file__))
    for name in ("ACTUAL_SOURCE_READONLY.json", "CPU_ENVIRONMENT_READONLY.json",
                 "BOUND_INDEPENDENT_REVIEW.json", "DESIGN_SOURCE_RECEIPT.json",
                 "FORMAT_RECEIPT.json", "ROUNDING_AND_FORMAT_RECEIPT.json",
                 "IMPLEMENTATION_WRITE_RECEIPT.json", "evidence_v1/PACK_FORMAT_RECEIPT.json",
                 "evidence_v1/PACK_ENRICH_FORMAT_RECEIPT.json"):
        add("preparation/" + name, ROOT / name)
    for name in ("CPUBlas.cpp", "BlasKernel.cpp"):
        add("pytorch_source/" + name, ROOT / "source" / name)
    for name, item in execution["members"].items():
        p = ROOT / "execution_v1" / name
        assert p.stat().st_size == item["bytes"]
        add("execution/" + name, p, item["sha256"])
    add("execution/MANIFEST.json", ROOT / "execution_v1/MANIFEST.json")
    add("execution/COMPLETE.json", ROOT / "execution_v1/COMPLETE.json")
    add("inputs/PARENT_DIAGNOSTIC_PROTOCOL.json", PARENT / "DIAGNOSTIC_PROTOCOL.json",
        "a96671e90092e6fbce4de0de4bd06c704e9cb70ab4e57a05dc7ef8685267e908")
    for name, expected in {
        "PROBE_CRITICAL_ACTIVATIONS.npz": "c04a4c855195ec4d4b02f8f31c5c5edf8ac2978115710179d52a8831cf14f004",
        "PROBE_INPUTS.npz": "6cd58f756942a2e7284ddc3415fa545dae6cb2ff09d07fdf9d36992e8ef06669",
        "PROBE_LOGITS.npz": "6eec437860fbdd994df785aa13dd16257de570e76882d5a6ca8bcc9d1f3d101d",
        "RESULT.json": "52b154395f2e9749e0e87af95ba95eb15fc2dbd9df55de1b5be48390b6e5beda",
    }.items():
        add("inputs/prior_qualification/" + name, PARENT / "qualify" / name, expected)
    reference = json.loads((ROOT / "PROTOCOL.json").read_text())["development"]["reference"]
    add("inputs/FIXED_REFERENCE_PER_EPISODE.npz", Path(reference["path"]), reference["sha256"])
    for relative, expected in parent["official_source_pins"].items():
        add("official/" + relative, Path(parent["work"]) / "official" / relative, expected)
    add("audit/INDEPENDENT_ARTIFACT_AUDIT.json", audit_path)
    add("audit/INDEPENDENT_ARTIFACT_AUDIT.py", audit_source, audit["auditor_source_sha256"])
    add("followup/FC_ONLY_RESULT.json", ROOT / "fc_only_ablation_v1/execution_v1/RESULT.json",
        "2595f4a161e3a39300e71ba945e02c54366b0c034efcbb6b87fd1113e8d08c55")
    add("followup/FC_ONLY_COMPLETE.json", ROOT / "fc_only_ablation_v1/execution_v1/COMPLETE.json",
        "c5a7e4ecd32e1d0f5098c3b8c8a45cf997a30525e320917c5422729840326a5d")
    add("audit/NATIVE_TERMINAL.json", OUT / "NATIVE_TERMINAL.json")
    add("RESULTS_ZH.md", OUT / "RESULTS_ZH.md")
    archive_manifest = {
        "schema": "hepta.babyai.epsilon.evidence.v1",
        "source_commit": frozen["commit"],
        "result_sha256": digest((ROOT / "execution_v1/RESULT.json").read_bytes()),
        "independent_audit_sha256": digest(audit_path.read_bytes()),
        "members": {name: {"bytes": len(data), "sha256": digest(data)} for name, data in sorted(members.items())},
        "new_model_forwards": 0, "new_training_steps": 0,
        "independent_audit_native_job_receipt_available": False,
        "audit_receipt_note": "Auditor source and report were read back and pinned; its process launch reply was lost on context recovery. No audit rerun was performed.",
        "scope": "Already disclosed BabyAI development. All included model weights are the public WeightCode checkpoint or its explicitly documented numerical transform.",
        "not_self_listed": ["EVIDENCE_MANIFEST.json"],
    }
    raw = (json.dumps(archive_manifest, indent=2, sort_keys=True) + "\n").encode()
    members["EVIDENCE_MANIFEST.json"] = raw
    with (OUT / "EVIDENCE_MANIFEST.json").open("xb") as stream:
        stream.write(raw)
    target = OUT / "Hepta_BabyAI_FC_Epsilon_Profile_20261202.zip"
    with zipfile.ZipFile(target, mode="x", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
        for name, data in sorted(members.items()):
            info = zipfile.ZipInfo(name, date_time=(2026, 12, 2, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o100644 << 16
            archive.writestr(info, data)
    with zipfile.ZipFile(target) as archive:
        assert sorted(archive.namelist()) == sorted(members)
        assert archive.testzip() is None
        for name, data in members.items():
            assert archive.read(name) == data, name
    assert target.stat().st_size < 67108864 and shutil.disk_usage(ROOT).free > 1073741824
    receipt = {"schema": "hepta.babyai.epsilon.delivery.v1", "path": str(target),
               "bytes": target.stat().st_size, "sha256": digest(target.read_bytes()),
               "members": len(members), "all_members_readback_verified": True,
               "source_commit": frozen["commit"], "independent_audit_sha256": digest(audit_path.read_bytes()),
               "CPU_seconds": time.process_time() - START_CPU,
               "wall_seconds": time.monotonic() - START_WALL,
               "new_model_forwards": 0, "new_training_steps": 0,
               "native_library_upload": False}
    save(OUT / "DELIVERY_RECEIPT.json", receipt)
    print(json.dumps(receipt, sort_keys=True), flush=True)


if __name__ == "__main__":
    main()
