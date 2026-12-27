"""Rebuild a v2 original oracle from the exact published output_distribution function."""
import hashlib
import json
from pathlib import Path

from automation_interval_math_oracle import command, identity

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
MANIFEST = HERE / "fixtures/intuition_distribution/manifest.json"


def source():
    manifest = json.loads(MANIFEST.read_bytes())
    assert manifest["schema"] == "codex.hia.intuition-distribution-original.v2"
    assert manifest["revision"] == "7c8e1aeb3776ea85225ebe31e2e0114f43bbe4ea"
    assert manifest["tree"] == "fc257ea1486d62500c6d3d96c8909d80024d9f11"
    originals = {}
    for row in manifest["files"]:
        relative = Path(row["path"])
        assert not relative.is_absolute() and ".." not in relative.parts
        path = (ROOT / relative).resolve(strict=True)
        assert path.is_relative_to(ROOT)
        actual = identity(path)
        assert all(actual[key] == row[key] for key in ("bytes", "sha256", "git_blob"))
        assert path.name not in originals
        originals[path.name] = path.read_bytes()
    binding = manifest["original_function"]
    calibrated = originals["original_calibrated.rs.txt"]
    assert hashlib.sha256(calibrated).hexdigest() == binding["sha256"]
    function = calibrated[binding["byte_start"]:binding["byte_end"]]
    assert function == originals["original_output_distribution.rs.txt"]
    assert len(function) == binding["block_bytes"] == 1961
    assert hashlib.sha256(function).hexdigest() == binding["block_sha256"]
    assert binding["block_sha256"] == "8764737acf5b5e4386dd01c0b125d4c9ebe545842932eacffbb857d22859789c"
    for key, filename in (
        ("original_propensity", "original_propensity.rs.txt"),
        ("original_decide", "original_decide_calibrated_with_routing.rs.txt"),
    ):
        row = manifest[key]
        assert calibrated[row["byte_start"]:row["byte_end"]] == originals[filename]
        assert hashlib.sha256(originals[filename]).hexdigest() == row["sha256"]
    prefix_row = manifest["unchanged_type_prefix_source"]
    prefix_source = (ROOT / prefix_row["path"]).read_bytes()
    assert hashlib.sha256(prefix_source).hexdigest() == prefix_row["sha256"]
    prefix = prefix_source[:prefix_row["prefix_bytes"]]
    assert len(prefix) == 27654 and b"fn select(" not in prefix
    assert hashlib.sha256(prefix).hexdigest() == prefix_row["prefix_sha256"]
    original = (prefix + originals["original_propensity.rs.txt"] + b"\n"
                + function + b"\n" + originals["oracle_evaluate.rs.txt"] + b"\n}\n")
    assert original == originals["original.rs.txt"], "derived original changed"
    return original + originals["oracle_main.rs.txt"], manifest


def compile_originals(work, rustc, report):
    rustc = Path(rustc)
    assert rustc.is_absolute() and rustc.is_file(), "explicit Rust compiler required"
    generated, manifest = source()
    source_path = work / "original_oracle.rs"
    source_path.write_bytes(generated)
    report["original_source"] = identity(source_path)
    report["inputs"][str(source_path)] = report["original_source"]["sha256"]
    report["original_source_authority"] = manifest
    report["original_scaffolding"] = manifest["derivation"]
    version = command([rustc, "--version", "--verbose"], work, "rustc-version", report).read_text()
    assert version.splitlines()[0].split()[1] == "1.96.0", version
    sysroot_path = command([rustc, "--print", "sysroot"], work, "rustc-sysroot", report)
    sysroot = Path(sysroot_path.read_text().strip()).resolve(strict=True)
    paths = {rustc.resolve(strict=True), (sysroot / "bin/rustc").resolve(strict=True)}
    paths.update(p.resolve(strict=True) for p in (sysroot / "lib").glob("*rustc_driver*"))
    paths.update(p.resolve(strict=True) for p in (sysroot / "lib").glob("*LLVM*"))
    assert any("rustc_driver" in str(path) for path in paths)
    report["original_tool_inputs"] = {str(path): identity(path) for path in sorted(paths)}
    report["inputs"].update({str(path): identity(path)["sha256"] for path in paths})
    binaries = {}
    for name, opt, checks in (("checked", "0", "yes"), ("optimized", "3", "no")):
        binary = work / f"original-{name}"
        debug = ["-C", "debuginfo=2"] if name == "checked" else []
        command([rustc, "--edition=2024", "--crate-name", "intuition_distribution_original_v2",
                 "-C", f"opt-level={opt}", *debug, "-C", f"overflow-checks={checks}",
                 source_path, "-o", binary], work, f"compile-{name}", report)
        binaries[name] = binary
        report["inputs"][str(binary)] = identity(binary)["sha256"]
    report["original_binaries"] = {name: identity(path) for name, path in binaries.items()}
    return binaries
