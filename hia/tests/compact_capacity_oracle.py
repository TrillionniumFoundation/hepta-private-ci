"""Execute the Git-blob-bound original six-domain Rust capacity predicate."""
import json
from pathlib import Path
import re

from automation_interval_math_oracle import command, identity

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
MANIFEST = HERE / "fixtures/compact_capacity/manifest.json"
REVISION = "4d3be07f7b4241dbcc3347780c021406c9c520c5"
ORIGINAL_BLOB = "062a307e439f69f0fca88e943687c35d224e6d83"
ORIGINAL_SHA256 = "5539a77a75996805c287177423eed7980ce1ba8e4000bade8ca9ef17f2b09ed3"


def source():
    manifest = json.loads(MANIFEST.read_bytes())
    assert manifest["schema"] == "codex.hia.compact-capacity-original.v1"
    assert manifest["revision"] == REVISION
    assert manifest["tree"] == "43276fd8ad4a36ec35ccea1cc4ec1001e5d45a58"
    assert manifest["source"]["git_blob"] == ORIGINAL_BLOB
    assert manifest["source"]["sha256"] == ORIGINAL_SHA256
    original = ROOT / manifest["fixture_path"]
    section = ROOT / manifest["section_path"]
    for path, row in [(original, manifest["source"]), (section, manifest["section"])]:
        actual = identity(path)
        assert all(actual[key] == row[key] for key in ("bytes", "sha256", "git_blob")), path
    full = original.read_text()
    start = full.index(manifest["extraction"]["start"])
    end = full.index(manifest["extraction"]["end"], start)
    exact = full[start:end].rstrip() + "\n"
    assert section.read_text() == exact, "original capacity extraction differs"
    assert exact.count("thiserror::Error") == 1
    stripped = exact.replace(", thiserror::Error", "")
    stripped, count = re.subn(r"^    #\[error\([^\n]*\)\]\n", "", stripped, flags=re.MULTILINE)
    assert count == 6 and "#[error" not in stripped
    return "use std::io::{self, Read, Write};\n" + stripped + MAIN, manifest


def compile_originals(work, rustc, report):
    rustc = Path(rustc)
    assert rustc.is_absolute() and rustc.is_file()
    generated, manifest = source()
    path = work / "original_oracle.rs"
    path.write_text(generated)
    report["original_source_authority"] = manifest
    report["original_scaffolding"] = (
        "Byte-exact original constants, structs, enum variants and validate body. "
        "Only thiserror derive/error display annotations are removed for standalone rustc. "
        "The crate differential tests retain those annotations and compare exact error text. "
        "The driver adds binary input/output and lossless u64-to-usize conversion."
    )
    report["original_source"] = identity(path)
    report["inputs"][str(path)] = identity(path)["sha256"]
    version = command([rustc, "--version", "--verbose"], work, "rustc-version", report).read_text()
    assert version.splitlines()[0].split()[1] == "1.96.0", version
    sysroot = Path(command([rustc, "--print", "sysroot"], work, "rustc-sysroot", report).read_text().strip())
    paths = {rustc.resolve(strict=True), (sysroot / "bin/rustc").resolve(strict=True)}
    paths.update(p.resolve(strict=True) for p in (sysroot / "lib").glob("*rustc_driver*"))
    paths.update(p.resolve(strict=True) for p in (sysroot / "lib").glob("*LLVM*"))
    assert any("rustc_driver" in str(p) for p in paths)
    report["original_tool_inputs"] = {str(p): identity(p) for p in sorted(paths)}
    report["inputs"].update({str(p): identity(p)["sha256"] for p in paths})
    binaries = {}
    for name, opt, checks in (("checked", "0", "yes"), ("optimized", "2", "no")):
        binary = work / f"original-{name}"
        command([rustc, "--edition=2024", "--crate-name", "compact_capacity_original",
                 "-C", f"opt-level={opt}", "-C", f"overflow-checks={checks}",
                 path, "-o", binary], work, f"compile-{name}", report)
        binaries[name] = binary
        report["inputs"][str(binary)] = identity(binary)["sha256"]
    report["original_binaries"] = {name: identity(path) for name, path in binaries.items()}
    return binaries


MAIN = r"""
fn main() {
    assert_eq!(usize::BITS, 64, "the locked HIA target has a complete u64 usize domain");
    let mut input = Vec::new();
    io::stdin().lock().read_to_end(&mut input).unwrap();
    assert_eq!(input.len() % 64, 0);
    let mut output = io::BufWriter::new(io::stdout().lock());
    for frame in input.chunks_exact(64) {
        let mut words = [0_u64; 8];
        for (word, bytes) in words.iter_mut().zip(frame.chunks_exact(8)) {
            *word = u64::from_le_bytes(bytes.try_into().unwrap());
        }
        assert_eq!(words[0], 1);
        assert_eq!(words[7], 0);
        let usage = CompactionCapacityUsageV2 {
            semantic_payload_bytes: words[1].try_into().unwrap(),
            source_metadata_bytes: words[2].try_into().unwrap(),
            receipts_and_proof_bytes: words[3].try_into().unwrap(),
            archive_bytes: words[4].try_into().unwrap(),
            durable_transaction_bytes: words[5].try_into().unwrap(),
            transient_memory_bytes: words[6].try_into().unwrap(),
        };
        let status = match usage.validate() {
            Ok(()) => 0_u64,
            Err(CompactionCapacityViolationV2::SemanticPayload) => 1,
            Err(CompactionCapacityViolationV2::SourceMetadata) => 2,
            Err(CompactionCapacityViolationV2::ReceiptsAndProof) => 3,
            Err(CompactionCapacityViolationV2::Archive) => 4,
            Err(CompactionCapacityViolationV2::DurableTransaction) => 5,
            Err(CompactionCapacityViolationV2::TransientMemory) => 6,
        };
        output.write_all(&status.to_le_bytes()).unwrap();
    }
}
"""
