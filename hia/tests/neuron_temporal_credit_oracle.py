"""Compile exact frozen 82-tree temporal arithmetic, not a reimplemented oracle."""
import hashlib
import json
from pathlib import Path
import subprocess

HERE = Path(__file__).resolve().parent
FIXTURE = HERE / "fixtures/neuron_temporal_credit"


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
    manifest = json.loads((FIXTURE / "manifest.json").read_text())
    for name, expected in manifest["files"].items():
        raw = (FIXTURE / name).read_bytes()
        actual = {"bytes": len(raw), "sha256": sha(raw),
                  "git_blob": hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()}
        assert actual == expected, ("frozen source changed", name)
    temporal = (FIXTURE / "temporal_credit.rs.txt").read_text()
    plasticity = (FIXTURE / "plasticity.rs.txt").read_text()
    original = temporal[temporal.index("fn valid_eligibility("):temporal.index("\n#[cfg(test)]")].rstrip() + "\n"
    assert original == (FIXTURE / "original_step.rs").read_text()
    names = ["validate_projection", "validate_trust_region", "dot_q24", "mul_q24", "round_q24",
             "scale_toward_zero", "group_map_digest", "push_id", "push_q24"]
    constants = [line for line in plasticity.splitlines() if line.startswith(
        ("const Q:", "const ELIGIBILITY_L1:", "const MAX_HISTORY:",
         "const MAX_ELIGIBILITY_DIMENSION:", "const MAX_MODULATORS:", "const MAX_GROUPS:"))]
    helpers = "\n".join(constants) + "\n\n" + "\n\n".join(item(plasticity, "fn " + name + "(")
                                                          for name in names) + "\n"
    assert helpers == (FIXTURE / "original_helpers.rs").read_text()
    begin = temporal.index("        let decay = decay_for_lag(lag)?;")
    end = temporal.index("\n    }\n\n    let unobserved", begin)
    finish_begin = temporal.index("    let mut projection_count = 0_u32;", end)
    finish_end = temporal.index("\n    let mut canonical = ", finish_begin)
    blocks = {"decay_power_q24": item(temporal, "fn decay_power_q24("),
              "feedback_step": temporal[begin:end],
              "final_projection": temporal[finish_begin:finish_end].rstrip()}
    blocks.update({name: item(plasticity, "fn " + name + "(")
                   for name in ["dot_q24", "mul_q24", "round_q24", "scale_toward_zero"]})
    for name, block in blocks.items():
        assert {"bytes": len(block.encode()), "sha256": sha(block.encode())} == manifest["blocks"][name]
    step = """fn original_step(
    action: &Action, item: &Feedback, groups: &[&ParameterGroupMapV1],
    contract: TemporalCreditContractV1, arm: TemporalCreditArmV1, lag: u64,
    mut sums: Vec<i128>, decay_for_lag: impl Fn(u64) -> Result<i64, TemporalCreditError>,
) -> Result<(Vec<i128>, i64, i64), TemporalCreditError> {
""" + blocks.pop("feedback_step") + "\n    Ok((sums, decay, scalar_mean))\n}\n"
    final = """fn original_final(
    groups: &[&ParameterGroupMapV1], sums: Vec<i128>, contract: TemporalCreditContractV1,
) -> Result<(Vec<TemporalGroupDeltaV1>, u32, i64), TemporalCreditError> {
""" + blocks.pop("final_projection") + "\n    Ok((deltas, projection_count, l1))\n}\n"
    return "\n\n".join(["const Q: i64 = 1 << 24;", TYPES, *blocks.values(), step, final, MAIN]), manifest


def compile_original(work, rustc, report):
    text, manifest = source()
    path = work / "neuron_temporal_credit_original.rs"
    path.write_text(text)
    binary = work / "neuron_temporal_credit_original"
    command = [str(rustc), "--edition=2024", "--crate-name", "neuron_temporal_credit_original",
               "-C", "opt-level=2", "-C", "overflow-checks=yes", str(path), "-o", str(binary)]
    with (work / "compile.stdout").open("xb") as stdout, (work / "compile.stderr").open("xb") as stderr:
        result = subprocess.run(command, stdout=stdout, stderr=stderr, timeout=60)
    report["original_compilation"] = {"command": command, "returncode": result.returncode,
                                      "source_sha256": sha(path.read_bytes()), "source_authority": manifest}
    assert result.returncode == 0, "frozen original Rust did not compile"
    report["original_compilation"]["binary_sha256"] = sha(binary.read_bytes())
    return binary


TYPES = r'''
#[derive(Debug)]
enum PlasticityError { Arithmetic }
#[derive(Debug)]
enum TemporalCreditError { Arithmetic, Projection(PlasticityError) }
impl From<PlasticityError> for TemporalCreditError {
    fn from(error: PlasticityError) -> Self { Self::Projection(error) }
}
struct Action { eligibility_q24: Vec<i64> }
struct Feedback { modulator_q24: Vec<i64> }
struct ParameterGroupMapV1 {
    group_id: u64, eligibility_projection_q24: Vec<i64>, modulator_projection_q24: Vec<i64>,
}
struct TemporalGroupDeltaV1 { group_id: u64, delta_q24: i64 }
#[derive(Clone, Copy)]
struct PlasticityTrustRegionV1 {
    learning_rate_q24: i64, maximum_group_delta_q24: i64, maximum_global_l1_q24: i64,
}
#[derive(Clone, Copy)]
struct TemporalCreditContractV1 { trust_region: PlasticityTrustRegionV1 }
#[derive(Clone, Copy)]
enum TemporalCreditArmV1 { Routed, Shuffled, Scalar, NoEligibility }
'''

MAIN = r'''
use std::io::{self, BufRead};
struct Cursor { words: Vec<u64>, index: usize }
impl Cursor {
    fn next(&mut self) -> u64 { let value = self.words[self.index]; self.index += 1; value }
    fn row(&mut self, size: usize) -> Vec<i64> {
        (0..size).map(|_| self.next() as i64).collect()
    }
}
fn main() {
    for line in io::stdin().lock().lines() {
        let line = line.unwrap();
        let mut input = Cursor {
            words: line.split_whitespace().map(|text| text.parse().unwrap()).collect(), index: 0,
        };
        let h: Vec<u64> = (0..16).map(|_| input.next()).collect();
        let g = usize::try_from(h[2]).unwrap();
        let d = usize::try_from(h[3]).unwrap();
        let m = usize::try_from(h[4]).unwrap();
        let contract = TemporalCreditContractV1 { trust_region: PlasticityTrustRegionV1 {
            learning_rate_q24: h[8] as i64, maximum_group_delta_q24: h[9] as i64,
            maximum_global_l1_q24: h[10] as i64,
        }};
        let answer: Vec<u64> = match h[1] {
            1 => {
                let action = Action { eligibility_q24: input.row(d) };
                let feedback = Feedback { modulator_q24: input.row(m) };
                let groups: Vec<_> = (0..g).map(|index| ParameterGroupMapV1 {
                    group_id: index as u64, eligibility_projection_q24: input.row(d),
                    modulator_projection_q24: input.row(m),
                }).collect();
                let refs: Vec<_> = groups.iter().collect();
                let sums = input.row(g).into_iter().map(i128::from).collect();
                let arm = match h[11] {
                    0 => TemporalCreditArmV1::Routed, 1 => TemporalCreditArmV1::Shuffled,
                    2 => TemporalCreditArmV1::Scalar, 3 => TemporalCreditArmV1::NoEligibility,
                    _ => panic!("unknown arm"),
                };
                let (sums, decay, mean) = original_step(
                    &action, &feedback, &refs, contract, arm, h[6], sums,
                    |lag| decay_power_q24(h[7] as i64, lag),
                ).unwrap();
                let mut answer = vec![1, 1, g as u64, h[5] + 1, decay as u64, mean as u64, 0, 0];
                answer.extend(sums.into_iter().map(|sum| i64::try_from(sum).unwrap() as u64));
                answer
            }
            2 => {
                let groups: Vec<_> = (0..g).map(|index| ParameterGroupMapV1 {
                    group_id: index as u64, eligibility_projection_q24: vec![],
                    modulator_projection_q24: vec![],
                }).collect();
                let refs: Vec<_> = groups.iter().collect();
                let sums = input.row(g).into_iter().map(i128::from).collect();
                let (deltas, projections, l1) = original_final(&refs, sums, contract).unwrap();
                let mut answer = vec![1, 2, g as u64, h[5], projections.into(), l1 as u64,
                                      u64::from(l1 > contract.trust_region.maximum_global_l1_q24), 0];
                answer.extend(deltas.into_iter().map(|row| row.delta_q24 as u64));
                answer
            }
            _ => panic!("unknown operation"),
        };
        assert_eq!(input.index, input.words.len());
        println!("{answer:?}");
    }
}
'''
