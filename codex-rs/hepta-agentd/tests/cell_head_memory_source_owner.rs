//! Actual Memory policies through strict fit/persist; numerical data and model
//! clock/frontier remain explicit fixtures, not independent users or teachers.
#![cfg(unix)]

use codex_hepta_agentd::CellHeadMemoryReplayTargetV1;
use codex_hepta_agentd::CellHeadSourceSetModelUpdateLeaseV1;
use codex_hepta_agentd::cell_head_source_set_model_update_binding_v1;
use codex_hepta_agentd::with_cell_head_memory_replay_v1;
use codex_hepta_neuron::*;
use codex_hepta_types::AuthorityPosture;
use pretty_assertions::assert_eq;
use std::sync::Arc;
use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;

#[path = "support/cell_head_memory_source.rs"]
mod memory;
#[path = "support/cell_head_source_set_model_update.rs"]
mod numerical;
use memory::*;
use numerical::*;

type Journal = CellHeadSourceSetTrainingJournalV1<WatchedWitness>;

struct MemoryReplayInputs<'a> {
    memory: &'a MemoryFixture,
    target: &'a CellHeadMemoryReplayTargetV1,
    rows: &'a CellHeadSourceRowsViewV1,
}

async fn preview(
    root: &std::path::Path,
    n: &Numerical,
    sources: &Sources,
    learner: &CellHeadUpdateLearnerV1<'_>,
    request: &CellUpdateRequestV1,
    replay: &MemoryReplayInputs<'_>,
    checks: Arc<AtomicUsize>,
) -> TestResult<(Journal, CellHeadSourceSetTrainingPreviewV1)> {
    let memory = replay.memory;
    let target = replay.target;
    let rows = replay.rows;
    let original = file(root, "strict-attempt")?;
    let witness = WatchedWitness {
        original: witness(root)?,
        probe_pools: memory.probe_pools.clone(),
        checks,
    };
    let result = with_cell_head_memory_replay_v1(
        &memory.consumer,
        target,
        rows,
        &memory.groups,
        &memory.owners(),
        budget(),
        |entry| {
            let mut owners = sources.owners(n);
            owners.sources = entry.source_grants().to_vec();
            let mut journal = CellHeadSourceSetTrainingJournalV1::open(original, witness, owners)?;
            let preview = journal.preview(learner, request, &n.binding)?;
            Ok((journal, preview))
        },
    )
    .await?;
    result.source_postcheck?;
    Ok(result.outcome?)
}

#[tokio::test]
async fn actual_memory_sources_cover_strict_fit_persistence_and_cold_readback() -> TestResult {
    let root = tempfile::tempdir()?;
    let n = numerical()?;
    let sources = Sources::new(&n)?;
    let mut learner = sources.learner(&n)?;
    let request = n.request(&learner)?;
    let rows = learner.source_rows_view(&n.binding)?;
    let target = CellHeadMemoryReplayTargetV1::new(&n.parent, &n.binding, &n.data.scope)?;
    let memory = MemoryFixture::new(root.path(), &target, &rows).await?;
    let checks = Arc::new(AtomicUsize::new(0));
    let (mut journal, preview) = preview(
        root.path(),
        &n,
        &sources,
        &learner,
        &request,
        &MemoryReplayInputs {
            memory: &memory,
            target: &target,
            rows: &rows,
        },
        checks.clone(),
    )
    .await?;
    assert_eq!(preview.owners().sources.len(), 4);
    let (_, _, owner) = authority(root.path())?;
    owner.put_lease(
        lease(cell_head_source_set_model_update_binding_v1(&preview)?),
        /*expected_revision*/ 0,
    )?;
    let model =
        CellHeadSourceSetModelUpdateLeaseV1::new(owner.verifier(), id(LEASE), /*revision*/ 1)?;
    let result = with_cell_head_memory_replay_v1(
        &memory.consumer,
        &target,
        &rows,
        &memory.groups,
        &memory.owners(),
        budget(),
        |entry| {
            let mut authorization = entry.authorization(&model);
            journal
                .admit(&mut learner, &request, &n.binding, &mut authorization)?
                .run()
        },
    )
    .await?;
    result.source_postcheck?;
    let completion = result.outcome?;
    assert!(matches!(
        completion.attempt.result,
        Ok(CellUpdateOutcomeV1::Candidate(_))
    ));
    assert_eq!(completion.attempt.authority, AuthorityPosture::DENY_ALL);
    assert_eq!(learner.attempt_receipt(), Some(&completion.attempt));
    // Original admission and completion witness CAS each observe both real
    // owner databases refusing another BEGIN IMMEDIATE with SQLite BUSY.
    assert_eq!(checks.load(Ordering::SeqCst), 4);
    let status = journal.readback(&request)?;
    drop(journal);
    let mut cold = open_journal(root.path(), preview.owners().clone())?;
    assert_eq!(cold.readback(&request)?, status);
    let mut fresh = sources.learner(&n)?;
    let retry = with_cell_head_memory_replay_v1(
        &memory.consumer,
        &target,
        &rows,
        &memory.groups,
        &memory.owners(),
        budget(),
        |entry| {
            let mut authorization = entry.authorization(&model);
            cold.admit(&mut fresh, &request, &n.binding, &mut authorization)
                .map(drop)
        },
    )
    .await?;
    retry.source_postcheck?;
    assert_eq!(retry.outcome, Err(E::AttemptAlreadyAdmitted));
    assert!(fresh.attempt_receipt().is_none());
    memory.stores[0]
        .revoke_shared_experience(&memory.access[0], &memory.uses[0][0])
        .await?;
    assert!(
        with_cell_head_memory_replay_v1::<()>(
            &memory.consumer,
            &target,
            &rows,
            &memory.groups,
            &memory.owners(),
            budget(),
            |_| panic!("revoked shard entered")
        )
        .await
        .is_err()
    );
    Ok(())
}

#[tokio::test]
async fn source_revision_and_actual_memory_budget_change_refuse_the_old_preview() -> TestResult {
    let root = tempfile::tempdir()?;
    let n = numerical()?;
    let sources = Sources::new(&n)?;
    let mut learner = sources.learner(&n)?;
    let request = n.request(&learner)?;
    let rows = learner.source_rows_view(&n.binding)?;
    let target = CellHeadMemoryReplayTargetV1::new(&n.parent, &n.binding, &n.data.scope)?;
    let mut memory = MemoryFixture::new(root.path(), &target, &rows).await?;
    let (mut journal, preview) = preview(
        root.path(),
        &n,
        &sources,
        &learner,
        &request,
        &MemoryReplayInputs {
            memory: &memory,
            target: &target,
            rows: &rows,
        },
        Arc::new(AtomicUsize::new(0)),
    )
    .await?;
    let (_, _, owner) = authority(root.path())?;
    owner.put_lease(
        lease(cell_head_source_set_model_update_binding_v1(&preview)?),
        /*expected_revision*/ 0,
    )?;
    let model =
        CellHeadSourceSetModelUpdateLeaseV1::new(owner.verifier(), id(LEASE), /*revision*/ 1)?;
    let mut changed = budget();
    changed.maximum_elapsed_micros += 1;
    let result = with_cell_head_memory_replay_v1(
        &memory.consumer,
        &target,
        &rows,
        &memory.groups,
        &memory.owners(),
        changed,
        |entry| {
            let mut authorization = entry.authorization(&model);
            journal
                .admit(&mut learner, &request, &n.binding, &mut authorization)
                .map(drop)
        },
    )
    .await?;
    result.source_postcheck?;
    assert_eq!(result.outcome, Err(E::SourceUseDenied));
    let prior = memory.uses.clone();
    // The first consumer has released SQLite before this actual policy update.
    memory.renew_first().await?;
    let old: Vec<_> = memory
        .stores
        .iter()
        .zip(&prior)
        .map(|(store, expected)| codex_hepta_memory::SharedReplayOwnerV1 { store, expected })
        .collect();
    assert!(
        with_cell_head_memory_replay_v1::<()>(
            &memory.consumer,
            &target,
            &rows,
            &memory.groups,
            &old,
            budget(),
            |_| panic!("old policy revision entered")
        )
        .await
        .is_err()
    );
    let result = with_cell_head_memory_replay_v1(
        &memory.consumer,
        &target,
        &rows,
        &memory.groups,
        &memory.owners(),
        budget(),
        |entry| {
            let mut authorization = entry.authorization(&model);
            journal
                .admit(&mut learner, &request, &n.binding, &mut authorization)
                .map(drop)
        },
    )
    .await?;
    result.source_postcheck?;
    assert_eq!(result.outcome, Err(E::SourceUseDenied));
    assert_eq!(
        journal.readback(&request)?,
        CellHeadSourceSetTrainingStatusV1::Empty
    );
    assert!(learner.attempt_receipt().is_none());
    Ok(())
}

#[tokio::test]
async fn model_revocation_inside_live_source_entry_keeps_original_unknown_without_fit() -> TestResult
{
    let root = tempfile::tempdir()?;
    let n = numerical()?;
    let sources = Sources::new(&n)?;
    let mut learner = sources.learner(&n)?;
    let request = n.request(&learner)?;
    let rows = learner.source_rows_view(&n.binding)?;
    let target = CellHeadMemoryReplayTargetV1::new(&n.parent, &n.binding, &n.data.scope)?;
    let memory = MemoryFixture::new(root.path(), &target, &rows).await?;
    let checks = Arc::new(AtomicUsize::new(0));
    let (mut journal, preview) = preview(
        root.path(),
        &n,
        &sources,
        &learner,
        &request,
        &MemoryReplayInputs {
            memory: &memory,
            target: &target,
            rows: &rows,
        },
        checks.clone(),
    )
    .await?;
    let (_, _, owner) = authority(root.path())?;
    owner.put_lease(
        lease(cell_head_source_set_model_update_binding_v1(&preview)?),
        /*expected_revision*/ 0,
    )?;
    let model =
        CellHeadSourceSetModelUpdateLeaseV1::new(owner.verifier(), id(LEASE), /*revision*/ 1)?;
    let result = with_cell_head_memory_replay_v1(
        &memory.consumer,
        &target,
        &rows,
        &memory.groups,
        &memory.owners(),
        budget(),
        |entry| {
            let mut authorization = entry.authorization(&model);
            let permit = journal.admit(&mut learner, &request, &n.binding, &mut authorization)?;
            owner
                .revoke(
                    LEASE,
                    /*expected_revision*/ 1,
                    d("actual-model-revocation").into_array(),
                )
                .map_err(|_| E::AuthorizationUnavailable)?;
            permit.run()
        },
    )
    .await?;
    result.source_postcheck?;
    assert_eq!(result.outcome, Err(E::ModelUpdateDenied));
    assert_eq!(checks.load(Ordering::SeqCst), 2);
    assert!(learner.attempt_receipt().is_none());
    assert!(matches!(
        journal.readback(&request)?,
        CellHeadSourceSetTrainingStatusV1::AdmittedUnknown(_)
    ));
    Ok(())
}

#[tokio::test]
async fn complete_grants_reject_other_actual_rows_and_missing_or_reused_fragments() -> TestResult {
    let root = tempfile::tempdir()?;
    let n = numerical()?;
    let sources = Sources::new(&n)?;
    let rows = sources.learner(&n)?.source_rows_view(&n.binding)?;
    let target = CellHeadMemoryReplayTargetV1::new(&n.parent, &n.binding, &n.data.scope)?;
    let memory = MemoryFixture::new(root.path(), &target, &rows).await?;
    for mode in [
        "missing-group",
        "missing-fragment",
        "duplicate-fragment",
        "other-owner",
    ] {
        let mut groups = memory.groups.clone();
        match mode {
            "missing-group" => {
                groups.pop();
            }
            "missing-fragment" => {
                groups[0].policy_ids.pop();
            }
            "duplicate-fragment" => {
                let duplicate = groups[0].policy_ids[0].clone();
                groups[0].policy_ids.push(duplicate);
            }
            _ => {
                groups[0].owner_id = groups[1].owner_id.clone();
            }
        }
        let result = with_cell_head_memory_replay_v1::<()>(
            &memory.consumer,
            &target,
            &rows,
            &groups,
            &memory.owners(),
            budget(),
            |_| panic!("incomplete owner-bound group entered"),
        )
        .await?;
        result.source_postcheck?;
        assert!(result.outcome.is_err(), "{mode}");
    }
    let mut changed = Numerical::new_with_first_input(Q / 7, Q / 2)?;
    changed.data.scope.agent_id = n.data.scope.agent_id.clone();
    let changed_sources = Sources::new(&changed)?;
    let different = changed_sources
        .learner(&changed)?
        .source_rows_view(&changed.binding)?;
    let result = with_cell_head_memory_replay_v1::<()>(
        &memory.consumer,
        &target,
        &different,
        &memory.groups,
        &memory.owners(),
        budget(),
        |_| panic!("same IDs with different actual input entered"),
    )
    .await?;
    result.source_postcheck?;
    assert!(result.outcome.is_err());
    Ok(())
}
