#![cfg(test)]

use super::*;
use pretty_assertions::assert_eq;
use pretty_assertions::assert_ne;

fn entered(path: &Path) -> AgentRunCoordinator {
    let mut owner = admitted(path);
    owner
        .decide_codex_effect(300, binding(), CodexEffectDecision::Entered, None)
        .unwrap();
    owner
}

fn admit_second(owner: &mut AgentRunCoordinator) {
    let mut value = snapshot();
    value.run_id = "run.2".to_string();
    owner.start_run(100, value.clone()).unwrap();
    owner
        .attach_context(
            200,
            1,
            ContextAttachment {
                run_id: value.run_id,
                request_digest: value.request_digest,
                objective_digest: value.objective_digest,
                body_digest: value.body_digest,
                artifact_set_digest: value.artifact_set_digest,
                authority_epoch: value.authority_epoch,
                generation: value.generation,
                fence_digest: value.fence_digest,
                deadline_ms: value.deadline_ms,
                context_digest: "7".repeat(64),
                compilation_receipt_digest: "8".repeat(64),
            },
        )
        .unwrap();
}

#[test]
fn exact_terminal_receipt_survives_restart_without_generic_same_phase_ack() {
    let temp = temp();
    let path = journal_path(&temp);
    let mut owner = entered(&path);
    let mut expected = owner
        .observe_terminal("run.1", 3, RunPhase::Succeeded, true)
        .unwrap();
    assert_eq!(expected.revision, 4);
    assert!(!expected.idempotent);
    assert!(expected.terminal_observed);
    assert_eq!(owner.unresolved_run_count(), 0);
    let bytes = owner.effect_journal_bytes_for_test(&path).unwrap();
    drop(owner);
    let mut owner = open(&path);
    expected.idempotent = true;
    assert_eq!(
        owner
            .observe_terminal("run.1", 3, RunPhase::Succeeded, true)
            .unwrap(),
        expected
    );
    assert_eq!(
        owner.observe_terminal("run.1", 2, RunPhase::Succeeded, true),
        Err(AgentRunError::StaleRevision)
    );
    assert_eq!(
        owner.observe_terminal("run.1", 4, RunPhase::Succeeded, true),
        Err(AgentRunError::InvalidTransition)
    );
    assert_eq!(
        owner.observe_terminal("run.1", 3, RunPhase::Failed, true),
        Err(AgentRunError::StaleRevision)
    );
    assert_eq!(owner.effect_journal_bytes_for_test(&path).unwrap(), bytes);
}

#[test]
fn old_indeterminate_ack_keeps_its_receipt_after_later_terminal_observation() {
    let temp = temp();
    let path = journal_path(&temp);
    let mut owner = entered(&path);
    let mut uncertain = owner
        .observe_terminal("run.1", 3, RunPhase::Indeterminate, false)
        .unwrap();
    assert_eq!(uncertain.revision, 4);
    assert_eq!(owner.unresolved_run_count(), 1);
    let mut completed = owner
        .observe_terminal("run.1", 4, RunPhase::Succeeded, true)
        .unwrap();
    assert_eq!(completed.revision, 5);
    let bytes = owner.effect_journal_bytes_for_test(&path).unwrap();
    drop(owner);
    let mut owner = open(&path);
    uncertain.idempotent = true;
    completed.idempotent = true;
    assert_eq!(
        owner
            .observe_terminal("run.1", 3, RunPhase::Indeterminate, false)
            .unwrap(),
        uncertain
    );
    assert_eq!(
        owner
            .observe_terminal("run.1", 4, RunPhase::Succeeded, true)
            .unwrap(),
        completed
    );
    assert_eq!(owner.run("run.1").unwrap().phase, RunPhase::Succeeded);
    assert_eq!(owner.run("run.1").unwrap().revision, 5);
    assert_eq!(owner.effect_journal_bytes_for_test(&path).unwrap(), bytes);
}

#[test]
fn first_same_phase_indeterminate_request_consumes_exactly_one_revision() {
    let temp = temp();
    let path = journal_path(&temp);
    let mut owner = entered(&path);
    assert_eq!(
        owner.mark_unresolved_indeterminate("owner lost").unwrap(),
        1
    );
    assert_eq!(owner.run("run.1").unwrap().revision, 4);
    let mut first = owner
        .observe_terminal("run.1", 4, RunPhase::Indeterminate, false)
        .unwrap();
    assert_eq!(first.revision, 5);
    assert!(!first.idempotent);
    first.idempotent = true;
    assert_eq!(
        owner
            .observe_terminal("run.1", 4, RunPhase::Indeterminate, false)
            .unwrap(),
        first
    );
    assert_eq!(owner.run("run.1").unwrap().revision, 5);
}

#[test]
fn competing_terminal_and_downgrade_intents_have_one_exact_cas_winner() {
    for first_phase in [RunPhase::Succeeded, RunPhase::Indeterminate] {
        let temp = temp();
        let path = journal_path(&temp);
        let mut owner = entered(&path);
        let first_observed = first_phase == RunPhase::Succeeded;
        let mut first = owner
            .observe_terminal("run.1", 3, first_phase, first_observed)
            .unwrap();
        let (other_phase, other_observed) = if first_observed {
            (RunPhase::Indeterminate, false)
        } else {
            (RunPhase::Succeeded, true)
        };
        let bytes = owner.effect_journal_bytes_for_test(&path).unwrap();
        assert_eq!(first.revision, 4);
        assert_eq!(
            owner.observe_terminal("run.1", 3, other_phase, other_observed),
            Err(AgentRunError::StaleRevision)
        );
        drop(owner);
        let mut owner = open(&path);
        first.idempotent = true;
        assert_eq!(
            owner
                .observe_terminal("run.1", 3, first_phase, first_observed)
                .unwrap(),
            first
        );
        assert_eq!(
            owner.observe_terminal("run.1", 3, other_phase, other_observed),
            Err(AgentRunError::StaleRevision)
        );
        assert_eq!(owner.effect_journal_bytes_for_test(&path).unwrap(), bytes);
    }
}

#[test]
fn concurrent_terminal_and_downgrade_publish_only_one_request() {
    let temp = temp();
    let path = journal_path(&temp);
    let owner = Arc::new(Mutex::new(entered(&path)));
    let barrier = Arc::new(Barrier::new(3));
    let tasks = [
        (RunPhase::Succeeded, true),
        (RunPhase::Indeterminate, false),
    ]
    .map(|(phase, observed)| {
        let owner = Arc::clone(&owner);
        let barrier = Arc::clone(&barrier);
        std::thread::spawn(move || {
            barrier.wait();
            (
                phase,
                observed,
                owner
                    .lock()
                    .unwrap()
                    .observe_terminal("run.1", 3, phase, observed),
            )
        })
    });
    barrier.wait();
    let results = tasks.map(|task| task.join().unwrap());
    assert_eq!(
        results
            .iter()
            .filter(|(_, _, result)| result.is_ok())
            .count(),
        1
    );
    assert_eq!(
        results
            .iter()
            .filter(|(_, _, result)| *result == Err(AgentRunError::StaleRevision))
            .count(),
        1
    );
    let (phase, observed, result) = results
        .into_iter()
        .find(|(_, _, result)| result.is_ok())
        .unwrap();
    let mut expected = result.unwrap();
    expected.idempotent = true;
    drop(owner);
    let mut owner = open(&path);
    assert_eq!(
        owner.observe_terminal("run.1", 3, phase, observed).unwrap(),
        expected
    );
}

#[test]
fn cancel_revision_and_timeout_frontier_survive_reopen() {
    let temp = temp();
    let path = journal_path(&temp);
    let mut owner = entered(&path);
    let (_, cancelled) = owner.cancel_run(400, "run.1", 3, "cancelled").unwrap();
    assert_eq!(cancelled.revision, 4);
    assert_eq!(cancelled.cancel_ack_deadline_ms, Some(3400));
    drop(owner);
    let mut owner = open(&path);
    assert_eq!(owner.run("run.1").unwrap(), cancelled);
    assert_eq!(
        owner.observe_terminal("run.1", 3, RunPhase::Cancelled, true),
        Err(AgentRunError::StaleRevision)
    );
    assert_eq!(owner.expire_deadlines(3400).unwrap(), 1);
    assert_eq!(owner.run("run.1").unwrap().phase, RunPhase::Indeterminate);
    assert_eq!(owner.run("run.1").unwrap().revision, 5);
    drop(owner);
    let mut owner = open(&path);
    let receipt = owner
        .observe_terminal("run.1", 5, RunPhase::Cancelled, true)
        .unwrap();
    assert_eq!(receipt.revision, 6);
    assert_eq!(receipt.cancel_reason.as_deref(), Some("cancelled"));
    assert!(receipt.terminal_observed);
    assert_eq!(owner.unresolved_run_count(), 0);
}

#[test]
fn full_enter_owner_and_read_only_effect_query_survive_reply_loss() {
    let temp = temp();
    let path = journal_path(&temp);
    let mut owner = admitted(&path);
    assert_eq!(owner.codex_effect_status(&binding()).unwrap(), None);
    let mut committed = owner
        .decide_codex_effect(300, binding(), CodexEffectDecision::Entered, None)
        .unwrap();
    let before = owner.run("run.1").unwrap();
    let bytes = owner.effect_journal_bytes_for_test(&path).unwrap();
    drop(owner);
    let mut owner = open(&path);
    committed.idempotent = true;
    assert_eq!(
        owner.codex_effect_status(&binding()).unwrap(),
        Some(committed)
    );
    assert_eq!(owner.reconciled_run_status("run.1").unwrap(), Some(before));
    assert_eq!(owner.runs.get("run.1").unwrap().snapshot, snapshot());
    assert_eq!(owner.run("run.1").unwrap().authority_epoch, 7);
    assert_eq!(owner.run("run.1").unwrap().fence_digest, "9".repeat(64));
    assert_eq!(owner.run("run.1").unwrap().deadline_ms, 10000);
    for variant in 0..6 {
        let mut changed = binding();
        match variant {
            0 => changed.run_id = "absent".to_string(),
            1 => changed.generation += 1,
            2 => changed.expected_revision += 1,
            3 => changed.request_digest = "b".repeat(64),
            4 => changed.context_digest = "c".repeat(64),
            5 => changed.compilation_receipt_digest = "d".repeat(64),
            _ => unreachable!(),
        }
        if variant == 0 {
            assert_eq!(owner.codex_effect_status(&changed).unwrap(), None);
        } else {
            assert_eq!(
                owner.codex_effect_status(&changed),
                Err(AgentRunError::Conflict)
            );
        }
    }
    assert!(owner.start_run(400, snapshot()).is_err());
    assert_eq!(owner.effect_journal_bytes_for_test(&path).unwrap(), bytes);
}

#[test]
fn read_only_abort_query_preserves_negative_evidence() {
    let temp = temp();
    let path = journal_path(&temp);
    let mut owner = admitted(&path);
    let mut committed = owner
        .decide_codex_effect(
            300,
            binding(),
            CodexEffectDecision::AbortedBeforeEffect,
            Some("unsent".to_string()),
        )
        .unwrap();
    let bytes = owner.effect_journal_bytes_for_test(&path).unwrap();
    drop(owner);
    let mut owner = open(&path);
    committed.idempotent = true;
    assert_eq!(
        owner.codex_effect_status(&binding()).unwrap(),
        Some(committed)
    );
    assert!(!owner.run("run.1").unwrap().terminal_observed);
    assert_eq!(
        owner.observe_terminal("run.1", 3, RunPhase::Cancelled, true),
        Err(AgentRunError::InvalidTransition)
    );
    assert_eq!(owner.effect_journal_bytes_for_test(&path).unwrap(), bytes);
}

#[test]
fn released_terminal_keeps_exact_receipt_and_cannot_reuse_run_identity() {
    let temp = temp();
    let path = journal_path(&temp);
    let mut owner = entered(&path);
    let mut terminal = owner
        .observe_terminal("run.1", 3, RunPhase::Failed, true)
        .unwrap();
    owner.remove_closed_run("run.1", 4).unwrap();
    assert_eq!(owner.run("run.1"), Some(terminal.clone()));
    let bytes = owner.effect_journal_bytes_for_test(&path).unwrap();
    drop(owner);
    let mut owner = open(&path);
    terminal.idempotent = true;
    assert_eq!(
        owner
            .observe_terminal("run.1", 3, RunPhase::Failed, true)
            .unwrap(),
        terminal
    );
    assert_eq!(
        owner.run("run.1"),
        Some(RunReceipt {
            idempotent: false,
            ..terminal.clone()
        })
    );
    assert!(owner.start_run(400, snapshot()).is_err());
    assert_eq!(owner.effect_journal_bytes_for_test(&path).unwrap(), bytes);
}

#[test]
fn decisions_may_enter_in_a_different_order_than_admission() {
    let temp = temp();
    let path = journal_path(&temp);
    let mut owner = admitted(&path);
    admit_second(&mut owner);
    let mut second = binding();
    second.run_id = "run.2".to_string();
    owner
        .decide_codex_effect(300, second, CodexEffectDecision::Entered, None)
        .unwrap();
    owner
        .decide_codex_effect(300, binding(), CodexEffectDecision::Entered, None)
        .unwrap();
    drop(owner);
    let owner = open(&path);
    assert_eq!(owner.runs.get("run.1").unwrap().incarnation, 1);
    assert_eq!(owner.runs.get("run.2").unwrap().incarnation, 2);
    assert_eq!(owner.unresolved_run_count(), 2);
}

#[test]
fn a_later_invalid_bulk_frame_fences_the_partial_durable_prefix() {
    let temp = temp();
    let path = journal_path(&temp);
    let mut owner = entered(&path);
    admit_second(&mut owner);
    let mut second = binding();
    second.run_id = "run.2".to_string();
    owner
        .decide_codex_effect(300, second, CodexEffectDecision::Entered, None)
        .unwrap();
    let before = owner.runs.clone();
    let mut after = before.clone();
    for record in after.values_mut() {
        record.revision += 1;
        record.phase = RunPhase::Cancelling;
        record.cancel_reason = Some("draining".to_string());
        record.cancel_ack_deadline_ms = Some(3400);
    }
    after.get_mut("run.2").unwrap().snapshot.fence_digest = "b".repeat(64);
    assert_eq!(
        owner
            .effects
            .as_mut()
            .unwrap()
            .commit_run_changes(&before, &after),
        Err(AgentRunError::EffectFrontierCorrupt)
    );
    assert_eq!(
        owner.effects.as_ref().unwrap().validate_current(),
        Err(AgentRunError::EffectFrontierUnavailable)
    );
    drop(owner);
    let owner = open(&path);
    assert_eq!(owner.run("run.1").unwrap().phase, RunPhase::Cancelling);
    assert_eq!(owner.run("run.1").unwrap().revision, 4);
    assert_eq!(owner.run("run.2").unwrap().phase, RunPhase::Dispatched);
    assert_eq!(owner.run("run.2").unwrap().revision, 3);
}

#[test]
fn schema_one_replays_decisions_without_inventing_a_full_owner() {
    for decision in [
        CodexEffectDecision::Entered,
        CodexEffectDecision::AbortedBeforeEffect,
    ] {
        let temp = temp();
        let path = journal_path(&temp);
        let mut owner = admitted(&path);
        let mut original = owner
            .decide_codex_effect(
                300,
                binding(),
                decision,
                (decision == CodexEffectDecision::AbortedBeforeEffect)
                    .then(|| "unsent".to_string()),
            )
            .unwrap();
        drop(owner);
        let frame = serde_json::json!({
            "schema": 1,
            "agent_id": composition().agent_id,
            "predecessor": "0".repeat(64),
            "receipt": original,
            "legacy": false
        });
        let mut bytes = serde_json::to_vec(&frame).unwrap();
        bytes.push(b'\n');
        std::fs::write(&path, &bytes).unwrap();
        let mut owner = open(&path);
        original.idempotent = true;
        assert_eq!(
            owner.codex_effect_status(&binding()).unwrap(),
            Some(original.clone())
        );
        assert_eq!(
            owner
                .decide_codex_effect(400, binding(), decision, original.reason.clone())
                .unwrap(),
            original
        );
        assert_eq!(owner.reconciled_run_status("run.1").unwrap(), None);
        assert_eq!(
            owner.observe_terminal("run.1", 3, RunPhase::Succeeded, true),
            Err(AgentRunError::RunNotFound)
        );
        assert!(owner.start_run(400, snapshot()).is_err());
        assert_eq!(owner.effect_journal_bytes_for_test(&path).unwrap(), bytes);
    }
}

#[test]
fn inconsistent_terminal_request_is_rejected_on_reopen() {
    let temp = temp();
    let path = journal_path(&temp);
    let mut owner = entered(&path);
    owner
        .observe_terminal("run.1", 3, RunPhase::Succeeded, true)
        .unwrap();
    drop(owner);
    let raw = std::fs::read_to_string(&path).unwrap();
    let changed = raw.replace("\"terminal_observed\":true", "\"terminal_observed\":false");
    assert_ne!(raw, changed);
    std::fs::write(&path, changed).unwrap();
    let mut owner = AgentRunCoordinator::compose_runtime(composition()).unwrap();
    assert_eq!(
        owner.open_effect_frontier(&path),
        Err(AgentRunError::EffectFrontierCorrupt)
    );
}

#[test]
fn terminal_native_crash_child() {
    let Ok(path) = std::env::var("HEPTA_CODEX_TERMINAL_CHILD_PATH") else {
        return;
    };
    let path = PathBuf::from(path);
    let mut owner = entered(&path);
    owner
        .observe_terminal("run.1", 3, RunPhase::Succeeded, true)
        .unwrap();
    crate::codex_effect_journal::crash_cut("terminal-after-publish");
}

#[test]
fn actual_process_kill_preserves_terminal_write_and_reply_loss_cuts() {
    use std::io::BufRead;
    use std::io::BufReader;
    use std::process::Command;
    use std::process::Stdio;
    use std::time::Duration;
    for cut in [
        "terminal-before-write",
        "terminal-after-write",
        "terminal-after-fsync",
        "terminal-after-publish",
    ] {
        let temp = temp();
        let path = journal_path(&temp);
        let mut child = Command::new(std::env::current_exe().unwrap())
            .args([
                "--exact",
                "lane_b_runtime::codex_effect::tests::terminal_tests::terminal_native_crash_child",
                "--nocapture",
            ])
            .env("HEPTA_CODEX_TERMINAL_CHILD_PATH", &path)
            .env("HEPTA_CODEX_OWNER_CRASH_CUT", cut)
            .stdout(Stdio::piped())
            .stderr(Stdio::inherit())
            .spawn()
            .unwrap();
        let output = child.stdout.take().unwrap();
        let (tx, rx) = std::sync::mpsc::channel();
        let reader = std::thread::spawn(move || {
            for line in BufReader::new(output).lines() {
                if line.unwrap().contains("HEPTA_CODEX_CUT_REACHED") {
                    let _ = tx.send(());
                    break;
                }
            }
        });
        let reached = rx.recv_timeout(Duration::from_secs(15));
        let _ = child.kill();
        let status = child.wait().unwrap();
        reader.join().unwrap();
        assert!(
            reached.is_ok(),
            "native child did not reach {cut}: {status}"
        );
        let mut owner = open(&path);
        let recorded = owner
            .effects
            .as_ref()
            .unwrap()
            .replay_terminal("run.1", 3, RunPhase::Succeeded, true)
            .unwrap();
        assert_eq!(recorded.is_some(), cut != "terminal-before-write");
        let result = owner
            .observe_terminal("run.1", 3, RunPhase::Succeeded, true)
            .unwrap();
        assert_eq!(result.idempotent, cut != "terminal-before-write");
        assert_eq!(result.revision, 4);
        assert!(result.terminal_observed);
        assert_eq!(owner.unresolved_run_count(), 0);
    }
}

#[test]
fn cancellation_winner_is_not_a_terminal_ack_and_remains_queryable_after_release() {
    let temp = temp();
    let path = journal_path(&temp);
    let mut owner = entered(&path);
    let (_, cancelled) = owner.cancel_run(400, "run.1", 3, "cancelled").unwrap();
    let first = owner.codex_revision_status(&binding(), 3).unwrap().unwrap();
    assert_eq!(first.expected_revision, 3);
    assert_eq!(first.binding, binding());
    assert_eq!(first.record.snapshot, snapshot());
    assert_eq!(first.record.incarnation, 1);
    assert_eq!(first.observation, None);
    let mut cancelled_replay = cancelled.clone();
    cancelled_replay.idempotent = true;
    assert_eq!(first.record.effect_receipt(true), cancelled_replay);
    assert_eq!(
        owner.observe_terminal("run.1", 3, RunPhase::Cancelled, true),
        Err(AgentRunError::StaleRevision)
    );
    assert_eq!(owner.expire_deadlines(3400).unwrap(), 1);
    let second = owner.codex_revision_status(&binding(), 4).unwrap().unwrap();
    assert_eq!(second.observation, None);
    assert_eq!(second.record.phase, RunPhase::Indeterminate);
    assert_eq!(second.record.revision, 5);
    let bytes = owner.effect_journal_bytes_for_test(&path).unwrap();
    assert_eq!(
        owner.cancel_run(3500, "run.1", 5, "cancelled"),
        Err(AgentRunError::TerminalObservationRequired)
    );
    assert_eq!(
        owner.mark_unresolved_indeterminate("owner lost").unwrap(),
        0
    );
    assert_eq!(owner.effect_journal_bytes_for_test(&path).unwrap(), bytes);
    let mut terminal = owner
        .observe_terminal("run.1", 5, RunPhase::Cancelled, true)
        .unwrap();
    owner.remove_closed_run("run.1", 6).unwrap();
    drop(owner);
    let mut owner = open(&path);
    let bytes = owner.effect_journal_bytes_for_test(&path).unwrap();
    let first = owner.codex_revision_status(&binding(), 3).unwrap().unwrap();
    let second = owner.codex_revision_status(&binding(), 4).unwrap().unwrap();
    let observed = owner.codex_revision_status(&binding(), 5).unwrap().unwrap();
    assert_eq!(first.record.effect_receipt(true), cancelled_replay);
    assert_eq!(first.observation, None);
    assert_eq!(second.record.revision, 5);
    assert_eq!(second.observation, None);
    terminal.idempotent = true;
    assert_eq!(observed.record.effect_receipt(true), terminal);
    assert_eq!(observed.observation, Some((RunPhase::Cancelled, true)));
    assert_eq!(
        owner.run("run.1"),
        Some(RunReceipt {
            idempotent: false,
            ..terminal.clone()
        })
    );
    assert!(
        owner
            .codex_revision_status(&binding(), 6)
            .unwrap()
            .is_none()
    );
    assert_eq!(owner.effect_journal_bytes_for_test(&path).unwrap(), bytes);
}

#[test]
fn historical_observation_query_keeps_the_exact_old_false_receipt() {
    let temp = temp();
    let path = journal_path(&temp);
    let mut owner = entered(&path);
    let mut uncertain = owner
        .observe_terminal("run.1", 3, RunPhase::Indeterminate, false)
        .unwrap();
    let mut terminal = owner
        .observe_terminal("run.1", 4, RunPhase::Succeeded, true)
        .unwrap();
    owner.remove_closed_run("run.1", 5).unwrap();
    drop(owner);
    let mut owner = open(&path);
    uncertain.idempotent = true;
    terminal.idempotent = true;
    let bytes = owner.effect_journal_bytes_for_test(&path).unwrap();
    let first = owner.codex_revision_status(&binding(), 3).unwrap().unwrap();
    let second = owner.codex_revision_status(&binding(), 4).unwrap().unwrap();
    assert_eq!(first.record.snapshot, snapshot());
    assert_eq!(first.record.effect_receipt(true), uncertain);
    assert_eq!(first.observation, Some((RunPhase::Indeterminate, false)));
    assert_eq!(second.record.effect_receipt(true), terminal);
    assert_eq!(second.observation, Some((RunPhase::Succeeded, true)));
    assert_eq!(
        owner.run("run.1"),
        Some(RunReceipt {
            idempotent: false,
            ..terminal.clone()
        })
    );
    assert_eq!(owner.effect_journal_bytes_for_test(&path).unwrap(), bytes);
}

#[test]
fn historical_revision_query_rejects_every_mismatched_binding_field() {
    let temp = temp();
    let path = journal_path(&temp);
    let mut owner = entered(&path);
    owner
        .observe_terminal("run.1", 3, RunPhase::Succeeded, true)
        .unwrap();
    let bytes = owner.effect_journal_bytes_for_test(&path).unwrap();
    for variant in 0..6 {
        let mut changed = binding();
        match variant {
            0 => changed.run_id = "absent".to_string(),
            1 => changed.generation += 1,
            2 => changed.expected_revision += 1,
            3 => changed.request_digest = "b".repeat(64),
            4 => changed.context_digest = "c".repeat(64),
            5 => changed.compilation_receipt_digest = "d".repeat(64),
            _ => unreachable!(),
        }
        if variant == 0 {
            assert!(owner.codex_revision_status(&changed, 3).unwrap().is_none());
        } else {
            assert_eq!(
                owner.codex_revision_status(&changed, 3).unwrap_err(),
                AgentRunError::Conflict
            );
        }
    }
    for revision in [0, u64::MAX] {
        assert_eq!(
            owner
                .codex_revision_status(&binding(), revision)
                .unwrap_err(),
            AgentRunError::InvalidIdentity("revision query")
        );
    }
    assert_eq!(owner.effect_journal_bytes_for_test(&path).unwrap(), bytes);
}

#[test]
fn schema_one_has_no_invented_revision_history() {
    let temp = temp();
    let path = journal_path(&temp);
    let mut owner = entered(&path);
    let receipt = owner.codex_effect_status(&binding()).unwrap().unwrap();
    drop(owner);
    let mut original = receipt;
    original.idempotent = false;
    let frame = serde_json::json!({
        "schema": 1,
        "agent_id": composition().agent_id,
        "predecessor": "0".repeat(64),
        "receipt": original,
        "legacy": false
    });
    let mut bytes = serde_json::to_vec(&frame).unwrap();
    bytes.push(b'\n');
    std::fs::write(&path, &bytes).unwrap();
    let mut owner = open(&path);
    assert!(owner.codex_effect_status(&binding()).unwrap().is_some());
    assert!(
        owner
            .codex_revision_status(&binding(), 3)
            .unwrap()
            .is_none()
    );
    assert_eq!(owner.reconciled_run_status("run.1").unwrap(), None);
    assert_eq!(owner.effect_journal_bytes_for_test(&path).unwrap(), bytes);
}

#[test]
fn historical_receipt_replay_rejects_owner_identity_changes_in_the_journal() {
    let temp = temp();
    let path = journal_path(&temp);
    let mut owner = entered(&path);
    owner
        .observe_terminal("run.1", 3, RunPhase::Succeeded, true)
        .unwrap();
    drop(owner);
    let original = std::fs::read_to_string(&path).unwrap();
    let all_lines: Vec<&str> = original.lines().collect();
    let original_lines: Vec<&str> = all_lines
        .iter()
        .copied()
        .filter(|line| serde_json::from_str::<serde_json::Value>(line).unwrap()["schema"] == 2)
        .collect();
    assert_eq!(original_lines.len(), 2);
    assert_eq!(all_lines.len(), 4);
    let prefix = all_lines[..all_lines.len() - 1].join("\n");
    for field in [
        "run_id",
        "generation",
        "request_digest",
        "objective_digest",
        "body_digest",
        "artifact_set_digest",
        "authority_epoch",
        "fence_digest",
        "deadline_ms",
        "incarnation",
        "context_digest",
        "compilation_receipt_digest",
    ] {
        let mut last: serde_json::Value = serde_json::from_str(original_lines[1]).unwrap();
        let record = &mut last["event"]["record"];
        match field {
            "run_id" => record["snapshot"][field] = serde_json::json!("run.other"),
            "generation" | "authority_epoch" | "deadline_ms" => {
                let value = record["snapshot"][field].as_u64().unwrap();
                record["snapshot"][field] = serde_json::json!(value + 1);
            }
            "incarnation" => record[field] = serde_json::json!(2),
            "context_digest" | "compilation_receipt_digest" => {
                record[field] = serde_json::json!("e".repeat(64));
            }
            _ => record["snapshot"][field] = serde_json::json!("e".repeat(64)),
        }
        let changed = format!("{}\n{}\n", prefix, serde_json::to_string(&last).unwrap());
        std::fs::write(&path, changed).unwrap();
        let mut owner = AgentRunCoordinator::compose_runtime(composition()).unwrap();
        assert_eq!(
            owner.open_effect_frontier(&path),
            Err(AgentRunError::EffectFrontierCorrupt)
        );
    }
}

#[test]
fn configured_recovery_cannot_import_or_reuse_a_ram_only_owner() {
    let temp = temp();
    let path = journal_path(&temp);
    let mut owner = entered(&path);
    owner.mark_unresolved_indeterminate("owner lost").unwrap();
    let recovery = RunRecovery {
        snapshot: snapshot(),
        revision: 4,
        context_digest: "7".repeat(64),
        compilation_receipt_digest: "8".repeat(64),
        cancel_reason: Some("owner lost".to_string()),
    };
    let bytes = owner.effect_journal_bytes_for_test(&path).unwrap();
    let retained = owner.recover_indeterminate(recovery.clone()).unwrap();
    assert!(retained.idempotent);
    assert_eq!(retained.revision, 4);
    assert_eq!(owner.effect_journal_bytes_for_test(&path).unwrap(), bytes);
    let terminal = owner
        .observe_terminal("run.1", 4, RunPhase::Failed, true)
        .unwrap();
    owner.remove_closed_run("run.1", 5).unwrap();
    let bytes = owner.effect_journal_bytes_for_test(&path).unwrap();
    assert_eq!(
        owner.recover_indeterminate(recovery.clone()),
        Err(AgentRunError::Conflict)
    );
    drop(owner);
    let mut owner = open(&path);
    assert_eq!(
        owner.recover_indeterminate(recovery.clone()),
        Err(AgentRunError::Conflict)
    );
    let mut unknown = recovery;
    unknown.snapshot.run_id = "absent".to_string();
    assert_eq!(
        owner.recover_indeterminate(unknown),
        Err(AgentRunError::Conflict)
    );
    assert_eq!(owner.run("run.1"), Some(terminal));
    assert_eq!(owner.run("absent"), None);
    assert_eq!(owner.effect_journal_bytes_for_test(&path).unwrap(), bytes);
}

#[test]
fn released_success_retains_exact_read_only_history_without_recreating_active_run() {
    let temp = temp();
    let path = journal_path(&temp);
    let mut owner = entered(&path);
    let mut terminal = owner
        .observe_terminal("run.1", 3, RunPhase::Succeeded, true)
        .unwrap_or_else(|error| panic!("commit terminal success: {error:?}"));
    let released = owner
        .remove_closed_run("run.1", 4)
        .unwrap_or_else(|error| panic!("release terminal success: {error:?}"));
    assert_eq!(released, terminal);
    assert_eq!(owner.run("run.1"), Some(terminal.clone()));
    let bytes = owner
        .effect_journal_bytes_for_test(&path)
        .unwrap_or_else(|error| panic!("read committed owner journal: {error}"));
    drop(owner);

    let mut owner = open(&path);
    terminal.idempotent = true;
    let saved = owner
        .codex_revision_status(&binding(), 3)
        .unwrap_or_else(|error| panic!("query exact terminal history: {error:?}"))
        .unwrap_or_else(|| panic!("released terminal history disappeared"));
    assert_eq!(saved.binding, binding());
    assert_eq!(saved.expected_revision, 3);
    assert_eq!(saved.record.snapshot, snapshot());
    assert_eq!(saved.record.effect_receipt(true), terminal);
    assert_eq!(saved.observation, Some((RunPhase::Succeeded, true)));
    assert_eq!(
        owner.run("run.1"),
        Some(RunReceipt {
            idempotent: false,
            ..terminal.clone()
        })
    );
    assert_eq!(owner.remove_closed_run("run.1", 4), Ok(terminal.clone()));
    assert_eq!(owner.active_run_count(), 0);
    assert_eq!(owner.unresolved_run_count(), 0);
    assert!(
        owner
            .observe_terminal("run.1", 4, RunPhase::Succeeded, true)
            .is_err()
    );
    assert!(owner.start_run(400, snapshot()).is_err());
    assert_eq!(
        owner
            .effect_journal_bytes_for_test(&path)
            .unwrap_or_else(|error| panic!("re-read committed owner journal: {error}")),
        bytes
    );
}
