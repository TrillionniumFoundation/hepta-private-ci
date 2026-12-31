"""Compile retained original calculations; journal/clock tests are separate."""
import hashlib
import json
from pathlib import Path
import subprocess

FIXTURES = Path(__file__).resolve().parent / "fixtures"


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def source():
    raw = (FIXTURES / "supervisor_restart_original.rs").read_bytes()
    manifest = json.loads((FIXTURES / "supervisor_restart_original.manifest.json").read_bytes())
    assert (len(raw), digest(raw)) == (manifest["bytes"], manifest["sha256"])
    assert hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest() == manifest["git_blob"]
    text = raw.decode()
    start = text.index("fn validate_state(")
    end = text.index("\nfn claim_restart_at(", start)
    validation = text[start:end]
    start = text.index("    validate_state(&state, maximum_attempts, now_ms)?;")
    end = text.index("    state.pending = true;", start)
    claim = text[start:end]
    start = text.index("fn backoff_for(")
    end = text.index("\nfn read_restart_budget", start)
    backoff = text[start:end]
    for name, block in (("validate_state", validation), ("claim", claim), ("backoff", backoff)):
        assert {"bytes": len(block.encode()), "sha256": digest(block.encode())} == manifest["blocks"][name]
    generated = '''use std::io::{self, BufRead};
use std::time::Duration;
const RESTART_BUDGET_SCHEMA_VERSION: u32 = 1;
#[derive(Debug)]
enum RestartBudgetError { Invalid(String), Exhausted }
struct RestartBudgetState {
    schema_version: u32, window_started_unix_ms: u64, attempts: u32,
    pending: bool, next_eligible_unix_ms: u64,
}
struct RestartClaim { attempt: u32, backoff: Duration, window_started_unix_ms: u64 }
''' + validation + '''
fn original_claim(state: &mut RestartBudgetState, maximum_attempts: u32,
    now_ms: u64, window_ms: u64) -> Result<RestartClaim, RestartBudgetError> {
''' + claim + '''    Ok(RestartClaim { attempt: state.attempts, backoff: Duration::ZERO,
        window_started_unix_ms: state.window_started_unix_ms })
}
''' + backoff + MAIN
    return generated, manifest


def compile_original(work, rustc, report):
    text, manifest = source()
    path = work / "original_oracle.rs"
    path.write_text(text)
    binary = work / "original_oracle"
    command = [str(rustc), "--edition=2024", "--crate-name", "supervisor_restart_original",
               "-C", "opt-level=0", "-C", "debuginfo=2", str(path), "-o", str(binary)]
    with (work / "compile.stdout").open("xb") as out, (work / "compile.stderr").open("xb") as err:
        result = subprocess.run(command, stdout=out, stderr=err, timeout=60)
    report["original_compilation"] = {"command": command, "returncode": result.returncode,
        "source_sha256": digest(path.read_bytes()), "source_authority": manifest}
    assert result.returncode == 0, "original Rust calculator did not compile"
    report["original_compilation"]["binary_sha256"] = digest(binary.read_bytes())
    return binary


MAIN = '''
fn main() {
    for input in io::stdin().lock().lines() {
        let input = input.unwrap();
        let v: Vec<u64> = input.split_whitespace().map(|s| s.parse().unwrap()).collect();
        assert_eq!(v.len(), 9);
        let result = if v[0] == 1 {
            let mut state = RestartBudgetState { schema_version: v[1].try_into().unwrap(),
                window_started_unix_ms: v[2], attempts: v[3].try_into().unwrap(),
                pending: v[7] != 0, next_eligible_unix_ms: v[8] };
            match original_claim(&mut state, v[4].try_into().unwrap(), v[5], v[6]) {
                Ok(r) => [u64::from(state.pending), u64::from(r.attempt),
                    state.window_started_unix_ms, r.backoff.as_millis().try_into().unwrap()],
                Err(RestartBudgetError::Exhausted) => [4, 0, 0, 0],
                Err(RestartBudgetError::Invalid(e)) => {
                    let status = match e.as_str() {
                        "restart budget state is outside configured bounds" => 2,
                        "clock rollback cannot replenish restart budget" => 3,
                        other => panic!("unexpected original error: {other}"),
                    };
                    [status, 0, 0, 0]
                }
            }
        } else {
            assert_eq!(v[0], 2);
            match backoff_for(v[1].try_into().unwrap(), Duration::new(v[2], v[3].try_into().unwrap())) {
                Ok(r) => [0, r.as_secs(), u64::from(r.subsec_nanos()), 0],
                Err(RestartBudgetError::Invalid(e)) => {
                    assert_eq!(e, "restart backoff overflow"); [5, 0, 0, 0]
                }
                Err(other) => panic!("unexpected original error: {other:?}"),
            }
        };
        println!("{} {} {} {}", result[0], result[1], result[2], result[3]);
    }
}
'''
