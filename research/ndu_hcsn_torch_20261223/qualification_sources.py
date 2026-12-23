"""Standard-library source/prerequisite gates, before scientific imports."""
import hashlib
import json
from pathlib import Path
import shutil
import zipfile

PHASE_SHA = "3413900c3d637dbe55834f1e52e85d304979e1a9ada99dd0c60e4f151fb538f8"
PROTOCOL_SHA = "8da19fd650166623fd74f9fd8b9c6252894d462c34be46836be282391a246ffd"
BACKWARD_SHA = "245fa337bdc120ebe2c7811a54f74f947e0ff5e24c1b29248e9c7f493ed2cbe9"
FORWARD = {
    "QUALIFICATION_PROTOCOL.json": "73bbb0fb306533f41611148dbf82ec0bf87f4a529bcfc67f7aff7c3281c05976",
    "ARCHIVE_PROTOCOL.json": "ba1feae14058cdf64ce5569a09b07c4917196d7562b222d870cfa31de5d6bfc1",
    "vectorized.py": "378a9f94a29cb8618bd53f92016384bb102c25018d90bc97297e221d168b95ef",
    "records.py": "12691f16d6ae8b6da46b2065d96e81c061cb75ef13c6511802310e73642668c4",
    "inputs.py": "d8a5f68342c5538ce817ea7c85d6346084a6e4af4b81263e0f2a26ce0e2ed166",
    "qualify_forward.py": "45b26fd56ce26904bd6fe1cd09df468a6f9b8756fb15da8dcb33d7b898d105f3",
    "benchmark_forward.py": "630786a15abfe22456792f8e3886e09613fcb3e816e2963eeb7278267091a877",
}
ARCHIVES = {
    "training": (4002316, "f369c7e1c82fbb8168579fc35c79149ca24704c7b5c7a4d6997004027957f87f"),
    "original": (9221712, "fb65bafe5905fddebe487cb5bf810bef3347a7f9381cd57ebefc4b0bec7f6264"),
}


def identity(path):
    raw = Path(path).read_bytes()
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def check_sources(manifest_path, expected_sha256):
    path = Path(manifest_path)
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected_sha256:
        raise ValueError("Qualification source manifest differs from approved identity")
    manifest = json.loads(raw)
    root = Path(__file__).resolve().parent.parent
    if manifest["schema"] != "hepta.ndu.torch-qualification-source-closure.v1":
        raise ValueError("Unknown qualification source closure")
    files = manifest["files"]
    required = {"ndu_hcsn_torch_20261223/phase_initial.py": PHASE_SHA,
                "ndu_hcsn_torch_20261223/TORCH_QUALIFICATION_PROTOCOL.json": PROTOCOL_SHA,
                "ndu_hcsn_vectorized_20261223/backward.py": BACKWARD_SHA}
    required.update({"ndu_hcsn_vectorized_20261223/"+name: digest
                     for name, digest in FORWARD.items()})
    for name, digest in required.items():
        if files.get(name, {}).get("sha256") != digest:
            raise ValueError("Frozen scientific source identity differs: "+name)
    own_files = ("qualify_torch.py", "qualification_sources.py", "qualification_context.py",
                 "qualification_records.py", "qualification_reference.py",
                 "qualification_candidate.py", "qualification_numerical.py",
                 "qualification_finite_difference.py", "qualification_structure.py",
                 "qualification_invalid.py", "prepare_scipy_overlay.py",
                 "DEPENDENCY_OVERLAY_CANDIDATE.json")
    if any("ndu_hcsn_torch_20261223/"+name not in files for name in own_files):
        raise ValueError("The qualification source closure is incomplete")
    observed = {}
    for name, expected in files.items():
        relative = Path(name)
        if relative.is_absolute() or ".." in relative.parts or len(relative.parts) != 2:
            raise ValueError("Source paths must be relative research-directory/file pairs")
        item = root/relative
        if item.is_symlink() or not item.is_file():
            raise ValueError("A regular source snapshot is required: "+name)
        observed[name] = identity(item)
        if observed[name] != expected:
            raise ValueError("Qualification source bytes differ: "+name)
    return manifest, observed, root


def preserve_sources(manifest_path, root, identities, output):
    destination = Path(output)/"execution_source"
    destination.mkdir()
    for name in sorted(identities):
        target = destination/name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(root/name, target)
    shutil.copyfile(manifest_path, destination/"SOURCE_CLOSURE.json")


def check_archives(training, original):
    result = {}
    for name, path in (("training", training), ("original", original)):
        result[name] = identity(path)
        expected = dict(zip(("bytes", "sha256"), ARCHIVES[name]))
        if result[name] != expected:
            raise ValueError("Frozen input archive differs: "+name)
    return result


def check_vjp_audit(path, expected_sha256, output):
    raw = Path(path).read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected_sha256:
        raise ValueError("Independent VJP prerequisite receipt differs")
    receipt = json.loads(raw)
    if receipt.get("passed") is not True:
        raise ValueError("Independent VJP qualification has not passed")
    (Path(output)/"VJP_PREREQUISITE.json").write_bytes(raw)
    return dict(bytes=len(raw), sha256=expected_sha256, passed=True,
                scope="Exact approved independent VJP receipt; no VJP rerun here")


def write_plain_json(path, value):
    Path(path).write_text(json.dumps(value, sort_keys=True, indent=2,
                                    allow_nan=False)+"\n", encoding="utf-8")


def archive_output(output):
    """The archive is a sibling; it never recursively contains itself."""
    output = Path(output)
    manifest = {}
    for path in sorted(output.rglob("*")):
        if path.is_file():
            raw = path.read_bytes()
            manifest[path.relative_to(output).as_posix()] = dict(
                bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())
    write_plain_json(output/"FILE_MANIFEST.json", manifest)
    path = output.with_suffix(".zip")
    with zipfile.ZipFile(path, "x", zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
        for item in sorted(output.rglob("*")):
            if item.is_file():
                archive.write(item, item.relative_to(output).as_posix())
    with zipfile.ZipFile(path) as archive:
        if archive.testzip() is not None:
            raise ValueError("Torch evidence archive CRC failed")
        if set(archive.namelist()) != set(manifest) | {"FILE_MANIFEST.json"}:
            raise ValueError("Torch evidence archive member set differs")
        for name, expected in manifest.items():
            raw = archive.read(name)
            if len(raw) != expected["bytes"] or hashlib.sha256(raw).hexdigest() != expected["sha256"]:
                raise ValueError("Torch evidence archive member identity differs")
    raw = path.read_bytes()
    return dict(name=path.name, bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest(),
                members=len(manifest)+1, crc_passed=True)


def check_dependency_receipt(path, expected_sha256, output):
    if path is None and expected_sha256 is None:
        return dict(mode="existing_installed_dependencies",
                    actual_versions_required_in_environment=True)
    if not path or not expected_sha256:
        raise ValueError("Both deployment receipt and its exact SHA are required")
    raw = Path(path).read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected_sha256:
        raise ValueError("Dependency deployment receipt differs")
    receipt = json.loads(raw)
    wanted = "72d1717fd3b5e6ec747327ce9bda32d5463f472c9dce9f54499e81fbd50245a1"
    if (receipt.get("passed") is not True
            or receipt.get("wheel", {}).get("sha256") != wanted
            or receipt.get("verified_wheel_members") != 1417
            or receipt.get("base_metadata_unchanged") is not True):
        raise ValueError("The exact offline dependency overlay has not qualified")
    (Path(output)/"DEPENDENCY_DEPLOYMENT.json").write_bytes(raw)
    return dict(mode="exact_offline_scipy_overlay", bytes=len(raw),
                sha256=expected_sha256, passed=True)
