"""Six complete-source temporal owners, using actual crates and real dependency custody."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import stat
import tomllib

import neuron_temporal_trace_dependencies as dependencies
from neuron_temporal_trace_execution import command, compiler, identity, track

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
FIXTURE = HERE / "fixtures/neuron_temporal_trace"
MANIFEST_SHA256 = "5f0ce80bbe23d139ebc4b7084b90e33859a8fed97e5e601de070b74549dda69f"
REVISION = "f7d5b6812f6352d71eb7e9fb9420356a25bba6ca"
TREE = "8aa7c99c9796573bbdc9956a82708999cf3f8d33"
CRATES = (
    ("codex-hepta-types", "hepta-types"),
    ("codex-hepta-cognitive-types", "hepta-cognitive-types"),
    ("codex-hepta-infer-core", "hepta-infer-core"),
    ("codex-hepta-neuron", "hepta-neuron"),
)
OWNER = "codex-rs/hepta-neuron/src/temporal_trace.rs"
BRIDGE = "codex-rs/utils/hia-native"


def original(report):
    path = FIXTURE / "manifest.json"
    raw = path.read_bytes()
    assert hashlib.sha256(raw).hexdigest() == MANIFEST_SHA256
    manifest = json.loads(raw)
    assert manifest["schema"] == "codex.hia.neuron-temporal-trace-original.v1"
    assert manifest["revision"] == REVISION and manifest["tree"] == TREE
    assert manifest["file_count"] == len(manifest["files"]) == 303
    track(report, path)
    for source_path, row in manifest["files"].items():
        fixture = ROOT / row["fixture_path"]
        actual = track(report, fixture)
        assert all(actual[key] == row[key] for key in ("bytes", "sha256", "git_blob")), source_path
    assert manifest["files"][OWNER]["bytes"] == 8718
    assert manifest["files"][OWNER]["sha256"] == (
        "c65f89f290b1c315075da7224cf06750b900194a9ef1c9cab90df209cb339a77")
    report["original_source_authority"] = manifest
    return manifest


def copy_source(source, destination, report):
    row = track(report, source)
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open("xb") as output:
        output.write(source.read_bytes())
    os.chmod(destination, stat.S_IMODE(source.stat().st_mode))
    actual = track(report, destination)
    assert actual["sha256"] == row["sha256"] and destination.stat().st_nlink == 1


def current_files(work, report):
    environment = dict(os.environ, GIT_NO_LAZY_FETCH="1", GIT_OPTIONAL_LOCKS="0")
    result = command([
        "/usr/bin/git", "-C", ROOT, "ls-tree", "-r", "-z", "HEAD", "--",
        *[f"codex-rs/{leaf}" for _, leaf in CRATES], BRIDGE,
    ], work, "current-real-source-tree", report, environment=environment)
    rows = {}
    for record in result.read_bytes().split(b"\0"):
        if not record:
            continue
        header, raw_path = record.split(b"\t", 1)
        mode, kind, oid = header.decode().split()
        relative = raw_path.decode()
        assert kind == "blob" and mode in ("100644", "100755")
        actual = track(report, ROOT / relative)
        assert actual["git_blob"] == oid, relative
        rows[relative] = actual
    report["current_compiled_source_tree"] = rows
    return rows


def materialize(work, manifest, current, report, *, owner=OWNER, driver_files=None):
    names = driver_files or (
        "neuron_temporal_trace_driver.rs.txt",
        "neuron_temporal_trace_root.rs.txt",
        "neuron_temporal_trace_main.rs.txt",
    )
    assert len(names) == 3 and len(set(names)) == 3
    assert owner in manifest["files"] and owner in current
    drivers = {leaf: (HERE / leaf).read_bytes() for leaf in names}
    for leaf in drivers:
        track(report, HERE / leaf)
    assert drivers[names[0]].startswith(b"\n// Test-only complete-object transport")
    roots = {}
    for version in ("original", "current-default", "current-native"):
        destination = work / version
        destination.mkdir()
        if version == "original":
            for relative, row in manifest["files"].items():
                copy_source(ROOT / row["fixture_path"], destination / relative, report)
        else:
            for relative in current:
                copy_source(ROOT / relative, destination / relative, report)
            for leaf in ("Cargo.toml", "Cargo.lock"):
                copy_source(ROOT / "codex-rs" / leaf,
                            destination / "codex-rs" / leaf, report)
        for relative, suffix in (
            (owner, drivers[names[0]]),
            ("codex-rs/hepta-neuron/src/lib.rs", drivers[names[1]]),
        ):
            path = destination / relative
            prefix = path.read_bytes()
            path.write_bytes(prefix + suffix)
            assert path.read_bytes()[:len(prefix)] == prefix
            assert path.read_bytes()[len(prefix):] == suffix
            # Generated files deliberately include only the exact appended child.
            # Replace the recorded generated copy identity after this local append.
            report["inputs"][str(path.resolve(strict=True))] = identity(path)["sha256"]
            report.setdefault("unchanged_source_prefixes", {}).setdefault(version, {})[relative] = {
                "bytes": len(prefix), "sha256": hashlib.sha256(prefix).hexdigest(),
                "appended_bytes": len(suffix), "appended_sha256": hashlib.sha256(suffix).hexdigest(),
                "generated": identity(path), "original_items_removed_or_rewritten": False,
            }
        main = destination / "oracle_main.rs"
        main.write_bytes(drivers[names[2]])
        track(report, main)
        roots[version] = destination
    return roots


def native_features(root):
    manifests = {
        name: tomllib.loads((root / "codex-rs" / leaf / "Cargo.toml").read_text())
        for name, leaf in CRATES
    }
    manifests["codex-utils-hia-native"] = tomllib.loads(
        (root / BRIDGE / "Cargo.toml").read_text())
    features = {name: set() for name in manifests}
    active = {name for name, _ in CRATES}
    pending = [("codex-hepta-neuron", "hia-native")]
    for name, manifest in manifests.items():
        if name in active and "default" in manifest.get("features", {}):
            pending.append((name, "default"))
    while pending:
        package, feature = pending.pop()
        if feature in features[package]:
            continue
        features[package].add(feature)
        active.add(package)
        for dependency in manifests[package].get("features", {})[feature]:
            if dependency.startswith("dep:"):
                name = dependency.removeprefix("dep:")
                assert name in manifests
                active.add(name)
                if "default" in manifests[name].get("features", {}):
                    pending.append((name, "default"))
            elif "/" in dependency:
                name, forwarded = dependency.split("/", 1)
                assert "?" not in name and name in manifests
                pending.append((name, forwarded))
            else:
                pending.append((package, dependency))
    assert "neuron-temporal-trace" in features["codex-utils-hia-native"]
    assert "hia-native" in features["codex-hepta-types"]
    assert "hia-native" not in features["codex-hepta-infer-core"]
    return manifests, features, active


def compile_versions(work, rustc, cargo, library_dir, report, *, owner=OWNER,
                     driver_files=None, module="neuron_temporal_trace",
                     native_main_flags=(), native_link_args=(), scope=None):
    rustc, host = compiler(rustc, work, report)
    manifest = original(report)
    current = current_files(work, report)
    baseline_workspace = tomllib.loads(
        (FIXTURE / "originals/codex-rs/Cargo.toml").read_text())["workspace"]
    current_workspace = tomllib.loads((ROOT / "codex-rs/Cargo.toml").read_text())["workspace"]
    for name in dependencies.DIRECT:
        assert baseline_workspace["dependencies"][name] == current_workspace["dependencies"][name]
    for _, leaf in CRATES:
        before = tomllib.loads((FIXTURE / "originals/codex-rs" / leaf / "Cargo.toml").read_text())
        after = tomllib.loads((ROOT / "codex-rs" / leaf / "Cargo.toml").read_text())
        for section in ("dependencies", "target"):
            if section == "target":
                assert before.get(section, {}) == after.get(section, {}), leaf
            else:
                old_external = {k: v for k, v in before.get(section, {}).items()
                                if k in dependencies.DIRECT}
                new_external = {k: v for k, v in after.get(section, {}).items()
                                if k in dependencies.DIRECT}
                assert old_external == new_external, leaf
    roots = materialize(work, manifest, current, report, owner=owner, driver_files=driver_files)
    dependency_dir, external = dependencies.prepare(
        FIXTURE / "originals", work, rustc, host, cargo, report)
    library_dir = Path(library_dir).resolve(strict=True)
    archives = sorted(library_dir.glob("libcodex_hia_*.a"))
    assert (library_dir / f"libcodex_hia_{module}.a") in archives
    for path in archives:
        track(report, path)
    native_link = [part for path in archives
                   for part in ("-l", "static=" + path.name[3:-2])]
    manifests, features, active = native_features(roots["current-native"])
    report["actual_native_feature_closure"] = {
        name: sorted(values) for name, values in features.items()
    }
    binaries = {}
    for profile, opt, checks in (("checked", "0", "yes"), ("optimized", "2", "no")):
        common = ["--edition=2024", "-C", f"opt-level={opt}",
                  "-C", f"overflow-checks={checks}", "-L", f"dependency={dependency_dir}"]
        for version, root in roots.items():
            native = version == "current-native"
            output = root / profile
            output.mkdir()
            compiled = dict(external)
            if native:
                bridge = output / "libcodex_utils_hia_native.rlib"
                source = root / BRIDGE / "src/lib.rs"
                argv = [rustc, *common, "--crate-name", "codex_utils_hia_native",
                        "--crate-type", "rlib", "-C", f"metadata=temporal_{version}_{profile}"]
                for feature in sorted(features["codex-utils-hia-native"]):
                    argv += ["--cfg", f'feature="{feature}"']
                command([*argv, source, "-o", bridge], work, f"bridge-{profile}", report,
                        compile=True)
                compiled["codex_utils_hia_native"] = bridge
                track(report, bridge)
            workspace = tomllib.loads((root / "codex-rs/Cargo.toml").read_text())["workspace"]
            for package, leaf in CRATES:
                crate = root / "codex-rs" / leaf
                metadata = tomllib.loads((crate / "Cargo.toml").read_text())
                assert metadata["package"]["name"] == package
                assert "build" not in metadata["package"] and not (crate / "build.rs").exists()
                library = metadata.get("lib", {})
                name = library.get("name", package.replace("-", "_"))
                target = output / f"lib{name}.rlib"
                argv = [rustc, *common, "--crate-name", name, "--crate-type", "rlib",
                        "-C", f"metadata=temporal_{version}_{profile}",
                        "-L", f"dependency={output}"]
                enabled = features[package] if native else (
                    {"default"} if "default" in metadata.get("features", {}) else set())
                for feature in sorted(enabled):
                    argv += ["--cfg", f'feature="{feature}"']
                for dependency, declaration in metadata.get("dependencies", {}).items():
                    if isinstance(declaration, dict) and declaration.get("optional"):
                        if not native or dependency not in active:
                            continue
                    key = dependency.replace("-", "_")
                    assert key in compiled, (package, dependency)
                    argv += ["--extern", f"{key}={compiled[key]}"]
                version_text = workspace["package"]["version"]
                semantic, _, pre = version_text.partition("-")
                major, minor, patch = semantic.split(".")
                environment = dict(os.environ)
                environment.update({
                    "CARGO_MANIFEST_DIR": str(crate), "CARGO_PKG_NAME": package,
                    "CARGO_PKG_VERSION": version_text,
                    "CARGO_PKG_VERSION_MAJOR": major, "CARGO_PKG_VERSION_MINOR": minor,
                    "CARGO_PKG_VERSION_PATCH": patch, "CARGO_PKG_VERSION_PRE": pre,
                })
                command([*argv, crate / library.get("path", "src/lib.rs"), "-o", target],
                        work, f"compile-{version}-{profile}-{name}", report,
                        compile=True, environment=environment)
                track(report, target)
                compiled[name] = target
            label = f"{version}-{profile}"
            binary = work / label
            argv = [rustc, *common, "--crate-name", label.replace("-", "_"),
                    "-L", f"dependency={output}", "--extern",
                    f"codex_hepta_neuron={compiled['codex_hepta_neuron']}",
                    root / "oracle_main.rs"]
            if native:
                argv += [*native_main_flags, "-L", f"native={library_dir}", *native_link,
                         *native_link_args]
            command([*argv, "-o", binary], work, f"link-{label}", report, compile=True)
            binaries[label] = binary
            report.setdefault("owner_binaries", {})[label] = track(report, binary)
    report["standalone_scope"] = scope or (
        "Whole actual TemporalTrace owner and actual full Types/CognitiveTypes/"
        "InferCore/Neuron crates, identical appended transport, two real Rust profiles. "
        "Current native uses its actual Cargo feature closure and real HIA archives. "
        "This additional differential gate does not replace original complete owner tests."
    )
    return binaries


def equal_files(expected, actual):
    offset = 0
    with expected.open("rb") as left, actual.open("rb") as right:
        while True:
            a, b = left.read(65_536), right.read(65_536)
            if a != b:
                first = next((i for i, pair in enumerate(zip(a, b)) if pair[0] != pair[1]),
                             min(len(a), len(b)))
                raise AssertionError(f"complete owner object differs at byte {offset + first}")
            if not a:
                return offset
            offset += len(a)
