"""Compile the byte-exact original post-calibration Rust statements."""
import json
from pathlib import Path

from automation_interval_math_oracle import command, identity

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
MANIFEST = HERE / "fixtures/neuron_output_plan/manifest.json"


def source():
    manifest = json.loads(MANIFEST.read_bytes())
    assert manifest["schema"] == "codex.hia.neuron-output-plan-original.v1"
    assert manifest["revision"] == "00f93527219d52e2454b4d477b09a8e72c233ad9"
    assert manifest["source_git_blob"] == "c3e48797c098c0cfae913e13d009e6d46f3fb22a"
    assert manifest["source_sha256"] == "48dbb58c88153f7f1407a971f76e4015b593466816d8b9c33aa7e9710d9b413c"
    blocks = {}
    for name, row in manifest["blocks"].items():
        path = ROOT / row["path"]
        actual = identity(path)
        assert all(actual[key] == row[key] for key in ("bytes", "sha256", "git_blob")), path
        assert row["byte_end"] - row["byte_start"] == row["bytes"]
        blocks[name] = path.read_bytes()
    whole = blocks["complete_output"]
    assert identity(ROOT / manifest["blocks"]["complete_output"]["path"])["git_blob"] == manifest["source_git_blob"]
    row = manifest["blocks"]["plan"]
    assert whole[row["byte_start"]:row["byte_end"]] == blocks["plan"]
    generated = PREFIX + blocks["plan"].decode("utf-8") + SUFFIX + MAIN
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
        command([rustc, "--edition=2024", "--crate-name", "neuron_output_plan_original",
                 "-C", f"opt-level={opt}", "-C", f"overflow-checks={checks}",
                 source_path, "-o", binary], work, f"compile-{name}", report)
        binaries[name] = binary
        report["inputs"][str(binary)] = identity(binary)["sha256"]
    report["original_binaries"] = {name: identity(path) for name, path in binaries.items()}
    return binaries


PREFIX = r"""
use std::io::{self, Read, Write};

#[derive(Debug)]
enum NeuronRuntimeError { Arithmetic }
struct NeuronResourceEnvelopeV1 {
    p99_latency_micros: u64,
    transient_allocation_bytes: u64,
    checkpoint_bytes: u64,
    write_amplification_ppm: u32,
}
struct NeuronRuntimeConfigV1 {
    state_width: usize,
    resource_envelope: NeuronResourceEnvelopeV1,
}
struct NeuronModelOutputV1 { transient_allocation_bytes: u64 }
struct SparseCheckpoint { bytes: usize, activation: Vec<i64> }
impl SparseCheckpoint {
    fn bounded_encoded_bytes(&self) -> usize { self.bytes }
    fn activation_q24(&self) -> &[i64] { &self.activation }
}
fn original(
    config: &NeuronRuntimeConfigV1,
    model: &NeuronModelOutputV1,
    checkpoint: &SparseCheckpoint,
    execution_micros: u64,
    mut abstain: bool,
) -> Result<(u64,u32,bool,Vec<u32>), NeuronRuntimeError> {
"""

SUFFIX = r"""
    Ok((journal_bytes_written, write_amplification_ppm, abstain, active_indices))
}
"""

MAIN = r"""
fn word(frame: &[u8], index: usize) -> u64 {
    u64::from_le_bytes(frame[index*8..index*8+8].try_into().unwrap())
}
fn main() {
    assert_eq!(usize::BITS, 64);
    std::panic::set_hook(Box::new(|_| {}));
    let mut input = Vec::new();
    io::stdin().lock().read_to_end(&mut input).unwrap();
    let mut output = io::BufWriter::new(io::stdout().lock());
    let mut offset = 0_usize;
    while offset < input.len() {
        let length = word(&input[offset..], 0) as usize;
        offset += 8;
        let frame = &input[offset..offset+length];
        offset += length;
        let width = word(frame, 1) as usize;
        assert_eq!(word(frame, 0), 1);
        assert!((5..=256).contains(&width));
        assert_eq!(length, 128+8*width);
        assert!(word(frame, 8) <= u32::MAX as u64 && word(frame, 9) <= 1);
        assert!((10..16).all(|index| word(frame,index)==0));
        let config = NeuronRuntimeConfigV1 {
            state_width: width,
            resource_envelope: NeuronResourceEnvelopeV1 {
                p99_latency_micros: word(frame,5),
                transient_allocation_bytes: word(frame,6),
                checkpoint_bytes: word(frame,7),
                write_amplification_ppm: word(frame,8) as u32,
            },
        };
        let model = NeuronModelOutputV1 { transient_allocation_bytes: word(frame,4) };
        let checkpoint = SparseCheckpoint {
            bytes: word(frame,2) as usize,
            activation: frame[128..].chunks_exact(8)
                .map(|raw| i64::from_le_bytes(raw.try_into().unwrap())).collect(),
        };
        let result = std::panic::catch_unwind(|| original(
            &config,&model,&checkpoint,word(frame,3),word(frame,9)==1));
        let (status,journal,amplification,abstain,indices) = match result {
            Ok(Ok((journal, amplification, abstain, indices))) =>
                (0,journal,u64::from(amplification),u64::from(abstain),indices),
            Ok(Err(NeuronRuntimeError::Arithmetic)) => (1,0,0,0,Vec::new()),
            Err(payload) => {
                let message = payload.downcast_ref::<&str>().copied()
                    .or_else(|| payload.downcast_ref::<String>().map(String::as_str));
                assert_eq!(message, Some("attempt to divide by zero"));
                (2,0,0,0,Vec::new())
            }
        };
        let mut body = Vec::new();
        for value in [1,status,journal,amplification,abstain,indices.len() as u64,length as u64,0] {
            body.extend_from_slice(&value.to_le_bytes());
        }
        body.extend_from_slice(frame);
        for index in indices { body.extend_from_slice(&u64::from(index).to_le_bytes()); }
        output.write_all(&(body.len() as u64).to_le_bytes()).unwrap();
        output.write_all(&body).unwrap();
    }
    assert_eq!(offset, input.len());
    output.flush().unwrap();
}
"""
