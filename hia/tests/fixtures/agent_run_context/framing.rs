// New framing only. The compiled types, method, and helpers are byte-for-byte
// slices of the frozen 3f Rust file, admitted before this driver is materialized.
use std::io::BufRead;
use std::io::{self};

fn main() {
    let phases = [
        RunPhase::Admitted,
        RunPhase::ContextAttached,
        RunPhase::Dispatched,
        RunPhase::Cancelling,
        RunPhase::Cancelled,
        RunPhase::Succeeded,
        RunPhase::Failed,
        RunPhase::Indeterminate,
    ];
    for (index, line) in io::stdin().lock().lines().enumerate() {
        let line = line.expect("complete fixed original input line");
        let words: Vec<u64> = line
            .split_whitespace()
            .map(|value| value.parse().expect("unsigned original input word"))
            .collect();
        assert_eq!(words.len(), 12);
        assert_eq!(words[0], 1);
        assert!(words[1] < 8 && words[4] > 0 && words[6] < 256);
        assert!(words[7] < 2 && words[8] < 2 && words[9..] == [0, 0, 0]);
        let record = RunRecord {
            snapshot: RunSnapshot {
                run_id: "run:context".to_string(),
                request_digest: "1".repeat(64),
                objective_digest: "2".repeat(64),
                body_digest: "3".repeat(64),
                artifact_set_digest: "4".repeat(64),
                authority_epoch: 1,
                generation: 1,
                fence_digest: "5".repeat(64),
                deadline_ms: words[4],
            },
            revision: words[2],
            phase: phases[usize::try_from(words[1]).expect("bounded phase")],
            context_digest: if words[7] == 1 {
                Some("6".repeat(64))
            } else if index % 2 == 0 {
                None
            } else {
                Some("8".repeat(64))
            },
            compilation_receipt_digest: if words[8] == 1 {
                Some("7".repeat(64))
            } else if index % 2 == 0 {
                Some("9".repeat(64))
            } else {
                None
            },
            cancel_reason: Some("preserve-original-reason".to_string()),
            cancel_ack_deadline_ms: Some(17),
        };
        let mut attachment = ContextAttachment {
            run_id: record.snapshot.run_id.clone(),
            request_digest: record.snapshot.request_digest.clone(),
            objective_digest: record.snapshot.objective_digest.clone(),
            body_digest: record.snapshot.body_digest.clone(),
            artifact_set_digest: record.snapshot.artifact_set_digest.clone(),
            authority_epoch: record.snapshot.authority_epoch,
            generation: record.snapshot.generation,
            fence_digest: record.snapshot.fence_digest.clone(),
            deadline_ms: record.snapshot.deadline_ms,
            context_digest: "6".repeat(64),
            compilation_receipt_digest: "7".repeat(64),
        };
        for (bit, digest) in [
            (0, &mut attachment.request_digest),
            (1, &mut attachment.objective_digest),
            (2, &mut attachment.body_digest),
            (3, &mut attachment.artifact_set_digest),
            (6, &mut attachment.fence_digest),
        ] {
            if words[6] & (1 << bit) == 0 {
                *digest = "f".repeat(64);
            }
        }
        if words[6] & (1 << 4) == 0 {
            attachment.authority_epoch = 2;
        }
        if words[6] & (1 << 5) == 0 {
            attachment.generation = 2;
        }
        if words[6] & (1 << 7) == 0 {
            attachment.deadline_ms = if words[4] == 1 { 2 } else { 1 };
        }
        let before = record.clone();
        let mut owner = OriginalCoordinator {
            runs: std::collections::BTreeMap::from([(record.snapshot.run_id.clone(), record)]),
        };
        // This is the retained original function; the driver supplies no branch model.
        let outcome = owner.attach_context(words[5], words[3], attachment.clone());
        let after = owner
            .runs
            .get("run:context")
            .expect("original run retained");
        let status = match &outcome {
            Ok(value) => {
                assert_eq!(*value, receipt(after, value.idempotent));
                u64::from(value.idempotent)
            }
            Err(AgentRunError::MixedSnapshot) => 2,
            Err(AgentRunError::StaleRevision) => 3,
            Err(AgentRunError::DeadlineElapsed) => 4,
            Err(AgentRunError::InvalidTransition) => 5,
            Err(AgentRunError::ArithmeticOverflow) => 6,
            other => panic!("unexpected original result: {other:?}"),
        };
        let replaced = after.context_digest != before.context_digest
            || after.compilation_receipt_digest != before.compilation_receipt_digest
            || after.phase != before.phase;
        if replaced {
            assert_eq!(
                after.context_digest.as_deref(),
                Some(attachment.context_digest.as_str())
            );
            assert_eq!(
                after.compilation_receipt_digest.as_deref(),
                Some(attachment.compilation_receipt_digest.as_str())
            );
            assert_eq!(after.phase, RunPhase::ContextAttached);
        } else {
            assert_eq!(after.revision, before.revision);
        }
        let phase = phases
            .iter()
            .position(|value| *value == after.phase)
            .expect("original phase");
        println!(
            "{} {} {} {} {} {} {} {} {}",
            status,
            phase,
            after.revision,
            u64::from(replaced),
            u64::from(after.context_digest.as_deref() == Some(attachment.context_digest.as_str())),
            u64::from(
                after.compilation_receipt_digest.as_deref()
                    == Some(attachment.compilation_receipt_digest.as_str())
            ),
            u64::from(after.snapshot == before.snapshot),
            u64::from(after.cancel_reason == before.cancel_reason),
            u64::from(after.cancel_ack_deadline_ms == before.cancel_ack_deadline_ms),
        );
    }
}
