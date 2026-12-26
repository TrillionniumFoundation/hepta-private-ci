"""Build the exact new source bundle locally; does not start a scientific run."""
import ast
import base64
import hashlib
import io
import json
from pathlib import Path
import zipfile

HERE = Path(__file__).resolve().parent
SOURCE = HERE.parent
BUNDLE_ROOT = SOURCE.parent.parent
TRANSFER_ROOT = Path("/tmp/pft_53fa14228509_frozen_j_correction_deployment_v1")
OLD_FREEZE = "73b9b18072c755c39c5ec501aaadbccf1f1c88953821c4dbc9e567dbcaa33f9f"
OLD_CORE = "cfe9ab2665204ff7854792c924442dd70e2f9d724e31838f9129ab23f2e60f27"
REMOTE_ROOT = "/home/qian-qi/HeptaRuntimeTasks/pft-ce-ray-53fa14228509-20261219"


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def write_new(path, value):
    with Path(path).open("x", encoding="utf-8") as stream:
        json.dump(value, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")


def source_entries():
    old_raw = (SOURCE.parent / "SOURCE_FREEZE.json").read_bytes()
    if sha(old_raw) != OLD_FREEZE:
        raise ValueError("original full-parameter manifest differs")
    for name, expected in json.loads(old_raw)["files"].items():
        if sha((SOURCE.parent / name).read_bytes()) != expected:
            raise ValueError("original scientific source differs: " + name)
    if sha((SOURCE.parent / "deployment/supervise_full_parameter.py").read_bytes()) != OLD_CORE:
        raise ValueError("reviewed owned-group core differs")
    parsed = ast.parse((SOURCE / "launch_correction.py").read_text())
    found = [ast.literal_eval(node.value) for node in parsed.body
             if isinstance(node, ast.Assign) and any(isinstance(x, ast.Name) and x.id == "SOURCE_NAMES" for x in node.targets)]
    if len(found) != 1 or len(found[0]) != 19 or len(set(found[0])) != 19:
        raise ValueError("exact nineteen-source set required")
    entries, pins = {}, {}
    for name in found[0]:
        path = (SOURCE / name).resolve()
        if any(item.is_symlink() for item in (SOURCE / name, *(SOURCE / name).parents)):
            raise ValueError("source symlink rejected")
        target = path.relative_to(BUNDLE_ROOT).as_posix()
        if target in entries:
            raise ValueError("duplicate bundle member")
        raw = path.read_bytes()
        entries[target], pins[name] = raw, sha(raw)
    manifest = {"schema": "pft.frozen-j-correction.executable-source-freeze.v1",
        "status": "registered-before-first-correction-execution", "files": dict(sorted(pins.items())),
        "original_full_parameter_freeze_sha256": OLD_FREEZE,
        "base_precision_harness_freeze_sha256": "67e1262c687cc9d28575f076c3f0de476146b21f2efefd1e32afca6b48242876"}
    raw = (json.dumps(manifest, indent=2, sort_keys=True) + "\n").encode()
    (SOURCE / "SOURCE_FREEZE.json").write_bytes(raw)
    entries[(SOURCE / "SOURCE_FREEZE.json").relative_to(BUNDLE_ROOT).as_posix()] = raw
    return entries, sha(raw)


def zip_bytes(entries):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for name, raw in sorted(entries.items()):
            info = zipfile.ZipInfo(name, date_time=(2026, 12, 19, 0, 0, 0))
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            info.compress_type = zipfile.ZIP_DEFLATED
            archive.writestr(info, raw, compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)
    data = buffer.getvalue()
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        if set(archive.namelist()) != set(entries) or len(archive.namelist()) != len(entries):
            raise ValueError("archive member set differs")
        for name, raw in entries.items():
            if archive.read(name) != raw:
                raise ValueError("archive member readback differs: " + name)
    return data


def main():
    entries, freeze_sha = source_entries()
    data = zip_bytes(entries)
    TRANSFER_ROOT.mkdir(mode=0o700, exist_ok=False)
    archive_path = TRANSFER_ROOT / "frozen_j_correction_bundle_v1.zip"
    with archive_path.open("xb") as stream:
        stream.write(data)
    manifest = {"schema": "pft.frozen-j-correction.deployment.v1",
        "source_freeze_sha256": freeze_sha, "source_entries": 19, "archive_members": len(entries),
        "archive": {"name": archive_path.name, "sha256": sha(data), "bytes": len(data)},
        "files": {name: {"sha256": sha(raw), "bytes": len(raw)} for name, raw in sorted(entries.items())},
        "remote_bundle": REMOTE_ROOT + "/frozen_j_correction_bundle_v1",
        "remote_output": REMOTE_ROOT + "/frozen_j_correction_run_v1",
        "remote_supervision": REMOTE_ROOT + "/frozen_j_correction_supervision_v1",
        "deployed": False, "scientific_experiment_executed": False}
    write_new(HERE / "DEPLOYMENT_MANIFEST.json", manifest)
    write_new(TRANSFER_ROOT / "TRANSFER_PAYLOAD.json",
              {"manifest": manifest, "archive_base64": base64.b64encode(data).decode("ascii")})
    print(json.dumps(manifest, sort_keys=True))


if __name__ == "__main__":
    main()
