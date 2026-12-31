"""Compile the frozen full calibration validator with fixed-width scaffolding."""
import json
from pathlib import Path

from automation_interval_math_oracle import command, identity

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
MANIFEST = HERE / "fixtures/neuron_calibration_profile/manifest.json"

def source():
    manifest = json.loads(MANIFEST.read_bytes())
    assert manifest["schema"] == "codex.hia.neuron-calibration-profile-original.v1"
    assert manifest["revision"] == "818aee4efeea5acbdf187454897d24e2577e218b"
    blocks = {}
    for name, row in manifest["blocks"].items():
        path = ROOT / row["path"]
        actual = identity(path)
        assert all(actual[key] == row[key] for key in ("bytes", "sha256", "git_blob")), path
        assert row["byte_end"] - row["byte_start"] == row["bytes"]
        blocks[name] = path.read_text()
    original = "\n".join(blocks[name] for name in ["q24", "maximum_error", "ppm", "profile", "impl"])
    return PREFIX + original + MAIN, manifest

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
        command([rustc, "--edition=2024", "--crate-name", "neuron_calibration_profile_original",
                 "-C", f"opt-level={opt}", "-C", f"overflow-checks={checks}",
                 source_path, "-o", binary], work, f"compile-{name}", report)
        binaries[name] = binary
        report["inputs"][str(binary)] = identity(binary)["sha256"]
    report["original_binaries"] = {name: identity(path) for name, path in binaries.items()}
    return binaries

PREFIX = r"""
use std::io::{self, Read, Write};
type Generation = u64;
#[derive(Clone, Debug, Eq, PartialEq)]
struct Digest32(u8);
impl Digest32 { fn is_zero(&self) -> bool { self.0 == 0 } }
#[derive(Debug)]
enum NeuronRuntimeError { EmptyDigest(&'static str), InvalidCalibration }
"""

MAIN = r"""
fn main() {
    let mut input = Vec::new();
    io::stdin().lock().read_to_end(&mut input).unwrap();
    assert_eq!(input.len() % 128, 0);
    let mut output = io::BufWriter::new(io::stdout().lock());
    for frame in input.chunks_exact(128) {
        let mut v = [0_u64; 16];
        for (word, bytes) in v.iter_mut().zip(frame.chunks_exact(8)) {
            *word = u64::from_le_bytes(bytes.try_into().unwrap());
        }
        assert_eq!(v[0], 1);
        assert_eq!(v[15], 0);
        let profile = NeuronCalibrationProfileV1 {
            calibration_artifact_digest: Digest32(1),
            ood_artifact_digest: Digest32(1),
            generation: v[1],
            valid_from_sequence: v[3],
            expires_after_sequence: v[4],
            zero_confidence_error_q24: v[5] as i64,
            maximum_in_domain_error_q24: v[6] as i64,
            minimum_confidence_ppm: v[7].try_into().unwrap(),
            maximum_ood_ppm: v[8].try_into().unwrap(),
            minimum_active_ppm: v[9].try_into().unwrap(),
            maximum_active_ppm: v[10].try_into().unwrap(),
            maximum_projection_count: 0,
            measured_ece_ppm: v[11].try_into().unwrap(),
            maximum_ece_ppm: v[12].try_into().unwrap(),
            measured_false_acceptance_ppm: v[13].try_into().unwrap(),
            maximum_false_acceptance_ppm: v[14].try_into().unwrap(),
        };
        let status = match profile.validate(v[2]) {
            Ok(()) => 0,
            Err(NeuronRuntimeError::InvalidCalibration) => 1,
            error => panic!("nonzero digest fixture failed: {error:?}"),
        };
        for word in [1, status, v[1], v[2], v[3], v[4], v[5], v[6], v[7], v[8],
                     v[9], v[10], v[11], v[12], v[13], v[14], 0, 0, 0, 0] {
            output.write_all(&word.to_le_bytes()).unwrap();
        }
    }
    output.flush().unwrap();
}
"""
