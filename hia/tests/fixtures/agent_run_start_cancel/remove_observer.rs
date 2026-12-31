// Observation only: the owner method and helpers are exact frozen slices.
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
    include!("original_remove_methods.rs");

    pub(super) fn expected_receipt(record: &RunRecord) -> RunReceipt {
        receipt(record, /*idempotent*/ false)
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

fn observe(words: &[u64]) -> [u64; 4] {
    assert_eq!(words.len(), 12);
    assert_eq!(&words[..2], &[2, 2]);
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
            deadline_ms: 0,
        },
        revision: words[3],
        phase: phase(words[2]),
        context_digest: Some("a".repeat(64)),
        compilation_receipt_digest: Some("b".repeat(64)),
        cancel_reason: Some("retained reason".to_string()),
        cancel_ack_deadline_ms: Some(u64::MAX),
    };
    let mut neighbor = current.clone();
    neighbor.snapshot.run_id = "neighbor".to_string();
    let mut owner = original::OriginalCoordinator {
        runs: BTreeMap::from([("neighbor".to_string(), neighbor)]),
        accepting_runs: false,
        max_active_runs: 1,
    };
    if words[5] == 1 {
        owner.runs.insert("run".to_string(), current.clone());
    }
    let mut expected_map = owner.runs.clone();
    let (status, removed) = match owner.remove_closed_run("run", words[4]) {
        Ok(value) => {
            assert_eq!(value, original::expected_receipt(&current));
            assert!(expected_map.remove("run").is_some());
            (0, 1)
        }
        Err(AgentRunError::StaleRevision) => (2, 0),
        Err(AgentRunError::InvalidTransition) => (4, 0),
        Err(AgentRunError::RunNotFound) => (8, 0),
        other => panic!("unexpected original removal result: {other:?}"),
    };
    assert_eq!(format!("{:?}", owner.runs), format!("{expected_map:?}"));
    assert!(!owner.accepting_runs);
    [status, words[2], words[3], removed]
}

fn main() {
    let mut input = Vec::new();
    std::io::stdin().read_to_end(&mut input).unwrap();
    assert_eq!(input.len() % 96, 0);
    let mut output = std::io::BufWriter::new(std::io::stdout().lock());
    for request in input.chunks_exact(96) {
        let words = request
            .chunks_exact(8)
            .map(|chunk| u64::from_le_bytes(chunk.try_into().unwrap()))
            .collect::<Vec<_>>();
        for value in observe(&words) {
            output.write_all(&value.to_le_bytes()).unwrap();
        }
    }
    output.flush().unwrap();
}
