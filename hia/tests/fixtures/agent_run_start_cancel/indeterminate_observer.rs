// Observation only: the state transition methods and helpers are frozen slices.
#![allow(dead_code)]
use std::collections::BTreeMap;
use std::io::Read;
use std::io::Write;

const MAX_RETAINED_RUNS: usize = 1_024;
const MAX_CANCEL_REASON_BYTES: usize = 512;
const CANCEL_ACK_TIMEOUT_MS: u64 = 3_000;
const DEADLINE_CANCEL_REASON: &str = "deadline_elapsed";

mod memory_input {
    #[derive(Clone, Debug)]
    pub struct ApprovedMemoryInputV1;
}

include!("original_types.rs");

mod original {
    use super::*;
    include!("original_owner.rs");
    include!("original_indeterminate_methods.rs");
}

fn word(raw: &[u8], offset: usize) -> u64 {
    u64::from_le_bytes(raw[offset..offset + 8].try_into().unwrap())
}

fn phase(code: u64) -> RunPhase {
    match code {
        0 => RunPhase::Admitted,
        1 => RunPhase::ContextAttached,
        2 => RunPhase::Dispatched,
        3 => RunPhase::Cancelling,
        4 => RunPhase::Cancelled,
        5 => RunPhase::Succeeded,
        6 => RunPhase::Failed,
        7 => RunPhase::Indeterminate,
        _ => panic!("invalid observer phase"),
    }
}

fn observe(raw: &[u8]) -> [u8; 576] {
    assert_eq!((word(raw, 0), word(raw, 8)), (3, 3));
    let current = RunRecord {
        approved_memory_input: None,
        snapshot: RunSnapshot {
            run_id: "run".to_string(),
            request_digest: "1".repeat(64),
            objective_digest: "2".repeat(64),
            body_digest: "3".repeat(64),
            artifact_set_digest: "4".repeat(64),
            fence_digest: "5".repeat(64),
            authority_epoch: 1,
            generation: 1,
            deadline_ms: word(raw, 40),
        },
        revision: word(raw, 24),
        phase: phase(word(raw, 16)),
        context_digest: Some("a".repeat(64)),
        compilation_receipt_digest: Some("b".repeat(64)),
        cancel_reason: (word(raw, 72) == 1)
            .then(|| String::from_utf8(raw[128..128 + word(raw, 80) as usize].to_vec()).unwrap()),
        cancel_ack_deadline_ms: (word(raw, 56) == 1).then(|| word(raw, 64)),
    };
    let reason = String::from_utf8(raw[640..640 + word(raw, 88) as usize].to_vec()).unwrap();
    let mut owner = original::OriginalCoordinator {
        runs: BTreeMap::from([("run".to_string(), current)]),
        accepting_runs: true,
        max_active_runs: 1,
    };
    let (status, changed) = match owner.mark_unresolved_indeterminate(&reason) {
        Ok(count) => (0, count as u64),
        Err(AgentRunError::ArithmeticOverflow) => (6, 3),
        other => panic!("unexpected original indeterminate result: {other:?}"),
    };
    assert!(owner.accepting_runs);
    let after = &owner.runs["run"];
    let reason = after
        .cancel_reason
        .as_deref()
        .unwrap_or_default()
        .as_bytes();
    let phase = match after.phase {
        RunPhase::Admitted => 0,
        RunPhase::ContextAttached => 1,
        RunPhase::Dispatched => 2,
        RunPhase::Cancelling => 3,
        RunPhase::Cancelled => 4,
        RunPhase::Succeeded => 5,
        RunPhase::Failed => 6,
        RunPhase::Indeterminate => 7,
    };
    let values = [
        status,
        phase,
        after.revision,
        u64::from(after.cancel_reason.is_some()),
        reason.len() as u64,
        u64::from(after.cancel_ack_deadline_ms.is_some()),
        after.cancel_ack_deadline_ms.unwrap_or_default(),
        changed,
    ];
    let mut output = [0_u8; 576];
    for (chunk, value) in output[..64].chunks_exact_mut(8).zip(values) {
        chunk.copy_from_slice(&value.to_le_bytes());
    }
    output[64..64 + reason.len()].copy_from_slice(reason);
    output
}

fn main() {
    let mut input = Vec::new();
    std::io::stdin().read_to_end(&mut input).unwrap();
    assert_eq!(input.len() % 1_152, 0);
    let mut output = std::io::BufWriter::new(std::io::stdout().lock());
    for request in input.chunks_exact(1_152) {
        output.write_all(&observe(request)).unwrap();
    }
    output.flush().unwrap();
}
