"""Compile the frozen real-time Rust functions and exact original blend expression."""
import hashlib
import json
from pathlib import Path
import subprocess
from neuron_temporal_credit_oracle import item, source as check_temporal_original

HERE = Path(__file__).resolve().parent
FIXTURE = HERE / "fixtures/neuron_real_time_credit"
TEMPORAL = HERE / "fixtures/neuron_temporal_credit"


def meta(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
            "git_blob": hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()}


def source():
    manifest = json.loads((FIXTURE / "manifest.json").read_text())
    for name, expected in manifest["files"].items():
        assert meta((FIXTURE / name).read_bytes()) == expected, ("frozen original changed", name)
    assert meta((TEMPORAL / "manifest.json").read_bytes()) == manifest["shared_manifest"]
    check_temporal_original()
    original = (FIXTURE / "real_time_credit.rs.txt").read_text()
    for name, expected in manifest["functions"].items():
        assert meta(item(original, "pub fn " + name + "(").encode()) == expected
    functions = "\n\n".join(item(original, "pub fn " + name + "(")
                            for name in manifest["functions"]) + "\n"
    assert functions == (FIXTURE / "original_functions.rs").read_text()
    shared = (TEMPORAL / "plasticity.rs.txt").read_text()
    types = "\n\n".join(item(original, marker) for marker in [
        "pub struct RealTimeClockIdentityV1", "pub struct RealTimeClocksV1",
        "impl RealTimeClocksV1"])
    # Struct derives are deliberately emitted only as type scaffolding. Algorithm
    # bodies below are exact frozen source blocks, including all checked arithmetic.
    types = types.replace("pub struct ", "#[derive(Clone, Copy)]\npub struct ")
    scalar = "\n\n".join(item(original, "pub fn " + name + "(") for name in [
        "real_time_decay_q24", "discount_reward_q24", "respond_state_q24", "update_time_due"])
    helpers = "\n\n".join(item(shared, "fn " + name + "(") for name in ["mul_q24", "round_q24"])
    state = item(original, "pub fn respond_state_q24(")
    begin = state.index("    Ok(round_q24(")
    expression = state[begin:state.rfind("}")].rstrip()
    blend = """fn original_blend(previous_q24: i64, observed_q24: i64, rho: i64)
        -> Result<i64, Error> {\n""" + expression + "\n}\n"
    manifest = {**manifest, "blend_expression": meta(expression.encode()),
                "numeric_helpers": {name: meta(item(shared, "fn " + name + "(").encode())
                                    for name in ["mul_q24", "round_q24"]}}
    return "\n\n".join([TYPES, types, helpers, scalar, blend, MAIN]), manifest


def compile_original(work, rustc, report):
    text, authority = source()
    path = work / "real_time_original.rs"
    binary = work / "real_time_original"
    path.write_text(text)
    command = [str(rustc), "--edition=2024", "--crate-name", "real_time_original",
               "-C", "opt-level=2", "-C", "overflow-checks=yes", str(path), "-o", str(binary)]
    with (work / "compile.stdout").open("xb") as stdout, (work / "compile.stderr").open("xb") as stderr:
        result = subprocess.run(command, stdout=stdout, stderr=stderr, timeout=60)
    report["original_compilation"] = {
        "command": command, "returncode": result.returncode, "authority": authority,
        "source_sha256": meta(path.read_bytes())["sha256"]}
    assert result.returncode == 0, "original real-time Rust did not compile"
    report["original_compilation"]["binary_sha256"] = meta(binary.read_bytes())["sha256"]
    return binary


TYPES = r'''
const Q: i64 = 1 << 24;
#[derive(Clone, Copy)]
pub struct Digest32([u8; 32]);
impl Digest32 { fn is_zero(self) -> bool { self.0 == [0; 32] } }
#[derive(Debug)]
pub enum PlasticityError { Arithmetic }
#[derive(Debug)]
pub enum Error { InvalidContract, FeedbackBeforeAction, Projection(PlasticityError) }
impl From<PlasticityError> for Error {
    fn from(error: PlasticityError) -> Self { Self::Projection(error) }
}
'''

MAIN = r'''
use std::io::{self, BufRead};
fn clocks(interval: u64) -> RealTimeClocksV1 {
    RealTimeClocksV1 {
        identity: RealTimeClockIdentityV1 {
            owner_scope_digest: Digest32([1; 32]), clock_domain_digest: Digest32([2; 32]),
            boot_digest: Digest32([3; 32]),
        },
        reward_discount_tau_us: 1, state_response_tau_us: 1,
        parameter_update_interval_us: interval, eligibility_tau_us: 1,
    }
}
fn main() {
    for line in io::stdin().lock().lines() {
        let words: Vec<u64> = line.unwrap().split_whitespace().map(|s| s.parse().unwrap()).collect();
        assert_eq!(words.len(), 16);
        assert_eq!(words[0], 1);
        assert!(words[5..].iter().all(|value| *value == 0));
        let a = words[2]; let b = words[3]; let c = words[4];
        let value = match words[1] {
            3 => real_time_decay_q24(a, b).unwrap() as u64,
            4 => mul_q24(a as i64, b as i64).unwrap() as u64,
            5 => original_blend(a as i64, b as i64, c as i64).unwrap() as u64,
            6 => u64::from(update_time_due(clocks(b), 0, a).unwrap()),
            _ => panic!("unknown operation"),
        };
        println!("{:?}", [1, words[1], a, b, c, value, 0, 0]);
    }
}
'''
