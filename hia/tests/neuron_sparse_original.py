"""Build a source-bound oracle from the unchanged original sparse Q24 loop."""

import hashlib
import json
import os
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[2]
FIXTURES = Path(__file__).resolve().parent / "fixtures/neuron_sparse"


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
        blob = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
        require(len(raw) == row["bytes"] and blob == row["git_blob"]
                and sha(path) == row["sha256"], "frozen Neuron source changed")
        sources[row["fixture"]] = raw.decode()
        inputs[str(path)] = sha(path)
    return manifest, sources, inputs


RAW_HARNESS = r'''
use std::io::{Read, Write};
const Q: i64 = 1 << 24;
const H: i64 = 8 * Q;
const ELIGIBILITY_L1: i64 = 4 * Q;
struct Edge { source: usize, target: usize, weight_q24: i64 }
struct Config {
    width: usize, top_k: usize, temporal_decay_q24: i64,
    inhibition_gain_q24: i64, inhibition: Vec<Edge>, activity_decay_q24: i64,
    target_activity_q24: i64, threshold_rate_q24: i64,
    threshold_min_q24: i64, threshold_max_q24: i64, eligibility_decay_q24: i64,
}
struct Tick { drive_q24: Vec<i64>, prediction_q24: Vec<i64> }
#[derive(Default)]
struct State {
    temporal: Vec<i64>, activation: Vec<i64>, activity: Vec<i64>,
    threshold: Vec<i64>, eligibility: Vec<i64>,
}
fn calculate(config: &Config, input: &Tick, previous: Option<&State>)
    -> (State, u32, u32, i64)
{
    let mut next = State {
        temporal: vec![0; config.width], activation: vec![0; config.width],
        activity: vec![0; config.width], threshold: vec![0; config.width],
        eligibility: vec![0; config.width],
    };
__ORIGINAL_LOOP__
__ORIGINAL_ACTIVE_COUNT__
    let active_fraction_ppm = __ORIGINAL_FRACTION__;
    let prediction_error_q24 = __ORIGINAL_PREDICTION__;
    (next, projections, active_fraction_ppm, prediction_error_q24)
}
__ORIGINAL_MUL__
fn word(raw: &[u8], index: usize) -> u64 {
    u64::from_le_bytes(raw[index*8..index*8+8].try_into().unwrap())
}
fn append(raw: &mut Vec<u8>, value: u64) { raw.extend_from_slice(&value.to_le_bytes()); }
fn evaluate(raw: &[u8]) -> Vec<u8> {
    let width = word(raw, 1) as usize;
    let vector = |which: usize| (0..width).map(|i| word(raw, 13+which*width+i) as i64).collect();
    let edge_start = 13+7*width;
    let config = Config {
        width, top_k: word(raw, 2) as usize,
        temporal_decay_q24: word(raw, 5) as i64, inhibition_gain_q24: word(raw, 6) as i64,
        activity_decay_q24: word(raw, 7) as i64, target_activity_q24: word(raw, 8) as i64,
        threshold_rate_q24: word(raw, 9) as i64, eligibility_decay_q24: word(raw, 10) as i64,
        threshold_min_q24: word(raw, 11) as i64, threshold_max_q24: word(raw, 12) as i64,
        inhibition: (0..word(raw, 3) as usize).map(|i| Edge {
            source: word(raw, edge_start+3*i) as usize,
            target: word(raw, edge_start+3*i+1) as usize,
            weight_q24: word(raw, edge_start+3*i+2) as i64,
        }).collect(),
    };
    let input = Tick { drive_q24: vector(0), prediction_q24: vector(1) };
    let prior = State { temporal: vector(2), activation: vector(3),
        activity: vector(4), threshold: vector(5), eligibility: vector(6) };
    let (next, projections, fraction, prediction) = calculate(
        &config, &input, if word(raw, 4) == 1 { Some(&prior) } else { None });
    let mut output = Vec::new();
    for value in [1, width as u64, projections as u64, fraction as u64, prediction as u64] {
        append(&mut output, value);
    }
    for i in 0..width {
        for value in [next.temporal[i], next.activation[i], next.activity[i],
                      next.threshold[i], next.eligibility[i]] {
            append(&mut output, value as u64);
        }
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
    source = sources["sparse.rs.txt"]
    begin = source.index("    let mut inhibition = vec![0_i64; config.width];")
    end = source.index("    next.projection_count = projections;", begin)
    selection = source[begin:end]
    active_begin = source.index("    let active_count = ", end)
    active_end = source.index("\n", active_begin)
    fraction_begin = source.index("active_fraction_ppm: ", active_end) + len("active_fraction_ppm: ")
    fraction_end = source.index(",\n", fraction_begin)
    prediction_begin = source.index("prediction_error_q24: ", fraction_end) + len("prediction_error_q24: ")
    prediction_end = source.index(",\n        projection_count:", prediction_begin)
    mul_begin = source.index("fn mul(a: i64, b: i64) -> i64 {")
    mul_end = source.index("\n#[cfg(test)]", mul_begin)
    fragments = {
        "__ORIGINAL_LOOP__": selection,
        "__ORIGINAL_ACTIVE_COUNT__": source[active_begin:active_end],
        "__ORIGINAL_FRACTION__": source[fraction_begin:fraction_end],
        "__ORIGINAL_PREDICTION__": source[prediction_begin:prediction_end],
        "__ORIGINAL_MUL__": source[mul_begin:mul_end],
    }
    require("scores.sort_by" in selection and "i128::from(ELIGIBILITY_L1)" in selection,
            "original Neuron loop boundary changed")
    harness = RAW_HARNESS
    for marker, fragment in fragments.items():
        require(harness.count(marker) == 1, "ambiguous Neuron original marker")
        harness = harness.replace(marker, fragment)
    work.mkdir(parents=True, exist_ok=False)
    path, binary = work / "original.rs", work / "original"
    path.write_text(harness)
    rustc = os.environ.get("RUSTC", "rustc")
    command = [rustc, "--edition=2024", "-C", "overflow-checks=yes", str(path), "-o", str(binary)]
    result = subprocess.run(command, capture_output=True, timeout=120)
    (work / "compile.stdout").write_bytes(result.stdout)
    (work / "compile.stderr").write_bytes(result.stderr)
    require(result.returncode == 0, "original Neuron loop did not compile")
    inputs.update({str(path): sha(path), str(binary): sha(binary)})
    report["original"] = {
        "source_authority": manifest, "inputs": dict(inputs),
        "fragments": {name: hashlib.sha256(value.encode()).hexdigest()
                      for name, value in fragments.items()},
        "harness_sha256": sha(path), "binary_sha256": sha(binary),
        "compiler": subprocess.check_output([rustc, "--version"]).decode().strip(),
        "command": command,
        "scope": "Verbatim original complete sparse numerical successor, stable top-k, Q24 ties-even multiplication, L1 projection and original receipt metric expressions. Raw frame wrappers do not invent canonical primitives. Configuration/frontier errors and checkpoint/receipt digests require the separate complete typed consumer comparison.",
    }
    return binary, inputs
