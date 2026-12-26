use std::fs::OpenOptions;
use std::path::PathBuf;
use std::sync::atomic::AtomicU64;
use std::sync::atomic::Ordering;

use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::ProbabilityQ32;
use codex_hepta_types::StableId;
use pretty_assertions::assert_eq;

use crate::AppendDisposition;
use crate::AuthenticatedDecisionRecordV2;
use crate::AuthenticatedInputReservationRecordV1;
use crate::AuthenticatedPrincipalV1;
use crate::CandidateSetCompleteness;
use crate::DatasetFreezePlanV2;
use crate::DurableLedger;
use crate::DurableLedgerError;
use crate::EpisodeDecision;
use crate::InputReservationContextV1;
use crate::LearningEpisodeV1;
use crate::LearningLedger;
use crate::LedgerAnchor;
use crate::LedgerError;
use crate::LedgerEvent;
use crate::LedgerRecovery;
use crate::OutcomeFinality;
use crate::OutcomeObservation;
use crate::ProductionLedgerError;
use crate::RetrievalAssignmentFact;
use crate::Revocation;
use crate::UnlearningLineageEventV1;
use crate::build_ledger_index_checkpoint;
use crate::freeze_dataset_from_ledger;
use crate::inspect_ledger;
use crate::verify_ledger_index_checkpoint;

#[path = "reserved_decision_tests.rs"]
mod reserved_decision_tests;

type TestResult<T = ()> = Result<T, Box<dyn std::error::Error>>;

fn id(s: &str) -> TestResult<StableId> {
    Ok(StableId::new(s)?)
}
fn digest(s: &str) -> Digest32 {
    Digest32::of_bytes(s.as_bytes())
}

fn reservation() -> TestResult<AuthenticatedInputReservationRecordV1> {
    Ok(AuthenticatedInputReservationRecordV1 {
        record_id: id("reservation")?,
        episode_id: id("run")?,
        context: InputReservationContextV1 {
            ledger_binding: digest("original-ledger"),
            predecessor_chain_digest: Digest32::ZERO,
            run_start_owner: id("original-host")?,
            run_start_sequence: 1,
            run_start_record_digest: digest("run-record"),
            run_start_chain_digest: digest("run-chain"),
            run_start_authentication_digest: digest("run-auth"),
            capture_scope_digest: digest("capture-scope"),
            capture_sequence: 1,
            capture_record_digest: digest("capture-record"),
            capture_chain_digest: digest("capture-chain"),
            request_bytes: 32,
            request_digest: digest("actual-request"),
            run_context_bytes: 64,
            run_context_digest: digest("actual-context"),
            run_snapshot_digest: digest("snapshot"),
            objective_digest: digest("objective"),
            policy_digest: digest("policy"),
            input_profile_digest: digest("hepta.agentd.durable-invocation-input.v1"),
            budget_digest: digest("complete-budget"),
            lifecycle_fence_digest: digest("fence"),
            authority_epoch: 1,
            lifecycle_generation: 1,
        },
        generator_id: id("generator")?,
        generator_controller_id: id("controller")?,
        generator_credential_chain_digest: digest("credential"),
        generator_signing_key_digest: digest("key"),
        generator_scope_digest: digest("scope"),
        generator_authority_epoch: 1,
        trust_distribution_digest: digest("root-signed-distribution"),
        trust_generation: 1,
        authentication_digest: digest("signed-evidence"),
    })
}

fn legacy() -> TestResult<LedgerEvent> {
    Ok(LedgerEvent::Decision(EpisodeDecision {
        record_id: id("old-decision")?,
        episode_id: id("run")?,
        objective_digest: digest("objective"),
        policy_id: id("policy")?,
        candidate_ids: vec![id("abstain")?, id("choice")?],
        selected_candidate_id: id("choice")?,
        selected_propensity: ProbabilityQ32::ONE,
        completeness: CandidateSetCompleteness::Complete,
        support_digest: digest("old-support"),
    }))
}

fn authenticated() -> TestResult<LedgerEvent> {
    Ok(LedgerEvent::AuthenticatedDecisionV2(
        AuthenticatedDecisionRecordV2 {
            record_id: id("old-v2-decision")?,
            episode_id: id("run")?,
            run_snapshot_digest: digest("snapshot"),
            objective_digest: digest("objective"),
            policy_digest: digest("policy"),
            generator_id: id("generator")?,
            generator_controller_id: id("controller")?,
            generator_credential_chain_digest: digest("credential"),
            generator_signing_key_digest: digest("key"),
            generator_scope_digest: digest("scope"),
            generator_authority_epoch: 1,
            candidate_ids: vec![id("abstain")?, id("choice")?],
            selected_candidate_id: id("choice")?,
            selected_propensity: ProbabilityQ32::ONE,
            candidate_completeness_digest: digest("complete"),
            support_digest: digest("old-support"),
            authentication_digest: digest("old-evidence"),
        },
    ))
}

fn revoke(target: &StableId) -> TestResult<LedgerEvent> {
    Ok(LedgerEvent::Revocation(Revocation {
        record_id: id("revocation")?,
        target_record_id: target.clone(),
        authority_id: id("revoker")?,
        reason_digest: digest("withdraw"),
    }))
}

#[test]
fn reservation_history_survives_revocation_replay_and_cold_projection() -> TestResult<()> {
    let original = reservation()?;
    let event = LedgerEvent::AuthenticatedInputReservationV1(original.clone());
    let mut ledger = LearningLedger::new();
    let first = ledger.append(event.clone()).unwrap();
    ledger.append(revoke(&original.record_id)?).unwrap();
    let snapshot = ledger.snapshot();
    let mut recovered = LearningLedger::from_snapshot(snapshot.clone()).unwrap();
    let replay = recovered.append(event).unwrap();
    assert_eq!(
        replay,
        crate::AppendReceipt {
            disposition: AppendDisposition::IdempotentReplay,
            ..first
        }
    );
    assert_eq!(
        recovered.historical_input_reservation(&id("run")?).unwrap(),
        snapshot.records().first()
    );
    assert_eq!(
        recovered
            .active_records()
            .iter()
            .map(|r| r.event.record_id())
            .collect::<Vec<_>>(),
        vec![&id("revocation")?]
    );
    for change in 0..4 {
        let mut next = original.clone();
        next.record_id = id("replacement")?;
        next.context.predecessor_chain_digest = snapshot.head_digest;
        match change {
            0 => next.context.lifecycle_generation += 1,
            1 => next.context.budget_digest = digest("new-budget"),
            2 => next.generator_signing_key_digest = digest("new-key"),
            3 => next.trust_generation += 1,
            _ => unreachable!(),
        }
        assert_eq!(
            recovered.append(LedgerEvent::AuthenticatedInputReservationV1(next)),
            Err(LedgerError::InputReservationAlreadyExists("run".into()))
        );
    }
    let mut changed = original;
    changed.context.request_digest = digest("replacement-input");
    assert_eq!(
        recovered.append(LedgerEvent::AuthenticatedInputReservationV1(changed)),
        Err(LedgerError::IdentityConflict("reservation".into()))
    );
    assert_eq!(recovered.snapshot(), snapshot);
    for old in [legacy()?, authenticated()?] {
        assert_eq!(
            recovered.append(old),
            Err(LedgerError::InputReservationAlreadyExists("run".into()))
        );
    }
    let checkpoint = build_ledger_index_checkpoint(&snapshot).unwrap();
    verify_ledger_index_checkpoint(&snapshot, &checkpoint).unwrap();
    let entry = checkpoint.lookup(&id("reservation")?).unwrap();
    assert_eq!((entry.event_kind, entry.active), (10, false));
    Ok(())
}

#[test]
fn legacy_decision_history_permanently_excludes_later_reservation() -> TestResult<()> {
    for old in [legacy()?, authenticated()?] {
        let mut ledger = LearningLedger::new();
        ledger.append(old.clone()).unwrap();
        for stage in 0..2 {
            if stage == 1 {
                ledger.append(revoke(old.record_id())?).unwrap();
            }
            let snapshot = ledger.snapshot();
            let mut recovered = LearningLedger::from_snapshot(snapshot.clone()).unwrap();
            let mut next = reservation()?;
            next.context.predecessor_chain_digest = snapshot.head_digest;
            assert_eq!(
                recovered.append(LedgerEvent::AuthenticatedInputReservationV1(next)),
                Err(LedgerError::EpisodeAlreadyExists("run".into()))
            );
            assert_eq!(recovered.snapshot(), snapshot);
        }
    }
    Ok(())
}

#[test]
fn reservation_is_not_legacy_completion_training_data_or_unlearning_source() -> TestResult<()> {
    let row = reservation()?;
    let mut ledger = LearningLedger::new();
    let first = ledger
        .append(LedgerEvent::AuthenticatedInputReservationV1(row.clone()))
        .unwrap();
    for event in [legacy()?, authenticated()?] {
        assert_eq!(
            ledger.append(event),
            Err(LedgerError::InputReservationAlreadyExists("run".into()))
        );
    }
    assert_eq!(
        ledger.append(LedgerEvent::Outcome(OutcomeObservation {
            record_id: id("outcome-record")?,
            outcome_id: id("outcome")?,
            episode_id: id("run")?,
            observer_id: id("observer")?,
            value: FixedQ32::ONE,
            finality: OutcomeFinality::Terminal,
            support_digest: digest("observation"),
        })),
        Err(LedgerError::EpisodeNotFound("run".into()))
    );
    assert_eq!(
        ledger.append(LedgerEvent::UnlearningLineageV1(UnlearningLineageEventV1 {
            record_id: id("unlearning")?,
            lineage_id: id("lineage")?,
            source_record_id: row.record_id,
            source_event_digest: first.event_digest,
            dataset_snapshot_id: id("dataset")?,
            dataset_digest: digest("dataset"),
            artifact_id: id("artifact")?,
            authority_id: id("authority")?,
            reason_digest: digest("reason"),
            authentication_digest: digest("evidence"),
        })),
        Err(LedgerError::UnlearningTargetInvalid)
    );
    assert_eq!(
        ledger.active_authenticated_decision(&id("run")?).unwrap(),
        None
    );
    assert!(LearningEpisodeV1::from_snapshot(&ledger.snapshot(), &id("run")?).is_err());
    let result = freeze_dataset_from_ledger(
        &ledger.snapshot(),
        DatasetFreezePlanV2 {
            snapshot_id: id("dataset")?,
            objective_digest: digest("objective"),
            inclusion_policy_digest: digest("inclusion"),
        },
        AuthenticatedPrincipalV1 {
            principal_id: id("evaluator")?,
            credential_chain_digest: digest("evaluator-credential"),
            signing_key_digest: digest("evaluator-key"),
            scope_digest: digest("scope"),
            authority_epoch: 1,
            authenticated_at: 1,
            expires_at: 10,
        },
        /*now*/ 2,
    );
    assert!(matches!(
        result,
        Err(ProductionLedgerError::AuthenticatedDecisionRequired)
    ));
    assert_eq!(ledger.records().len(), 1);
    Ok(())
}

#[test]
fn reservation_rejects_wrong_head_profile_and_bounds_without_mutating_history() -> TestResult<()> {
    for change in 0..7 {
        let mut row = reservation()?;
        let expected = match change {
            0 => {
                row.context.predecessor_chain_digest = digest("different-head");
                LedgerError::InputReservationBinding
            }
            1 => {
                row.context.request_bytes = 65537;
                LedgerError::InputReservationCapacity
            }
            2 => {
                row.context.run_context_bytes = 0;
                LedgerError::InputReservationCapacity
            }
            3 => {
                row.context.capture_sequence = 0;
                LedgerError::InputReservationBinding
            }
            4 => {
                row.context.input_profile_digest = digest("all-seven-inputs");
                LedgerError::InputReservationBinding
            }
            5 => {
                row.authentication_digest = Digest32::ZERO;
                LedgerError::EmptyDigest("input reservation commitment")
            }
            6 => {
                row.trust_generation = 0;
                LedgerError::InputReservationBinding
            }
            _ => unreachable!(),
        };
        let mut ledger = LearningLedger::new();
        assert_eq!(
            ledger.append(LedgerEvent::AuthenticatedInputReservationV1(row)),
            Err(expected)
        );
        assert_eq!(ledger.snapshot(), LearningLedger::new().snapshot());
    }
    Ok(())
}

static NEXT_FILE: AtomicU64 = AtomicU64::new(/*v*/ 0);
struct FixtureFile(PathBuf);
impl Drop for FixtureFile {
    fn drop(&mut self) {
        let _ = std::fs::remove_file(&self.0);
    }
}

#[test]
fn durable_original_file_rebuilds_reservation_index_without_new_execution_fact() -> TestResult<()> {
    let path = FixtureFile(std::env::temp_dir().join(format!(
        "hepta-input-reservation-{}-{}",
        std::process::id(),
        NEXT_FILE.fetch_add(/*val*/ 1, Ordering::Relaxed)
    )));
    let file = OpenOptions::new()
        .create_new(true)
        .read(true)
        .write(true)
        .open(&path.0)
        .unwrap();
    let row = reservation()?;
    let binding = row.context.ledger_binding;
    let event = LedgerEvent::AuthenticatedInputReservationV1(row.clone());
    let mut ledger = DurableLedger::create(file, binding, /*max_records*/ 8).unwrap();
    let first = ledger.append(Digest32::ZERO, event.clone()).unwrap();
    let last = ledger
        .append(first.chain_digest, revoke(&row.record_id)?)
        .unwrap();
    let expected = ledger.snapshot().unwrap();
    let anchor = LedgerAnchor {
        sequence: last.sequence.get(),
        chain_digest: last.chain_digest,
    };
    drop(ledger);
    let original_bytes = std::fs::read(&path.0).unwrap();
    assert_eq!(
        inspect_ledger(
            std::fs::File::open(&path.0).unwrap(),
            binding,
            /*max_records*/ 8,
            anchor
        )
        .unwrap(),
        expected
    );
    let file = OpenOptions::new()
        .read(true)
        .write(true)
        .open(&path.0)
        .unwrap();
    let mut recovered = DurableLedger::recover(
        file,
        binding,
        /*max_records*/ 8,
        LedgerRecovery::Acknowledged(anchor),
    )
    .unwrap();
    assert_eq!(
        recovered.append(Digest32::ZERO, event).unwrap().disposition,
        AppendDisposition::IdempotentReplay
    );
    let mut replacement = row;
    replacement.record_id = id("replacement")?;
    replacement.context.predecessor_chain_digest = expected.head_digest;
    assert_eq!(
        recovered.append(
            expected.head_digest,
            LedgerEvent::AuthenticatedInputReservationV1(replacement)
        ),
        Err(DurableLedgerError::Semantic(
            LedgerError::InputReservationAlreadyExists("run".into())
        ))
    );
    assert_eq!(recovered.snapshot().unwrap(), expected);
    drop(recovered);
    assert_eq!(std::fs::read(&path.0).unwrap(), original_bytes);
    Ok(())
}

#[test]
fn reservation_codec_is_complete_bounded_and_rejects_trailing_or_partial_material() -> TestResult<()>
{
    let event = LedgerEvent::AuthenticatedInputReservationV1(reservation()?);
    let encoded = crate::ledger::encode_event(&event);
    assert_eq!(crate::durable_codec::decode_event(&encoded).unwrap(), event);
    assert!(encoded.len() < crate::durable_codec::MAX_EVENT);
    for end in 0..encoded.len() {
        assert!(crate::durable_codec::decode_event(&encoded[..end]).is_err());
    }
    let mut trailing = encoded;
    trailing.push(/*value*/ 0);
    assert!(crate::durable_codec::decode_event(&trailing).is_err());
    for old in [legacy()?, authenticated()?] {
        let bytes = crate::ledger::encode_event(&old);
        assert_eq!(crate::durable_codec::decode_event(&bytes).unwrap(), old);
    }
    Ok(())
}

#[test]
fn retrieval_input_facts_can_surround_reservation_without_becoming_decisions() -> TestResult<()> {
    let retrieval = |record_id: &str| -> TestResult<LedgerEvent> {
        Ok(LedgerEvent::RetrievalAssignment(RetrievalAssignmentFact {
            record_id: id(record_id)?,
            episode_id: id("run")?,
            cue_digest: digest("cue"),
            policy_digest: digest("policy"),
            source_completeness_digest: digest("complete"),
            candidate_union_digest: digest("union"),
            recall_packet_digest: digest("recall"),
            enumerated_candidate_digests: vec![],
            legal_candidate_indices: vec![],
            selected_candidate_indices: vec![],
            delivered_candidate_indices: vec![],
            context_exposed: false,
            published_context_digest: None,
            omitted_by_policy_limits: 0,
            assignment_propensity: ProbabilityQ32::ONE,
            downstream_policy_digest: None,
            delivery_propensity: ProbabilityQ32::ONE,
            completeness: CandidateSetCompleteness::Complete,
            support_digest: digest("support"),
        }))
    };
    let mut ledger = LearningLedger::new();
    let before = ledger.append(retrieval("retrieval-before")?).unwrap();
    let mut row = reservation()?;
    row.context.predecessor_chain_digest = before.chain_digest;
    ledger
        .append(LedgerEvent::AuthenticatedInputReservationV1(row))
        .unwrap();
    ledger.append(retrieval("retrieval-after")?).unwrap();
    let restored = LearningLedger::from_snapshot(ledger.snapshot()).unwrap();
    assert_eq!(restored.snapshot(), ledger.snapshot());
    assert_eq!(
        restored.active_authenticated_decision(&id("run")?).unwrap(),
        None
    );
    assert!(
        restored
            .historical_input_reservation(&id("run")?)
            .unwrap()
            .is_some()
    );
    Ok(())
}
