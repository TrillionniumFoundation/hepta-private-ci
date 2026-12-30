#![cfg(test)]

use super::*;
use pretty_assertions::assert_eq;

fn attachment(value: &RunSnapshot) -> ContextAttachment {
    ContextAttachment {
        run_id: value.run_id.clone(),
        request_digest: value.request_digest.clone(),
        objective_digest: value.objective_digest.clone(),
        body_digest: value.body_digest.clone(),
        artifact_set_digest: value.artifact_set_digest.clone(),
        authority_epoch: value.authority_epoch,
        generation: value.generation,
        fence_digest: value.fence_digest.clone(),
        deadline_ms: value.deadline_ms,
        context_digest: "7".repeat(64),
        compilation_receipt_digest: "8".repeat(64),
    }
}

#[test]
fn admission_and_context_reopen_with_the_complete_snapshot_without_an_effect_receipt() {
    let temp = temp();
    let path = journal_path(&temp);
    let mut owner = open(&path);
    let admitted = owner.start_run(100, snapshot()).unwrap();
    drop(owner);
    let mut owner = open(&path);
    assert_eq!(owner.run("run.1"), Some(admitted.clone()));
    assert_eq!(
        owner.run_observation("run.1"),
        Some((snapshot(), 1, admitted))
    );
    assert_eq!(owner.active_run_count(), 1);
    assert_eq!(owner.unresolved_run_count(), 0);
    assert_eq!(owner.codex_effect_status(&binding()).unwrap(), None);
    let attached = owner
        .attach_context(200, 1, attachment(&snapshot()))
        .unwrap();
    drop(owner);

    let mut owner = open(&path);
    let bytes = owner.effect_journal_bytes_for_test(&path).unwrap();
    assert_eq!(owner.run("run.1"), Some(attached.clone()));
    assert_eq!(
        owner.run_observation("run.1"),
        Some((snapshot(), 1, attached.clone()))
    );
    assert_eq!(attached.phase, RunPhase::ContextAttached);
    assert_eq!(attached.revision, 2);
    assert!(!attached.terminal_observed);
    assert_eq!(owner.codex_effect_status(&binding()).unwrap(), None);
    assert!(
        owner
            .codex_revision_status(&binding(), 2)
            .unwrap()
            .is_none()
    );
    let mut replay = attached;
    replay.idempotent = true;
    assert_eq!(
        owner
            .attach_context(300, 1, attachment(&snapshot()))
            .unwrap(),
        replay
    );
    assert_eq!(owner.effect_journal_bytes_for_test(&path).unwrap(), bytes);
}

#[test]
fn pre_decision_cancellation_retains_an_idempotently_released_tombstone() {
    for attached in [false, true] {
        for action in ["cancel", "deadline", "drain"] {
            let temp = temp();
            let path = journal_path(&temp);
            let mut owner = open(&path);
            owner.start_run(100, snapshot()).unwrap();
            if attached {
                owner
                    .attach_context(200, 1, attachment(&snapshot()))
                    .unwrap();
            }
            let revision = if attached { 2 } else { 1 };
            match action {
                "cancel" => {
                    owner
                        .cancel_run(400, "run.1", revision, "cancelled")
                        .unwrap();
                }
                "deadline" => {
                    assert_eq!(owner.expire_deadlines(10_000).unwrap(), 1);
                }
                "drain" => {
                    assert_eq!(owner.begin_drain(400, "draining").unwrap(), 0);
                }
                _ => unreachable!(),
            }
            let closed = owner.run("run.1").unwrap();
            assert_eq!(closed.phase, RunPhase::Cancelled);
            assert_eq!(closed.revision, revision + 1);
            assert_eq!(owner.codex_effect_status(&binding()).unwrap(), None);
            assert_eq!(owner.active_run_count(), 0);
            assert_eq!(owner.unresolved_run_count(), 0);
            drop(owner);

            let mut owner = open(&path);
            assert_eq!(
                owner.run_observation("run.1"),
                Some((snapshot(), 1, closed.clone()))
            );
            assert_eq!(
                owner.remove_closed_run("run.1", closed.revision).unwrap(),
                closed
            );
            drop(owner);
            let mut owner = open(&path);
            let bytes = owner.effect_journal_bytes_for_test(&path).unwrap();
            assert_eq!(owner.run("run.1"), Some(closed.clone()));
            assert_eq!(
                owner.run_observation("run.1"),
                Some((snapshot(), 1, closed.clone()))
            );
            let mut replay = closed.clone();
            replay.idempotent = true;
            assert_eq!(
                owner.remove_closed_run("run.1", closed.revision).unwrap(),
                replay
            );
            assert_eq!(
                owner.remove_closed_run("run.1", closed.revision + 1),
                Err(AgentRunError::StaleRevision)
            );
            assert_eq!(
                owner.start_run(400, snapshot()),
                Err(AgentRunError::Conflict)
            );
            assert_eq!(owner.codex_effect_status(&binding()).unwrap(), None);
            assert!(
                owner
                    .codex_revision_status(&binding(), closed.revision)
                    .unwrap()
                    .is_none()
            );
            assert_eq!(owner.active_run_count(), 0);
            assert_eq!(owner.unresolved_run_count(), 0);
            assert_eq!(owner.effect_journal_bytes_for_test(&path).unwrap(), bytes);
            let mut next = snapshot();
            next.run_id = "run.2".to_string();
            let admitted = owner.start_run(400, next.clone()).unwrap();
            assert_eq!(owner.run_observation("run.2"), Some((next, 2, admitted)));
            assert_eq!(owner.active_run_count(), 1);
        }
    }
}

#[test]
fn released_pre_effect_abort_stays_negative_after_reopen() {
    let temp = temp();
    let path = journal_path(&temp);
    let mut owner = admitted(&path);
    let negative = owner
        .decide_codex_effect(
            300,
            binding(),
            CodexEffectDecision::AbortedBeforeEffect,
            Some("unsent".to_string()),
        )
        .unwrap();
    let closed = owner.run("run.1").unwrap();
    assert!(!closed.terminal_observed);
    assert_eq!(owner.remove_closed_run("run.1", 3).unwrap(), closed);
    drop(owner);
    let mut owner = open(&path);
    let bytes = owner.effect_journal_bytes_for_test(&path).unwrap();
    assert_eq!(owner.run("run.1"), Some(closed.clone()));
    assert_eq!(
        owner.run_observation("run.1"),
        Some((snapshot(), 1, closed.clone()))
    );
    let mut duplicate = closed;
    duplicate.idempotent = true;
    assert_eq!(owner.remove_closed_run("run.1", 3).unwrap(), duplicate);
    let mut expected = negative;
    expected.idempotent = true;
    assert_eq!(
        owner.codex_effect_status(&binding()).unwrap(),
        Some(expected)
    );
    assert_eq!(
        owner.observe_terminal("run.1", 3, RunPhase::Succeeded, true),
        Err(AgentRunError::RunNotFound)
    );
    assert!(
        owner
            .decide_codex_effect(400, binding(), CodexEffectDecision::Entered, None)
            .is_err()
    );
    assert_eq!(owner.active_run_count(), 0);
    assert_eq!(owner.unresolved_run_count(), 0);
    assert_eq!(owner.effect_journal_bytes_for_test(&path).unwrap(), bytes);
}

#[test]
fn first_decision_cannot_change_the_durable_admission_owner() {
    let temp = temp();
    let path = journal_path(&temp);
    let mut owner = admitted(&path);
    owner
        .decide_codex_effect(300, binding(), CodexEffectDecision::Entered, None)
        .unwrap();
    drop(owner);
    let original = std::fs::read_to_string(&path).unwrap();
    let lines: Vec<&str> = original.lines().collect();
    assert_eq!(lines.len(), 3);
    let prefix = lines[..2].join("\n");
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
        let mut frame: serde_json::Value = serde_json::from_str(lines[2]).unwrap();
        let record = &mut frame["event"]["record"];
        match field {
            "run_id" => record["snapshot"][field] = serde_json::json!("run.other"),
            "generation" | "authority_epoch" | "deadline_ms" => {
                let value = record["snapshot"][field].as_u64().unwrap();
                record["snapshot"][field] = serde_json::json!(value + 1);
            }
            "incarnation" => record[field] = serde_json::json!(2),
            "context_digest" | "compilation_receipt_digest" => {
                record[field] = serde_json::json!("e".repeat(64))
            }
            _ => record["snapshot"][field] = serde_json::json!("e".repeat(64)),
        }
        std::fs::write(
            &path,
            format!("{}\n{}\n", prefix, serde_json::to_string(&frame).unwrap()),
        )
        .unwrap();
        let mut owner = AgentRunCoordinator::compose_runtime(composition()).unwrap();
        assert_eq!(
            owner.open_effect_frontier(&path),
            Err(AgentRunError::EffectFrontierCorrupt)
        );
    }
}

#[test]
fn schema_two_decisions_and_released_receipts_remain_readable_without_schema_three() {
    let temp = temp();
    let path = journal_path(&temp);
    let mut owner = admitted(&path);
    owner
        .decide_codex_effect(300, binding(), CodexEffectDecision::Entered, None)
        .unwrap();
    let terminal = owner
        .observe_terminal("run.1", 3, RunPhase::Succeeded, true)
        .unwrap();
    owner.remove_closed_run("run.1", 4).unwrap();
    drop(owner);
    let original = std::fs::read_to_string(&path).unwrap();
    let mut legacy = Vec::new();
    let mut predecessor = "0".repeat(64);
    let mut frames = 0;
    for line in original.lines() {
        let mut frame: serde_json::Value = serde_json::from_str(line).unwrap();
        if frame["schema"] != 2 {
            continue;
        }
        frame["predecessor"] = serde_json::json!(predecessor);
        let mut bytes = serde_json::to_vec(&frame).unwrap();
        bytes.push(b'\n');
        predecessor = codex_hepta_types::Digest32::of_bytes(&bytes).to_string();
        legacy.extend_from_slice(&bytes);
        frames += 1;
    }
    assert_eq!(frames, 3);
    std::fs::write(&path, &legacy).unwrap();
    let mut owner = open(&path);
    assert_eq!(owner.run("run.1"), Some(terminal.clone()));
    assert_eq!(
        owner.run_observation("run.1"),
        Some((snapshot(), 1, terminal.clone()))
    );
    assert_eq!(owner.active_run_count(), 0);
    assert_eq!(owner.unresolved_run_count(), 0);
    let mut replay = terminal;
    replay.idempotent = true;
    assert_eq!(owner.remove_closed_run("run.1", 4).unwrap(), replay);
    assert_eq!(
        owner
            .observe_terminal("run.1", 3, RunPhase::Succeeded, true)
            .unwrap(),
        replay
    );
    assert!(
        owner
            .codex_effect_status(&binding())
            .unwrap()
            .unwrap()
            .idempotent
    );
    assert_eq!(owner.effect_journal_bytes_for_test(&path).unwrap(), legacy);
}

#[test]
fn configuring_a_frontier_cannot_import_an_ephemeral_admission() {
    let temp = temp();
    let path = journal_path(&temp);
    let mut owner = AgentRunCoordinator::compose_runtime(composition()).unwrap();
    owner.start_run(100, snapshot()).unwrap();
    owner.configure_effect_frontier(path.clone()).unwrap();
    assert_eq!(
        owner.reconciled_run_status("run.1"),
        Err(AgentRunError::Conflict)
    );
    assert!(std::fs::read(&path).unwrap().is_empty());
    drop(owner);
    let mut owner = open(&path);
    assert_eq!(owner.reconciled_run_status("run.1").unwrap(), None);
    assert_eq!(owner.codex_effect_status(&binding()).unwrap(), None);
}

#[test]
fn codex_effect_admission_crash_child() {
    let Ok(path) = std::env::var("HEPTA_CODEX_ADMISSION_CHILD_PATH") else {
        return;
    };
    let path = std::path::PathBuf::from(path);
    let action = std::env::var("HEPTA_CODEX_ADMISSION_CHILD_ACTION").unwrap();
    let mut owner = open(&path);
    owner.start_run(100, snapshot()).unwrap();
    match action.as_str() {
        "admission" => {}
        "preparation" => {
            owner
                .attach_context(200, 1, attachment(&snapshot()))
                .unwrap();
        }
        _ => panic!("unknown admission crash action"),
    }
    crate::codex_effect_journal::crash_cut(&format!("{action}-after-publish"));
}

#[test]
fn actual_process_kill_replays_admission_and_context_cuts() {
    use std::io::BufRead;
    use std::io::BufReader;
    use std::process::Command;
    use std::process::Stdio;
    use std::time::Duration;
    for action in ["admission", "preparation"] {
        for cut in [
            "before-write",
            "after-write",
            "after-fsync",
            "after-publish",
        ] {
            let temp = temp();
            let path = journal_path(&temp);
            let full_cut = format!("{action}-{cut}");
            let mut child = Command::new(std::env::current_exe().unwrap())
                .args(["--exact", "lane_b_runtime::codex_effect::tests::admission_tests::codex_effect_admission_crash_child", "--nocapture"])
                .env("HEPTA_CODEX_ADMISSION_CHILD_PATH", &path)
                .env("HEPTA_CODEX_ADMISSION_CHILD_ACTION", action)
                .env("HEPTA_CODEX_OWNER_CRASH_CUT", &full_cut)
                .stdout(Stdio::piped()).stderr(Stdio::inherit()).spawn().unwrap();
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
                "native child did not reach {full_cut}: {status}"
            );
            let mut owner = open(&path);
            let bytes = owner.effect_journal_bytes_for_test(&path).unwrap();
            if action == "admission" && cut == "before-write" {
                assert_eq!(owner.run("run.1"), None);
                assert_eq!(owner.active_run_count(), 0);
            } else {
                let record = owner.run("run.1").unwrap();
                let attached = action == "preparation" && cut != "before-write";
                assert_eq!(
                    record.phase,
                    if attached {
                        RunPhase::ContextAttached
                    } else {
                        RunPhase::Admitted
                    }
                );
                assert_eq!(record.revision, if attached { 2 } else { 1 });
                assert_eq!(
                    owner.run_observation("run.1"),
                    Some((snapshot(), 1, record))
                );
                assert_eq!(owner.active_run_count(), 1);
            }
            assert_eq!(owner.unresolved_run_count(), 0);
            assert_eq!(owner.codex_effect_status(&binding()).unwrap(), None);
            assert!(
                owner
                    .codex_revision_status(&binding(), 2)
                    .unwrap()
                    .is_none()
            );
            assert_eq!(owner.effect_journal_bytes_for_test(&path).unwrap(), bytes);
        }
    }
}
