#![cfg(unix)]
//! Public read adapter, canonical Cell transitions, actual file bytes and real
//! durable operation/learning owners. The feature backend is a bounded fixture.

use std::fs::File;
use std::io::Seek;
use std::io::SeekFrom;

use codex_hepta_agentd::*;
use codex_hepta_contracts::FinalUseRevocations;
use codex_hepta_learning_ledger::*;
use codex_hepta_operations::*;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::Generation;

#[path = "support/read_action_cell.rs"]
mod cell;
#[path = "support/read_action_faults.rs"]
mod faults;
#[path = "../src/native_terminal_owners_test_support.rs"]
mod owners;

use cell::TestResult;
use cell::digest;
use cell::id;

const CONTENT: &[u8] = b"skip\nheader\nanswer=42\nignored";
const APPROVED: std::ops::Range<u64> = 5..22;

#[tokio::test]
async fn cell_selected_actions_drive_distinct_ranges_and_observer_scores_actual_bytes() -> TestResult
{
    for (input, action, expected, score) in [
        (
            0,
            ReadActionKindV1::FirstLine,
            &b"header\n"[..],
            FixedQ32::ZERO,
        ),
        (
            1,
            ReadActionKindV1::EntireApprovedRange,
            &b"header\nanswer=42\n"[..],
            FixedQ32::ONE,
        ),
        (2, ReadActionKindV1::Abstain, &b""[..], FixedQ32::ZERO),
    ] {
        let root = tempfile::tempdir()?;
        let path = root.path().join("approved");
        std::fs::write(&path, CONTENT)?;
        let mut original = File::open(&path)?;
        original.seek(SeekFrom::Start(2))?;
        let mut profile = ReadActionProfileV1::new(
            original.try_clone()?,
            digest("resource"),
            APPROVED,
            cell::definition().semantic_digest()?,
            Generation::new(7)?,
        )?;
        let (mut owner, choice) = cell::choice(&format!("read-{input}"), input)?;
        let proposal = profile.propose(
            &owner,
            &choice.scope,
            &choice.operation_id,
            choice.semantic_request_digest,
        )?;
        let intent = proposal.operation_intent().clone();
        let operations =
            DurableOperationStore::open(&root.path().join("operations.sqlite")).await?;
        let (authority, signed, claim) =
            cell::grant(&root.path().join("authority"), &operations, &intent).await?;

        // Generator commits the actual chosen ID and proposal before the read.
        let (mut ledger, signing) = owners::learning(
            &root.path().join("learning"),
            owners::WitnessMode::Writable,
            owners::now_ms()?,
        )?;
        let mut decision = owners::decision("typed-read")?;
        decision.episode_id = choice.scope.run_id.clone();
        decision.candidate_ids = choice
            .policy
            .iter()
            .map(|row| row.candidate_id.clone())
            .collect();
        decision.selected_candidate_id = choice.selected_candidate.clone();
        decision.completeness.candidate_count = 3;
        decision.completeness.candidates_digest = candidate_ids_digest_v2(&decision.candidate_ids);
        decision.completeness.canonical_order_digest =
            candidate_order_digest_v2(&decision.candidate_ids);
        decision.support_digest = intent.payload_digest;
        let evidence = signing.sign(
            LearningEvidenceRoleV1::Generator,
            &decision_signing_payload_v2(&decision)?,
        )?;
        let appended = ledger.append_decision(Digest32::ZERO, decision, &evidence, signing.now)?;

        let ReadActionExecutionV1::Acknowledged(receipt) = profile
            .execute(
                &mut owner,
                proposal,
                &operations,
                &authority,
                &signed,
                &claim,
            )
            .await?
        else {
            return Err("unsettled read".into());
        };
        assert_eq!(
            (
                receipt.selected_action(),
                receipt.bytes(),
                receipt.status(),
                receipt.source_state()
            ),
            (
                action,
                expected,
                &ReadActionPhysicalStatusV1::Completed,
                ReadActionSourceStateV1::Current
            )
        );
        assert_eq!(
            original.stream_position()?,
            2,
            "pread must not change the shared cursor"
        );
        let record = operations
            .operation(&intent.scope_id, &intent.operation_id)
            .await?
            .ok_or("record")?;
        assert_eq!(
            (record.state, record.dispatch_digest),
            (DurableOperationState::Dispatched, Some(receipt.digest()))
        );

        // An independent fixture Observer sees only the completed returned bytes.
        let value = if receipt.status() == &ReadActionPhysicalStatusV1::Completed
            && receipt
                .bytes()
                .windows(b"answer=42".len())
                .any(|part| part == b"answer=42")
        {
            FixedQ32::ONE
        } else {
            FixedQ32::ZERO
        };
        assert_eq!(value, score);
        let now = owners::now_ms()?;
        let outcome = AuthenticatedOutcomeV1 {
            record_id: id("read-outcome-record"),
            outcome_id: id("read-outcome"),
            episode_id: choice.scope.run_id,
            observer: signing.principals[1].clone(),
            observed_at: Some(now),
            value: Some(value),
            unit_profile_digest: digest("local-read-utility"),
            support_digest: receipt.digest(),
            watermark: OutcomeWatermarkV1 {
                latest_observable_at: now,
                expected_delay_profile_digest: digest("immediate-read"),
                terminality: OutcomeTerminalityV1::Terminal,
                censoring_reason: None,
                correction_predecessor: None,
                finalized_at: Some(now),
            },
        };
        let evidence = signing.sign(
            LearningEvidenceRoleV1::Observer,
            &outcome_signing_payload_v2(&outcome),
        )?;
        ledger.append_outcome(appended.chain_digest, outcome, &evidence, now)?;
    }
    Ok(())
}

#[tokio::test]
async fn file_identity_offset_range_and_fresh_content_are_bound_without_claiming_a_content_snapshot()
-> TestResult {
    let root = tempfile::tempdir()?;
    let path = root.path().join("approved");
    std::fs::write(&path, CONTENT)?;
    let mut profile = ReadActionProfileV1::new(
        File::open(&path)?,
        digest("resource"),
        APPROVED,
        cell::definition().semantic_digest()?,
        Generation::new(7)?,
    )?;
    let (mut owner, choice) = cell::choice("identity", 1)?;
    let proposal = profile.propose(
        &owner,
        &choice.scope,
        &choice.operation_id,
        choice.semantic_request_digest,
    )?;
    let operations = DurableOperationStore::open(&root.path().join("operations.sqlite")).await?;
    let (authority, signed, claim) = cell::grant(
        &root.path().join("authority"),
        &operations,
        proposal.operation_intent(),
    )
    .await?;
    // Same inode, different content: the observation must report the new bytes.
    std::fs::write(&path, b"skip\nheader\nanswer=99\nignored")?;
    let moved = root.path().join("original-inode");
    std::fs::rename(&path, &moved)?;
    std::fs::write(
        &path,
        b"skip\nreplacement contents outside approved descriptor",
    )?;
    let mut replacement = ReadActionProfileV1::new(
        File::open(&path)?,
        digest("resource"),
        APPROVED,
        cell::definition().semantic_digest()?,
        Generation::new(7)?,
    )?;
    let replacement_proposal = replacement.propose(
        &owner,
        &choice.scope,
        &choice.operation_id,
        choice.semantic_request_digest,
    )?;
    assert_ne!(
        replacement_proposal.operation_intent().payload_digest,
        proposal.operation_intent().payload_digest
    );
    assert!(matches!(
        replacement
            .execute(
                &mut owner,
                proposal.clone(),
                &operations,
                &authority,
                &signed,
                &claim
            )
            .await,
        Err(ReadActionErrorV1::Binding(_))
    ));
    let shorter = ReadActionProfileV1::new(
        File::open(&moved)?,
        digest("resource"),
        5..12,
        cell::definition().semantic_digest()?,
        Generation::new(7)?,
    )?;
    let shorter_proposal = shorter.propose(
        &owner,
        &choice.scope,
        &choice.operation_id,
        choice.semantic_request_digest,
    )?;
    assert_ne!(
        shorter_proposal.operation_intent().payload_digest,
        proposal.operation_intent().payload_digest
    );
    let ReadActionExecutionV1::Acknowledged(receipt) = profile
        .execute(
            &mut owner,
            proposal,
            &operations,
            &authority,
            &signed,
            &claim,
        )
        .await?
    else {
        return Err("unsettled read".into());
    };
    assert_eq!(
        (receipt.bytes(), receipt.source_state()),
        (
            &b"header\nanswer=99\n"[..],
            ReadActionSourceStateV1::Current
        )
    );
    Ok(())
}

#[test]
fn executor_generation_fences_but_does_not_rename_the_same_logical_action() -> TestResult {
    let root = tempfile::tempdir()?;
    let path = root.path().join("approved");
    std::fs::write(&path, CONTENT)?;
    let (owner, choice) = cell::choice("fencing", 0)?;
    let mut intents = Vec::new();
    for generation in [7, 8] {
        let profile = ReadActionProfileV1::new(
            File::open(&path)?,
            digest("resource"),
            APPROVED,
            cell::definition().semantic_digest()?,
            Generation::new(generation)?,
        )?;
        intents.push(
            profile
                .propose(
                    &owner,
                    &choice.scope,
                    &choice.operation_id,
                    choice.semantic_request_digest,
                )?
                .operation_intent()
                .clone(),
        );
    }
    assert_ne!(intents[0].owner_generation, intents[1].owner_generation);
    assert_eq!(intents[0].semantic_digest(), intents[1].semantic_digest());
    assert_eq!(
        intents[0].final_use_binding(),
        intents[1].final_use_binding()
    );
    Ok(())
}

#[tokio::test]
async fn stale_cell_and_revoked_final_use_never_reach_file_dispatch() -> TestResult {
    let root = tempfile::tempdir()?;
    let path = root.path().join("approved");
    std::fs::write(&path, CONTENT)?;
    let mut profile = ReadActionProfileV1::new(
        File::open(&path)?,
        digest("resource"),
        APPROVED,
        cell::definition().semantic_digest()?,
        Generation::new(7)?,
    )?;
    let (mut owner, choice) = cell::choice("source", 0)?;
    let proposal = profile.propose(
        &owner,
        &choice.scope,
        &choice.operation_id,
        choice.semantic_request_digest,
    )?;
    let operations = DurableOperationStore::open(&root.path().join("operations.sqlite")).await?;
    let (authority, signed, claim) = cell::grant(
        &root.path().join("authority"),
        &operations,
        proposal.operation_intent(),
    )
    .await?;
    authority.update_revocations(FinalUseRevocations {
        authority_epoch: 9,
        revision: 2,
        revoked_grant_ids: [signed.grant.grant_id.clone()].into(),
    })?;
    assert!(matches!(
        profile
            .execute(
                &mut owner,
                proposal.clone(),
                &operations,
                &authority,
                &signed,
                &claim
            )
            .await,
        Err(ReadActionErrorV1::Operation(_))
    ));
    owner.reset_at_frontier(
        &choice.scope,
        digest("new-frontier"),
        /*writer_epoch*/ 2,
    )?;
    assert!(matches!(
        profile
            .execute(
                &mut owner,
                proposal.clone(),
                &operations,
                &authority,
                &signed,
                &claim
            )
            .await,
        Err(ReadActionErrorV1::Binding(_))
    ));
    let record = operations
        .operation(&claim.intent.scope_id, &claim.intent.operation_id)
        .await?
        .ok_or("record")?;
    assert_eq!(
        (record.state, record.dispatch_digest),
        (DurableOperationState::Prepared, None)
    );
    assert!(
        profile
            .propose(
                &owner,
                &choice.scope,
                &choice.operation_id,
                choice.semantic_request_digest
            )
            .is_err()
    );
    Ok(())
}

#[tokio::test]
async fn truncation_before_entry_is_refused_but_failed_read_is_an_observed_fact() -> TestResult {
    for write_only in [false, true] {
        let root = tempfile::tempdir()?;
        let path = root.path().join("approved");
        std::fs::write(&path, CONTENT)?;
        let file = if write_only {
            std::fs::OpenOptions::new().write(true).open(&path)?
        } else {
            File::open(&path)?
        };
        let mut profile = ReadActionProfileV1::new(
            file,
            digest("resource"),
            APPROVED,
            cell::definition().semantic_digest()?,
            Generation::new(7)?,
        )?;
        let (mut owner, choice) = cell::choice("io-boundary", 0)?;
        let proposal = profile.propose(
            &owner,
            &choice.scope,
            &choice.operation_id,
            choice.semantic_request_digest,
        )?;
        let operations =
            DurableOperationStore::open(&root.path().join("operations.sqlite")).await?;
        let (authority, signed, claim) = cell::grant(
            &root.path().join("authority"),
            &operations,
            proposal.operation_intent(),
        )
        .await?;
        if !write_only {
            std::fs::write(&path, b"tiny")?;
        }
        let result = profile
            .execute(
                &mut owner,
                proposal,
                &operations,
                &authority,
                &signed,
                &claim,
            )
            .await;
        if write_only {
            let ReadActionExecutionV1::Acknowledged(receipt) = result? else {
                return Err("unsettled read".into());
            };
            assert!(matches!(
                receipt.status(),
                ReadActionPhysicalStatusV1::Failed(_)
            ));
            assert_eq!(receipt.bytes(), b"");
        } else {
            assert!(matches!(result, Err(ReadActionErrorV1::Binding(_))));
        }
        let record = operations
            .operation(&claim.intent.scope_id, &claim.intent.operation_id)
            .await?
            .ok_or("record")?;
        assert_eq!(
            record.state,
            if write_only {
                DurableOperationState::Dispatched
            } else {
                DurableOperationState::Prepared
            }
        );
    }
    Ok(())
}

#[tokio::test]
async fn source_drift_at_entry_refuses_and_drift_after_read_preserves_the_fact() -> TestResult {
    for snapshot_number in [2, 3] {
        let root = tempfile::tempdir()?;
        let path = root.path().join("approved");
        std::fs::write(&path, CONTENT)?;
        let mut profile = ReadActionProfileV1::new(
            File::open(&path)?,
            digest("resource"),
            APPROVED,
            cell::definition().semantic_digest()?,
            Generation::new(7)?,
        )?;
        let (owner, choice) = cell::choice("drift", 0)?;
        let proposal = profile.propose(
            &owner,
            &choice.scope,
            &choice.operation_id,
            choice.semantic_request_digest,
        )?;
        let mut owner = faults::Owner::new(owner, faults::AtSnapshot::Drift(snapshot_number));
        let operations =
            DurableOperationStore::open(&root.path().join("operations.sqlite")).await?;
        let (authority, signed, claim) = cell::grant(
            &root.path().join("authority"),
            &operations,
            proposal.operation_intent(),
        )
        .await?;
        let result = profile
            .execute(
                &mut owner,
                proposal,
                &operations,
                &authority,
                &signed,
                &claim,
            )
            .await;
        if snapshot_number == 2 {
            assert!(matches!(result, Err(ReadActionErrorV1::Binding(_))));
        } else {
            let ReadActionExecutionV1::Acknowledged(receipt) = result? else {
                return Err("unsettled read".into());
            };
            assert_eq!(
                (receipt.bytes(), receipt.source_state()),
                (&b"header\n"[..], ReadActionSourceStateV1::Changed)
            );
        }
        let record = operations
            .operation(&claim.intent.scope_id, &claim.intent.operation_id)
            .await?
            .ok_or("record")?;
        assert_eq!(
            record.state,
            if snapshot_number == 2 {
                DurableOperationState::Prepared
            } else {
                DurableOperationState::Dispatched
            }
        );
    }
    Ok(())
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn writeback_failure_retains_observation_and_reopen_does_not_reexecute_unknown_action()
-> TestResult {
    let root = tempfile::tempdir()?;
    let path = root.path().join("approved");
    std::fs::write(&path, CONTENT)?;
    let mut profile = ReadActionProfileV1::new(
        File::open(&path)?,
        digest("resource"),
        APPROVED,
        cell::definition().semantic_digest()?,
        Generation::new(7)?,
    )?;
    let (owner, choice) = cell::choice("unknown", 1)?;
    let proposal = profile.propose(
        &owner,
        &choice.scope,
        &choice.operation_id,
        choice.semantic_request_digest,
    )?;
    let operations = DurableOperationStore::open(&root.path().join("operations.sqlite")).await?;
    let mut owner = faults::Owner::new(
        owner,
        faults::AtSnapshot::CloseAfterRead(operations.clone()),
    );
    let (authority, signed, claim) = cell::grant(
        &root.path().join("authority"),
        &operations,
        proposal.operation_intent(),
    )
    .await?;
    let ReadActionExecutionV1::ObservedUnsettled { receipt, reason } = profile
        .execute(
            &mut owner,
            proposal.clone(),
            &operations,
            &authority,
            &signed,
            &claim,
        )
        .await?
    else {
        return Err("expected post-read writeback failure".into());
    };
    assert!(!reason.is_empty());
    assert_eq!(receipt.bytes(), b"header\nanswer=42\n");
    let reopened = DurableOperationStore::open(operations.path()).await?;
    let record = reopened
        .operation(&claim.intent.scope_id, &claim.intent.operation_id)
        .await?
        .ok_or("record")?;
    assert_eq!(
        (record.state, record.dispatch_digest),
        (DurableOperationState::Dispatching, None)
    );
    assert_eq!(
        reopened.prepare_intent(&claim.intent).await?.disposition,
        PrepareDisposition::AlreadyPresent
    );
    for generation in [7, 8] {
        assert_eq!(
            reopened
                .claim_next(
                    &claim.intent.destination,
                    &id("recovery-worker"),
                    Generation::new(generation)?,
                    std::time::Duration::from_secs(30)
                )
                .await?,
            None,
            "unknown operations cannot issue another claim even to a newer owner"
        );
    }
    std::fs::write(&path, b"skip\nheader\nanswer=99\nignored")?;
    assert!(matches!(
        profile
            .execute(&mut owner, proposal, &reopened, &authority, &signed, &claim)
            .await,
        Err(ReadActionErrorV1::Operation(_))
    ));
    assert_eq!(
        reopened
            .operation(&claim.intent.scope_id, &claim.intent.operation_id)
            .await?,
        Some(record)
    );
    assert_eq!(
        owner.snapshot_count(),
        4,
        "a rejected replay must not enter or re-read"
    );
    Ok(())
}
