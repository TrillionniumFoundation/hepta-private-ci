"""Compile the retained NDU Pareto functions without translating their algorithm."""

import hashlib
import json
import os
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[2]
FIXTURES = Path(__file__).resolve().parent / "fixtures/ndu_pareto"


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def frozen_sources():
    manifest_path = FIXTURES / "original.json"
    manifest = json.loads(manifest_path.read_bytes())
    inputs = {str(path): sha(path) for path in (manifest_path, Path(__file__).resolve())}
    sources = {}
    for row in manifest["files"]:
        path = FIXTURES / row["fixture"]
        raw = path.read_bytes()
        identity = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
        require(len(raw) == row["bytes"] and identity == row["git_blob"]
                and sha(path) == row["sha256"], "frozen NDU source changed")
        sources[row["fixture"]] = raw.decode()
        inputs[str(path)] = sha(path)
    return manifest, sources, inputs


RAW_HARNESS = r'''
use std::collections::BTreeMap;
use std::io::{Read, Write};
type StableId = usize;
#[derive(Clone, Copy)]
struct FixedQ32(i64);
impl FixedQ32 { const ZERO: Self = Self(0); fn raw(self) -> i64 { self.0 } }
#[derive(Clone, Copy)]
enum AxisDirection { Maximize, Minimize }
#[derive(Clone)]
struct AxisValue { axis: StableId, value: FixedQ32 }
#[derive(Clone)]
struct CandidateUtility { candidate_id: usize, utility: Vec<AxisValue> }
__ORIGINAL_PARETO__
fn word(raw: &[u8], index: usize) -> u64 {
    u64::from_le_bytes(raw[index*8..index*8+8].try_into().unwrap())
}
fn append(raw: &mut Vec<u8>, value: u64) { raw.extend_from_slice(&value.to_le_bytes()); }
fn evaluate(raw: &[u8]) -> Vec<u8> {
    let n = word(raw, 1) as usize;
    let d = word(raw, 2) as usize;
    let dimensions: Vec<_> = (0..d).map(|i| (i, if word(raw, 3+i*2) == 0 {
        AxisDirection::Maximize
    } else { AxisDirection::Minimize })).collect();
    let tolerances = (0..d).map(|i| (i, FixedQ32(word(raw, 4+i*2) as i64))).collect();
    let rows: Vec<_> = (0..n).map(|i| CandidateUtility {
        candidate_id: i,
        utility: (0..d).map(|a| AxisValue {
            axis: a, value: FixedQ32(word(raw, 3+d*2+i*d+a) as i64)
        }).collect()
    }).collect();
    let selected = pareto_frontier(&rows, &dimensions, &tolerances);
    let mut output = Vec::new();
    append(&mut output, 1);
    append(&mut output, n as u64);
    for i in 0..n {
        append(&mut output, u64::from(selected.iter().any(|row| row.candidate_id == i)));
    }
    output
}
fn main() {
    let mut input = Vec::new();
    std::io::stdin().read_to_end(&mut input).unwrap();
    let mut at = 0;
    let mut output = Vec::new();
    while at < input.len() {
        let size = u64::from_le_bytes(input[at..at+8].try_into().unwrap()) as usize;
        at += 8;
        let reply = evaluate(&input[at..at+size]);
        at += size;
        append(&mut output, reply.len() as u64);
        output.extend_from_slice(&reply);
    }
    std::io::stdout().write_all(&output).unwrap();
}
'''


def build_original(work, report):
    manifest, sources, inputs = frozen_sources()
    scoring = sources["scoring.rs.txt"]
    first = scoring[scoring.index("pub(crate) fn pareto_frontier("):scoring.index("#[cfg(test)]")]
    second = scoring[scoring.index("fn axis_value("):scoring.index("pub(crate) fn score_frontier(")]
    selected = first + second
    require("i128::from(left_value.raw())" in selected
            and "left_raw > right_raw + tolerance_raw" in selected,
            "original NDU comparison boundary changed")
    work.mkdir(parents=True, exist_ok=False)
    path, binary = work / "original.rs", work / "original"
    path.write_text(RAW_HARNESS.replace("__ORIGINAL_PARETO__", selected))
    rustc = os.environ.get("RUSTC", "rustc")
    command = [rustc, "--edition=2024", "-C", "overflow-checks=yes", str(path), "-o", str(binary)]
    result = subprocess.run(command, capture_output=True, timeout=120)
    (work / "compile.stdout").write_bytes(result.stdout)
    (work / "compile.stderr").write_bytes(result.stderr)
    require(result.returncode == 0, "original NDU Pareto did not compile")
    inputs.update({str(path): sha(path), str(binary): sha(binary)})
    report["original"] = {
        "source_authority": manifest, "inputs": dict(inputs), "command": command,
        "function_sha256": hashlib.sha256(selected.encode()).hexdigest(),
        "harness_sha256": sha(path), "binary_sha256": sha(binary),
        "scope": "Verbatim original Pareto, dominates and axis lookup functions over ordinal identity wrappers. Full policy-bound receipt and error behavior is qualified separately by the typed original/current consumer.",
    }
    return binary, inputs
