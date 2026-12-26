"""Compile exact retained Agentd deadline functions, including partial errors."""
import hashlib
import json
from pathlib import Path
import subprocess

HERE = Path(__file__).resolve().parent
FIXTURE = HERE / "fixtures" / "agent_run_deadline"


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def item(text, marker):
    start = text.index(marker)
    opened = text.index("{", start)
    depth = 1
    end = opened + 1
    while depth:
        depth += (text[end] == "{") - (text[end] == "}")
        end += 1
    return text[start:end]


MARKERS = {
    "RunPhase": "#[derive(Clone, Copy, Debug, Eq, PartialEq)]\npub enum RunPhase",
    "RunSnapshot": "#[derive(Clone, Debug, Eq, PartialEq)]\npub struct RunSnapshot",
    "AgentRunError": "#[derive(Clone, Debug, Eq, PartialEq)]\npub enum AgentRunError",
    "RunRecord": "#[derive(Clone, Debug)]\nstruct RunRecord",
    "expire_record": "fn expire_record(",
    "cancel_ack_deadline": "fn cancel_ack_deadline(",
    "advance_revision": "fn advance_revision(",
}


def source():
    raw = (FIXTURE / "lane_b_runtime.rs.txt").read_bytes()
    manifest = json.loads((FIXTURE / "manifest.json").read_text())
    blob = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
    assert (len(raw), sha(raw), blob) == (manifest["bytes"], manifest["sha256"], manifest["git_blob"])
    text = raw.decode()
    blocks = {name: item(text, marker) for name, marker in MARKERS.items()}
    for name, block in blocks.items():
        assert {"bytes": len(block.encode()), "sha256": sha(block.encode())} == manifest["blocks"][name]
    constants = [line for line in text.splitlines()
                 if line.startswith(("const CANCEL_ACK_TIMEOUT_MS:", "const DEADLINE_CANCEL_REASON:"))]
    assert len(constants) == 2
    step = "\n\n".join(blocks[name] for name in
                         ("expire_record", "cancel_ack_deadline", "advance_revision")) + "\n"
    assert (FIXTURE / "original_step.rs").read_text() == step
    return "\n\n".join(constants + list(blocks.values())) + "\n" + MAIN, manifest


def compile_original(work, rustc, report):
    text, manifest = source()
    path = work / "agent_run_deadline_original.rs"
    path.write_text(text)
    binary = work / "agent_run_deadline_original"
    command = [str(rustc), "--edition=2024", "--crate-name", "agent_run_deadline_original",
               "-C", "opt-level=2", "-C", "overflow-checks=yes", str(path), "-o", str(binary)]
    with (work / "compile.stdout").open("xb") as out, (work / "compile.stderr").open("xb") as err:
        completed = subprocess.run(command, stdout=out, stderr=err, timeout=60)
    report["original_compilation"] = {"command": command, "returncode": completed.returncode,
                                    "source_sha256": sha(path.read_bytes()), "source_authority": manifest}
    assert completed.returncode == 0, "frozen original Rust failed to compile"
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
        assert_eq!(words.len(), 8);
        assert_eq!(words[0], 1);
        let mut record = RunRecord {
            snapshot: RunSnapshot { run_id: "run".into(), request_digest: "a".repeat(64),
                objective_digest: "b".repeat(64), body_digest: "c".repeat(64),
                artifact_set_digest: "d".repeat(64), authority_epoch: 1, generation: 1,
                fence_digest: "e".repeat(64), deadline_ms: words[3] },
            revision: words[2], phase: phases[words[1] as usize],
            context_digest: Some("f".repeat(64)), compilation_receipt_digest: None,
            cancel_reason: Some("untouched".into()),
            cancel_ack_deadline_ms: if words[5] == 1 { Some(words[6]) } else { None },
        };
        let status = match expire_record(&mut record, words[4]) {
            Ok(false) => 0, Ok(true) => 1,
            Err(AgentRunError::ArithmeticOverflow) => 2,
            other => panic!("unexpected original result: {other:?}"),
        };
        let phase = phases.iter().position(|p| *p == record.phase).unwrap();
        let reason = match record.cancel_reason.as_deref() {
            Some("untouched") => 0, Some(DEADLINE_CANCEL_REASON) => 1,
            other => panic!("unexpected reason: {other:?}"),
        };
        println!("{} {} {} {} {} {}", status, phase, record.revision, reason,
            u64::from(record.cancel_ack_deadline_ms.is_some()),
            record.cancel_ack_deadline_ms.unwrap_or_default());
    }
}
'''
