"""Compile exact old/current owners around one lossless test-only driver."""
import hashlib
import json
from pathlib import Path

from automation_interval_math_oracle import command, identity

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
MANIFEST = HERE / "fixtures/fleet_lease/manifest.json"
MANIFEST_SHA256 = "6ee29a35ad35b73564c4fc5e893381a33bb25e9c2549dc62475d359b3b3c9350"
REVISION = "af251193763b37ded8d1fd8bf1383cc4ce09afd9"
TREE = "36436ffb2137a6cf7c4c33c40471c412a56de615"
ORIGINAL_BLOB = "52ed38e94b47eb60d310d6a483ef8ede7bea5310"
ORIGINAL_SHA256 = "86eb90a562d3996719b4309c70c13d9b09f0153c11c0088c7d14e9b5c2879467"
OWNER = "codex-rs/hepta-fleet/src/lease_ledger.rs"
BRIDGE = "codex-rs/utils/hia-native/src/lib.rs"


def track(report, path):
    path = Path(path).resolve(strict=True)
    row = identity(path)
    report["inputs"][str(path)] = row["sha256"]
    return row


def original(report):
    manifest_raw = MANIFEST.read_bytes()
    assert hashlib.sha256(manifest_raw).hexdigest() == MANIFEST_SHA256
    manifest = json.loads(manifest_raw)
    assert manifest["schema"] == "codex.hia.fleet-lease-original.v1"
    assert manifest["revision"] == REVISION and manifest["tree"] == TREE
    assert manifest["files"]["lease_ledger"]["git_blob"] == ORIGINAL_BLOB
    assert manifest["files"]["lease_ledger"]["sha256"] == ORIGINAL_SHA256
    for name, row in manifest["files"].items():
        actual = track(report, ROOT / row["fixture_path"])
        assert all(actual[key] == row[key] for key in ("bytes", "sha256", "git_blob")), name
        if name != "lease_ledger":
            current = ROOT / row["source_path"]
            track(report, current)
            assert current.read_bytes() == (ROOT / row["fixture_path"]).read_bytes(), name
    raw = (ROOT / manifest["files"]["lease_ledger"]["fixture_path"]).read_bytes()
    assert len(raw) == 12063 and hashlib.sha256(raw).hexdigest() == ORIGINAL_SHA256
    report["original_source_authority"] = manifest
    report["original_scaffolding"] = (
        "Complete byte-exact original owner file, with no removed derives, attributes, "
        "branches, types or method bodies. One identical binary I/O driver is appended "
        "to the original, current default and actual current native owner sources. "
        "Private state seeding is explicit test setup, not a production authority bypass. "
        "All result fields and the complete before/after BTreeMap objects are compared."
    )
    return raw


def compiler_identity(rustc, work, report):
    rustc = Path(rustc)
    assert rustc.is_absolute() and rustc.is_file()
    version = command([rustc, "--version", "--verbose"], work, "rustc-version", report).read_text()
    assert version.splitlines()[0].split()[1] == "1.96.0", version
    sysroot = Path(command([rustc, "--print", "sysroot"], work, "rustc-sysroot", report).read_text().strip())
    paths = {rustc.resolve(strict=True), (sysroot / "bin/rustc").resolve(strict=True)}
    paths.update(path.resolve(strict=True) for path in (sysroot / "lib").glob("*rustc_driver*"))
    paths.update(path.resolve(strict=True) for path in (sysroot / "lib").glob("*LLVM*"))
    assert any("rustc_driver" in str(path) for path in paths)
    report["original_tool_inputs"] = {str(path): track(report, path) for path in sorted(paths)}
    return rustc


def compile_versions(work, rustc, library_dir, report):
    """Compile complete real owner files, including the actual native adapter."""
    rustc = compiler_identity(rustc, work, report)
    old = original(report)
    current = (ROOT / OWNER).read_bytes()
    driver_path = HERE / "fleet_lease_driver.rs.txt"
    driver = driver_path.read_bytes()
    assert driver.startswith(b"\n// Test-only binary transport")
    for path in (MANIFEST, ROOT / OWNER, driver_path, ROOT / BRIDGE,
                 ROOT / "codex-rs/utils/hia-native/src/borrowed.rs",
                 ROOT / "codex-rs/utils/hia-native/src/fleet_lease.rs"):
        track(report, path)
    generated = work / "owner-sources"
    generated.mkdir()
    sources = {}
    for name, prefix in (("original", old), ("current-default", current),
                         ("current-native", current)):
        path = generated / (name.replace("-", "_") + ".rs")
        path.write_bytes(prefix + driver)
        actual = path.read_bytes()
        assert actual[:len(prefix)] == prefix and actual[len(prefix):] == driver
        sources[name] = path
        report.setdefault("owner_source_prefixes", {})[name] = {
            "prefix_bytes": len(prefix), "prefix_sha256": hashlib.sha256(prefix).hexdigest(),
            "driver_bytes": len(driver), "driver_sha256": hashlib.sha256(driver).hexdigest(),
            "generated": track(report, path), "owner_bytes_modified": False,
        }
    for leaf in ("lease_native.rs", "lease_native_wire.rs"):
        source = ROOT / "codex-rs/hepta-fleet/src" / leaf
        track(report, source)
        copied = generated / leaf
        copied.write_bytes(source.read_bytes())
        assert copied.read_bytes() == source.read_bytes()
        track(report, copied)
    library_dir = library_dir.resolve(strict=True)
    archive = library_dir / "libcodex_hia_fleet_lease.a"
    track(report, archive)
    binaries = {}
    for profile, opt, checks in (("checked", "0", "yes"), ("optimized", "2", "no")):
        flags = ["--edition=2024", "-C", f"opt-level={opt}",
                 "-C", f"overflow-checks={checks}"]
        bridge = work / f"libcodex_utils_hia_native_{profile}.rlib"
        command([rustc, *flags, "--crate-name", "codex_utils_hia_native",
                 "--crate-type", "rlib", "--cfg", 'feature="hia-native"',
                 "--cfg", 'feature="fleet-lease"', ROOT / BRIDGE, "-o", bridge],
                work, f"compile-bridge-{profile}", report)
        track(report, bridge)
        for version, path in sources.items():
            label = version + "-" + profile
            binary = work / label
            argv = [rustc, *flags, "--crate-name", "fleet_lease_" + label.replace("-", "_"), path]
            if version == "current-native":
                argv += ["--cfg", 'feature="hia-native"', "--extern",
                         f"codex_utils_hia_native={bridge}", "-L", f"native={library_dir}",
                         "-l", "static=codex_hia_fleet_lease"]
            command([*argv, "-o", binary], work, "compile-" + label, report)
            binaries[label] = binary
            report.setdefault("owner_binaries", {})[label] = track(report, binary)
    report["standalone_scope"] = (
        "The full original/default/native LeaseLedger, public resource methods and actual "
        "typed native adapter are executed. This is an additional differential ABI gate; "
        "the original Fleet crate and consumer tests remain separate required gates."
    )
    return binaries


def equal_files(expected, actual):
    """Compare every byte, not only digests, without retaining giant ledgers in memory."""
    offset = 0
    with expected.open("rb") as left, actual.open("rb") as right:
        while True:
            a, b = left.read(65_536), right.read(65_536)
            if a != b:
                mismatch = next((i for i, pair in enumerate(zip(a, b))
                                 if pair[0] != pair[1]), min(len(a), len(b)))
                raise AssertionError(f"complete owner result/state differs at byte {offset + mismatch}")
            if not a:
                return offset
            offset += len(a)
