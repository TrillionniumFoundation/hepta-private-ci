"""Build exact original sha2 bytes; reuse the original bounded process runner."""
from pathlib import Path
import json
import os
import shutil
import tomllib

from intuition_request_admission_dependencies import (
    command, track, unpack_original_archive,
)
REGISTRY = "registry+https://github.com/rust-lang/crates.io-index"
ORIGINAL_LOCK_SHA = "fcd12a45523ed451a8d7232f6f07efa3ea88c1fe0364e9870c2a903780c906dd"
# These complete lock identities are frozen source authorities, not caller-selected hashes.
ORIGINAL_LOCK_AUTHORITIES = (
    ORIGINAL_LOCK_SHA,
    "08d8983e32944b049c3f058fa6fe048a904a38146196fcb4cd6ad5ef0ba7d6e6",  # Control Finalize b65.
    "fdd8a153087ebb0ee3d8f6d8d4a9e7d4a27148c5a94cf4ba314e56823a6443e9",  # Control snapshot f006.
)
ORIGINAL_PACKAGES = {
    "sha2": "0.10.9", "cfg-if": "1.0.4", "cpufeatures": "0.2.17",
    "digest": "0.10.7", "crypto-common": "0.1.7", "block-buffer": "0.10.4",
    "generic-array": "0.14.7", "typenum": "1.20.0", "version_check": "0.9.5",
    "libc": "0.2.192",
}


def prepare_sha2(
    work, rustc, host, fixture, manifest, report, *, original_lock_sha256=ORIGINAL_LOCK_SHA,
):
    if original_lock_sha256 not in ORIGINAL_LOCK_AUTHORITIES:
        raise ValueError("original Cargo.lock authority was not reviewed")
    variable = "HIA_PROMPT_LOCAL_SHADOW_SHA2_CUSTODY"
    if variable in os.environ:
        if not os.environ[variable]:
            raise ValueError("an explicitly selected dependency custody directory is empty")
        from prompt_local_shadow_encoding_dependency_custody import admit_sha2_custody
        # A rejected explicit custody input never falls back to a Cargo build.
        return admit_sha2_custody(
            Path(os.environ[variable]), work, rustc, host, fixture, manifest, report,
            original_lock_sha256=original_lock_sha256,
        )
    result = build_sha2(
        work, rustc, host, fixture, manifest, report,
        original_lock_sha256=original_lock_sha256,
    )
    report["sha2_dependency_mode"] = "source-build"
    report["new_cargo_commands"] = 2
    return result


def build_sha2(
    work, rustc, host, fixture, manifest, report, *, original_lock_sha256=ORIGINAL_LOCK_SHA,
):
    """Two new Cargo commands; no original-oracle or native-library execution."""
    project = work / "sha2-project"
    project.mkdir()
    vendor = project / "vendor"
    vendor.mkdir()
    cargo_home = project / "cargo-home"
    cargo_home.mkdir()
    cargo = rustc.parent / "cargo"
    if not cargo.is_file() or cargo.is_symlink():
        raise ValueError("the actual compiler's Cargo executable is required")
    track(report, cargo)
    lock_path = fixture / "original_Cargo.lock"
    lock = track(report, lock_path, manifest["original_cargo_lock"])
    if (original_lock_sha256 not in ORIGINAL_LOCK_AUTHORITIES
            or lock["sha256"] != original_lock_sha256):
        raise ValueError("original Cargo.lock authority differs")
    report["sha2_original_lock_authority"] = lock
    locked = {(row["name"], row["version"]): row
              for row in tomllib.loads(lock_path.read_text())["package"]}
    packages = manifest["sha2_packages"]
    if (len(packages) != 10
            or {row["name"]: row["version"] for row in packages} != ORIGINAL_PACKAGES):
        raise ValueError("original sha2 source closure count differs")
    cache_root = Path(os.environ.get("CARGO_HOME", Path.home() / ".cargo"))
    packages_report = []
    for package in packages:
        key = package["name"], package["version"]
        if (locked[key].get("checksum") != package["checksum"]
                or locked[key].get("source") != REGISTRY):
            raise ValueError("dependency does not match the full original Cargo.lock")
        filename = f"{package['name']}-{package['version']}.crate"
        archives = sorted((cache_root / "registry/cache").glob(f"*/{filename}"))
        if len(archives) != 1 or archives[0].is_symlink():
            raise ValueError(f"exactly one cached original registry archive is required: {filename}")
        packages_report.append(unpack_original_archive(archives[0], package, vendor, report))
    report["sha2_original_sources"] = packages_report
    (project / ".cargo").mkdir()
    config = project / ".cargo/config.toml"
    config.write_text('[source.crates-io]\nreplace-with = "original-encoding-sources"\n'
                      '[source.original-encoding-sources]\ndirectory = '
                      + json.dumps(str(vendor)) + "\n")
    (project / "src").mkdir()
    source = project / "src/lib.rs"
    source.write_text("pub use sha2::{Digest, Sha256};\n")
    cargo_manifest = project / "Cargo.toml"
    cargo_manifest.write_text(
        '[package]\nname = "prompt-shadow-encoding-original-sha2"\nversion = "0.0.0"\n'
        'edition = "2024"\npublish = false\n[workspace]\n[dependencies]\n'
        + "".join(f'{p["name"]} = "={p["version"]}"\n' for p in packages)
        + '[profile.dev]\ndebug = 0\nincremental = false\n'
    )
    for path in (config, source, cargo_manifest):
        track(report, path)
    target = project / "target"
    environment = {"RUSTC": str(rustc), "CARGO_HOME": str(cargo_home),
                   "CARGO_BUILD_JOBS": "1", "CARGO_TARGET_DIR": str(target),
                   "PATH": str(rustc.parent) + os.pathsep + os.environ.get("PATH", "")}
    command([cargo, "generate-lockfile", "--offline", "--manifest-path", cargo_manifest],
            project, "01-offline-lock", report, group="dependency", environment=environment)
    new_lock = project / "Cargo.lock"
    resolved = tomllib.loads(new_lock.read_text())["package"]
    registry = [row for row in resolved if "source" in row]
    expected = {(p["name"], p["version"], p["checksum"], REGISTRY) for p in packages}
    if {(p["name"], p["version"], p["checksum"], p["source"]) for p in registry} != expected:
        raise ValueError("offline Cargo changed the original package closure")
    track(report, new_lock)
    messages = command(
        [cargo, "build", "--frozen", "--offline", "--manifest-path", cargo_manifest,
         "--target", host, "--target-dir", target, "--jobs", "1", "--message-format=json"],
        project, "02-frozen-build", report, group="dependency", environment=environment,
    )
    retained = {}
    for line in messages.read_text().splitlines():
        message = json.loads(line)
        if message.get("reason") != "compiler-artifact":
            continue
        package_manifest = Path(message["manifest_path"])
        if package_manifest == cargo_manifest:
            continue
        if not package_manifest.resolve().is_relative_to(vendor.resolve()):
            raise ValueError("Cargo built a dependency outside the verified original sources")
        for filename in message["filenames"]:
            path = Path(filename)
            if path.suffix not in (".rlib", ".a"):
                continue
            if not path.resolve().is_relative_to(target.resolve()):
                raise ValueError("dependency artifact is outside the isolated target")
            row = track(report, path)
            if path.name in retained and retained[path.name] != row:
                raise ValueError("ambiguous original dependency artifact")
            retained[path.name] = row
    sha2 = [row for name, row in retained.items()
            if name.startswith("libsha2-") and name.endswith(".rlib")]
    if len(sha2) != 1 or not retained:
        raise ValueError("the actual sha2 rlib or complete compiled closure is missing")
    closure = work / "original-dependency-closure"
    closure.mkdir()
    for name, row in sorted(retained.items()):
        shutil.copyfile(row["path"], closure / name)
        track(report, closure / name, row)
    report["sha2_dependency_artifacts"] = list(retained.values())
    report["sha2_dependency_commands"] = 2
    report["sha2_stub_used"] = False
    return closure / Path(sha2[0]["path"]).name, closure
