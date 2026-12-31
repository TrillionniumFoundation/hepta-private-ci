"""Compile the exact tick validator with explicit digest-matched raw scaffolding."""
import json
from pathlib import Path

from automation_interval_math_oracle import command, identity

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
MANIFEST = HERE / "fixtures/neuron_tick_input/manifest.json"

def source():
    manifest = json.loads(MANIFEST.read_bytes())
    assert manifest["schema"] == "codex.hia.neuron-tick-input-original.v1"
    assert manifest["revision"] == "818aee4efeea5acbdf187454897d24e2577e218b"
    blocks = {}
    for name, row in manifest["blocks"].items():
        path = ROOT / row["path"]
        actual = identity(path)
        assert all(actual[key] == row[key] for key in ("bytes", "sha256", "git_blob")), path
        assert row["byte_end"] - row["byte_start"] == row["bytes"]
        blocks[name] = path.read_text()
    original = "\n".join(blocks[name] for name in ["q24", "bound", "maximum_features", "input", "validator"])
    return PREFIX + original + MAIN, manifest

def compile_originals(work, rustc, report):
    rustc = Path(rustc)
    assert rustc.is_absolute() and rustc.is_file(), "explicit Rust compiler required"
    generated, manifest = source()
    source_path = work / "original_oracle.rs"
    source_path.write_text(generated, encoding="utf-8")
    report["original_source"] = identity(source_path)
    report["original_source_authority"] = manifest
    report["original_scaffolding"] = "Raw predicate only: canonical digest explicitly matched. Typed tests use real hashing and error priority. Actual original Vec lengths are instantiated up to 4096."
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
        command([rustc, "--edition=2024", "--crate-name", "neuron_tick_input_original",
                 "-C", f"opt-level={opt}", "-C", f"overflow-checks={checks}",
                 source_path, "-o", binary], work, f"compile-{name}", report)
        binaries[name] = binary
        report["inputs"][str(binary)] = identity(binary)["sha256"]
    report["original_binaries"] = {name: identity(path) for name, path in binaries.items()}
    return binaries

PREFIX = r"""
use std::io::{self, Read, Write};
type StableId = String;
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct Digest32(u8);
impl Digest32 { fn is_zero(self) -> bool { self.0 == 0 } }
#[derive(Debug)]
pub enum NeuronRuntimeError { InvalidInput, FeatureDigestMismatch }
fn canonical_feature_vector_digest_v1(_values: &[i64]) -> Digest32 { Digest32(1) }
"""

MAIN = r"""
fn main() {
    let mut input = Vec::new();
    io::stdin().lock().read_to_end(&mut input).unwrap();
    assert_eq!(input.len() % 4160, 0);
    let mut output = io::BufWriter::new(io::stdout().lock());
    for frame in input.chunks_exact(4160) {
        let mut v = [0_u64; 520];
        for (word, bytes) in v.iter_mut().zip(frame.chunks_exact(8)) {
            *word = u64::from_le_bytes(bytes.try_into().unwrap());
        }
        assert_eq!(v[0], 1);
        assert!(v[4..8].iter().all(|word| *word <= 1));
        let count: usize = v[3].try_into().unwrap();
        assert!(count <= 4096, "bounded original-vector fixture");
        let mut values = vec![0; count];
        for (value, word) in values.iter_mut().zip(&v[8..]) { *value = *word as i64; }
        let digest = |zero: u64| Digest32(if zero == 0 { 1 } else { 0 });
        let tick = NeuronTickInputV1 {
            tick_id: "tick.original".into(), subject_id: "subject.original".into(),
            logical_sequence: v[1], monotonic_time_micros: v[2],
            checkpoint_digest: digest(v[4]), input_feature_digest: Digest32(1),
            feature_vector_q24: values, objective_digest: digest(v[5]),
            ndu_snapshot_digest: digest(v[6]), body_generation: None,
            modulator_digest: Some(digest(v[7])),
        };
        let status = match validate_tick_input(&tick) {
            Ok(()) => 0,
            Err(NeuronRuntimeError::InvalidInput) => 1,
            error => panic!("digest-matched original fixture failed: {error:?}"),
        };
        for word in [1, status, v[1], v[2], v[3], v[4], v[5], v[6], v[7], 0, 0, 0] {
            output.write_all(&word.to_le_bytes()).unwrap();
        }
    }
    output.flush().unwrap();
}
"""
