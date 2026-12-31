"""Compile the exact 89c Rust arithmetic and projection block."""
import hashlib
import json
from pathlib import Path
import subprocess

HERE = Path(__file__).resolve().parent
FIXTURE = HERE / "fixtures/neuron_plasticity"
MARKERS = {
    "aggregate_eligibility": "fn aggregate_eligibility(",
    "dot_q24": "fn dot_q24(",
    "mul_q24": "fn mul_q24(",
    "round_q24": "fn round_q24(",
    "scale_toward_zero": "fn scale_toward_zero(",
}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def item(text, marker):
    start = text.index(marker)
    end = text.index("{", start) + 1
    depth = 1
    while depth:
        depth += (text[end] == "{") - (text[end] == "}")
        end += 1
    return text[start:end]


def source():
    raw = (FIXTURE / "plasticity.rs.txt").read_bytes()
    manifest = json.loads((FIXTURE / "manifest.json").read_text())
    blob = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
    assert (len(raw), sha(raw), blob) == (manifest["bytes"], manifest["sha256"], manifest["git_blob"])
    text = raw.decode()
    blocks = {name: item(text, marker) for name, marker in MARKERS.items()}
    begin = text.index("pub fn accumulate_plasticity(")
    blocks["projection"] = text[text.index("    let mut projection_count = 0_u32;"):
                                text.index("\n    let eligibility_digest = ", begin)]
    for name, block in blocks.items():
        assert {"bytes": len(block.encode()), "sha256": sha(block.encode())} == manifest["blocks"][name]
    step = text[begin:text.index("\n#[cfg(test)]", begin)].rstrip() + "\n"
    assert (FIXTURE / "original_step.rs").read_text() == step
    assert sha(step.encode()) == manifest["original_step_sha256"]
    constants = [line for line in text.splitlines()
                 if line.startswith(("const Q:", "const ELIGIBILITY_L1:", "const MAX_HISTORY:",
                                     "const MAX_ELIGIBILITY_DIMENSION:"))]
    assert len(constants) == 4
    error = item(text, "#[derive(Clone, Debug, Eq, PartialEq)]\npub enum PlasticityError")
    projection = """fn original_project(
    eligibility: &[i64], independent_modulator: &IndependentModulatorV1,
    parameter_groups: &[ParameterGroupMapV1], trust_region: PlasticityTrustRegionV1,
) -> Result<(Vec<ParameterGroupDeltaV1>, u32), PlasticityError> {
    let groups: Vec<_> = parameter_groups.iter().collect();
""" + blocks.pop("projection") + "\n    Ok((group_deltas, projection_count))\n}\n"
    return "\n\n".join(constants + [error, TYPES] + list(blocks.values()) + [projection, MAIN]), manifest


def compile_original(work, rustc, report):
    text, manifest = source()
    path = work / "neuron_plasticity_original.rs"
    path.write_text(text)
    binary = work / "neuron_plasticity_original"
    command = [str(rustc), "--edition=2024", "--crate-name", "neuron_plasticity_original",
               "-C", "opt-level=2", "-C", "overflow-checks=yes", str(path), "-o", str(binary)]
    with (work / "compile.stdout").open("xb") as out, (work / "compile.stderr").open("xb") as err:
        completed = subprocess.run(command, stdout=out, stderr=err, timeout=60)
    report["original_compilation"] = {
        "command": command, "returncode": completed.returncode,
        "source_sha256": sha(path.read_bytes()), "source_authority": manifest,
    }
    assert completed.returncode == 0, "frozen original Rust failed to compile"
    report["original_compilation"]["binary_sha256"] = sha(binary.read_bytes())
    return binary


TYPES = r'''
struct Digest32([u8; 32]);
impl Digest32 { fn is_zero(&self) -> bool { self.0 == [0; 32] } }
struct EligibilityTraceSampleV1 { checkpoint_digest: Digest32, eligibility_q24: Vec<i64> }
struct IndependentModulatorV1 { values_q24: Vec<i64> }
struct ParameterGroupMapV1 {
    group_id: u64, eligibility_projection_q24: Vec<i64>, modulator_projection_q24: Vec<i64>,
}
struct ParameterGroupDeltaV1 {
    group_id: u64, eligibility_q24: i64, modulator_q24: i64, delta_q24: i64,
}
struct PlasticityTrustRegionV1 {
    learning_rate_q24: i64, maximum_group_delta_q24: i64, maximum_global_l1_q24: i64,
}
'''

MAIN = r'''
use std::io::{self, BufRead};
struct Cursor { words: Vec<i64>, index: usize }
impl Cursor {
    fn next(&mut self) -> i64 { let value = self.words[self.index]; self.index += 1; value }
    fn size(&mut self) -> usize { usize::try_from(self.next()).unwrap() }
    fn row(&mut self, size: usize) -> Vec<i64> { (0..size).map(|_| self.next()).collect() }
}
fn main() {
    for line in io::stdin().lock().lines() {
        let line = line.unwrap();
        let mut input = Cursor {
            words: line.split_whitespace().map(|s| s.parse().unwrap()).collect(), index: 0,
        };
        let answer = match input.next() {
            1 => {
                let count = input.size();
                let history: Vec<_> = (0..count).map(|_| {
                    let digest = u8::try_from(input.next()).unwrap();
                    let size = input.size();
                    EligibilityTraceSampleV1 {
                        checkpoint_digest: Digest32([digest; 32]), eligibility_q24: input.row(size),
                    }
                }).collect();
                match aggregate_eligibility(&history) {
                    Ok(values) => [vec![0], values].concat(),
                    Err(error) => vec![match error {
                        PlasticityError::HistoryCountOutOfRange => 1,
                        PlasticityError::EligibilityDimensionOutOfRange => 2,
                        PlasticityError::EmptyCheckpointDigest => 3,
                        PlasticityError::EligibilityDimensionMismatch => 4,
                        PlasticityError::EligibilityNormExceeded => 5,
                        other => panic!("unexpected original error: {other:?}"),
                    }],
                }
            }
            2 => {
                let d = input.size(); let m = input.size(); let count = input.size();
                let trust = PlasticityTrustRegionV1 { learning_rate_q24: input.next(),
                    maximum_group_delta_q24: input.next(), maximum_global_l1_q24: input.next() };
                let eligibility = input.row(d);
                let modulator = IndependentModulatorV1 { values_q24: input.row(m) };
                let groups: Vec<_> = (0..count).map(|index| ParameterGroupMapV1 {
                    group_id: index as u64,
                    eligibility_projection_q24: input.row(d), modulator_projection_q24: input.row(m),
                }).collect();
                let (groups, count) = original_project(&eligibility, &modulator, &groups, trust).unwrap();
                let mut answer = vec![0, i64::from(count)];
                for group in groups {
                    answer.extend([group.eligibility_q24, group.modulator_q24, group.delta_q24]);
                }
                answer
            }
            3 => {
                let count = input.size(); let cap = input.next(); let values = input.row(count);
                let total = values.iter().map(|value| value.abs()).sum::<i64>();
                let projected = total > cap;
                let mut answer = vec![0, i64::from(projected)];
                for value in values {
                    answer.push(if projected { scale_toward_zero(value, cap, total).unwrap() } else { value });
                }
                answer
            }
            other => panic!("unknown probe operation: {other}"),
        };
        assert_eq!(input.index, input.words.len());
        println!("{answer:?}");
    }
}
'''
