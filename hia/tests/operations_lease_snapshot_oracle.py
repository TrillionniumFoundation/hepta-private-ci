"""Compile the frozen lease predicate and complete original snapshot model."""
import gzip
import hashlib
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess

ROOT = Path(__file__).resolve().parents[2]
REVISION = "828fbcd5eb82ad92344db08450e268d4ee9a5e07"
SOURCES = (
    ("durable_store.rs", "operations_lease_snapshot_original.rs.gz",
     "codex-rs/hepta-operations/src/durable_store.rs",
     "1a99c0481f5c7f6657338d5825da4b66fb86c3172a5acba4f7b6a466b6f59403"),
    ("durable_model.rs", "operations_lease_model_original.rs.gz",
     "codex-rs/hepta-operations/src/durable_model.rs",
     "f26394387243b5578bff328ec41ce4deeaa7a9bdc72e4303a07a9497dc889609"),
)
DRIVER = r"""
pub use codex_hepta_operations::ReconciliationOutcome;
mod durable_model;
use durable_model::{DispatchClaim, DurableOperationError, DurableOutboxState,
                    OperationIntentV1, OutboxStatusV1};
use codex_hepta_types::{Digest32, Generation, StableId};
use std::io::{BufRead, Write};

fn read_id(body: &[u8], at: &mut usize) -> StableId {
    let size = u16::from_le_bytes(body[*at..*at + 2].try_into().unwrap()) as usize;
    *at += 2;
    let value = StableId::new(std::str::from_utf8(&body[*at..*at + size]).unwrap())
        .expect("corpus has actual typed IDs");
    *at += size;
    value
}

fn intent(body: &[u8], generation: u64) -> OperationIntentV1 {
    let mut at = 0;
    let scope_id = read_id(body, &mut at);
    let operation_id = read_id(body, &mut at);
    let present = body[at];
    at += 1;
    let expected_predecessor = if present == 1 {
        Some(read_id(body, &mut at))
    } else {
        assert_eq!(&body[at..at + 2], &[0, 0]);
        at += 2;
        None
    };
    let destination = read_id(body, &mut at);
    let payload_digest = Digest32::from_array(body[at..at + 32].try_into().unwrap());
    assert_eq!(at + 32, body.len());
    OperationIntentV1 {
        scope_id, operation_id, expected_predecessor, destination, payload_digest,
        owner_generation: Generation::new(generation).unwrap(),
    }
}

fn observe(raw: &[u8]) -> [u64; 4] {
    let words: Vec<u64> = raw[..160].chunks_exact(8)
        .map(|word| u64::from_le_bytes(word.try_into().unwrap())).collect();
    let mut at = 160;
    let status_worker = if words[15] == 1 {
        let next = at + words[16] as usize;
        let value = StableId::new(std::str::from_utf8(&raw[at..next]).unwrap()).unwrap();
        at = next;
        Some(value)
    } else { None };
    let next = at + words[17] as usize;
    let claim_worker = StableId::new(std::str::from_utf8(&raw[at..next]).unwrap()).unwrap();
    at = next;
    let next = at + words[18] as usize;
    let status_intent = intent(&raw[at..next], words[12]);
    at = next;
    let claim_intent = intent(&raw[at..], words[13]);
    let state = match words[4] {
        0 => DurableOutboxState::Queued, 1 => DurableOutboxState::Leased,
        2 => DurableOutboxState::Acknowledged, 3 => DurableOutboxState::Indeterminate,
        4 => DurableOutboxState::Quarantined, _ => panic!("typed state"),
    };
    let status = OutboxStatusV1 {
        intent: status_intent, state, fence: words[5], attempts: words[7].try_into().unwrap(),
        worker_id: status_worker,
        lease_until_unix_ms: if words[9] == 1 { Some(words[10]) } else { None },
        next_eligible_unix_ms: 0, acknowledgement_digest: None, created_at_unix_ms: 0,
        updated_at_unix_ms: words[3], terminal_at_unix_ms: None,
    };
    let claim = DispatchClaim {
        intent: claim_intent, worker_id: claim_worker,
        owner_generation: Generation::new(words[14]).unwrap(), fence: words[6],
        attempts: words[8].try_into().unwrap(), expires_at_unix_ms: words[11],
    };
    let now = i64::from_le_bytes(words[2].to_le_bytes());
    let decision = match validate_claim_snapshot(&status, &claim, now) {
        Ok(()) => 0,
        Err(DurableOperationError::ClockRollback) => 1,
        Err(DurableOperationError::StaleLease) => 2,
        Err(DurableOperationError::Corrupt(message)) if message == "negative integer" => 3,
        other => panic!("unexpected original result: {other:?}"),
    };
    [1, decision, words[2], raw.len() as u64]
}

fn main() {
    let mut output = std::io::BufWriter::new(std::io::stdout().lock());
    for line in std::io::stdin().lock().lines() {
        let line = line.unwrap();
        let raw: Vec<u8> = line.as_bytes().chunks_exact(2)
            .map(|pair| u8::from_str_radix(std::str::from_utf8(pair).unwrap(), 16).unwrap())
            .collect();
        let words = observe(&raw);
        writeln!(output, "{} {} {} {}", words[0], words[1], words[2], words[3]).unwrap();
    }
}
"""


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def extract_function(source, name):
    text = source.decode()
    start = text.index("fn " + name + "(")
    at = text.index("{", start) + 1
    depth = 1
    while depth:
        depth += (text[at] == "{") - (text[at] == "}")
        at += 1
    return text[start:at]


def frozen_sources(contract):
    rows = [contract["source_authority"], *contract["original_dependencies"]]
    require(len(rows) == len(SOURCES), "frozen original inventory differs")
    sources, inputs = {}, {}
    for row, (name, fixture, owner, expected) in zip(rows, SOURCES):
        path = ROOT / "hia/tests/fixtures" / fixture
        raw = gzip.decompress(path.read_bytes())
        blob = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
        require(digest(raw) == expected, "frozen original source changed: " + owner)
        require(row == dict(revision=REVISION, path=owner, blob=blob, sha256=expected,
                            bytes=len(raw), fixture=str(path.relative_to(ROOT))),
                "frozen original authority changed: " + owner)
        sources[name] = raw
        inputs[str(path)] = digest(path.read_bytes())
    functions = {name: extract_function(sources["durable_store.rs"], name)
                 for name in ("validate_claim_snapshot", "to_u64")}
    require({name: digest(text.encode()) for name, text in functions.items()}
            == contract["selected_original_functions"], "original predicate selection changed")
    return sources, functions, inputs


def build_original(sources, functions, work, report):
    (work / "durable_model.rs").write_bytes(sources["durable_model.rs"])
    (work / "main.rs").write_text(DRIVER + "\n" + "\n\n".join(functions.values()) + "\n")
    rustc, cargo = os.environ.get("RUSTC") or shutil.which("rustc"), shutil.which("cargo")
    require(rustc and cargo, "rustc and cargo are required")
    target = Path(os.environ.get("HIA_ORACLE_CARGO_TARGET_DIR", str(work / "dependencies")))
    command = [cargo, "build", "--locked", "--no-default-features",
               "-p", "codex-hepta-operations", "--message-format=json", "--target-dir", str(target)]
    result = subprocess.run(command, cwd=ROOT / "codex-rs", capture_output=True, timeout=1200)
    (work / "cargo.stdout").write_bytes(result.stdout)
    (work / "cargo.stderr").write_bytes(result.stderr)
    require(result.returncode == 0, "locked default dependency build failed")
    names = ("codex_hepta_operations", "codex_hepta_types", "codex_hepta_contracts")
    artifacts = {name: set() for name in names}
    for line in result.stdout.splitlines():
        row = json.loads(line)
        name = row.get("target", {}).get("name")
        if row.get("reason") == "compiler-artifact" and name in artifacts:
            artifacts[name].update(path for path in row["filenames"] if path.endswith(".rlib"))
    require(all(len(paths) == 1 for paths in artifacts.values()), "default dependency inventory differs")
    artifacts = {name: Path(next(iter(paths))) for name, paths in artifacts.items()}
    library = artifacts["codex_hepta_operations"]
    dependencies = library.parent if library.parent.name == "deps" else library.parent / "deps"
    binary = work / "original"
    command = [rustc, "--edition=2024", "-Awarnings", str(work / "main.rs"),
               "-L", f"dependency={dependencies}", "-o", str(binary)]
    for name, path in artifacts.items():
        command += ["--extern", f"{name}={path}"]
    result = subprocess.run(command, cwd=ROOT / "codex-rs", capture_output=True, timeout=180)
    (work / "rustc.stdout").write_bytes(result.stdout)
    (work / "rustc.stderr").write_bytes(result.stderr)
    require(result.returncode == 0, "original selected predicate compilation failed: "
            + result.stderr.decode())
    report["original_compilation"] = dict(
        source_revision=REVISION, functions={name: digest(text.encode())
                                            for name, text in functions.items()},
        frozen_model_sha256=digest(sources["durable_model.rs"]),
        dependency_libraries={name: dict(path=str(path), sha256=digest(path.read_bytes()))
                              for name, path in artifacts.items()},
        workspace_lock_sha256=digest((ROOT / "codex-rs/Cargo.lock").read_bytes()),
        binary_sha256=digest(binary.read_bytes()), rustc_command=command,
        scope="Exact frozen validate_claim_snapshot and to_u64 bodies with the complete "
              "frozen snapshot model. Default Rust libraries provide existing identifier, "
              "digest, generation, authority error and unused reconciliation types; "
              "the current lease wrapper is never called.")
    return binary


def evaluate(binary, requests, work, report):
    unique = dict.fromkeys(requests)
    require(unique, "empty typed original corpus")
    result = subprocess.run([str(binary)],
                            input=("\n".join(raw.hex() for raw in unique) + "\n").encode(),
                            capture_output=True, timeout=180)
    (work / "oracle.stderr").write_bytes(result.stderr)
    require(result.returncode == 0, "frozen selected predicate execution failed")
    replies = result.stdout.splitlines()
    require(len(replies) == len(unique), "incomplete original predicate results")
    outputs, counts = {}, {}
    for raw, line in zip(unique, replies):
        words = tuple(map(int, line.split()))
        require(len(words) == 4 and words[0] == 1, "invalid original observer result")
        outputs[raw] = struct.pack("<4Q", *words)
        counts[str(words[1])] = counts.get(str(words[1]), 0) + 1
    report["original_execution"] = dict(cases=len(outputs), decisions=counts)
    return outputs
