"""Build an oracle from retained, unchanged Agentd owner functions."""
import hashlib
import json
from pathlib import Path
import subprocess

HERE = Path(__file__).resolve().parent
FIXTURE = HERE / "fixtures" / "agent_run_transition"
SOURCE_FIXTURE = HERE / "fixtures" / "agent_run_deadline" / "lane_b_runtime.rs.txt"


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def item(text, marker):
    start = text.index(marker)
    opened = text.index("{", start)
    depth, end = 1, opened + 1
    while depth:
        depth += (text[end] == "{") - (text[end] == "}")
        end += 1
    return text[start:end]


MARKERS = {
    "RunPhase": "#[derive(Clone, Copy, Debug, Eq, PartialEq)]\npub enum RunPhase",
    "RunPhase_impl": "impl RunPhase {",
    "RunSnapshot": "#[derive(Clone, Debug, Eq, PartialEq)]\npub struct RunSnapshot",
    "RunReceipt": "#[derive(Clone, Debug, Eq, PartialEq)]\npub struct RunReceipt",
    "AgentRunError": "#[derive(Clone, Debug, Eq, PartialEq)]\npub enum AgentRunError",
    "RunRecord": "#[derive(Clone, Debug)]\nstruct RunRecord",
    "mark_dispatched": "    pub fn mark_dispatched(",
    "observe_terminal": "    pub fn observe_terminal(",
    "validate_identity": "fn validate_identity(",
    "require_revision": "fn require_revision(",
    "require_live_deadline": "fn require_live_deadline(",
    "advance_revision": "fn advance_revision(",
    "receipt": "fn receipt(",
}
TYPE_NAMES = ("RunPhase", "RunPhase_impl", "RunSnapshot", "RunReceipt", "AgentRunError", "RunRecord")
HELPER_NAMES = ("validate_identity", "require_revision", "require_live_deadline", "advance_revision", "receipt")


def owner_source(blocks):
    # Only the container is reduced: these two methods access no owner field except runs.
    return ("struct AgentRunCoordinator {\n    runs: std::collections::BTreeMap<String, RunRecord>,\n}\n"
            "\nimpl AgentRunCoordinator {\n" + blocks["mark_dispatched"] + "\n\n"
            + blocks["observe_terminal"] + "\n}\n\n"
            + "\n\n".join(blocks[name] for name in HELPER_NAMES) + "\n")


def source():
    raw = SOURCE_FIXTURE.read_bytes()
    manifest = json.loads((FIXTURE / "manifest.json").read_text())
    blob = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
    assert (len(raw), sha(raw), blob) == (manifest["bytes"], manifest["sha256"], manifest["git_blob"])
    blocks = {name: item(raw.decode(), marker) for name, marker in MARKERS.items()}
    for name, block in blocks.items():
        assert {"bytes": len(block.encode()), "sha256": sha(block.encode())} == manifest["blocks"][name]
    owner = owner_source(blocks)
    assert (FIXTURE / "original_owner.rs").read_text() == owner
    return "\n\n".join(blocks[name] for name in TYPE_NAMES) + "\n\n" + owner + MAIN, manifest


def compile_original(work, rustc, report):
    text, manifest = source()
    path = work / "agent_run_transition_original.rs"
    path.write_text(text)
    binary = work / "agent_run_transition_original"
    command = [str(rustc), "--edition=2024", "--crate-name", "agent_run_transition_original",
               "-C", "opt-level=2", "-C", "overflow-checks=yes", str(path), "-o", str(binary)]
    with (work / "compile.stdout").open("xb") as out, (work / "compile.stderr").open("xb") as err:
        completed = subprocess.run(command, stdout=out, stderr=err, timeout=60)
    report["original_compilation"] = {"command": command, "returncode": completed.returncode,
                                    "source_sha256": sha(path.read_bytes()), "source_authority": manifest}
    assert completed.returncode == 0, "frozen original owner methods failed to compile"
    report["original_compilation"]["binary_sha256"] = sha(binary.read_bytes())
    return binary


MAIN = r'''
use std::io::{self, BufRead};
fn main() {
    let phases = [RunPhase::Admitted, RunPhase::ContextAttached, RunPhase::Dispatched,
        RunPhase::Cancelling, RunPhase::Cancelled, RunPhase::Succeeded,
        RunPhase::Failed, RunPhase::Indeterminate];
    for line in io::stdin().lock().lines() {
        let line = line.unwrap();
        let words: Vec<u64> = line.split_whitespace().map(|s| s.parse().unwrap()).collect();
        assert_eq!(words.len(), 12);
        assert_eq!(words[0], 1);
        let record = RunRecord {
            snapshot: RunSnapshot { run_id: "run".into(), request_digest: "a".repeat(64),
                objective_digest: "b".repeat(64), body_digest: "c".repeat(64),
                artifact_set_digest: "d".repeat(64), authority_epoch: 1, generation: 1,
                fence_digest: "e".repeat(64), deadline_ms: words[5] },
            revision: words[3], phase: phases[words[2] as usize],
            context_digest: Some("f".repeat(64)), compilation_receipt_digest: None,
            cancel_reason: Some("untouched".into()), cancel_ack_deadline_ms: Some(17),
        };
        let mut owner = AgentRunCoordinator { runs: std::collections::BTreeMap::from([("run".into(), record)]) };
        let outcome = if words[1] == 0 {
            owner.mark_dispatched(words[6], "run", words[4])
        } else {
            owner.observe_terminal("run", words[4], phases[words[7] as usize], words[8] == 1)
        };
        let status = match outcome {
            Ok(receipt) => u64::from(receipt.idempotent),
            Err(AgentRunError::StaleRevision) => 2,
            Err(AgentRunError::DeadlineElapsed) => 3,
            Err(AgentRunError::InvalidTransition) => 4,
            Err(AgentRunError::ContextRequired) => 5,
            Err(AgentRunError::TerminalObservationRequired) => 6,
            Err(AgentRunError::ArithmeticOverflow) => 7,
            other => panic!("unexpected original result: {other:?}"),
        };
        let record = owner.runs.get("run").unwrap();
        let phase = phases.iter().position(|p| *p == record.phase).unwrap();
        assert!(record.cancel_ack_deadline_ms == Some(17) || record.cancel_ack_deadline_ms.is_none());
        println!("{} {} {} {}", status, phase, record.revision, u64::from(record.cancel_ack_deadline_ms.is_none()));
    }
}
'''
