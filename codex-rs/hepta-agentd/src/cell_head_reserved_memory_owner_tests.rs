//! Actual owner composition with authored fixture keys/rows, not production issuers.
#![cfg(unix)]

use super::*;
use codex_hepta_learning_ledger::LearningEvidenceRoleV1;
use codex_hepta_learning_ledger::ProductionReservedOutcomeV3;
use codex_hepta_learning_ledger::reserved_outcome_signing_payload_v3;
use codex_hepta_neuron::*;
use codex_hepta_types::AuthorityPosture;
use std::path::Path;
use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;
use std::time::Duration;

#[allow(dead_code, reason = "reuse original durable owner fixture unchanged")]
#[path = "../tests/support/terminal_cell_owner.rs"]
mod ledger;
#[path = "../tests/support/cell_head_memory_source.rs"]
mod memory;
#[path = "../tests/support/cell_head_source_set_model_update.rs"]
mod numerical;
#[path = "../tests/support/reserved_replay.rs"]
mod reserved_fixture;
use memory::*;
use numerical::E;
use numerical::*;
use reserved_fixture::ReservedFixture;

struct Setup {
    n: Numerical,
    sources: Sources,
    rows: CellHeadSourceRowsViewV1,
    target: CellHeadMemoryReplayTargetV1,
    memory: MemoryFixture,
    learning: Arc<IntuitionPolicyLearningSink>,
    host: AgentdIntuitionPolicyHostV1,
    dataset: ReservedDatasetSnapshotReceiptV1,
    outcome: ProductionReservedOutcomeV3,
    clock: Clock,
    relations: Vec<Vec<SignedReservedDecisionReplayBindingV1>>,
    _files: ledger::Fixture,
}

impl Setup {
    async fn new(root: &Path) -> TestResult<Self> {
        let n = numerical()?;
        let sources = Sources::new(&n)?;
        let rows = sources.learner(&n)?.source_rows_view(&n.binding)?;
        let target = CellHeadMemoryReplayTargetV1::new(&n.parent, &n.binding, &n.data.scope)?;
        let memory = MemoryFixture::new(root, &target, &rows).await?;
        let original = ReservedFixture::new()?;
        let relations = original.relations(&memory, &rows)?;
        let verifier = Arc::new(original.writer.verifier().clone());
        let learning = Arc::new(IntuitionPolicyLearningSink::new(original.writer));
        let host = AgentdIntuitionPolicyHostV1::new_product(
            memory.consumer.agent_id().clone(),
            1,
            verifier,
            crate::AgentdIntuitionPolicyPinsV2 {
                policy_profile_digest: d("profile"),
                policy_digest: d("policy"),
                policy_generation: codex_hepta_intuition::PolicyGeneration::new(1)?,
                objective_class_digest: d("objective-class"),
                model_artifact_digest: d("model"),
                scorer_contract_digest: d("scorer"),
                calibration_artifact_digest: d("calibration"),
                ood_artifact_digest: d("ood"),
                risk_rule_digest: d("risk"),
                rng_owner_digest: None,
            },
            Arc::clone(&learning),
        )?;
        Ok(Self {
            n,
            sources,
            rows,
            target,
            memory,
            learning,
            host,
            dataset: original.dataset,
            outcome: original.outcome,
            clock: original.clock,
            relations,
            _files: original.files,
        })
    }

    fn groups(&self) -> Vec<CellHeadReservedMemoryOwnerGroupV1<'_>> {
        self.memory
            .groups
            .iter()
            .zip(&self.relations)
            .map(|(payload, relations)| CellHeadReservedMemoryOwnerGroupV1 {
                payload: payload.clone(),
                dataset: &self.dataset,
                relations,
            })
            .collect()
    }

    fn request<'a>(
        &'a self,
        groups: &'a [CellHeadReservedMemoryOwnerGroupV1<'a>],
        owners: &'a [SharedReplayOwnerV1<'a>],
    ) -> CellHeadReservedMemoryOwnerRequestV1<'a> {
        CellHeadReservedMemoryOwnerRequestV1 {
            spawn_generation: 1,
            consumer: &self.memory.consumer,
            target: &self.target,
            actual_rows: &self.rows,
            groups,
            owners,
            budget: budget(),
            clock: &self.clock,
        }
    }
}

struct OwnerWitness {
    memory: WatchedWitness,
    learning: Arc<IntuitionPolicyLearningSink>,
    checks: Arc<AtomicUsize>,
}

impl AnchorWitnessStore for OwnerWitness {
    fn current(&self) -> Result<Option<JournalAnchor>, WitnessStoreError> {
        self.memory.current()
    }

    fn compare_and_swap(
        &mut self,
        previous: Option<JournalAnchor>,
        next: JournalAnchor,
    ) -> Result<(), WitnessStoreError> {
        assert!(matches!(
            self.learning.try_with_writer(|_| ()),
            Err(AgentdIntuitionPolicyError::LearningLockBusy)
        ));
        self.checks.fetch_add(1, Ordering::SeqCst);
        self.memory.compare_and_swap(previous, next)
    }
}

struct Prepared {
    journal: CellHeadSourceSetTrainingJournalV1<OwnerWitness>,
    preview: CellHeadSourceSetTrainingPreviewV1,
    writer_checks: Arc<AtomicUsize>,
    memory_checks: Arc<AtomicUsize>,
}

async fn preview(
    setup: &Setup,
    root: &Path,
    learner: &CellHeadUpdateLearnerV1<'_>,
    request: &CellUpdateRequestV1,
) -> TestResult<Prepared> {
    let writer_checks = Arc::new(AtomicUsize::new(0));
    let memory_checks = Arc::new(AtomicUsize::new(0));
    let witness = OwnerWitness {
        memory: WatchedWitness {
            original: witness(root)?,
            probe_pools: setup.memory.probe_pools.clone(),
            checks: Arc::clone(&memory_checks),
        },
        learning: Arc::clone(&setup.learning),
        checks: Arc::clone(&writer_checks),
    };
    let original = file(root, "strict-attempt")?;
    let groups = setup.groups();
    let owners = setup.memory.owners();
    let result = with_policy_owned_cell_head_reserved_memory_replay_v1(
        &setup.host,
        &setup.learning,
        setup.request(&groups, &owners),
        |entry| {
            let mut binding = setup.sources.owners(&setup.n);
            binding.sources = entry.source_grants().to_vec();
            let mut journal = CellHeadSourceSetTrainingJournalV1::open(original, witness, binding)?;
            let preview = journal.preview(learner, request, &setup.n.binding)?;
            Ok((journal, preview))
        },
    )
    .await?;
    result.source_postcheck?;
    let (journal, preview) = result.outcome?;
    Ok(Prepared {
        journal,
        preview,
        writer_checks,
        memory_checks,
    })
}

#[tokio::test]
async fn original_policy_owner_two_phase_fit_lost_reply_and_cold_no_refit() -> TestResult {
    let root = tempfile::tempdir()?;
    let setup = Setup::new(root.path()).await?;
    let mut learner = setup.sources.learner(&setup.n)?;
    let request = setup.n.request(&learner)?;
    let mut prepared = preview(&setup, root.path(), &learner, &request).await?;
    // Real externally awaited phase, after both original owners were released.
    tokio::task::yield_now().await;
    setup.learning.try_with_writer(|_| ())?;
    for pool in &setup.memory.probe_pools {
        pool.begin_with("BEGIN IMMEDIATE").await?.rollback().await?;
    }
    let (_, _, issuer) = authority(root.path())?;
    issuer.put_lease(
        lease(crate::cell_head_source_set_model_update_binding_v1(
            &prepared.preview,
        )?),
        /*expected_revision*/ 0,
    )?;
    let model = CellHeadSourceSetModelUpdateLeaseV1::new(
        issuer.verifier(),
        id(LEASE),
        /*revision*/ 1,
    )?;
    let groups = setup.groups();
    let owners = setup.memory.owners();
    let result = with_policy_owned_cell_head_reserved_memory_replay_v1(
        &setup.host,
        &setup.learning,
        setup.request(&groups, &owners),
        |entry| {
            let mut authorization = entry.authorization(&model);
            prepared
                .journal
                .admit(&mut learner, &request, &setup.n.binding, &mut authorization)?
                .run()
        },
    )
    .await?;
    // A reachable producer-side delivery failure, without inventing a journal state.
    let (sender, receiver) = tokio::sync::oneshot::channel();
    drop(receiver);
    let undelivered = match sender.send(result) {
        Err(value) => value,
        Ok(()) => panic!("dropped receiver unexpectedly accepted completion"),
    };
    undelivered.source_postcheck?;
    let completed = undelivered.outcome?;
    assert_eq!(completed.attempt.authority, AuthorityPosture::DENY_ALL);
    assert!(matches!(
        completed.attempt.result,
        Ok(CellUpdateOutcomeV1::Candidate(_))
    ));
    assert_eq!(prepared.writer_checks.load(Ordering::SeqCst), 2);
    assert_eq!(prepared.memory_checks.load(Ordering::SeqCst), 4);
    let status = prepared.journal.readback(&request)?;
    drop(prepared.journal);
    let mut cold = open_journal(root.path(), prepared.preview.owners().clone())?;
    assert_eq!(cold.readback(&request)?, status);
    let mut fresh_learner = setup.sources.learner(&setup.n)?;
    let retry = with_policy_owned_cell_head_reserved_memory_replay_v1(
        &setup.host,
        &setup.learning,
        setup.request(&groups, &owners),
        |entry| {
            let mut authorization = entry.authorization(&model);
            cold.admit(
                &mut fresh_learner,
                &request,
                &setup.n.binding,
                &mut authorization,
            )
            .map(drop)
        },
    )
    .await?;
    retry.source_postcheck?;
    assert!(matches!(
        retry.outcome,
        Err(CellHeadReservedMemoryOwnerErrorV1::Training(
            E::AttemptAlreadyAdmitted
        ))
    ));
    assert!(fresh_learner.attempt_receipt().is_none());
    Ok(())
}

#[tokio::test]
async fn configured_sink_identity_and_generation_reject_before_callback() -> TestResult {
    let root = tempfile::tempdir()?;
    let setup = Setup::new(root.path()).await?;
    let foreign_files = ledger::Fixture::new();
    let foreign = Arc::new(IntuitionPolicyLearningSink::new(foreign_files.writer()));
    assert_eq!(foreign.trust_digest()?, setup.learning.trust_digest()?);
    let groups = setup.groups();
    let owners = setup.memory.owners();
    let result = with_policy_owned_cell_head_reserved_memory_replay_v1(
        &setup.host,
        &foreign,
        setup.request(&groups, &owners),
        |_| -> Result<(), E> {
            panic!("same trust/owner labels cannot replace the configured Arc")
        },
    )
    .await;
    assert!(matches!(
        result,
        Err(CellHeadReservedMemoryOwnerErrorV1::LearningOwner(
            AgentdIntuitionPolicyError::InvalidHost("learning owner identity")
        ))
    ));
    let mut request = setup.request(&groups, &owners);
    request.spawn_generation += 1;
    let result = with_policy_owned_cell_head_reserved_memory_replay_v1(
        &setup.host,
        &setup.learning,
        request,
        |_| -> Result<(), E> { panic!("stale generation entered") },
    )
    .await;
    assert!(matches!(
        result,
        Err(CellHeadReservedMemoryOwnerErrorV1::LearningOwner(
            AgentdIntuitionPolicyError::GenerationFence
        ))
    ));
    Ok(())
}

#[tokio::test]
async fn busy_then_poisoned_original_writer_both_refuse_without_fallback() -> TestResult {
    let root = tempfile::tempdir()?;
    let setup = Setup::new(root.path()).await?;
    let learning = Arc::clone(&setup.learning);
    let (entered, observed) = std::sync::mpsc::channel();
    let (release, wait) = std::sync::mpsc::channel();
    let holding = std::thread::spawn(move || {
        learning
            .with_writer(|_| {
                entered.send(()).expect("notify held writer");
                wait.recv_timeout(Duration::from_secs(5))
                    .expect("release held writer");
            })
            .expect("original writer");
    });
    observed.recv_timeout(Duration::from_secs(5))?;
    let groups = setup.groups();
    let owners = setup.memory.owners();
    let busy = with_policy_owned_cell_head_reserved_memory_replay_v1(
        &setup.host,
        &setup.learning,
        setup.request(&groups, &owners),
        |_| -> Result<(), E> { panic!("busy writer admitted a callback") },
    )
    .await;
    release.send(())?;
    holding.join().expect("writer holder completed");
    let busy = busy?;
    busy.source_postcheck?;
    assert!(matches!(
        busy.outcome,
        Err(CellHeadReservedMemoryOwnerErrorV1::LearningOwner(
            AgentdIntuitionPolicyError::LearningLockBusy
        ))
    ));
    let learning = Arc::clone(&setup.learning);
    assert!(
        std::thread::spawn(move || {
            let _ = learning.with_writer(|_| panic!("deliberately poison the original writer"));
        })
        .join()
        .is_err()
    );
    let poisoned = with_policy_owned_cell_head_reserved_memory_replay_v1(
        &setup.host,
        &setup.learning,
        setup.request(&groups, &owners),
        |_| -> Result<(), E> { panic!("poisoned writer admitted a callback") },
    )
    .await?;
    poisoned.source_postcheck?;
    assert!(matches!(
        poisoned.outcome,
        Err(CellHeadReservedMemoryOwnerErrorV1::LearningOwner(
            AgentdIntuitionPolicyError::LearningLockPoisoned
        ))
    ));
    Ok(())
}

#[tokio::test]
async fn actual_original_ledger_correction_after_preview_rejects_reentry() -> TestResult {
    let root = tempfile::tempdir()?;
    let setup = Setup::new(root.path()).await?;
    let learner = setup.sources.learner(&setup.n)?;
    let request = setup.n.request(&learner)?;
    let mut prepared = preview(&setup, root.path(), &learner, &request).await?;
    let mut corrected = setup.outcome.clone();
    corrected.outcome = ledger::outcome(
        "corrected-result",
        "corrected-id",
        Some("reserved-result-id"),
        180,
    );
    setup.learning.with_writer(|writer| {
        let evidence = ledger::sign(
            writer.verifier(),
            "observer",
            LearningEvidenceRoleV1::Observer,
            &reserved_outcome_signing_payload_v3(&corrected)?,
        );
        writer.append_reserved_outcome_v3(
            writer.snapshot()?.head_digest,
            corrected,
            &evidence,
            /*now*/ 50,
        )
    })??;
    let groups = setup.groups();
    let owners = setup.memory.owners();
    let result = with_policy_owned_cell_head_reserved_memory_replay_v1(
        &setup.host,
        &setup.learning,
        setup.request(&groups, &owners),
        |_| -> Result<(), E> {
            panic!("current original Ledger correction was replaced by preview cache")
        },
    )
    .await?;
    result.source_postcheck?;
    assert!(matches!(
        result.outcome,
        Err(CellHeadReservedMemoryOwnerErrorV1::Training(
            E::SourceUseDenied
        ))
    ));
    assert_eq!(
        prepared.journal.readback(&request)?,
        CellHeadSourceSetTrainingStatusV1::Empty
    );
    assert!(learner.attempt_receipt().is_none());
    Ok(())
}

#[tokio::test]
async fn cancellation_during_memory_acquisition_holds_no_ledger_guard_or_callback() -> TestResult {
    let root = tempfile::tempdir()?;
    let setup = Setup::new(root.path()).await?;
    let blocker = setup.memory.probe_pools[0]
        .begin_with("BEGIN IMMEDIATE")
        .await?;
    let called = AtomicUsize::new(0);
    let groups = setup.groups();
    let owners = setup.memory.owners();
    let mut pending = Box::pin(with_policy_owned_cell_head_reserved_memory_replay_v1(
        &setup.host,
        &setup.learning,
        setup.request(&groups, &owners),
        |_| {
            called.fetch_add(1, Ordering::SeqCst);
            Ok(())
        },
    ));
    tokio::select! {
        _ = &mut pending => panic!("held original SQLite writer must prevent entry"),
        _ = tokio::time::sleep(Duration::from_millis(40)) => {}
    }
    setup.learning.try_with_writer(|_| ())?;
    drop(pending);
    blocker.rollback().await?;
    assert_eq!(called.load(Ordering::SeqCst), 0);
    let fresh = with_policy_owned_cell_head_reserved_memory_replay_v1(
        &setup.host,
        &setup.learning,
        setup.request(&groups, &owners),
        |entry| Ok(entry.source_grants().len()),
    )
    .await?;
    fresh.source_postcheck?;
    assert_eq!(fresh.outcome?, 4);
    Ok(())
}

#[tokio::test]
async fn expired_source_postcheck_preserves_actual_durable_completion() -> TestResult {
    let root = tempfile::tempdir()?;
    let setup = Setup::new(root.path()).await?;
    let mut learner = setup.sources.learner(&setup.n)?;
    let request = setup.n.request(&learner)?;
    let mut prepared = preview(&setup, root.path(), &learner, &request).await?;
    let (_, _, issuer) = authority(root.path())?;
    issuer.put_lease(
        lease(crate::cell_head_source_set_model_update_binding_v1(
            &prepared.preview,
        )?),
        /*expected_revision*/ 0,
    )?;
    let model = CellHeadSourceSetModelUpdateLeaseV1::new(
        issuer.verifier(),
        id(LEASE),
        /*revision*/ 1,
    )?;
    let groups = setup.groups();
    let owners = setup.memory.owners();
    let result = with_policy_owned_cell_head_reserved_memory_replay_v1(
        &setup.host,
        &setup.learning,
        setup.request(&groups, &owners),
        |entry| {
            let mut authorization = entry.authorization(&model);
            let completed = prepared
                .journal
                .admit(&mut learner, &request, &setup.n.binding, &mut authorization)?
                .run()?;
            // Exhaust the SAME committed budget after durable completion, never
            // substitute a smaller request budget between preview and admission.
            std::thread::sleep(Duration::from_micros(budget().maximum_elapsed_micros));
            Ok(completed)
        },
    )
    .await?;
    assert!(result.source_postcheck.is_err());
    let completed = result.outcome?;
    assert_eq!(learner.attempt_receipt(), Some(&completed.attempt));
    assert!(matches!(
        prepared.journal.readback(&request)?,
        CellHeadSourceSetTrainingStatusV1::Completed { .. }
    ));
    Ok(())
}
