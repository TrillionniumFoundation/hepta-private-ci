//! Real durable Ledger, Memory and ModelUpdate owners with explicit test keys.
//! Authored numeric rows do not establish independent-user learning or work.
#![cfg(unix)]

use codex_hepta_agentd::*;
use codex_hepta_learning_ledger::LearningEvidenceRoleV1;
use codex_hepta_neuron::*;
use codex_hepta_types::AuthorityPosture;
use std::sync::Arc;
use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;

#[allow(dead_code, reason = "reuse the exact original durable owner fixture")]
#[path = "support/terminal_cell_owner.rs"]
mod ledger;
use ledger as ledger_support;
#[path = "support/terminal_cell_recovery.rs"]
mod ledger_recovery;
#[path = "support/cell_head_memory_source.rs"]
mod memory;
#[path = "support/cell_head_source_set_model_update.rs"]
mod numerical;
#[path = "support/reserved_replay.rs"]
mod reserved;
use memory::*;
use numerical::*;
use reserved::ReservedFixture;

#[tokio::test]
async fn reserved_original_ancestry_reaches_actual_memory_fit_and_cold_completion() -> TestResult {
    let root = tempfile::tempdir()?;
    let n = numerical()?;
    let sources = Sources::new(&n)?;
    let mut learner = sources.learner(&n)?;
    let request = n.request(&learner)?;
    let rows = learner.source_rows_view(&n.binding)?;
    let target = CellHeadMemoryReplayTargetV1::new(&n.parent, &n.binding, &n.data.scope)?;
    let memory = MemoryFixture::new(root.path(), &target, &rows).await?;
    let reserved = ReservedFixture::new()?;
    let signatures = reserved.relations(&memory, &rows)?;
    let groups = reserved.groups(&memory, &signatures);
    let owners = memory.owners();
    let checks = Arc::new(AtomicUsize::new(0));
    let original = file(root.path(), "strict-attempt")?;
    let witness = WatchedWitness {
        original: witness(root.path())?,
        probe_pools: memory.probe_pools.clone(),
        checks: checks.clone(),
    };
    let previewed = with_cell_head_reserved_memory_replay_v1(
        CellHeadReservedMemoryRequestV1 {
            consumer: &memory.consumer,
            target: &target,
            actual_rows: &rows,
            groups: &groups,
            owners: &owners,
            budget: budget(),
            clock: &reserved.clock,
        },
        |entry| {
            let mut bindings = sources.owners(&n);
            bindings.sources = entry.source_grants().to_vec();
            let mut journal =
                CellHeadSourceSetTrainingJournalV1::open(original, witness, bindings)?;
            let preview = journal.preview(&learner, &request, &n.binding)?;
            Ok((journal, preview))
        },
    )
    .await?;
    previewed.source_postcheck?;
    let (mut journal, preview) = previewed.outcome?;
    assert_eq!(preview.owners().sources.len(), 4);
    let (_, _, owner) = authority(root.path())?;
    owner.put_lease(
        lease(cell_head_source_set_model_update_binding_v1(&preview)?),
        /*expected_revision*/ 0,
    )?;
    let model =
        CellHeadSourceSetModelUpdateLeaseV1::new(owner.verifier(), id(LEASE), /*revision*/ 1)?;
    let result = with_cell_head_reserved_memory_replay_v1(
        CellHeadReservedMemoryRequestV1 {
            consumer: &memory.consumer,
            target: &target,
            actual_rows: &rows,
            groups: &groups,
            owners: &owners,
            budget: budget(),
            clock: &reserved.clock,
        },
        |entry| {
            let mut authorization = entry.authorization(&model);
            journal
                .admit(&mut learner, &request, &n.binding, &mut authorization)?
                .run()
        },
    )
    .await?;
    result.source_postcheck?;
    let completed = result.outcome?;
    assert!(matches!(
        completed.attempt.result,
        Ok(CellUpdateOutcomeV1::Candidate(_))
    ));
    assert_eq!(completed.attempt.authority, AuthorityPosture::DENY_ALL);
    assert_eq!(learner.attempt_receipt(), Some(&completed.attempt));
    assert_eq!(checks.load(Ordering::SeqCst), 4);
    let status = journal.readback(&request)?;
    drop(journal);
    let mut cold = open_journal(root.path(), preview.owners().clone())?;
    assert_eq!(cold.readback(&request)?, status);
    let mut retry_learner = sources.learner(&n)?;
    let retry = with_cell_head_reserved_memory_replay_v1(
        CellHeadReservedMemoryRequestV1 {
            consumer: &memory.consumer,
            target: &target,
            actual_rows: &rows,
            groups: &groups,
            owners: &owners,
            budget: budget(),
            clock: &reserved.clock,
        },
        |entry| {
            let mut authorization = entry.authorization(&model);
            cold.admit(&mut retry_learner, &request, &n.binding, &mut authorization)
                .map(drop)
        },
    )
    .await?;
    retry.source_postcheck?;
    assert_eq!(retry.outcome, Err(E::AttemptAlreadyAdmitted));
    assert!(retry_learner.attempt_receipt().is_none());
    Ok(())
}

#[tokio::test]
async fn reserved_relations_reject_substitutions_and_old_signature_domain_before_callback()
-> TestResult {
    let root = tempfile::tempdir()?;
    let n = numerical()?;
    let sources = Sources::new(&n)?;
    let rows = sources.learner(&n)?.source_rows_view(&n.binding)?;
    let target = CellHeadMemoryReplayTargetV1::new(&n.parent, &n.binding, &n.data.scope)?;
    let memory = MemoryFixture::new(root.path(), &target, &rows).await?;
    let reserved = ReservedFixture::new()?;
    let original = reserved.relations(&memory, &rows)?;
    for mode in 0..9 {
        let mut signed = original.clone();
        let first = &mut signed[0][0];
        match mode {
            0 => first.binding.typed_rows_digest = d("substituted-row-values"),
            1 => first.binding.reservation.reservation_chain_digest = d("foreign-ancestor"),
            2 => first.binding.reservation.canonical_trace_digest = d("different-output"),
            3 => first.binding.source.source_policy_revision += 1,
            4 => first.binding.source.consumer_workspace_digest = d("other-workspace"),
            5 => first.binding.generator_controller_id = id("another-controller"),
            6 => {
                first.evidence = ledger::sign(
                    reserved.writer.verifier(),
                    "generator",
                    LearningEvidenceRoleV1::Generator,
                    &decision_replay_binding_payload_v1(&first.binding.source)?,
                )
            }
            7 => {
                signed[0].pop();
            }
            8 => {
                signed[0].push(original[0][0].clone());
            }
            _ => unreachable!(),
        }
        // Re-sign changed claims: rejection must depend on the actual owners,
        // rather than only the signature's ordinary byte-integrity check.
        if mode < 6 {
            signed[0][0].evidence = ledger::sign(
                reserved.writer.verifier(),
                "generator",
                LearningEvidenceRoleV1::Generator,
                &reserved_decision_replay_payload_v1(&signed[0][0].binding)?,
            );
        }
        let groups = reserved.groups(&memory, &signed);
        let result = with_cell_head_reserved_memory_replay_v1::<()>(
            CellHeadReservedMemoryRequestV1 {
                consumer: &memory.consumer,
                target: &target,
                actual_rows: &rows,
                groups: &groups,
                owners: &memory.owners(),
                budget: budget(),
                clock: &reserved.clock,
            },
            |_| panic!("invalid signed relation entered the consumer"),
        )
        .await?;
        result.source_postcheck?;
        assert!(result.outcome.is_err(), "substitution {mode}");
    }
    let mut changed = Numerical::new_with_first_input(Q / 7, Q / 2)?;
    changed.data.scope.agent_id = n.data.scope.agent_id.clone();
    let changed_sources = Sources::new(&changed)?;
    let changed_rows = changed_sources
        .learner(&changed)?
        .source_rows_view(&changed.binding)?;
    assert!(
        verify_reserved_decision_replay_bindings_v1(
            &reserved.writer,
            &reserved.dataset,
            &memory.uses[0][0],
            &changed_rows,
            &original[0][..1],
            /*now*/ 50
        )
        .is_err()
    );
    Ok(())
}

#[tokio::test]
async fn actual_outcome_correction_and_memory_renewal_invalidate_old_source_relations() -> TestResult
{
    let root = tempfile::tempdir()?;
    let n = numerical()?;
    let sources = Sources::new(&n)?;
    let rows = sources.learner(&n)?.source_rows_view(&n.binding)?;
    let target = CellHeadMemoryReplayTargetV1::new(&n.parent, &n.binding, &n.data.scope)?;
    let mut memory = MemoryFixture::new(root.path(), &target, &rows).await?;
    let mut reserved = ReservedFixture::new()?;
    let original = reserved.relations(&memory, &rows)?;
    memory.renew_first().await?;
    let groups = reserved.groups(&memory, &original);
    let result = with_cell_head_reserved_memory_replay_v1::<()>(
        CellHeadReservedMemoryRequestV1 {
            consumer: &memory.consumer,
            target: &target,
            actual_rows: &rows,
            groups: &groups,
            owners: &memory.owners(),
            budget: budget(),
            clock: &reserved.clock,
        },
        |_| panic!("old source revision entered"),
    )
    .await?;
    result.source_postcheck?;
    assert_eq!(result.outcome, Err(E::SourceUseDenied));
    drop(groups);
    let current = reserved.relations(&memory, &rows)?;
    reserved.correct()?;
    let groups = reserved.groups(&memory, &current);
    let result = with_cell_head_reserved_memory_replay_v1::<()>(
        CellHeadReservedMemoryRequestV1 {
            consumer: &memory.consumer,
            target: &target,
            actual_rows: &rows,
            groups: &groups,
            owners: &memory.owners(),
            budget: budget(),
            clock: &reserved.clock,
        },
        |_| panic!("corrected frozen dataset entered"),
    )
    .await?;
    result.source_postcheck?;
    assert_eq!(result.outcome, Err(E::SourceUseDenied));
    Ok(())
}

#[tokio::test]
async fn signed_relation_and_reserved_dataset_survive_original_owner_cold_reopen() -> TestResult {
    let root = tempfile::tempdir()?;
    let n = numerical()?;
    let sources = Sources::new(&n)?;
    let rows = sources.learner(&n)?.source_rows_view(&n.binding)?;
    let target = CellHeadMemoryReplayTargetV1::new(&n.parent, &n.binding, &n.data.scope)?;
    let memory = MemoryFixture::new(root.path(), &target, &rows).await?;
    let reserved = ReservedFixture::new()?;
    let signatures = reserved.relations(&memory, &rows)?;
    let before = verify_reserved_decision_replay_bindings_v1(
        &reserved.writer,
        &reserved.dataset,
        &memory.uses[0][0],
        &rows,
        &signatures[0][..1],
        /*now*/ 50,
    )?;
    let frontier = reserved.writer.witness_frontier()?;
    drop(reserved.writer);
    let cold = reserved.files.recover_writer(64, frontier);
    let after = verify_reserved_decision_replay_bindings_v1(
        &cold,
        &reserved.dataset,
        &memory.uses[0][0],
        &rows,
        &signatures[0][..1],
        /*now*/ 50,
    )?;
    assert_eq!(before, after);
    assert!(
        verify_reserved_decision_replay_bindings_v1(
            &cold,
            &reserved.dataset,
            &memory.uses[0][0],
            &rows,
            &signatures[0][..1],
            /*now*/ 91
        )
        .is_err()
    );
    Ok(())
}

#[tokio::test]
async fn live_reserved_entry_rejects_future_issuance_and_expiry_during_consumption() -> TestResult {
    use ed25519_dalek::Signer;
    let root = tempfile::tempdir()?;
    let n = numerical()?;
    let sources = Sources::new(&n)?;
    let rows = sources.learner(&n)?.source_rows_view(&n.binding)?;
    let target = CellHeadMemoryReplayTargetV1::new(&n.parent, &n.binding, &n.data.scope)?;
    let memory = MemoryFixture::new(root.path(), &target, &rows).await?;
    let reserved = ReservedFixture::new()?;
    let original = reserved.relations(&memory, &rows)?;
    let mut future = original.clone();
    for relation in future.iter_mut().flatten() {
        relation.evidence.issued_at = 51;
        relation.evidence.signature = ed25519_dalek::SigningKey::from_bytes(&[1; 32])
            .sign(&relation.evidence.signing_bytes())
            .to_bytes();
    }
    let groups = reserved.groups(&memory, &future);
    let result = with_cell_head_reserved_memory_replay_v1::<()>(
        CellHeadReservedMemoryRequestV1 {
            consumer: &memory.consumer,
            target: &target,
            actual_rows: &rows,
            groups: &groups,
            owners: &memory.owners(),
            budget: budget(),
            clock: &reserved.clock,
        },
        |_| panic!("future-issued signature entered consumer"),
    )
    .await?;
    result.source_postcheck?;
    assert_eq!(result.outcome, Err(E::SourceUseDenied));
    let groups = reserved.groups(&memory, &original);
    reserved.clock.now.store(89, Ordering::SeqCst);
    let entered = std::cell::Cell::new(false);
    let result = with_cell_head_reserved_memory_replay_v1(
        CellHeadReservedMemoryRequestV1 {
            consumer: &memory.consumer,
            target: &target,
            actual_rows: &rows,
            groups: &groups,
            owners: &memory.owners(),
            budget: budget(),
            clock: &reserved.clock,
        },
        |entry| {
            entry.check_current()?;
            entered.set(true);
            // Advance the host authority clock in milliseconds inside the real
            // locked consumer; the Memory seconds grant remains current.
            reserved.clock.now.store(91, Ordering::SeqCst);
            entry.check_current()
        },
    )
    .await?;
    result.source_postcheck?;
    assert!(entered.get(), "expiry must occur inside the live consumer");
    assert_eq!(result.outcome, Err(E::SourceUseDenied));
    Ok(())
}
