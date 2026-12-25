"""Compile the exact baseline numeric block with only type and stream adapters."""
import json
from pathlib import Path

from automation_interval_math_oracle import command, identity

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
MANIFEST = HERE / "fixtures/neuron_interval_plan/manifest.json"


def source():
    manifest = json.loads(MANIFEST.read_bytes())
    assert manifest["schema"] == "codex.hia.neuron-interval-plan-original.v1"
    assert manifest["revision"] == "9f8d40f3f3ff8ddbf2cb6b804385a2169a6a315c"
    blocks = {}
    for name, row in manifest["blocks"].items():
        path = ROOT / row["path"]
        actual = identity(path)
        assert all(actual[key] == row[key] for key in ("bytes", "sha256", "git_blob")), path
        assert row["byte_end"] - row["byte_start"] == row["bytes"]
        blocks[name] = path.read_text()
    generated = PREFIX + blocks["numeric"] + "\n    Ok((elapsed, substep_micros, substeps))\n}\n" + MAIN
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
        command([rustc, "--edition=2024", "--crate-name", "neuron_interval_plan_original",
                 "-C", f"opt-level={opt}", "-C", f"overflow-checks={checks}",
                 source_path, "-o", binary], work, f"compile-{name}", report)
        binaries[name] = binary
        report["inputs"][str(binary)] = identity(binary)["sha256"]
    report["original_binaries"] = {name: identity(path) for name, path in binaries.items()}
    return binaries


PREFIX = r"""
use std::io::{self, Read, Write};

#[derive(Clone, Copy)]
enum HcsnIntegrationV1 {
    ValueKernel,
    PopulationGrid { step_micros: u64, max_substeps: u32 },
    PopulationAge { max_step_micros: u64, max_substeps: u32 },
}
struct HcsnTimeProfileV1 {
    maximum_gap_micros: u64,
    forecast_horizon_micros: u64,
    integration: HcsnIntegrationV1,
}
struct Previous { sequence: u64 }
#[derive(Debug)]
enum HcsnTimeError {
    Arithmetic,
    NonIncreasingTime,
    GapExceeded,
    GridMisaligned,
    SubstepLimit,
}
fn numeric(
    profile: &HcsnTimeProfileV1,
    previous: &Previous,
    start_micros: u64,
    end_micros: u64,
) -> Result<(u64, u64, u32), HcsnTimeError> {
"""

MAIN = r"""
fn main() {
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
        assert_eq!(v[9..], [0, 0, 0]);
        let integration = match v[1] {
            0 => HcsnIntegrationV1::ValueKernel,
            1 => HcsnIntegrationV1::PopulationGrid {
                step_micros: v[7], max_substeps: v[8].try_into().unwrap(),
            },
            2 => HcsnIntegrationV1::PopulationAge {
                max_step_micros: v[7], max_substeps: v[8].try_into().unwrap(),
            },
            _ => panic!("invalid test mode"),
        };
        let profile = HcsnTimeProfileV1 {
            maximum_gap_micros: v[5], forecast_horizon_micros: v[6], integration,
        };
        let previous = Previous { sequence: v[2] };
        let (status, elapsed, step, count) = match numeric(&profile, &previous, v[3], v[4]) {
            Ok((elapsed, step, count)) => (0_u64, elapsed, step, u64::from(count)),
            Err(error) => {
                let status = match error {
                    HcsnTimeError::Arithmetic => 1,
                    HcsnTimeError::NonIncreasingTime => 2,
                    HcsnTimeError::GapExceeded => 3,
                    HcsnTimeError::GridMisaligned => 4,
                    HcsnTimeError::SubstepLimit => 5,
                };
                (status, 0, 0, 0)
            }
        };
        for word in [1, status, elapsed, step, count,
                     v[1], v[2], v[3], v[4], v[5], v[6], v[7], v[8], 0, 0, 0] {
            output.write_all(&word.to_le_bytes()).unwrap();
        }
    }
    output.flush().unwrap();
}
"""
