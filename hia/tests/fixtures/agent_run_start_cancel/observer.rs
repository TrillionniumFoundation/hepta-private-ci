// Observation scaffold only. Original state transitions and their helpers are
// included without edits from the independently bound source projection.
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
}

fn word(raw: &[u8], offset: usize) -> u64 {
    u64::from_le_bytes(raw[offset..offset + 8].try_into().unwrap())
}

fn snapshot(raw: &[u8]) -> RunSnapshot {
    RunSnapshot {
        run_id: String::from_utf8(raw[8..8 + word(raw, 0) as usize].to_vec()).unwrap(),
        request_digest: String::from_utf8(raw[136..200].to_vec()).unwrap(),
        objective_digest: String::from_utf8(raw[200..264].to_vec()).unwrap(),
        body_digest: String::from_utf8(raw[264..328].to_vec()).unwrap(),
        artifact_set_digest: String::from_utf8(raw[328..392].to_vec()).unwrap(),
        fence_digest: String::from_utf8(raw[392..456].to_vec()).unwrap(),
        authority_epoch: word(raw, 456),
        generation: word(raw, 464),
        deadline_ms: word(raw, 472),
    }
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

fn record(snapshot: RunSnapshot) -> RunRecord {
    RunRecord {
        approved_memory_input: None,
        snapshot,
        revision: 1,
        phase: RunPhase::Admitted,
        context_digest: Some("a".repeat(64)),
        compilation_receipt_digest: Some("b".repeat(64)),
        cancel_reason: None,
        cancel_ack_deadline_ms: None,
    }
}

fn observe(raw: &[u8]) -> [u8; 576] {
    let mut result = [0_u8; 576];
    let values: [u64; 8];
    if word(raw, 8) == 0 {
        let incoming = snapshot(&raw[64..544]);
        let mut owner = original::OriginalCoordinator {
            runs: BTreeMap::new(),
            accepting_runs: word(raw, 24) == 1,
            max_active_runs: word(raw, 40) as usize,
        };
        let mut active = word(raw, 32);
        if word(raw, 16) == 1 {
            let mut current = record(snapshot(&raw[544..1_024]));
            if active == 0 {
                current.phase = RunPhase::Succeeded;
            } else {
                active -= 1;
            }
            owner.runs.insert(incoming.run_id.clone(), current);
        }
        let mut index = 0;
        while owner.runs.len() < word(raw, 48) as usize {
            let id = format!("observer-filler-{index}");
            index += 1;
            if owner.runs.contains_key(&id) {
                continue;
            }
            let mut filler = record(incoming.clone());
            filler.snapshot.run_id = id.clone();
            if active == 0 {
                filler.phase = RunPhase::Succeeded;
            } else {
                active -= 1;
            }
            owner.runs.insert(id, filler);
        }
        assert_eq!(active, 0);
        let status = match owner.start_run(0, incoming) {
            Ok(receipt) => u64::from(receipt.idempotent),
            Err(AgentRunError::Conflict) => 2,
            Err(AgentRunError::AdmissionClosed) => 3,
            Err(AgentRunError::CapacityExceeded) => 4,
            other => panic!("unexpected original start result: {other:?}"),
        };
        values = [status, 0, 0, 0, 0, 0, 0, 0];
    } else {
        let mut current = record(RunSnapshot {
            run_id: "run".to_string(),
            request_digest: "1".repeat(64),
            objective_digest: "2".repeat(64),
            body_digest: "3".repeat(64),
            artifact_set_digest: "4".repeat(64),
            fence_digest: "5".repeat(64),
            authority_epoch: 1,
            generation: 1,
            deadline_ms: word(raw, 40),
        });
        current.phase = phase(word(raw, 16));
        current.revision = word(raw, 24);
        current.cancel_ack_deadline_ms = (word(raw, 56) == 1).then(|| word(raw, 64));
        current.cancel_reason = (word(raw, 72) == 1)
            .then(|| String::from_utf8(raw[128..128 + word(raw, 80) as usize].to_vec()).unwrap());
        let reason = String::from_utf8(raw[640..640 + word(raw, 88) as usize].to_vec()).unwrap();
        let mut owner = original::OriginalCoordinator {
            runs: BTreeMap::from([("run".to_string(), current)]),
            accepting_runs: true,
            max_active_runs: 1,
        };
        let (status, disposition) =
            match owner.cancel_run(word(raw, 48), "run", word(raw, 32), &reason) {
                Ok((disposition, receipt)) => (
                    u64::from(receipt.idempotent),
                    match disposition {
                        CancellationDisposition::CancelledBeforeDispatch => 0,
                        CancellationDisposition::CancellingAfterDispatch => 1,
                        CancellationDisposition::AlreadyTerminal => 2,
                    },
                ),
                Err(error) => (
                    match error {
                        AgentRunError::StaleRevision => 2,
                        AgentRunError::Conflict => 3,
                        AgentRunError::InvalidTransition => 4,
                        AgentRunError::TerminalObservationRequired => 5,
                        AgentRunError::ArithmeticOverflow => 6,
                        other => panic!("unexpected original cancel result: {other:?}"),
                    },
                    3,
                ),
            };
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
        values = [
            status,
            phase,
            after.revision,
            u64::from(after.cancel_reason.is_some()),
            reason.len() as u64,
            u64::from(after.cancel_ack_deadline_ms.is_some()),
            after.cancel_ack_deadline_ms.unwrap_or_default(),
            disposition,
        ];
        result[64..64 + reason.len()].copy_from_slice(reason);
    }
    for (chunk, word) in result[..64].chunks_exact_mut(8).zip(values) {
        chunk.copy_from_slice(&word.to_le_bytes());
    }
    result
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
