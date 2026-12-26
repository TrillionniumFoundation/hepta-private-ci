"""Compile the exact original numeric predicate and original dimension constants."""
import json
from pathlib import Path

from automation_interval_math_oracle import command, identity

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
MANIFEST = HERE / "fixtures/neuron_runtime_config/manifest.json"


def source():
    manifest = json.loads(MANIFEST.read_bytes())
    assert manifest["schema"] == "codex.hia.neuron-runtime-config-original.v1"
    assert manifest["revision"] == "71ffe9546a962211e400b0b66f8dffdfada5f4c9"
    blocks = {}
    for name, row in manifest["blocks"].items():
        path = ROOT / row["path"]
        actual = identity(path)
        assert all(actual[key] == row[key] for key in ("bytes", "sha256", "git_blob")), path
        assert row["byte_end"] - row["byte_start"] == row["bytes"]
        blocks[name] = path.read_text()
    generated = (PREFIX + blocks["constants"] + "\nimpl NeuronRuntimeConfigV1 {\n"
                 + "fn invalid(&self, native: &SparseConfig) -> bool {\n"
                 + blocks["numeric"] + "\n}\n}\n" + MAIN)
    return generated, manifest


def compile_originals(work, rustc, report):
    rustc = Path(rustc)
    assert rustc.is_absolute() and rustc.is_file(), "explicit Rust compiler required"
    generated, manifest = source()
    source_path = work / "original_oracle.rs"
    source_path.write_text(generated, encoding="utf-8")
    report["original_source"] = identity(source_path)
    report["original_source_authority"] = manifest
    version = command([rustc, "--version", "--verbose"], work, "rustc-version", report).read_text()
    assert version.splitlines()[0].split()[1] == "1.96.0", version
    sysroot_path = command([rustc, "--print", "sysroot"], work, "rustc-sysroot", report)
    sysroot = Path(sysroot_path.read_text().strip()).resolve(strict=True)
    paths = {rustc.resolve(strict=True), (sysroot / "bin/rustc").resolve(strict=True)}
    paths.update(p.resolve(strict=True) for p in (sysroot / "lib").glob("*rustc_driver*"))
    paths.update(p.resolve(strict=True) for p in (sysroot / "lib").glob("*LLVM*"))
    assert any("rustc_driver" in str(p) for p in paths)
    report["original_tool_inputs"] = {str(p): identity(p) for p in sorted(paths)}
    report["inputs"].update({str(p): identity(p)["sha256"] for p in paths})
    binaries = {}
    for name, opt, checks in [("checked", "0", "yes"), ("optimized", "2", "no")]:
        binary = work / f"original-{name}"
        command([rustc, "--edition=2024", "--crate-name", "neuron_runtime_config_original",
                 "-C", f"opt-level={opt}", "-C", f"overflow-checks={checks}",
                 source_path, "-o", binary], work, f"compile-{name}", report)
        binaries[name] = binary
        report["inputs"][str(binary)] = identity(binary)["sha256"]
    report["original_binaries"] = {name: identity(path) for name, path in binaries.items()}
    return binaries


PREFIX = r"""
use std::io::{self, Read, Write};

struct SparseConfig { width: usize }
struct NeuronResourceEnvelopeV1 {
    p95_latency_micros: u64,
    p99_latency_micros: u64,
    transient_allocation_bytes: u64,
    checkpoint_bytes: u64,
    write_amplification_ppm: u32,
}
struct NeuronRuntimeConfigV1 {
    state_width: usize,
    input_feature_dimension: usize,
    modulator_dimension: usize,
    resource_envelope: NeuronResourceEnvelopeV1,
}
"""

MAIN = r"""
fn main() {
    assert_eq!(usize::BITS, 64);
    let mut input = Vec::new();
    io::stdin().lock().read_to_end(&mut input).unwrap();
    assert_eq!(input.len() % 96, 0);
    let mut output = io::BufWriter::new(io::stdout().lock());
    for frame in input.chunks_exact(96) {
        let mut v = [0_u64; 12];
        for (word, bytes) in v.iter_mut().zip(frame.chunks_exact(8)) {
            *word = u64::from_le_bytes(bytes.try_into().unwrap());
        }
        assert_eq!(v[0], 1);
        assert_eq!(v[10..], [0, 0]);
        let native = SparseConfig { width: v[2].try_into().unwrap() };
        let config = NeuronRuntimeConfigV1 {
            state_width: v[1].try_into().unwrap(),
            input_feature_dimension: v[3].try_into().unwrap(),
            modulator_dimension: v[4].try_into().unwrap(),
            resource_envelope: NeuronResourceEnvelopeV1 {
                p95_latency_micros: v[5],
                p99_latency_micros: v[6],
                transient_allocation_bytes: v[7],
                checkpoint_bytes: v[8],
                write_amplification_ppm: v[9].try_into().unwrap(),
            },
        };
        let status = u64::from(config.invalid(&native));
        for word in [1, status, v[1], v[2], v[3], v[4], v[5], v[6],
                     v[7], v[8], v[9], 0, 0, 0, 0, 0] {
            output.write_all(&word.to_le_bytes()).unwrap();
        }
    }
    output.flush().unwrap();
}
"""
