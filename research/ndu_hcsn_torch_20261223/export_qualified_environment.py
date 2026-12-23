"""Export a small environment admission only from a passed original Torch artifact/audit.

Standard-library post-processing. No Torch/NumPy import or scientific replay.
The qualification artifact and independent audit must both be externally SHA-pinned.
"""
import argparse
import hashlib
import io
import json
from pathlib import Path
import re
import zipfile

SCIENCE = "16cbaa844f3f0e5dbcca39dd37b18a9a4be598e2a7703fa8813b9ef6d86eafb5"
AUDITOR = "8782f890bfe93f414b9845d8d58a88784bf98d71acd3f7c33e35bf2de7fb8c3f"
VJP_AUDIT = "176eeb5a892130a5627bf5fa2c76774df68fff2a0ef005cfefce344726d7205c"
PACKAGES = ("torch", "numpy", "scipy", "mpmath")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def identity(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def checked_read(path, expected):
    require(re.fullmatch(r"[0-9a-f]{64}", expected) is not None, "Explicit SHA256 required")
    raw = path.read_bytes()
    require(identity(raw)["sha256"] == expected, "Pinned input differs: "+path.name)
    return raw


def export(archive_raw, audit_raw):
    audit = json.loads(audit_raw)
    require(audit.get("passed") is True
            and audit.get("independent_saved_array_gates_passed") is True
            and audit.get("recorded_qualification_passed") is True, "Independent audit must pass")
    require(audit.get("audit_source_manifest_sha256") == AUDITOR
            and audit.get("scientific_source_manifest_sha256") == SCIENCE
            and audit.get("independent_vjp_prerequisite_sha256") == VJP_AUDIT,
            "Frozen science, auditor and prerequisite identities")
    artifact = identity(archive_raw)
    require(audit.get("original_archive_sha256") == artifact["sha256"]
            and audit.get("original_archive_bytes") == artifact["bytes"],
            "Audit must describe this exact original artifact")
    with zipfile.ZipFile(io.BytesIO(archive_raw)) as archive:
        names = archive.namelist()
        require(len(names) == len(set(names)) and archive.testzip() is None,
                "Complete original ZIP CRC and unique members")
        manifest = json.loads(archive.read("FILE_MANIFEST.json"))
        require(set(names) == set(manifest) | {"FILE_MANIFEST.json"}, "Complete manifest")
        for name, expected in manifest.items():
            require(identity(archive.read(name)) == expected, "Member bytes differ: "+name)
        require(manifest["execution_source/SOURCE_CLOSURE.json"]["sha256"] == SCIENCE,
                "Original artifact scientific closure")
        status = json.loads(archive.read("QUALIFICATION_STATUS.json"))
        require(all(status.get(k) is True for k in ("completed", "passed", "complete_evidence")),
                "Complete scientific qualification must pass")
        before = json.loads(archive.read("ENVIRONMENT_BEFORE.json"))
        after = json.loads(archive.read("ENVIRONMENT_AFTER.json"))
    require(before["python"] == after["python"] == "3.13.18", "Qualified exact Colab Python")
    require(before["torch_compiled_cuda"] is None and after["torch_compiled_cuda"] is None
            and before["actual_torch_version"] == after["actual_torch_version"] == "2.14.1+cpu",
            "Qualified CPU-only Torch")
    packages, entries = {}, {}
    for name in PACKAGES:
        a, b = before["actual_modules"][name], after["actual_modules"][name]
        require(a == b, "Before/after imported module identity: "+name)
        version = before["package_versions"][name]
        require(version == after["package_versions"][name] == a["version"],
                "Actual/distribution package versions: "+name)
        entry = dict(bytes=a["module_file_bytes"], sha256=a["module_file_sha256"])
        require(type(entry["bytes"]) is int and 0 < entry["bytes"] <= 1024**2
                and re.fullmatch(r"[0-9a-f]{64}", entry["sha256"]) is not None,
                "Actual module entry identity: "+name)
        packages[name], entries[name] = version, entry
    admission = dict(python=before["python"], packages=packages, module_entry_identities=entries,
        qualification=dict(artifact_sha256=artifact["sha256"],
                           audit_sha256=identity(audit_raw)["sha256"], passed=True))
    return admission


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("archive", "audit", "output"):
        parser.add_argument("--"+name, type=Path, required=True)
    for name in ("archive-sha256", "audit-sha256"):
        parser.add_argument("--"+name, required=True)
    args = parser.parse_args()
    require(not args.output.exists(), "New admission output path required")
    archive = checked_read(args.archive, args.archive_sha256)
    audit = checked_read(args.audit, args.audit_sha256)
    result = export(archive, audit)
    raw = (json.dumps(result, sort_keys=True, indent=2)+"\n").encode()
    with args.output.open("xb") as handle:
        handle.write(raw)
    print(json.dumps(dict(output=identity(raw), qualification=result["qualification"],
        scientific_replay=False, whole_dependency_package_rehash_claimed=False), sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
