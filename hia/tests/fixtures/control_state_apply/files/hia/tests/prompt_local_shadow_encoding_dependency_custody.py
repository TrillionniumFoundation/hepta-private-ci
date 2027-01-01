"""Admit one byte-bound dependency archive; never reuse original test outcomes."""
from pathlib import Path
import json
import shutil
import stat
import tomllib

from intuition_request_admission_dependencies import track
from prompt_local_shadow_encoding_dependencies import ORIGINAL_LOCK_AUTHORITIES

ENVIRONMENT = "HIA_PROMPT_LOCAL_SHADOW_SHA2_CUSTODY"
MANIFEST_SHA = "851b4d6fa90c4cdf7d32284db4b9b0cd5c6e05be3c48752139da4d60158cdb48"
REPORT_SHA = "48f2660aecac50340a77ad6a93616db19b0952b4e171f618ba7b6a171400adf4"
LOCK_SHA = "fcd12a45523ed451a8d7232f6f07efa3ea88c1fe0364e9870c2a903780c906dd"


def safe_file(root, relative):
    relative = Path(relative)
    if relative.is_absolute() or ".." in relative.parts or not relative.parts:
        raise ValueError("dependency custody path escapes its directory")
    path = root
    for component in relative.parts:
        path = path / component
        if path.is_symlink():
            raise ValueError("dependency custody links are not admitted")
    if not stat.S_ISREG(path.lstat().st_mode) or path.stat().st_nlink != 1:
        raise ValueError("dependency custody requires distinct regular files")
    return path


def toolchain_bytes(snapshot):
    root = snapshot["root"]
    def visit(value):
        if isinstance(value, dict):
            return {key: visit(item) for key, item in value.items()
                    if key not in ("path", "root", "standard_library_root",
                                   "mode", "standard_library_root_mode")}
        if isinstance(value, list):
            return [visit(item) for item in value]
        if isinstance(value, str) and value.startswith(root + "/"):
            return "<toolchain>/" + value[len(root) + 1:]
        return value
    return visit(snapshot)


def admit_sha2_custody(
    root, work, rustc, host, fixture, manifest, report, *, original_lock_sha256=LOCK_SHA,
):
    if root.is_symlink() or not root.is_dir():
        raise ValueError("explicit dependency custody directory is unavailable")
    root = root.resolve(strict=True)
    manifest_path = safe_file(root, "manifest.json")
    if track(report, manifest_path)["sha256"] != MANIFEST_SHA:
        raise ValueError("dependency custody manifest is not the reviewed archive")
    custody = json.loads(manifest_path.read_bytes())
    if (custody["schema"] != "hia.prompt-local-shadow-encoding.sha2-custody.v1"
            or custody["source_report_sha256"] != REPORT_SHA
            or custody["original_lock_sha256"] != LOCK_SHA
            or custody["source_commit"] != "59b4c63f96d139255a4322d86e709f39de8400a2"
            or custody["new_cargo_commands"] != 0
            or custody["native_qualification_transferred"] is not False
            or custody["original_execution_transferred"] is not False):
        raise ValueError("dependency custody authority differs")
    entries = custody["entries"]
    if len(entries) != 680:
        raise ValueError("dependency custody inventory differs")
    by_relative = {row["relative_path"]: row for row in entries}
    by_original = {row["original_path"]: row for row in entries}
    if len(by_relative) != len(entries) or len(by_original) != len(entries):
        raise ValueError("duplicate dependency custody path")
    actual_files = set()
    for path in root.rglob("*"):
        if path.is_symlink():
            raise ValueError("dependency custody contains a link")
        if path.is_file():
            actual_files.add(path.relative_to(root).as_posix())
        elif not path.is_dir():
            raise ValueError("dependency custody contains a special file")
    if actual_files != set(by_relative) | {"manifest.json"}:
        raise ValueError("dependency custody file set changed")
    for row in entries:
        track(report, safe_file(root, row["relative_path"]), row)
    source = json.loads(safe_file(root, "evidence/original-report.json").read_bytes())
    if (by_relative["evidence/original-report.json"]["sha256"] != REPORT_SHA
            or source["passed"] is not True or source["inputs_unchanged"] is not True
            or source["original_toolchain"]["unchanged"] is not True):
        raise ValueError("original dependency producing report is not admitted")
    for row in entries:
        if row["relative_path"] != "evidence/original-report.json":
            if source["inputs"].get(row["original_path"]) != row["sha256"]:
                raise ValueError("copied dependency input was not bound by the original report")
    lock_path = fixture / "original_Cargo.lock"
    lock = track(report, lock_path, manifest["original_cargo_lock"])
    producing_lock_path = safe_file(root, "evidence/original_Cargo.lock")
    producing_lock = track(report, producing_lock_path, by_relative["evidence/original_Cargo.lock"])
    if (original_lock_sha256 not in ORIGINAL_LOCK_AUTHORITIES
            or lock["sha256"] != original_lock_sha256
            or producing_lock["sha256"] != LOCK_SHA):
        raise ValueError("current and producing original locks differ")
    packages = {(row["name"], row["version"]): row["checksum"]
                for row in manifest["sha2_packages"]}
    if len(manifest["sha2_packages"]) != 10 or len(packages) != 10:
        raise ValueError("current original SHA-256 package inventory differs")
    original_packages = source["sha2_original_sources"]
    if len(original_packages) != 10 or {
        (row["name"], row["version"]): row["registry_checksum"] for row in original_packages
    } != packages:
        raise ValueError("producing SHA-256 package closure differs")
    current_locked = {(row["name"], row["version"]): row
                      for row in tomllib.loads(lock_path.read_text())["package"]}
    producing_locked = {(row["name"], row["version"]): row
                        for row in tomllib.loads(producing_lock_path.read_text())["package"]}
    for key, checksum in packages.items():
        current_package = current_locked.get(key)
        producing_package = producing_locked.get(key)
        if (current_package is None or current_package != producing_package
                or current_package.get("checksum") != checksum
                or current_package.get("source") != "registry+https://github.com/rust-lang/crates.io-index"):
            raise ValueError("complete original SHA-256 package rows differ across locks")
    for package in original_packages:
        archive_row = by_original[package["archive"]["path"]]
        if archive_row["sha256"] != package["registry_checksum"]:
            raise ValueError("original registry archive differs")
        prefix = package["source_directory"] + "/"
        vendor_entries = {
            path[len(prefix):]: row for path, row in by_original.items()
            if path.startswith(prefix)
        }
        checksum_row = vendor_entries[".cargo-checksum.json"]
        checksum = json.loads(safe_file(root, checksum_row["relative_path"]).read_bytes())
        source_files = {name: row for name, row in vendor_entries.items()
                        if name != ".cargo-checksum.json"}
        if (checksum["package"] != package["registry_checksum"]
                or checksum["files"] != {name: row["sha256"] for name, row in source_files.items()}
                or len(source_files) != package["file_count"]
                or sum(row["bytes"] for row in source_files.values()) != package["source_bytes"]):
            raise ValueError("complete original source package bytes differ")
    registry = "registry+https://github.com/rust-lang/crates.io-index"
    resolved = tomllib.loads(safe_file(root, "project/Cargo.lock").read_text())["package"]
    if {(row["name"], row["version"], row["checksum"], row["source"])
        for row in resolved if "source" in row} != {
        (name, version, checksum, registry) for (name, version), checksum in packages.items()
    }:
        raise ValueError("producing offline dependency resolution differs")
    project = tomllib.loads(safe_file(root, "project/Cargo.toml").read_text())
    if project["dependencies"] != {name: "=" + version for name, version in packages}:
        raise ValueError("producing direct dependency versions differ")
    before_path = safe_file(root, "evidence/toolchain-before.json")
    after_path = safe_file(root, "evidence/toolchain-after.json")
    before = json.loads(before_path.read_bytes())
    if before != json.loads(after_path.read_bytes()) or before["host"] != host:
        raise ValueError("producing compiler/standard-library custody differs")
    current_row = report["original_toolchain"]["before"]
    track(report, Path(current_row["path"]), current_row)
    current = json.loads(Path(current_row["path"]).read_bytes())
    if current["compiler"]["path"] != str(rustc) or toolchain_bytes(before) != toolchain_bytes(current):
        raise ValueError("compiler, runtime or complete standard-library bytes are incompatible")
    cargo = track(report, rustc.parent / "cargo")
    if cargo["sha256"] != source["inputs"].get(before["root"] + "/bin/cargo"):
        raise ValueError("original producing Cargo executable bytes differ")
    commands = source["dependency_commands"]
    original_project = by_relative["project/Cargo.toml"]["original_path"]
    original_target = str(Path(original_project).parent / "target")
    original_cargo = before["root"] + "/bin/cargo"
    expected_commands = [
        [original_cargo, "generate-lockfile", "--offline", "--manifest-path", original_project],
        [original_cargo, "build", "--frozen", "--offline", "--manifest-path", original_project,
         "--target", host, "--target-dir", original_target, "--jobs", "1", "--message-format=json"],
    ]
    if (len(commands) != 2 or [row["argv"] for row in commands] != expected_commands
            or any(row["returncode"] != 0 or row["status"] != "completed" for row in commands)):
        raise ValueError("original dependency producing command inventory differs")
    artifacts = source["sha2_dependency_artifacts"]
    artifact_by_name = {Path(row["path"]).name: row for row in artifacts}
    if len(artifacts) != 11 or len(artifact_by_name) != 11:
        raise ValueError("original compiled dependency inventory differs")
    stdout = by_original[commands[1]["stdout"]["path"]]
    produced = set()
    for line in safe_file(root, stdout["relative_path"]).read_text().splitlines():
        message = json.loads(line)
        if message.get("reason") != "compiler-artifact":
            continue
        package_manifest = Path(message["manifest_path"])
        if package_manifest == Path(original_project):
            continue
        if not package_manifest.is_relative_to(Path(original_project).parent / "vendor"):
            raise ValueError("producing Cargo used a source outside its frozen vendor tree")
        for filename in message["filenames"]:
            artifact = Path(filename)
            if artifact.suffix in (".rlib", ".a"):
                if not artifact.is_relative_to(original_target):
                    raise ValueError("producing artifact escaped its isolated target")
                produced.add(str(artifact))
    if produced != {row["path"] for row in artifacts}:
        raise ValueError("recorded libraries do not match original Cargo output")
    retained_entries = {Path(path).name: row for path, row in by_relative.items()
                        if path.startswith("closure/")}
    if set(retained_entries) != set(artifact_by_name):
        raise ValueError("copied closure differs from the original compiled set")
    closure = work / "original-dependency-closure"
    closure.mkdir()
    copied = []
    for name, row in sorted(retained_entries.items()):
        artifact = artifact_by_name[name]
        if any(row[field] != artifact[field] for field in ("bytes", "sha256")):
            raise ValueError("copied compiled library bytes differ")
        source_path = safe_file(root, row["relative_path"])
        target = closure / name
        shutil.copyfile(source_path, target)
        copied.append(track(report, target, artifact))
    sha2 = [closure / name for name in retained_entries
            if name.startswith("libsha2-") and name.endswith(".rlib")]
    if len(sha2) != 1:
        raise ValueError("the exact original SHA-256 rlib is missing or ambiguous")
    relocated_sources = []
    for package in original_packages:
        archive = by_original[package["archive"]["path"]]
        relocated_sources.append({
            **package,
            "archive": track(report, safe_file(root, archive["relative_path"]), archive),
            "source_directory": str(root / "vendor" / f"{package['name']}-{package['version']}"),
            "original_archive": package["archive"],
            "original_source_directory": package["source_directory"],
        })
    report.update(
        sha2_dependency_mode="verified-custody", sha2_dependency_commands=0,
        new_cargo_commands=0, sha2_stub_used=False, sha2_dependency_artifacts=copied,
        sha2_original_sources=relocated_sources,
        dependency_custody={
            "environment": ENVIRONMENT, "directory": str(root),
            "manifest": track(report, manifest_path),
            "source_report": track(report, safe_file(root, "evidence/original-report.json")),
            "entries": entries, "original_dependency_commands": commands,
            "current_original_lock": lock, "producing_original_lock": producing_lock,
            "original_lock_bytes_equal": lock["sha256"] == producing_lock["sha256"],
            "complete_original_package_rows_equal": True,
            "producing_toolchain": source["original_toolchain"],
            "current_toolchain": current_row, "compiler_and_standard_library_bytes_equal": True,
            "relocated_comparison_excludes": [
                "absolute paths", "file and directory permission modes",
            ],
            "both_complete_physical_toolchain_snapshots_retained": True,
            "system_sdk_and_linker_closure_fully_bound": False,
            "native_qualification_transferred": False,
            "original_execution_transferred": False,
        },
    )
    return sha2[0], closure
