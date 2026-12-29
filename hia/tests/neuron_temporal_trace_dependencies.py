"""Normal locked Cargo dependencies for complete, unchanged original crate sources."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import stat
import tarfile
import tomllib

from neuron_temporal_trace_execution import command, identity, track

DIRECT = ("serde", "serde_json", "sha2", "ed25519-dalek")


def scalar(value):
    if isinstance(value, str):
        return json.dumps(value)
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, list):
        return "[" + ", ".join(scalar(item) for item in value) + "]"
    raise AssertionError(f"unexpected original dependency value: {value!r}")


def declaration(value, extra_features=()):
    value = {"version": value} if isinstance(value, str) else dict(value)
    features = list(value.get("features", []))
    features.extend(item for item in extra_features if item not in features)
    if features:
        value["features"] = features
    assert set(value) <= {"version", "features", "default-features"}
    return "{ " + ", ".join(f"{key} = {scalar(item)}" for key, item in value.items()) + " }"



def original_path_patches(document, reference_lock, originals, report):
    by_name = {}
    for package in reference_lock["package"]:
        by_name.setdefault(package["name"], []).append(package)
    todo = [p for name in DIRECT for p in by_name[name]]
    reachable = {}
    while todo:
        package = todo.pop()
        key = (package["name"], package["version"], package.get("source"))
        if key in reachable:
            continue
        reachable[key] = package
        for dependency in package.get("dependencies", []):
            parts = dependency.split(" (", 1)[0].split()
            selected = by_name[parts[0]]
            if len(parts) > 1:
                selected = [p for p in selected if p["version"] == parts[1]]
            assert selected, dependency
            todo.extend(selected)
    result = {}
    table = document.get("patch", {}).get("crates-io", {})
    root = (originals / "codex-rs").resolve(strict=True)
    for package in reachable.values():
        if package.get("source") is not None:
            continue
        name = package["name"]
        declaration = table[name]
        assert set(declaration) == {"path"}, (name, declaration)
        directory = (root / declaration["path"]).resolve(strict=True)
        assert directory.is_relative_to(root) and directory != root
        manifest = tomllib.loads((directory / "Cargo.toml").read_text())
        assert manifest["package"]["name"] == name
        assert manifest["package"]["version"] == package["version"]
        files = []
        for path in sorted(directory.rglob("*")):
            assert not path.is_symlink(), path
            if path.is_file():
                files.append({"relative_path": path.relative_to(directory).as_posix(),
                              **track(report, path)})
        assert files
        result[name] = {"root": str(directory), "original_declaration": declaration,
                        "version": package["version"], "files": files}
    report["original_workspace_path_patches"] = result
    return result


def registry_custody(metadata, reference_lock, report, path_patches):
    packages = {p["id"]: p for p in metadata["packages"]}
    nodes = {n["id"]: n for n in metadata["resolve"]["nodes"]}
    root = metadata["resolve"]["root"]
    selected = set()
    todo = [root]
    while todo:
        current = todo.pop()
        if current in selected:
            continue
        selected.add(current)
        todo.extend(nodes[current]["dependencies"])
    expected = {
        (p["name"], p["version"], p.get("source")): p
        for p in reference_lock["package"]
    }
    rows = []
    for key in sorted(selected - {root}):
        package = packages[key]
        source = package.get("source")
        original = expected[(package["name"], package["version"], source)]
        directory = Path(package["manifest_path"]).parent.resolve(strict=True)
        if source is None:
            patch = path_patches[package["name"]]
            assert package["version"] == patch["version"]
            assert directory == Path(patch["root"])
            members = []
            for row in patch["files"]:
                actual = track(report, directory / row["relative_path"])
                assert all(actual[k] == row[k] for k in ("bytes", "sha256", "git_blob"))
                members.append({"relative_path": row["relative_path"], **actual})
            rows.append({"package_id": key, "name": package["name"],
                         "version": package["version"], "source": None,
                         "original_workspace_patch": patch["original_declaration"],
                         "features": sorted(nodes[key]["features"]), "files": members})
            continue
        assert source.startswith("registry+"), package["name"]
        checksum_path = directory / ".cargo-checksum.json"
        checksum = None
        if checksum_path.exists():
            assert not checksum_path.is_symlink()
            checksum = json.loads(checksum_path.read_bytes())
            assert checksum["package"] == original["checksum"]
            assert isinstance(checksum["files"], dict)
        archive = (directory.parents[2] / "cache" / directory.parent.name
                   / f"{package['name']}-{package['version']}.crate")
        archive_identity = track(report, archive)
        assert archive_identity["sha256"] == original["checksum"]
        packaged = {}
        with tarfile.open(archive, "r:gz") as source_archive:
            prefix = f"{package['name']}-{package['version']}"
            for member in source_archive.getmembers():
                relative = Path(member.name)
                assert not relative.is_absolute() and ".." not in relative.parts
                assert relative.parts[0] == prefix
                if member.isdir():
                    continue
                assert member.isfile() and len(relative.parts) > 1
                name = Path(*relative.parts[1:]).as_posix()
                assert name not in packaged
                raw = source_archive.extractfile(member).read()
                assert len(raw) == member.size
                packaged[name] = hashlib.sha256(raw).hexdigest()
        if checksum is not None:
            assert all(packaged.get(name) == digest
                       for name, digest in checksum["files"].items()), package["name"]
        members = []
        for relative, expected_sha in sorted(packaged.items()):
            rel = Path(relative)
            assert not rel.is_absolute() and ".." not in rel.parts
            actual = track(report, directory / rel)
            assert actual["sha256"] == expected_sha, (package["name"], relative)
            members.append({"relative_path": relative, **actual})
        checksum_metadata = track(report, checksum_path) if checksum is not None else None
        rows.append({
            "package_id": key, "name": package["name"], "version": package["version"],
            "source": source, "package_checksum": original["checksum"], "crate_archive": archive_identity,
            "cargo_optional_checksum_metadata": checksum_metadata,
            "features": sorted(nodes[key]["features"]), "files": members,
        })
    return rows


def prepare(originals, work, rustc, host, cargo, report):
    """Generate a real fixture lock from the real source lock, never hand-write it."""
    original_manifest = originals / "codex-rs/Cargo.toml"
    original_lock = originals / "codex-rs/Cargo.lock"
    document = tomllib.loads(original_manifest.read_text())
    workspace = document["workspace"]
    reference_lock = tomllib.loads(original_lock.read_text())
    path_patches = original_path_patches(document, reference_lock, originals, report)
    for path in (original_manifest, original_lock):
        track(report, path)
    fixture = work / "dependencies"
    fixture.mkdir()
    (fixture / "src").mkdir()
    manifest_text = (
        '[package]\nname = "hia-temporal-trace-dependency-custody"\n'
        'version = "0.0.0"\nedition = "2024"\n[workspace]\n'
        '[dependencies]\n'
    )
    for name in DIRECT:
        extras = ("derive",) if name == "serde" else ()
        manifest_text += f"{name} = {declaration(workspace['dependencies'][name], extras)}\n"
    manifest_text += (
        '\n[target.\'cfg(all(target_os = "linux", target_arch = "x86_64", '
        'target_env = "gnu"))\'.dependencies]\n'
        f"sha2 = {declaration(workspace['dependencies']['sha2'], ('asm',))}\n"
    )
    if path_patches:
        manifest_text += "\n[patch.crates-io]\n"
        for name, row in sorted(path_patches.items()):
            manifest_text += f"{name} = {{ path = {json.dumps(row['root'])} }}\n"
    (fixture / "Cargo.toml").write_text(manifest_text)
    (fixture / "src/lib.rs").write_text(
        "//! Dependency producer only; all owner source is compiled separately.\n"
    )
    shutil.copyfile(original_lock, fixture / "Cargo.lock")
    environment = dict(os.environ)
    environment.update({
        "RUSTC": str(rustc), "CARGO_NET_OFFLINE": "true",
        "CARGO_BUILD_JOBS": "2", "CARGO_INCREMENTAL": "0",
        "CARGO_PROFILE_DEV_DEBUG": "0",
    })
    for name in ("RUSTFLAGS", "CARGO_ENCODED_RUSTFLAGS", "RUSTC_WRAPPER",
                 "RUSTC_WORKSPACE_WRAPPER"):
        environment.pop(name, None)
    cargo = Path(cargo).resolve(strict=True)
    assert cargo.is_absolute()
    track(report, cargo)
    metadata_args = [
        cargo, "metadata", "--offline", "--format-version", "1",
        "--filter-platform", host, "--manifest-path", fixture / "Cargo.toml",
    ]
    generated = command(metadata_args, work, "dependency-normal-lock", report,
                        compile=True, environment=environment)
    metadata = json.loads(generated.read_bytes())
    actual_lock = tomllib.loads((fixture / "Cargo.lock").read_text())
    expected = {(p["name"], p["version"], p.get("source")): p
                for p in reference_lock["package"]}
    for package in actual_lock["package"]:
        if package["name"] == "hia-temporal-trace-dependency-custody":
            assert package["version"] == "0.0.0" and "source" not in package
            continue
        old = expected[(package["name"], package["version"], package.get("source"))]
        assert package.get("checksum") == old.get("checksum"), package["name"]
    lock_before = identity(fixture / "Cargo.lock")
    locked = command([*metadata_args[:2], "--locked", *metadata_args[2:]], work,
                     "dependency-locked-metadata", report, compile=True,
                     environment=environment)
    assert json.loads(locked.read_bytes())["resolve"] == metadata["resolve"]
    assert identity(fixture / "Cargo.lock") == lock_before
    source_rows = registry_custody(metadata, reference_lock, report, path_patches)
    target = work / "dependency-target"
    build = command([
        cargo, "build", "--locked", "--offline", "--lib",
        "--manifest-path", fixture / "Cargo.toml", "--target-dir", target,
        "--message-format=json-render-diagnostics",
    ], work, "dependency-locked-build", report, compile=True, environment=environment)
    messages = [json.loads(line) for line in build.read_text().splitlines() if line.strip()]
    assert any(row.get("reason") == "build-finished" and row["success"] for row in messages)
    packages = {p["id"]: p for p in metadata["packages"]}
    roots = next(n for n in metadata["resolve"]["nodes"]
                 if n["id"] == metadata["resolve"]["root"])
    direct_ids = {packages[key]["name"]: key for key in roots["dependencies"]}
    assert set(DIRECT) <= set(direct_ids)
    destination = work / "dependency-custody"
    destination.mkdir()
    artifacts = []
    by_package = {}
    for message in messages:
        if message.get("reason") != "compiler-artifact":
            continue
        package_id = message["package_id"]
        if package_id == metadata["resolve"]["root"]:
            continue
        for filename in message["filenames"]:
            source = Path(filename)
            if source.suffix not in (".rlib", ".so", ".dylib", ".dll"):
                continue
            actual = track(report, source)
            copied = destination / source.name
            if copied.exists():
                assert copied.read_bytes() == source.read_bytes()
            else:
                shutil.copyfile(source, copied)
                os.chmod(copied, stat.S_IMODE(source.stat().st_mode))
            frozen = track(report, copied)
            assert frozen["sha256"] == actual["sha256"] and copied.stat().st_nlink == 1
            artifacts.append({
                "package_id": package_id, "target": message["target"],
                "source": actual, "frozen": frozen,
            })
            by_package.setdefault(package_id, []).append(copied)
    direct = {}
    for name in DIRECT:
        selected = [path for path in by_package[direct_ids[name]] if path.suffix == ".rlib"]
        assert len(selected) == 1, (name, selected)
        direct[name.replace("-", "_")] = selected[0]
    assert registry_custody(metadata, reference_lock, report, path_patches) == source_rows
    assert identity(fixture / "Cargo.lock") == lock_before
    for path in (fixture / "Cargo.toml", fixture / "Cargo.lock", fixture / "src/lib.rs"):
        track(report, path)
    custody = {
        "schema": "codex.hia.neuron-temporal-trace-dependency-custody.v1",
        "normal_cargo_lock": lock_before, "original_lock": identity(original_lock),
        "direct": {key: identity(value) for key, value in direct.items()},
        "registry_sources": source_rows, "artifacts": artifacts,
        "qualification_scope": "Real locked dependencies only; no owner test qualification.",
    }
    report["dependency_custody"] = custody
    (work / "dependency-custody.json").write_text(json.dumps(custody, indent=2) + "\n")
    return destination, direct
