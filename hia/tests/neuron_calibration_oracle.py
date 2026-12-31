"""Compile the exact baseline calibrate function and PPM constant; frame results."""
import json
from pathlib import Path

from automation_interval_math_oracle import command, identity

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
MANIFEST = HERE / "fixtures/neuron_calibration/manifest.json"


def source():
    manifest = json.loads(MANIFEST.read_bytes())
    assert manifest["schema"] == "codex.hia.neuron-calibration-original.v1"
    assert manifest["revision"] == "34bf817281ced42092b1fefb937e715dd7d47fba"
    blocks = {}
    for name, row in manifest["blocks"].items():
        path = ROOT / row["path"]
        actual = identity(path)
        assert all(actual[key] == row[key] for key in ("bytes", "sha256", "git_blob")), path
        assert row["byte_end"] - row["byte_start"] == row["bytes"]
        blocks[name] = path.read_text()
    generated = PREFIX + blocks["constant"] + blocks["calibrate"] + MAIN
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
        command([rustc, "--edition=2024", "--crate-name", "neuron_calibration_original",
                 "-C", f"opt-level={opt}", "-C", f"overflow-checks={checks}",
                 source_path, "-o", binary], work, f"compile-{name}", report)
        binaries[name] = binary
        report["inputs"][str(binary)] = identity(binary)["sha256"]
    report["original_binaries"] = {name: identity(path) for name, path in binaries.items()}
    return binaries


PREFIX = r"""
use std::io::{self, Read, Write};

struct NeuronCalibrationProfileV1 {
    valid_from_sequence: u64,
    expires_after_sequence: u64,
    zero_confidence_error_q24: i64,
    maximum_in_domain_error_q24: i64,
    minimum_confidence_ppm: u32,
    maximum_ood_ppm: u32,
    minimum_active_ppm: u32,
    maximum_active_ppm: u32,
    maximum_projection_count: u32,
}
struct SparseSignalReceipt {
    prediction_error_q24: i64,
    active_fraction_ppm: u32,
    projection_count: u32,
}
#[derive(Debug)]
enum NeuronRuntimeError { Arithmetic }
"""

MAIN = r"""
fn main() {
    let mut input = Vec::new();
    io::stdin().lock().read_to_end(&mut input).unwrap();
    assert_eq!(input.len() % 128, 0);
    let hook = std::panic::take_hook();
    std::panic::set_hook(Box::new(|_| {}));
    let mut output = io::BufWriter::new(io::stdout().lock());
    for frame in input.chunks_exact(128) {
        let mut v = [0_u64; 16];
        for (word, bytes) in v.iter_mut().zip(frame.chunks_exact(8)) {
            *word = u64::from_le_bytes(bytes.try_into().unwrap());
        }
        assert_eq!(v[0], 1);
        assert_eq!(v[14..], [0, 0]);
        let profile = NeuronCalibrationProfileV1 {
            valid_from_sequence: v[2], expires_after_sequence: v[3],
            zero_confidence_error_q24: v[5] as i64,
            maximum_in_domain_error_q24: v[6] as i64,
            minimum_confidence_ppm: v[7].try_into().unwrap(),
            maximum_ood_ppm: v[8].try_into().unwrap(),
            minimum_active_ppm: v[9].try_into().unwrap(),
            maximum_active_ppm: v[10].try_into().unwrap(),
            maximum_projection_count: v[11].try_into().unwrap(),
        };
        let receipt = SparseSignalReceipt {
            prediction_error_q24: v[4] as i64,
            active_fraction_ppm: v[12].try_into().unwrap(),
            projection_count: v[13].try_into().unwrap(),
        };
        let result = std::panic::catch_unwind(|| calibrate(&profile, &receipt, v[1]));
        let (status, confidence, ood, abstain) = match result {
            Ok(Ok((confidence, ood, abstain))) =>
                (0_u64, u64::from(confidence), u64::from(ood), u64::from(abstain)),
            Ok(Err(NeuronRuntimeError::Arithmetic)) => (1, 0, 0, 0),
            Err(payload) => {
                let message = payload.downcast_ref::<&str>().copied()
                    .or_else(|| payload.downcast_ref::<String>().map(String::as_str));
                if message != Some("attempt to divide by zero") {
                    std::panic::resume_unwind(payload);
                }
                (2, 0, 0, 0)
            }
        };
        for word in [1, status, confidence, ood, abstain,
                     v[1], v[2], v[3], v[4], v[5], v[6], v[7],
                     v[8], v[9], v[10], v[11], v[12], v[13], 0, 0] {
            output.write_all(&word.to_le_bytes()).unwrap();
        }
    }
    output.flush().unwrap();
    std::panic::set_hook(hook);
}
"""
