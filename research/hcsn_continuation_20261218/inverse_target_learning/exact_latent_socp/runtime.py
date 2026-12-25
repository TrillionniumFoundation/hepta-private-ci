"""Local pinned-wheel staging and dependency identity; no network or installer."""

from email.parser import BytesParser
import hashlib
import importlib
from importlib import metadata
import json
import platform
from pathlib import Path, PurePosixPath
import stat
import sys
import zipfile


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify_sources(package_directory, expected_manifest_sha256):
    manifest_path = package_directory / "FROZEN_SOURCES_V1.json"
    if sha256(manifest_path) != expected_manifest_sha256:
        raise ValueError("frozen manifest SHA256 mismatch")
    manifest = json.loads(manifest_path.read_text())
    records = []
    for expected in manifest["files"]:
        path = package_directory / expected["path"]
        data = path.read_bytes()
        actual = {"path": expected["path"], "bytes": len(data),
                  "sha256": hashlib.sha256(data).hexdigest()}
        if actual != expected:
            raise ValueError("frozen source mismatch: " + expected["path"])
        records.append(actual)
    return {"manifest_sha256": sha256(manifest_path), "files": records,
            "parent_source_commit": manifest["parent_source_commit"]}


def module_identity(name):
    module = importlib.import_module(name)
    origin = Path(module.__file__).resolve()
    try:
        distribution_version = metadata.version(name)
    except metadata.PackageNotFoundError:
        distribution_version = None
    return {"version": str(getattr(module, "__version__", distribution_version)),
            "distribution_version": distribution_version,
            "origin": str(origin), "origin_sha256": sha256(origin)}


def loaded_dependency_files(vendor_directory):
    roots = {"numpy", "scipy", "clarabel", "cffi", "_cffi_backend", "pycparser"}
    files = {}
    for name, module in list(sys.modules.items()):
        if name.split(".")[0] not in roots:
            continue
        origin = getattr(module, "__file__", None)
        if origin is None:
            continue
        path = Path(origin).resolve()
        if path.is_file() and str(path) not in files:
            files[str(path)] = {"bytes": path.stat().st_size, "sha256": sha256(path)}
    return {"loaded_module_files": files, "vendor_directory": str(vendor_directory)}


def stage_and_identify(wheel_path, output_directory, dependencies):
    if platform.python_version() != dependencies["observed"]["python_version"]:
        raise ValueError("Python version differs from the frozen capability observation")
    if sys.platform != "linux" or platform.machine() != "x86_64":
        raise ValueError("the pinned wheel requires Linux x86_64")
    observed = {}
    for name in ("numpy", "scipy"):
        observed[name] = module_identity(name)
        expected = dependencies["observed"][name]
        if observed[name]["version"] != expected["version"] or observed[name]["origin_sha256"] != expected["origin_sha256"]:
            raise ValueError("base dependency identity mismatch: " + name)
    wheel = dependencies["clarabel_wheel"]
    if sha256(wheel_path) != wheel["sha256"]:
        raise ValueError("Clarabel wheel SHA256 mismatch")
    if "clarabel" in sys.modules:
        raise ValueError("Clarabel was imported before isolated wheel staging")
    vendor = output_directory / "vendor"
    vendor.mkdir()
    extracted = []
    metadata_text = None
    with zipfile.ZipFile(wheel_path) as archive:
        infos = archive.infolist()
        if len(infos) > 1000 or sum(item.file_size for item in infos) > 50_000_000:
            raise ValueError("unexpected wheel archive size")
        for item in infos:
            relative = PurePosixPath(item.filename)
            mode = item.external_attr >> 16
            if (relative.is_absolute() or ".." in relative.parts or not relative.parts
                    or relative.parts[0] not in ("clarabel", "clarabel.libs", "clarabel-0.11.1.dist-info")
                    or stat.S_ISLNK(mode)):
                raise ValueError("unsupported wheel archive entry")
            path = vendor.joinpath(*relative.parts)
            if item.is_dir():
                path.mkdir(parents=True, exist_ok=True)
                continue
            path.parent.mkdir(parents=True, exist_ok=True)
            data = archive.read(item)
            with path.open("xb") as handle:
                handle.write(data)
            extracted.append({"path": str(relative), "bytes": len(data),
                              "sha256": hashlib.sha256(data).hexdigest()})
            if item.filename == "clarabel-0.11.1.dist-info/METADATA":
                metadata_text = data
    if metadata_text is None:
        raise ValueError("wheel METADATA missing")
    parsed = BytesParser().parsebytes(metadata_text)
    requires = parsed.get_all("Requires-Dist") or []
    # This release's official project metadata has only these unversioned requirements.
    # A different requirement is a preflight failure, never a request to resolve/install it.
    if sorted(value.strip().lower() for value in requires) != ["cffi", "numpy", "scipy"]:
        raise ValueError("wheel requirements differ from the frozen dependency declaration")
    if parsed["Name"].lower() != "clarabel" or parsed["Version"] != wheel["version"]:
        raise ValueError("wheel name/version mismatch")
    sys.path.insert(0, str(vendor))
    observed["cffi"] = module_identity("cffi")
    observed["_cffi_backend"] = module_identity("_cffi_backend")
    observed["pycparser"] = module_identity("pycparser")
    observed["clarabel"] = module_identity("clarabel")
    if observed["clarabel"]["version"] != wheel["version"]:
        raise ValueError("native Clarabel import version mismatch")
    if not Path(observed["clarabel"]["origin"]).is_relative_to(vendor.resolve()):
        raise ValueError("Clarabel import escaped the isolated vendor directory")
    return {"python": sys.version, "platform": platform.platform(), "executable": sys.executable,
            "modules": observed, "wheel_sha256": wheel["sha256"], "wheel_files": extracted,
            "requires_dist": requires, "wheel_metadata": metadata_text.decode("utf-8"),
            "system_installation_performed": False, "network_access_performed": False,
            **loaded_dependency_files(vendor)}
