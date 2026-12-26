//! Pure-core facts test ancestry and persistence, not a real Generator or worker.

use super::*;
use crate::AuthenticatedDecisionRecordV3;
use crate::DecisionReservationBindingV1;
use crate::input_reservation_context_digest_v1;
use pretty_assertions::assert_eq;

fn reserved() -> TestResult<(LearningLedger, AuthenticatedDecisionRecordV3)> {
    let mut ledger = LearningLedger::new();
    let input = reservation()?;
    let receipt = ledger.append(LedgerEvent::AuthenticatedInputReservationV1(input.clone()))?;
    let LedgerEvent::AuthenticatedDecisionV2(mut decision) = authenticated()? else {
        return Err("authenticated fixture must be V2".into());
    };
    decision.record_id = id("reserved-decision")?;
    decision.authentication_digest = digest("asserted-v3-evidence");
    let completed = AuthenticatedDecisionRecordV3 {
        decision,
        reservation: DecisionReservationBindingV1 {
            reservation_record_id: input.record_id,
            reservation_sequence: receipt.sequence.get(),
            reservation_event_digest: receipt.event_digest,
            reservation_chain_digest: receipt.chain_digest,
            input_context_digest: input_reservation_context_digest_v1(&input.context)?,
            canonical_envelope_digest: digest("actual-envelope-claim"),
            canonical_trace_digest: digest("actual-trace-claim"),
            prepared_policy_digest: digest("actual-prepared-policy-claim"),
        },
        trust_distribution_digest: input.trust_distribution_digest,
        trust_generation: input.trust_generation,
    };
    Ok((ledger, completed))
}

#[test]
fn reserved_decision_is_unique_original_history_and_survives_cold_replay() -> TestResult<()> {
    let (mut ledger, completed) = reserved()?;
    // Other legitimate episodes may advance the ledger while a reserved worker
    // runs. Its reservation must remain an exact ancestor, not the latest head.
    let LedgerEvent::Decision(mut other) = legacy()? else {
        unreachable!()
    };
    other.record_id = id("other-decision")?;
    other.episode_id = id("other-run")?;
    ledger.append(LedgerEvent::Decision(other)).unwrap();
    let event = LedgerEvent::AuthenticatedDecisionV3(completed.clone());
    let first = ledger.append(event.clone()).unwrap();
    assert_eq!(first.sequence.get(), 3);
    let before = ledger.snapshot();
    let mut permutation = completed.clone();
    permutation.decision.candidate_ids.reverse();
    assert_eq!(
        ledger
            .append(LedgerEvent::AuthenticatedDecisionV3(permutation))
            .unwrap(),
        crate::AppendReceipt {
            disposition: AppendDisposition::IdempotentReplay,
            ..first
        }
    );
    assert_eq!(ledger.snapshot(), before);
    assert_eq!(
        ledger.historical_reserved_decision(&id("run")?).unwrap(),
        before.records().last()
    );
    let checkpoint = build_ledger_index_checkpoint(&before).unwrap();
    assert_eq!(
        checkpoint
            .lookup(&id("reserved-decision")?)
            .map(|e| (e.event_kind, e.active)),
        Some((11, true))
    );

    ledger.append(revoke(&id("reservation")?)?).unwrap();
    let withdrawn = ledger.snapshot();
    let mut restored = LearningLedger::from_snapshot(withdrawn.clone()).unwrap();
    assert_eq!(
        restored.append(event).unwrap(),
        crate::AppendReceipt {
            disposition: AppendDisposition::IdempotentReplay,
            ..first
        }
    );
    assert_eq!(
        restored.historical_reserved_decision(&id("run")?).unwrap(),
        before.records().last()
    );
    let checkpoint = build_ledger_index_checkpoint(&withdrawn).unwrap();
    verify_ledger_index_checkpoint(&withdrawn, &checkpoint).unwrap();
    assert_eq!(
        checkpoint
            .lookup(&id("reserved-decision")?)
            .map(|e| (e.event_kind, e.active)),
        Some((11, false))
    );
    let mut replacement = completed;
    replacement.decision.record_id = id("replacement-decision")?;
    assert_eq!(
        restored.append(LedgerEvent::AuthenticatedDecisionV3(replacement)),
        Err(LedgerError::EpisodeAlreadyExists("run".into()))
    );
    for old in [legacy()?, authenticated()?] {
        assert_eq!(
            restored.append(old),
            Err(LedgerError::InputReservationAlreadyExists("run".into()))
        );
    }
    let mut new_input = reservation()?;
    new_input.record_id = id("replacement-reservation")?;
    new_input.context.predecessor_chain_digest = withdrawn.head_digest;
    assert_eq!(
        restored.append(LedgerEvent::AuthenticatedInputReservationV1(new_input)),
        Err(LedgerError::EpisodeAlreadyExists("run".into()))
    );
    assert_eq!(restored.snapshot(), withdrawn);
    Ok(())
}

#[test]
fn reserved_decision_requires_exact_ancestry_and_original_authenticated_identity() -> TestResult<()>
{
    let (mut ledger, completed) = reserved()?;
    let before = ledger.snapshot();
    for change in 0..21 {
        let mut changed = completed.clone();
        match change {
            0 => changed.reservation.reservation_record_id = id("another-reservation")?,
            1 => changed.reservation.reservation_sequence += 1,
            2 => changed.reservation.reservation_event_digest = digest("other-event"),
            3 => changed.reservation.reservation_chain_digest = digest("other-chain"),
            4 => changed.reservation.input_context_digest = digest("other-input"),
            5 => changed.decision.run_snapshot_digest = digest("other-snapshot"),
            6 => changed.decision.objective_digest = digest("other-objective"),
            7 => changed.decision.policy_digest = digest("other-policy"),
            8 => changed.decision.generator_id = id("other-generator")?,
            9 => changed.decision.generator_controller_id = id("other-controller")?,
            10 => changed.decision.generator_credential_chain_digest = digest("other-credential"),
            11 => changed.decision.generator_signing_key_digest = digest("other-key"),
            12 => changed.decision.generator_scope_digest = digest("other-scope"),
            13 => changed.decision.generator_authority_epoch += 1,
            14 => changed.trust_distribution_digest = digest("other-distribution"),
            15 => changed.trust_generation += 1,
            16 => changed.decision.episode_id = id("other-run")?,
            17 => changed.reservation.canonical_envelope_digest = Digest32::ZERO,
            18 => changed.reservation.canonical_trace_digest = Digest32::ZERO,
            19 => changed.reservation.prepared_policy_digest = Digest32::ZERO,
            20 => changed.trust_generation = 0,
            _ => unreachable!(),
        }
        assert!(
            ledger
                .append(LedgerEvent::AuthenticatedDecisionV3(changed))
                .is_err()
        );
        assert_eq!(ledger.snapshot(), before);
    }
    let mut absent = LearningLedger::new();
    assert_eq!(
        absent.append(LedgerEvent::AuthenticatedDecisionV3(completed.clone())),
        Err(LedgerError::ReservedDecisionBinding)
    );
    assert_eq!(absent.snapshot(), LearningLedger::new().snapshot());
    ledger.append(revoke(&id("reservation")?)?).unwrap();
    let withdrawn = ledger.snapshot();
    assert_eq!(
        ledger.append(LedgerEvent::AuthenticatedDecisionV3(completed)),
        Err(LedgerError::EpisodeRevoked("run".into()))
    );
    assert_eq!(ledger.snapshot(), withdrawn);
    Ok(())
}

#[test]
fn legacy_consumers_cannot_drop_reserved_decision_ancestry() -> TestResult<()> {
    let (mut ledger, completed) = reserved()?;
    ledger
        .append(LedgerEvent::AuthenticatedDecisionV3(completed))
        .unwrap();
    // A same-objective V2 episode must not let the old dataset silently omit V3.
    let LedgerEvent::AuthenticatedDecisionV2(mut other) = authenticated()? else {
        unreachable!()
    };
    other.episode_id = id("legacy-other-run")?;
    ledger
        .append(LedgerEvent::AuthenticatedDecisionV2(other))
        .unwrap();
    let before = ledger.snapshot();
    assert_eq!(
        ledger.active_authenticated_decision(&id("run")?),
        Err(LedgerError::ReservedDecisionProfileRequired)
    );
    assert_eq!(
        ledger.append(LedgerEvent::Outcome(OutcomeObservation {
            record_id: id("legacy-outcome")?,
            outcome_id: id("outcome")?,
            episode_id: id("run")?,
            observer_id: id("independent-observer")?,
            value: FixedQ32::from_raw(/*raw*/ 1),
            finality: OutcomeFinality::Terminal,
            support_digest: digest("outcome-support"),
        })),
        Err(LedgerError::ReservedDecisionProfileRequired)
    );
    let plan = DatasetFreezePlanV2 {
        snapshot_id: id("dataset")?,
        objective_digest: digest("objective"),
        inclusion_policy_digest: digest("policy"),
    };
    let evaluator = AuthenticatedPrincipalV1 {
        principal_id: id("evaluator")?,
        credential_chain_digest: digest("eval-credential"),
        signing_key_digest: digest("eval-key"),
        scope_digest: digest("scope"),
        authority_epoch: 1,
        authenticated_at: 1,
        expires_at: 100,
    };
    assert!(matches!(
        freeze_dataset_from_ledger(&before, plan, evaluator, /*now*/ 50),
        Err(ProductionLedgerError::Ledger(
            LedgerError::ReservedDecisionProfileRequired
        ))
    ));
    assert!(LearningEpisodeV1::from_snapshot(&before, &id("run")?).is_err());
    assert_eq!(ledger.snapshot(), before);
    Ok(())
}

#[test]
fn reserved_decision_codec_is_bounded_and_rejects_recursive_or_wrong_nested_tags() -> TestResult<()>
{
    let (_, completed) = reserved()?;
    let event = LedgerEvent::AuthenticatedDecisionV3(completed);
    let encoded = crate::ledger::encode_event(&event);
    assert!(encoded.len() < crate::durable_codec::MAX_EVENT);
    assert_eq!(crate::durable_codec::decode_event(&encoded).unwrap(), event);
    for end in 0..encoded.len() {
        assert!(crate::durable_codec::decode_event(&encoded[..end]).is_err());
    }
    let domain = b"hepta.learning-ledger.event.v1".len();
    for bad_tag in [0, 10, 11, 255] {
        let mut bad = encoded.clone();
        bad[domain + 1 + 4 + domain] = bad_tag;
        assert!(crate::durable_codec::decode_event(&bad).is_err());
    }
    let mut bad = encoded.clone();
    bad[domain + 1..domain + 5].copy_from_slice(&u32::MAX.to_be_bytes());
    assert!(crate::durable_codec::decode_event(&bad).is_err());
    let mut trailing = encoded;
    trailing.push(/*value*/ 0);
    assert!(crate::durable_codec::decode_event(&trailing).is_err());
    Ok(())
}

#[test]
fn durable_reserved_decision_recovers_exact_anchors_without_new_execution_authority()
-> TestResult<()> {
    let (core, completed) = reserved()?;
    let reservation_event = core.snapshot().records()[0].event.clone();
    let event = LedgerEvent::AuthenticatedDecisionV3(completed);
    let path = FixtureFile(std::env::temp_dir().join(format!(
        "hepta-reserved-decision-{}-{}",
        std::process::id(),
        NEXT_FILE.fetch_add(/*val*/ 1, Ordering::Relaxed)
    )));
    let file = OpenOptions::new()
        .create_new(true)
        .read(true)
        .write(true)
        .open(&path.0)
        .unwrap();
    let binding = reservation()?.context.ledger_binding;
    let mut writer = DurableLedger::create(file, binding, /*max_records*/ 8).unwrap();
    let original = writer.append(Digest32::ZERO, reservation_event).unwrap();
    let result = writer.append(original.chain_digest, event.clone()).unwrap();
    let last = writer
        .append(result.chain_digest, revoke(&id("reservation")?)?)
        .unwrap();
    let snapshot = writer.snapshot().unwrap();
    let anchor = LedgerAnchor {
        sequence: last.sequence.get(),
        chain_digest: last.chain_digest,
    };
    drop(writer);
    let bytes = std::fs::read(&path.0).unwrap();
    assert_eq!(
        inspect_ledger(
            std::fs::File::open(&path.0).unwrap(),
            binding,
            /*max_records*/ 8,
            anchor
        )
        .unwrap(),
        snapshot
    );
    let file = OpenOptions::new()
        .read(true)
        .write(true)
        .open(&path.0)
        .unwrap();
    let mut writer = DurableLedger::recover(
        file,
        binding,
        /*max_records*/ 8,
        LedgerRecovery::Acknowledged(anchor),
    )
    .unwrap();
    assert_eq!(
        writer.append(original.chain_digest, event).unwrap(),
        crate::AppendReceipt {
            disposition: AppendDisposition::IdempotentReplay,
            ..result
        }
    );
    assert_eq!(writer.snapshot().unwrap(), snapshot);
    let recovered = LearningLedger::from_snapshot(snapshot).unwrap();
    assert!(
        recovered
            .historical_reserved_decision(&id("run")?)
            .unwrap()
            .is_some()
    );
    assert!(
        recovered
            .active_records()
            .iter()
            .all(|r| !matches!(&r.event, LedgerEvent::AuthenticatedDecisionV3(_)))
    );
    drop(writer);
    assert_eq!(std::fs::read(&path.0).unwrap(), bytes);
    Ok(())
}
