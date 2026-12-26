"""Execute the frozen original Prompt selection loop and FixedQ32 implementation."""
from pathlib import Path
import hashlib
import subprocess

HERE = Path(__file__).resolve().parent
FIXTURE = HERE / "fixtures" / "prompt_portfolio_step"
REVISION = "9e8de9afcedf22bb1007bb6a8d541fbcb2c0a987"
FILES = {
    "optimizer.rs.txt": (11030, "9bcf90ff3c0a69de56c7772c32eba5b2ab9c910ac3108edf0688f3bce9b41b95"),
    "fixed.rs.txt": (5451, "f779edacd5aea64356628e9bb23d51ae13b0f163f0e1b211044b3a37a20cb3bc"),
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def frozen_source():
    values = {}
    for name, (size, wanted) in FILES.items():
        raw = (FIXTURE / name).read_bytes()
        require(len(raw) == size and hashlib.sha256(raw).hexdigest() == wanted,
                "complete original Prompt source: " + name)
        values[name] = raw
    return values


def selected_blocks(values):
    original = values["optimizer.rs.txt"]
    spans = {
        "disposition": (b"#[derive(Clone, Copy, Debug, Eq, PartialEq)]\npub enum CandidateDisposition", b"\n\n#[derive(Clone, Debug, Eq, PartialEq)]\npub struct CandidateDecision"),
        "decision": (b"#[derive(Clone, Debug, Eq, PartialEq)]\npub struct CandidateDecision", b"\n\n#[derive(Clone, Debug, Eq, PartialEq)]\npub struct PromptPortfolioReceipt"),
        "selection_loop": (b"    for candidate in &request.candidates {\n        let disposition = ", b"\n\n    let total_cost = request"),
        "factor_pair": (b"fn canonical_factor_pair(", b"\n\nfn disposition_code("),
        "disposition_code": (b"fn disposition_code(", b"\n\nfn push_id("),
    }
    blocks, records = {}, {}
    for name, (first, last) in spans.items():
        require(original.count(first) == 1, "unique original Rust block: " + name)
        start = original.index(first)
        end = original.index(last, start)
        block = original[start:end]
        blocks[name] = block.decode()
        records[name] = {"start_byte": start, "bytes": len(block),
                         "sha256": hashlib.sha256(block).hexdigest()}
    return blocks, records


PREFIX = r'''#![allow(dead_code)]
use std::collections::BTreeSet;
use std::io::{Read, Write};
#[path = "fixed-original.rs"] mod fixed;
use fixed::FixedQ32;
type StableId = u64;
#[derive(Debug)] enum Error { Arithmetic }
struct PromptCandidate {
    candidate_id: StableId, factor_id: StableId, admitted: bool, legal: bool,
    expected_gain: FixedQ32, cost: u64,
}
struct OptimizationRequest { candidates: Vec<PromptCandidate>, maximum_selected: usize }
'''

BEFORE_LOOP = r'''
fn original_step(w: &[u64; 13]) -> Result<[u64; 6], Error> {
    let request = OptimizationRequest {
        maximum_selected: usize::try_from(w[3]).unwrap(),
        candidates: vec![PromptCandidate { candidate_id: 2, factor_id: 1,
            admitted: w[8] == 1, legal: w[9] == 1,
            expected_gain: FixedQ32::from_raw(w[6] as i64), cost: w[7] }],
    };
    let conflicts = if w[10] == 1 { BTreeSet::from([(0, 1)]) } else { BTreeSet::new() };
    let substitutes = if w[11] == 1 { BTreeSet::from([(0, 1)]) } else { BTreeSet::new() };
    let mut selected = vec![0; usize::try_from(w[2]).unwrap()];
    // Graph membership is supplied to this pure boundary; this marker exercises
    // the original BTreeSet pair lookup independently of the selected count.
    let mut selected_factor_ids = BTreeSet::from([0]);
    let mut decisions = Vec::new();
    let mut remaining = w[1];
    let mut total_gain = FixedQ32::from_raw(w[4] as i64);
    let mut marginal_excluded_gain = FixedQ32::from_raw(w[5] as i64);
'''

AFTER_LOOP = r'''
    Ok([0, u64::from(disposition_code(decisions[0].disposition)), remaining,
        u64::try_from(selected.len()).unwrap(), total_gain.raw() as u64,
        marginal_excluded_gain.raw() as u64])
}
fn main() {
    let mut input = Vec::new();
    std::io::stdin().read_to_end(&mut input).unwrap();
    assert_eq!(input.len() % 104, 0);
    let mut output = std::io::BufWriter::new(std::io::stdout().lock());
    for raw in input.chunks_exact(104) {
        let w: [u64; 13] = std::array::from_fn(|i|
            u64::from_le_bytes(raw[i * 8..i * 8 + 8].try_into().unwrap()));
        assert!(w[0] == 1 && w[1] <= w[12] && w[12] <= 1_000_000
            && w[2] <= w[3] && w[3] > 0 && w[3] <= 128
            && (w[4] as i64) >= 0 && (w[5] as i64) >= 0 && w[7] > 0
            && w[8..12].iter().all(|value| *value <= 1));
        // The public optimizer returns Err before publishing a receipt. The ABI
        // represents that same error with its untouched input state.
        let result = original_step(&w).unwrap_or([1, 8, w[1], w[2], w[4], w[5]]);
        for word in result { output.write_all(&word.to_le_bytes()).unwrap(); }
        output.write_all(raw).unwrap();
    }
    output.flush().unwrap();
}
'''


def command(argv, work, label, report, stdin=None, timeout=120):
    row = {"label": label, "argv": [str(value) for value in argv], "timeout_seconds": timeout}
    report.setdefault("commands", []).append(row)
    result = subprocess.run(row["argv"], input=stdin, capture_output=True, cwd=work, timeout=timeout)
    for key, raw in (("stdout", result.stdout), ("stderr", result.stderr)):
        path = work / (label + "." + key)
        path.write_bytes(raw)
        row[key] = {"path": str(path), "bytes": len(raw), "sha256": digest(path)}
    row["returncode"] = result.returncode
    require(result.returncode == 0, "original Rust oracle command failed: " + label)
    return result.stdout


def evaluate(requests, work, report, rustc):
    originals = frozen_source()
    blocks, records = selected_blocks(originals)
    source = (PREFIX + blocks["disposition"] + "\n" + blocks["decision"] + "\n"
              + blocks["factor_pair"] + "\n" + blocks["disposition_code"] + "\n"
              + BEFORE_LOOP + blocks["selection_loop"] + AFTER_LOOP).encode()
    (work / "reference.rs").write_bytes(source)
    (work / "fixed-original.rs").write_bytes(originals["fixed.rs.txt"])
    rustc = Path(rustc).resolve(strict=True)
    version = command([rustc, "--version", "--verbose"], work, "rustc-version", report).decode()
    require(version.splitlines()[0].split()[1] == "1.96.0", "pinned independent Rust oracle version")
    sysroot = Path(command([rustc, "--print", "sysroot"], work, "rustc-sysroot", report).decode().strip())
    paths = {rustc, (sysroot / "bin/rustc").resolve(strict=True)}
    paths.update(path.resolve(strict=True) for pattern in ("*rustc_driver*", "*LLVM*")
                 for path in (sysroot / "lib").glob(pattern))
    require(any("rustc_driver" in str(path) for path in paths), "actual Rust driver library")
    tools = {str(path): digest(path) for path in paths}
    report.setdefault("inputs", {}).update(tools)
    report["original_reference"] = {"revision": REVISION, "files": FILES,
        "selected_original_blocks": records, "whole_original_fixed_module": True,
        "generated_harness_sha256": digest(work / "reference.rs"),
        "opaque_identifiers_represented_by": "u64 identifiers preserve exact BTreeSet equality and ordering",
        "original_selection_loop_bytes_preserved": True}
    raw = b"".join(requests)
    (work / "reference-input.bin").write_bytes(raw)
    results = []
    for name, opt, checks in (("checked", "0", "yes"), ("optimized", "2", "no")):
        binary = work / ("reference-" + name)
        command([rustc, "--edition=2024", "--crate-name", "prompt_portfolio_original",
                 "-C", "opt-level=" + opt, "-C", "overflow-checks=" + checks,
                 work / "reference.rs", "-o", binary], work, "compile-" + name, report)
        output = command([binary], work, "reference-" + name, report, stdin=raw)
        require(len(output) == len(requests) * 152, "complete original reference response")
        replies = [output[index * 152:(index + 1) * 152] for index in range(len(requests))]
        require(all(reply[48:] == request for request, reply in zip(requests, replies, strict=True)),
                "original reference binds every request")
        results.append(replies)
    require(results[0] == results[1], "checked and optimized original Rust loop agree")
    require(all(digest(path) == wanted for path, wanted in tools.items()), "original Rust tools unchanged")
    require(frozen_source() == originals, "original Prompt fixtures unchanged")
    report["reference_cases"] = len(requests)
    report["original_rust_oracle_executed"] = True
    return results[0]
