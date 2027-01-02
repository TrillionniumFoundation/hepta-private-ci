"""Verify fixed wheel contents, installed payloads and active dependencies."""
import hashlib
import importlib.metadata
import json
import os
from email.parser import BytesParser
from pathlib import Path
import sys
import sysconfig
import traceback
import zipfile

import pip
from pip._vendor.packaging.markers import default_environment
from pip._vendor.packaging.requirements import Requirement
from pip._vendor.packaging.specifiers import SpecifierSet
from pip._vendor.packaging.utils import canonicalize_name

ROOT = Path(__file__).resolve().parent
WORK = Path(sys.argv[1]).resolve()
from frozen_inputs import PINS
from wheel_payload import verify_payload
OUT = WORK / "dependency-verification"
OUT.mkdir(exist_ok=False)


def require(ok, message):
    if not ok:
        raise ValueError(message)


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def save(name, value):
    path = OUT / name
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x") as handle:
        json.dump(value, handle, indent=2)
        handle.write("\n")


packages = {}
payloads = {}
scripts = {}
issues = []
status = "FAILED"
completed_packages = []
try:
    require(sys.version_info[:3] == (3, 12, 8) and pip.__version__ == "24.3.1", "fixed parser runtime")
    require(Path(sys.prefix) == WORK / "venv" and sys.prefix != sys.base_prefix, "isolated venv")
    versions = {canonicalize_name(name): item["version"] for name, item in PINS["packages"].items()}
    require(len(versions) == 53, "fixed package denominator")
    installed = {}
    for distribution in importlib.metadata.distributions():
        name = canonicalize_name(distribution.metadata["Name"])
        require(name not in installed, "duplicate installed distribution")
        installed[name] = distribution.version
    require(installed == versions, "actual installed distribution set")
    save("INSTALLED_DISTRIBUTIONS.json", installed)
    for name, pin in sorted(PINS["packages"].items()):
        wheel_path = WORK / "wheels" / pin["filename"]
        raw = wheel_path.read_bytes()
        require(identity(raw) == {key: pin[key] for key in ["bytes", "sha256"]}, "actual wheel: " + name)
        with zipfile.ZipFile(wheel_path) as archive:
            names = [entry.filename for entry in archive.infolist() if not entry.is_dir()]
            require(len(names) == len(set(names)), "duplicate wheel members")
            metadata_names = [entry for entry in names if entry.endswith(".dist-info/METADATA")]
            wheel_names = [entry for entry in names if entry.endswith(".dist-info/WHEEL")]
            record_names = [entry for entry in names if entry.endswith(".dist-info/RECORD")]
            require(len(metadata_names) == len(wheel_names) == len(record_names) == 1, "wheel metadata members")
            metadata_raw = archive.read(metadata_names[0])
            metadata = BytesParser().parsebytes(metadata_raw)
            wheel = BytesParser().parsebytes(archive.read(wheel_names[0]))
            require(canonicalize_name(metadata["Name"]) == name and metadata["Version"] == pin["version"],
                    "wheel internal name/version")
            require(SpecifierSet(metadata.get("Requires-Python", "")).contains("3.12.8"), "wheel Python requirement")
            scheme = {"true": "purelib", "false": "platlib"}.get(wheel["Root-Is-Purelib"])
            require(scheme is not None, "wheel installation scheme")
            requirements = metadata.get_all("Requires-Dist", [])
            packages[name] = {"wheel": identity(raw), "metadata": identity(metadata_raw),
                              "requires_python": metadata.get("Requires-Python"),
                              "requires_dist": requirements,
                              "release_requires_dist_identical": requirements == pin["requires_dist"]}
            for member in names:
                contents = archive.read(member)
                if member == record_names[0]:
                    continue
                installed_file, installed_bytes, transformation = verify_payload(
                    member, contents, scheme, sysconfig.get_paths(), sys.executable,
                    sys.getfilesystemencoding(), os.linesep)
                key = str(installed_file)
                require(key not in payloads, "overlapping wheel payload ownership")
                payloads[key] = {"package": name, "member": member, **identity(installed_bytes)}
                if transformation["scheme"] == "scripts":
                    retained = "installed-scripts/" + name + "/" + member
                    target = OUT / retained
                    target.parent.mkdir(parents=True, exist_ok=True)
                    with target.open("xb") as handle:
                        handle.write(installed_bytes)
                    scripts[member] = {"installed_path": key, "retained_as": retained,
                                       "original_wheel_member": identity(contents),
                                       "actual_installed_bytes": identity(installed_bytes),
                                       **transformation}
            save("packages/" + name + ".json", packages[name])
            completed_packages.append(name)
    environment = default_environment()
    active = {name: {""} for name in packages}
    active["fsspec"].add("http")
    changed = True
    while changed:
        changed = False
        for name, item in packages.items():
            for value in item["requires_dist"]:
                requirement = Requirement(value)
                require(requirement.url is None, "direct dependency URL")
                if requirement.marker and not any(
                    requirement.marker.evaluate({**environment, "extra": extra}) for extra in active[name]
                ):
                    continue
                child = canonicalize_name(requirement.name)
                require(child in active and requirement.specifier.contains(versions[child]),
                        "fixed wheel dependency closure: " + name + " requires " + value)
                old = len(active[child])
                active[child].update(requirement.extras)
                changed |= old != len(active[child])
    require(set(scripts) == {"dill-0.3.8.data/scripts/get_gprof", "dill-0.3.8.data/scripts/get_objgraph",
                             "dill-0.3.8.data/scripts/undill", "unidiff-0.7.5.data/scripts/unidiff"},
            "fixed original script payload set")
    save("INSTALLED_SCRIPTS.json", scripts)
    save("INSTALLED_PAYLOADS.json", payloads)
    save("ACTIVE_DEPENDENCIES.json", {"extras": {name: sorted(value) for name, value in active.items()},
                                     "marker_environment": environment})
    status = "FIXED_WHEEL_AND_INSTALLED_PAYLOADS_VERIFIED"
except Exception as error:
    issues.append({"error_type": type(error).__name__, "error": str(error)})
    with (OUT / "FAILURE.txt").open("x") as handle:
        handle.write(traceback.format_exc())
    print(traceback.format_exc())
finally:
    save("RESULT.json", {"status": status, "planned_packages": 53, "packages_verified": len(completed_packages),
                        "completed_packages": completed_packages,
                        "payload_files_verified": len(payloads), "issues": issues,
                        "script_payloads_verified": len(scripts),
                        "script_shebang_rewrites_verified": sum(item["shebang_rewritten"] for item in scripts.values()),
                        "scope": "Original fixed wheels and actual installed library/script bytes with the pinned pip shebang transform; generated entry-point wrappers and rewritten RECORD files are not payload-equivalence claims",
                        "official_generator_calls": 0, "task_executions": 0, "model_executions": 0,
                        "docker_executions": 0})
sys.exit(0 if status == "FIXED_WHEEL_AND_INSTALLED_PAYLOADS_VERIFIED" else 1)
