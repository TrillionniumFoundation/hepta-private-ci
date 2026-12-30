"""Admit and compile a complete, versioned Rust source without substituting math."""
import json
import sys
from pathlib import Path

from automation_interval_math_oracle import command, identity

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
FIXTURE = "hia/tests/fixtures/neuron_f32_q24_v1"
REVISION = "70fcd2631943096f75f7e0388c4d2092e4847205"
ORIGINALS = {
    "f32_q24_input.rs": (2511, "70d47500162cebde1918372647218ae0cc3c21e91bc0d45b37c7cf615295f629",
                         "410a45dec51eb9192cac6aacf07e664f9a0132fc"),
    "f32_q24_input_tests.rs": (3224, "64d557fffb5f2cfd6846b7409f16f625d1693c00ad10b9bfc7625d70f3998ecb",
                               "ee552ff56324f72b4e2c4ecff14573c3e9319a09"),
}
ROUTE = b'''#[cfg(feature = "hia-native")]
#[path = "f32_q24_input_native.rs"]
mod native;
#[cfg(feature = "hia-native")]
pub use native::f32_word_to_q24_v1;

'''
DEFAULT = b'#[cfg(not(feature = "hia-native"))]\n'
SIGNATURE = b'pub fn f32_word_to_q24_v1(bits: u32) -> Result<i64, F32Q24InputError> {'


def admit_source(root=ROOT):
    if sys.flags.optimize:
        raise RuntimeError("qualification requires unoptimized Python")
    manifest_path = root / FIXTURE / "manifest.json"
    manifest = json.loads(manifest_path.read_bytes())
    assert manifest["schema"] == "codex.hia.neuron-f32-q24-original.v1"
    assert manifest["revision"] == REVISION, "original source revision differs"
    assert set(manifest["files"]) == set(ORIGINALS), "original file inventory differs"
    inputs = {str(manifest_path): identity(manifest_path)}
    for name, (size, digest, blob) in ORIGINALS.items():
        expected = {"path": "codex-rs/hepta-neuron/src/" + name,
                    "fixture": FIXTURE + "/" + name + ".txt",
                    "bytes": size, "sha256": digest, "git_blob": blob}
        assert manifest["files"][name] == expected, "fixed original identity differs"
        frozen = root / expected["fixture"]
        actual = identity(frozen)
        assert (actual["bytes"], actual["sha256"], actual["git_blob"]) == (size, digest, blob)
        live = root / expected["path"]
        raw = live.read_bytes()
        if name == "f32_q24_input.rs":
            assert raw.count(ROUTE) == 1, "native route must occur exactly once"
            assert raw.count(DEFAULT + SIGNATURE) == 1, "original default body must remain gated"
            raw = raw.replace(ROUTE, b"", 1).replace(DEFAULT + SIGNATURE, SIGNATURE, 1)
        assert raw == frozen.read_bytes(), "complete original default source or tests changed"
        inputs[str(frozen)] = actual
        inputs[str(live)] = identity(live)
    return manifest, inputs


def compile_originals(work, rustc, report):
    rustc = Path(rustc)
    assert rustc.is_absolute() and rustc.is_file(), "explicit Rust compiler required"
    manifest, sources = admit_source()
    report["original_source_authority"] = manifest
    report["inputs"].update({path: row["sha256"] for path, row in sources.items()})
    version = command([rustc, "--version", "--verbose"], work, "rustc-version", report).read_text()
    assert version.splitlines()[0].split()[1] == "1.96.0", version
    path = command([rustc, "--print", "sysroot"], work, "rustc-sysroot", report)
    sysroot = Path(path.read_text().strip()).resolve(strict=True)
    tools = {rustc.resolve(strict=True), (sysroot / "bin/rustc").resolve(strict=True)}
    tools.update(p.resolve(strict=True) for p in (sysroot / "lib").glob("*rustc_driver*"))
    tools.update(p.resolve(strict=True) for p in (sysroot / "lib").glob("*LLVM*"))
    assert any("rustc_driver" in str(p) for p in tools), "actual Rust compiler driver missing"
    report["original_tool_inputs"] = {str(p): identity(p) for p in sorted(tools)}
    report["inputs"].update({str(p): row["sha256"] for p, row in report["original_tool_inputs"].items()})
    binaries = {}
    for name, opt, checks in [("checked", "0", "yes"), ("optimized", "2", "no")]:
        binary = work / f"original-{name}"
        command([rustc, "--edition=2024", "--crate-name", "neuron_f32_q24_original",
                 "-C", f"opt-level={opt}", "-C", f"overflow-checks={checks}",
                 HERE / "neuron_f32_q24_original.rs", "-o", binary], work, f"compile-{name}", report)
        binaries[name] = binary
        report["inputs"][str(binary)] = identity(binary)["sha256"]
    report["original_binaries"] = {name: identity(path) for name, path in binaries.items()}
    return binaries
