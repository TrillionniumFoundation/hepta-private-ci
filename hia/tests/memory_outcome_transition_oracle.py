"""Build byte-identical frozen Memory outcome decisions without candidate code."""

import hashlib
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess

ROOT = Path(__file__).resolve().parents[2]
REVISION = "4333c769158e26eda1ceb34878e1c6b45758e59d"
TREE = "0ad3af6803814ab93581ad316c7ae0a0c62a2e5f"
SOURCE_PATH = "codex-rs/hepta-memory/src/local_lease_outbox.rs"
FIXTURE = "hia/tests/fixtures/memory_outcome_transition/local_lease_outbox.rs.txt"
SOURCE_SHA = "259da5a1511f832352a911c6e89e986574b7ab9afcc0921dc257c411ea47f75e"
SOURCE_BLOB = "d03eba4c798aca46e143877ec2888d616b86f0d7"
FRAGMENTS = {
    "state_enum": {
        "sha256": "dfd422337398cf52bb7db7afaab9fbf5ae9cd69989620ddf531b9187eafe2ef5",
        "bytes": 106,
        "start_line": 230,
        "end_line": 236
    },
    "state_impl": {
        "sha256": "ab19c285734915efb4e43fbb4bb2c2068dfe8164855baf70873eeea5890f5a9a",
        "bytes": 324,
        "start_line": 238,
        "end_line": 248
    },
    "transition": {
        "sha256": "aeefb05da6814a642790293113ae0d57ec2fed1bf054b6d642afdd7343ce5d55",
        "bytes": 2854,
        "start_line": 4219,
        "end_line": 4286
    },
    "corrupt": {
        "sha256": "71b0ce04c1356dcb1e5b1c9685d3afc86094082588ba3f713e4ca612f79a4f3c",
        "bytes": 118,
        "start_line": 5420,
        "end_line": 5422
    },
    "verify_event_chain": {
        "sha256": "5571264e81225a363afffd376f5b43162bb75f207aaf36167510806e412114ce",
        "bytes": 4422,
        "start_line": 4093,
        "end_line": 4203
    },
    "unresolved": {
        "sha256": "1948d79355295befb71db0eb22b2f30d5d530a09a20b4fc159cb2d555cb59b9e",
        "bytes": 1666,
        "start_line": 4310,
        "end_line": 4355
    },
    "current_outcome": {
        "sha256": "af5a0d885d20e473038e6cefd7c3e1fe5b811f5ff544f09c2eb1438ce2941aa0",
        "bytes": 1200,
        "start_line": 4779,
        "end_line": 4811
    }
}


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def file_digest(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def frozen_source():
    path = ROOT / FIXTURE
    manifest_path = ROOT / "hia/tests/fixtures/memory_outcome_transition/original.json"
    raw = path.read_bytes()
    manifest = json.loads(manifest_path.read_bytes())
    require(manifest["schema"] == "codex.hia.memory-outcome-original.v1"
            and manifest["revision"] == REVISION and manifest["tree"] == TREE,
            "original Memory outcome authority changed")
    require(manifest["files"] == [{
        "path": SOURCE_PATH, "fixture": FIXTURE, "git_blob": SOURCE_BLOB,
        "sha256": SOURCE_SHA, "bytes": 207567,
    }] and manifest["fragments"] == FRAGMENTS, "original Memory outcome inventory changed")
    require(len(raw) == 207567 and digest(raw) == SOURCE_SHA
            and hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest() == SOURCE_BLOB,
            "original Memory outcome bytes changed")
    step_path = ROOT / "hia/tests/fixtures/memory_outcome_transition/original_step.rs"
    require(step_path.read_text() == generated_step(raw.decode()),
            "typed frozen outcome fixture differs from the exact original fragments")
    return raw.decode(), manifest, {
        str(path): SOURCE_SHA, str(manifest_path): file_digest(manifest_path),
        str(step_path): file_digest(step_path),
    }


def selected_blocks(source):
    """Return the complete original function, state declarations and error wrapper."""
    markers = {
        "state_enum": ("pub enum LocalOutcomeState {", "\n\nimpl LocalOutcomeState {"),
        "state_impl": ("impl LocalOutcomeState {",
                       "\n\n#[derive(Clone, Debug, Eq, PartialEq)]\npub struct QueuedReceipt"),
        "transition": ("fn advance_outcome_state(", "\n\n/// Reject a normal release/rollback"),
        "corrupt": ("fn corrupt(message: impl Into<String>)",
                    "\n\n/// Reopen-time integrity verification"),
        "verify_event_chain": ("async fn verify_event_chain(",
                               "\n\npub(crate) async fn verify_event_chain_integrity("),
        "unresolved": ("fn ensure_no_unresolved_outcomes_except(",
                       "\n\nasync fn verify_outbox_chain("),
        "current_outcome": ("async fn current_outcome(", "\n\nasync fn next_event_sequence("),
    }
    blocks = {}
    for name, (start, end) in markers.items():
        require(source.count(start) == 1, "ambiguous frozen start: " + name)
        begin = source.index(start)
        finish = source.index(end, begin)
        block = source[begin:finish]
        actual = {
            "sha256": digest(block.encode()), "bytes": len(block.encode()),
            "start_line": source[:begin].count("\n") + 1,
            "end_line": source[:finish].count("\n") + 1,
        }
        require(actual == FRAGMENTS[name], "frozen fragment changed: " + name)
        blocks[name] = block
    return blocks


STEP_PRELUDE = "use std::collections::BTreeMap;\nuse std::collections::BTreeSet;\n\nuse codex_hepta_contracts::AgentId;\nuse codex_hepta_contracts::Sha256Digest;\nuse sqlx::Row;\nuse sqlx::Sqlite;\nuse sqlx::Transaction;\n\nuse crate::local_lease_outbox::active_lease_fences;\nuse crate::local_lease_outbox::checked_event_row;\nuse crate::local_lease_outbox::digest_from_row;\nuse crate::local_lease_outbox::event_digest;\nuse crate::local_lease_outbox::parse_agent;\nuse crate::local_lease_outbox::read_u64;\nuse crate::local_lease_outbox::validate_text;\nuse crate::local_lease_outbox::EventRow;\nuse crate::local_lease_outbox::GENESIS_EVENT_SHA256;\nuse crate::local_lease_outbox::MAX_EVENT_ROWS;\nuse crate::LocalLeaseOutboxError;\n\n#[derive(Clone, Copy, Debug, Eq, PartialEq)]\n"


def generated_step(source):
    blocks = selected_blocks(source)
    return STEP_PRELUDE + "\n\n".join(blocks[name] for name in (
        "state_enum", "state_impl", "transition", "corrupt",
        "verify_event_chain", "unresolved", "current_outcome",
    )) + "\n"


PRELUDE = r"""
use std::collections::{BTreeMap, BTreeSet};
use std::io::{Read, Write};

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum LocalLeaseOutboxError {
    Corrupt(String),
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
"""

EPILOGUE = r"""
fn decode_state(value: u64) -> LocalOutcomeState {
    match value {
        0 => LocalOutcomeState::Queued, 1 => LocalOutcomeState::Indeterminate,
        2 => LocalOutcomeState::Committed, 3 => LocalOutcomeState::Rejected,
        4 => LocalOutcomeState::RolledBack, _ => panic!("invalid state code"),
    }
}
fn state_code(value: LocalOutcomeState) -> u64 {
    match value {
        LocalOutcomeState::Queued => 0, LocalOutcomeState::Indeterminate => 1,
        LocalOutcomeState::Committed => 2, LocalOutcomeState::Rejected => 3,
        LocalOutcomeState::RolledBack => 4,
    }
}
fn observe(raw: &[u8]) -> Vec<u8> {
    assert_eq!(raw.len(), 40);
    let words: [u64; 5] = std::array::from_fn(|index| {
        u64::from_le_bytes(raw[index * 8..index * 8 + 8].try_into().unwrap())
    });
    assert!(words[0] == 1 && words[1] <= 1 && words[2] <= 4
            && words[3] <= 6 && words[4] <= 1);
    let key = "case";
    let kind = ["admitted", "indeterminate", "reconcile_committed", "reconcile_rejected",
                "reconcile_still_indeterminate", "rolled_back", "unknown"][words[3] as usize];
    let mut states = BTreeMap::from([("unrelated".into(), LocalOutcomeState::Rejected)]);
    if words[1] == 1 {
        states.insert(key.into(), decode_state(words[2]));
    }
    let mut seen = BTreeSet::from([("unrelated".into(), kind.into())]);
    if words[4] == 1 {
        seen.insert((key.into(), kind.into()));
    }
    let before_states = states.clone();
    let mut expected_seen = seen.clone();
    expected_seen.insert((key.into(), kind.into()));
    let result = advance_outcome_state(&mut states, &mut seen, key, kind);
    assert_eq!(seen, expected_seen, "seen_kinds insertion is retained on every outcome");
    let header = match result {
        Ok(()) => {
            let next = *states.get(key).expect("successful next state");
            let mut expected_states = before_states;
            expected_states.insert(key.into(), next);
            assert_eq!(states, expected_states, "unrelated states are unchanged");
            [1, 0, state_code(next), 0]
        }
        Err(LocalLeaseOutboxError::Corrupt(message)) => {
            assert_eq!(states, before_states, "failed transition does not change states");
            let code = if message == format!("occurrence {key} contains duplicate {kind} transition") {
                1
            } else if message == format!("occurrence {key} has {kind} transition before admission") {
                2
            } else if message == format!("occurrence {key} contains a late or duplicate admission") {
                3
            } else if let Some(state) = before_states.get(key) {
                assert_eq!(message, format!("occurrence {key} has invalid {kind} transition from {}", state.as_str()));
                4
            } else {
                panic!("unexpected original error: {message:?}");
            };
            [1, 1, 0, code]
        }
    };
    let mut output = Vec::with_capacity(72);
    for word in header { output.extend_from_slice(&word.to_le_bytes()); }
    output.extend_from_slice(raw);
    output
}
fn main() {
    let mut input = Vec::new();
    std::io::stdin().read_to_end(&mut input).unwrap();
    assert!(!input.is_empty() && input.len() % 40 == 0);
    let stdout = std::io::stdout();
    let mut output = std::io::BufWriter::new(stdout.lock());
    for raw in input.chunks_exact(40) { output.write_all(&observe(raw)).unwrap(); }
    output.flush().unwrap();
}
"""


def generated_source(source):
    blocks = selected_blocks(source)
    text = PRELUDE + "\n\n".join(blocks[name] for name in (
        "state_enum", "state_impl", "transition", "corrupt",
    )) + EPILOGUE
    require(all(text.count(blocks[name]) == 1 for name in (
        "state_enum", "state_impl", "transition", "corrupt",
    )), "original outcome statements changed or duplicated")
    return text


def build_original(work, report):
    source, manifest, bindings = frozen_source()
    rustc_name = os.environ.get("RUSTC") or shutil.which("rustc")
    require(rustc_name is not None, "rustc is required; no Python decision oracle is accepted")
    rustc = Path(rustc_name).resolve(strict=True)
    version = subprocess.check_output([str(rustc), "-vV"], text=True)
    sysroot = Path(subprocess.check_output([str(rustc), "--print", "sysroot"], text=True).strip())
    libdir = Path(subprocess.check_output([str(rustc), "--print", "target-libdir"], text=True).strip())
    compiler_paths = [rustc, *sorted(libdir.glob("*.rlib")),
                      *sorted(libdir.glob("*.so")), *sorted((sysroot / "lib").glob("librustc_driver*"))]
    require(len(compiler_paths) > 2, "Rust compiler and standard-library identity unavailable")
    compiler_inputs = {str(path): file_digest(path) for path in compiler_paths}
    text = generated_source(source)
    main = work / "original.rs"
    main.write_text(text)
    binary = work / "original"
    command = [str(rustc), "--edition=2024", "-Awarnings", "-C", "overflow-checks=yes",
               str(main), "-o", str(binary)]
    result = subprocess.run(command, capture_output=True, timeout=180)
    (work / "rustc.stdout").write_bytes(result.stdout)
    (work / "rustc.stderr").write_bytes(result.stderr)
    require(result.returncode == 0, "frozen original outcome compilation failed: " + result.stderr.decode())
    bindings.update(compiler_inputs)
    bindings[str(main)] = file_digest(main)
    bindings[str(binary)] = file_digest(binary)
    require(all(file_digest(path) == sha for path, sha in bindings.items()),
            "original source, compiler or binary changed during compilation")
    report["original_compilation"] = dict(
        authority=manifest, selected_blocks={name: FRAGMENTS[name] for name in (
            "state_enum", "state_impl", "transition", "corrupt",
        )}, rustc=str(rustc), rustc_version=version,
        command=command, generated_source_sha256=digest(text.encode()), binary_sha256=file_digest(binary),
        inputs=bindings,
        scope="Byte-identical full advance_outcome_state, original state enum/as_str and corrupt "
              "wrapper. Only I/O, framing and the Corrupt error container are harness code. The "
              "original function itself mutates real BTreeMap/BTreeSet values; observed mutation "
              "and error ordering are checked. Journal SQL, hashing and authoritative writes "
              "require separate real owner qualification.",
    )
    return binary


def evaluate(binary, requests, work, report):
    unique = dict.fromkeys(requests)
    require(bool(unique), "empty original Memory outcome corpus")
    inputs = b"".join(unique)
    require(all(len(raw) == 40 for raw in unique), "invalid original outcome request extent")
    (work / "original-inputs.bin").write_bytes(inputs)
    result = subprocess.run([str(binary)], input=inputs, capture_output=True, timeout=180)
    (work / "original.stdout").write_bytes(result.stdout)
    (work / "original.stderr").write_bytes(result.stderr)
    require(result.returncode == 0, "original Memory outcome execution failed: " + result.stderr.decode())
    require(len(result.stdout) == 72 * len(unique), "incomplete original Memory outcome observations")
    outputs, counts = {}, {}
    for index, raw in enumerate(unique):
        value = result.stdout[index * 72:(index + 1) * 72]
        words = struct.unpack("<9Q", value)
        require(value[32:] == raw and words[0] == 1,
                "original outcome observation identity differs")
        require((words[1] == 0 and words[2] <= 4 and words[3] == 0)
                or (words[1] == 1 and words[2] == 0 and 1 <= words[3] <= 4),
                "original outcome observation envelope differs")
        outputs[raw] = value
        key = ":".join(str(word) for word in words[1:4])
        counts[key] = counts.get(key, 0) + 1
    report["original_execution"] = dict(
        cases=len(unique), decisions=counts,
        input_sha256=digest(inputs), output_sha256=digest(result.stdout),
        map_and_seen_mutation_checks=True,
    )
    return outputs


def recheck_original(report):
    require(all(file_digest(path) == sha
                for path, sha in report["original_compilation"]["inputs"].items()),
            "original source, harness, compiler or executable changed during qualification")
