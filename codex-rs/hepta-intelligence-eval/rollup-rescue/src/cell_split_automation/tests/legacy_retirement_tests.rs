//! Legacy retirement-intent compatibility under the current observation owner.
//!
//! Completion fixtures represent pre-existing records only. These tests do not
//! authorize or dispatch drain, deletion, a provider call, or parent retirement.

use pretty_assertions::assert_eq;

use super::*;

fn legacy_retirement_fixture(
    split: &CellSplitV1,
    proposal: &CellSplitProposalReceiptV1,
) -> (CellSplitLifecycleJournalV1, RecordedCompletionFixture) {
    let (mut pending, mut observations) = retained_observation_fixture(split, proposal);
    pending.begin_retirement(split).expect("legacy prepare");
    let mut evaluated_split = split.clone();
    observations
        .evaluation
        .value
        .bind_contract(&mut evaluated_split)
        .expect("same independent evaluation");
    assert_eq!(
        split.evaluation_subject_digest().expect("original subject"),
        evaluated_split
            .evaluation_subject_digest()
            .expect("evaluated subject")
    );
    let request = phase_request(
        observations.observation_owner_id(),
        &evaluated_split,
        proposal,
        &pending,
        CellSplitEffectPhaseV1::Retirement,
    )
    .expect("legacy exact predecessor request");
    observations.retirement = completion_fixture(&request, observations.retirement.value.clone());
    (pending, observations)
}

#[test]
fn legacy_retirement_intent_requires_preparation_and_replays_exact_plan() {
    let split = split();
    let proposal = proposal(&split);
    let (mut journal, _) = retained_observation_fixture(&split, &proposal);
    let original = journal.clone();
    assert!(!journal.retirement_pending(&split).expect("unprepared"));
    assert_eq!(
        journal.retire(&split),
        Err(CellSplitLifecycleErrorV1::InvalidTransition)
    );
    assert_eq!(journal, original);

    journal.begin_retirement(&split).expect("prepare");
    assert_eq!(journal.current_state, CellSplitLifecycleStateV1::Retained);
    assert_eq!(journal.events.len(), 5);
    assert!(journal.retirement_pending(&split).expect("prepared intent"));
    let prepared = journal.clone();
    assert_eq!(
        journal.begin_retirement(&split),
        Err(CellSplitLifecycleErrorV1::InvalidTransition)
    );
    assert_eq!(journal, prepared);
    let mut altered_plan = split.clone();
    altered_plan.retirement.drain_watermark_digest = digest(/* seed */ 130);
    assert_eq!(
        journal.retirement_pending(&altered_plan),
        Err(CellSplitLifecycleErrorV1::Binding)
    );
    let mut changed_resource = split.clone();
    changed_resource.resources.communication_bytes += 1;
    assert_eq!(
        journal.retirement_pending(&changed_resource),
        Err(CellSplitLifecycleErrorV1::Binding)
    );
    assert_eq!(
        journal.retire_with_completion_receipt(&altered_plan, digest(/* seed */ 201)),
        Err(CellSplitLifecycleErrorV1::Binding)
    );
    assert_eq!(journal, prepared);

    let mut replayed =
        CellSplitLifecycleJournalV1::replay(split.split_id.clone(), journal.events.clone())
            .expect("legacy replay");
    assert_eq!(replayed, prepared);
    assert_eq!(replayed.canonical_bytes(), prepared.canonical_bytes());
    replayed.retire(&split).expect("legacy terminal evidence");
    assert_eq!(replayed.events.len(), 6);
    assert_eq!(replayed.current_state, CellSplitLifecycleStateV1::Retired);
    assert_eq!(
        replayed.events.last().expect("terminal").evidence_digest,
        split.retirement.tombstone_digest
    );
}

#[test]
fn mismatched_legacy_intent_is_rejected_before_retirement_observation() {
    let split = split();
    let proposal = proposal(&split);
    let (mut journal, mut observations) = retained_observation_fixture(&split, &proposal);
    let mut different_plan = split.clone();
    different_plan.retirement.drain_watermark_digest = digest(/* seed */ 130);
    journal
        .begin_retirement(&different_plan)
        .expect("intent for another complete plan");
    let mut owner = CellSplitInMemoryJournalOwnerV1::default();
    owner.commit(&journal).expect("stored historical intent");

    assert_eq!(
        run_cell_split_automation_v1(&split, &proposal, &mut owner, &mut observations),
        Err(CellSplitAutomationErrorV1::Lifecycle(
            CellSplitLifecycleErrorV1::Binding
        ))
    );
    assert_eq!(observations.observations, [1, 1, 0]);
    assert_eq!(
        owner.load(&split.split_id).expect("unchanged"),
        Some(journal)
    );
}

#[test]
fn legacy_intent_reopens_original_files_with_the_same_typed_completion() {
    let directory = tempfile::tempdir().expect("private original files");
    let ledger_path = directory.path().join("ledger");
    let witness_path = directory.path().join("witness");
    let split = split();
    let proposal = proposal(&split);
    let (pending, mut observations) = legacy_retirement_fixture(&split, &proposal);
    let binding = digest(/* seed */ 202);
    let mut owner = CellSplitLearningLedgerJournalOwnerV1::create(
        std::fs::File::create(&ledger_path).expect("ledger"),
        std::fs::File::create(&witness_path).expect("witness"),
        binding,
        /* maximum_records */ 32,
    )
    .expect("original owner");
    owner.commit(&pending).expect("durable legacy prepare");
    assert_eq!(
        owner.load(&split.split_id).expect("stored"),
        Some(pending.clone())
    );
    drop(owner);

    let reopen = || {
        CellSplitLearningLedgerJournalOwnerV1::recover(
            std::fs::OpenOptions::new()
                .read(true)
                .write(true)
                .open(&ledger_path)
                .expect("reopen ledger"),
            std::fs::OpenOptions::new()
                .read(true)
                .write(true)
                .open(&witness_path)
                .expect("reopen witness"),
            binding,
            /* maximum_records */ 32,
        )
        .expect("cold original owner")
    };
    let mut reopened = reopen();
    assert_eq!(
        reopened.load(&split.split_id).expect("cold prepare"),
        Some(pending.clone())
    );
    let expected_completion = observations.retirement.reference_digest();
    let result = run_cell_split_automation_v1(&split, &proposal, &mut reopened, &mut observations)
        .expect("read independent typed completion");
    assert_eq!(result.state, CellSplitLifecycleStateV1::Retired);
    assert_eq!(
        result.retirement_completion_digest,
        Some(expected_completion)
    );
    assert_eq!(result.awaiting_owner, None);
    let terminal = reopened
        .load(&split.split_id)
        .expect("load")
        .expect("journal");
    assert_eq!(&terminal.events[..pending.events.len()], &pending.events);
    assert_eq!(terminal.events.len(), 6);
    assert_eq!(observations.observations, [1; 3]);
    drop(reopened);

    let mut reopened = reopen();
    let repeated =
        run_cell_split_automation_v1(&split, &proposal, &mut reopened, &mut observations)
            .expect("same historical completion");
    assert_eq!(repeated, result);
    assert_eq!(
        reopened.load(&split.split_id).expect("same journal"),
        Some(terminal)
    );
    assert_eq!(observations.observations, [2; 3]);
}

#[test]
fn prepared_legacy_history_rejects_a_different_typed_tombstone() {
    let split = split();
    let proposal = proposal(&split);
    let (pending, mut observations) = legacy_retirement_fixture(&split, &proposal);
    observations.retirement.value.tombstone_digest = digest(/* seed */ 34);
    let mut owner = CellSplitInMemoryJournalOwnerV1::default();
    owner.commit(&pending).expect("durable prepare");
    assert_eq!(
        run_cell_split_automation_v1(&split, &proposal, &mut owner, &mut observations),
        Err(CellSplitAutomationErrorV1::Binding(
            "retirement completion plan"
        ))
    );
    assert_eq!(
        owner.load(&split.split_id).expect("unchanged"),
        Some(pending)
    );
}

struct RetirementStateFixture {
    records: RecordedCompletionFixture,
    observed: Result<CellSplitEffectObservationV1<CellSplitRetirementReceiptV1>, &'static str>,
}

impl CellSplitAutomationExecutorV1 for RetirementStateFixture {
    type Error = &'static str;

    fn observation_owner_id(&self) -> &StableId {
        self.records.observation_owner_id()
    }

    fn observe_evaluation(
        &mut self,
        request: &CellSplitEffectRequestV1,
        split: &CellSplitV1,
    ) -> Result<CellSplitEffectObservationV1<CellSplitLongHorizonEvaluationReceiptV1>, Self::Error>
    {
        self.records.observe_evaluation(request, split)
    }

    fn observe_canary(
        &mut self,
        request: &CellSplitEffectRequestV1,
        split: &CellSplitV1,
    ) -> Result<CellSplitEffectObservationV1<CellSplitCanaryReceiptV1>, Self::Error> {
        self.records.observe_canary(request, split)
    }

    fn observe_retirement(
        &mut self,
        request: &CellSplitEffectRequestV1,
        _split: &CellSplitV1,
    ) -> Result<CellSplitEffectObservationV1<CellSplitRetirementReceiptV1>, Self::Error> {
        assert_eq!(request, &self.records.retirement.request);
        self.records.observations[2] += 1;
        self.observed.clone()
    }
}

#[test]
fn unresolved_legacy_retirement_preserves_durable_intent_without_replay() {
    let split = split();
    let proposal = proposal(&split);
    for observed in [
        Ok(CellSplitEffectObservationV1::NotObserved),
        Ok(CellSplitEffectObservationV1::Pending),
        Ok(CellSplitEffectObservationV1::Indeterminate),
        Err("provider outcome unknown"),
    ] {
        let (pending, records) = legacy_retirement_fixture(&split, &proposal);
        let mut observations = RetirementStateFixture { records, observed };
        let mut owner = CellSplitInMemoryJournalOwnerV1::default();
        owner.commit(&pending).expect("durable prepare");
        let before = pending.canonical_bytes();
        let result = run_cell_split_automation_v1(&split, &proposal, &mut owner, &mut observations);
        match &observations.observed {
            Err(_) => assert_eq!(
                result,
                Err(CellSplitAutomationErrorV1::Executor(
                    "provider outcome unknown".to_string()
                ))
            ),
            Ok(_) => {
                let result = result.expect("read-only uncertainty");
                assert_eq!(result.state, CellSplitLifecycleStateV1::Retained);
                assert!(result.awaiting_owner.is_some());
                assert_eq!(result.retirement_completion_digest, None);
            }
        }
        let after = owner.load(&split.split_id).expect("load").expect("journal");
        assert_eq!(after, pending);
        assert_eq!(after.canonical_bytes(), before);
        assert!(after.retirement_pending(&split).expect("same intent"));
        assert_eq!(observations.records.observations, [1; 3]);
    }
}

#[test]
fn legacy_terminal_tombstone_still_needs_separate_typed_owner_completion() {
    let split = split();
    let proposal = proposal(&split);
    let (mut terminal, records) = legacy_retirement_fixture(&split, &proposal);
    terminal.retire(&split).expect("legacy terminal record");
    let mut owner = CellSplitInMemoryJournalOwnerV1::default();
    owner.commit(&terminal).expect("historical terminal");
    let mut observations = RetirementStateFixture {
        records,
        observed: Ok(CellSplitEffectObservationV1::NotObserved),
    };
    let result = run_cell_split_automation_v1(&split, &proposal, &mut owner, &mut observations)
        .expect("historical state is not owner completion");
    assert_eq!(result.state, CellSplitLifecycleStateV1::Retired);
    assert!(matches!(
        result.awaiting_owner,
        Some((_, CellSplitObservationStateV1::NotObserved))
    ));
    assert_eq!(result.retirement_completion_digest, None);
    assert_eq!(
        owner.load(&split.split_id).expect("unchanged"),
        Some(terminal.clone())
    );

    let expected = observations.records.retirement.reference_digest();
    let completed =
        run_cell_split_automation_v1(&split, &proposal, &mut owner, &mut observations.records)
            .expect("same independent typed completion");
    assert_eq!(completed.awaiting_owner, None);
    assert_eq!(completed.retirement_completion_digest, Some(expected));
    assert_eq!(
        owner.load(&split.split_id).expect("same terminal bytes"),
        Some(terminal)
    );
}
