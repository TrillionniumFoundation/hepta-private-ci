//! Real signed-trust and durable-witness fixtures; no worker-execution claim.

use super::*;
use crate::DecisionReservationBindingV1;
use crate::input_reservation_context_digest_v1;
use pretty_assertions::assert_eq;

fn reserved_request(writer: &mut LedgerWriter) -> ProductionReservedDecisionV3 {
    let input = reservation(writer);
    let signed = sign_reservation(writer, &input);
    let admitted = fresh(must(writer.append_input_reservation_v1(
        input.clone(),
        &signed,
        /*now*/ 50,
    )));
    let mut decision = decision();
    decision.run_snapshot_digest = input.context.run_snapshot_digest;
    ProductionReservedDecisionV3 {
        decision,
        reservation: DecisionReservationBindingV1 {
            reservation_record_id: input.record_id,
            reservation_sequence: admitted.append().sequence.get(),
            reservation_event_digest: admitted.append().event_digest,
            reservation_chain_digest: admitted.append().chain_digest,
            input_context_digest: must(input_reservation_context_digest_v1(&input.context)),
            canonical_envelope_digest: digest("signed-envelope-claim"),
            canonical_trace_digest: digest("signed-trace-claim"),
            prepared_policy_digest: digest("signed-policy-claim"),
        },
        expected_predecessor: admitted.append().chain_digest,
        expected_trust_distribution_digest: writer.trust_distribution_digest(),
        expected_trust_generation: writer.trust_generation(),
    }
}

fn sign_reserved(
    writer: &LedgerWriter,
    request: &ProductionReservedDecisionV3,
) -> SignedLearningEvidenceV1 {
    sign(
        writer.verifier(),
        "generator",
        LearningEvidenceRoleV1::Generator,
        &must(reserved_decision_signing_payload_v3(request)),
    )
}

fn append_other_reservation(writer: &mut LedgerWriter) -> AppendReceipt {
    let mut other = reservation(writer);
    other.record_id = id("other-reservation");
    other.episode_id = id("other-episode");
    let signed = sign_reservation(writer, &other);
    fresh(must(
        writer.append_input_reservation_v1(other, &signed, /*now*/ 50),
    ))
    .append()
    .clone()
}

fn rotate_fixture_trust(writer: &mut LedgerWriter, next: LearningEvidenceTrustV1, generation: u64) {
    let key = trust_root_key();
    let root = LearningTrustRootV1 {
        root_id: id("learning-root"),
        scope_digest: digest("scope"),
        verifying_key: key.verifying_key().to_bytes(),
        valid_from: 1,
        expires_at: 200,
        revoked_at: None,
    };
    let mut signed = SignedLearningTrustDistributionV1 {
        distribution: LearningTrustDistributionV1 {
            distribution_id: id("next-trust"),
            generation,
            effective_at: 50,
            trust: next,
        },
        root_id: root.root_id.clone(),
        issued_at: 45,
        expires_at: 90,
        signature: [0; 64],
    };
    signed.signature = key.sign(&must(signed.signing_bytes())).to_bytes();
    must(writer.rotate_trust(&root, signed, /*now*/ 50));
}

#[test]
fn signed_reserved_decision_uses_original_ancestor_and_exact_cold_history() {
    let fixture = Fixture::new();
    let mut writer = fixture.writer();
    let mut request = reserved_request(&mut writer);
    // The original reservation remains an ancestor while another run advances.
    request.expected_predecessor = append_other_reservation(&mut writer).chain_digest;
    let evidence = sign_reserved(&writer, &request);
    let appended =
        must(writer.append_reserved_decision_v3(request.clone(), &evidence, /*now*/ 50));
    assert_eq!(appended.disposition, AppendDisposition::Appended);
    assert_eq!(appended.sequence.get(), 3);
    assert_eq!(
        must(writer.witness_frontier()),
        must(writer.backend.frontier())
    );
    let snapshot = must(writer.snapshot());
    let LedgerEvent::AuthenticatedDecisionV3(stored) = &snapshot.records()[2].event else {
        panic!("production writer must preserve the separate V3 profile");
    };
    assert_eq!(
        (
            &stored.reservation,
            stored.trust_distribution_digest,
            stored.trust_generation
        ),
        (
            &request.reservation,
            request.expected_trust_distribution_digest,
            request.expected_trust_generation
        )
    );
    let generator = principal("generator");
    assert_eq!(
        (
            &stored.decision.generator_id,
            &stored.decision.generator_controller_id,
            stored.decision.generator_credential_chain_digest,
            stored.decision.generator_signing_key_digest,
            stored.decision.generator_scope_digest,
            stored.decision.generator_authority_epoch,
            stored.decision.authentication_digest
        ),
        (
            &generator.principal_id,
            &id("generator-controller"),
            generator.credential_chain_digest,
            generator.signing_key_digest,
            generator.scope_digest,
            generator.authority_epoch,
            signed_evidence_digest(&evidence)
        )
    );
    let before = persistent_state(&mut writer);
    let mut permutation = request;
    permutation.decision.candidate_ids.reverse();
    assert_eq!(
        must(writer.append_reserved_decision_v3(permutation.clone(), &evidence, /*now*/ 50)),
        AppendReceipt {
            disposition: AppendDisposition::IdempotentReplay,
            ..appended
        }
    );
    assert_eq!(persistent_state(&mut writer), before);
    drop(writer);
    let mut writer = reopen(&fixture, /*readonly_witness*/ false);
    assert_eq!(
        must(writer.historical_reserved_decision_receipt_v3(&permutation, &evidence)),
        Some(expected_history(
            &writer,
            &appended,
            HistoricalAppendStateV1::WitnessAcknowledged
        ))
    );
    assert_eq!(persistent_state(&mut writer), before);
}

#[test]
fn reserved_payload_binds_new_fields_and_cannot_use_the_v2_signature() {
    let fixture = Fixture::new();
    let mut writer = fixture.writer();
    let request = reserved_request(&mut writer);
    let payload = must(reserved_decision_signing_payload_v3(&request));
    let evidence = sign_reserved(&writer, &request);
    let before = persistent_state(&mut writer);
    for change in 0..22 {
        let mut altered = request.clone();
        match change {
            0 => altered.reservation.reservation_record_id = id("other-input"),
            1 => altered.reservation.reservation_sequence += 1,
            2 => altered.reservation.reservation_event_digest = digest("other-event"),
            3 => altered.reservation.reservation_chain_digest = digest("other-chain"),
            4 => altered.reservation.input_context_digest = digest("other-context"),
            5 => altered.reservation.canonical_envelope_digest = digest("other-envelope"),
            6 => altered.reservation.canonical_trace_digest = digest("other-trace"),
            7 => altered.reservation.prepared_policy_digest = digest("other-prepared"),
            8 => altered.expected_predecessor = digest("other-post-head"),
            9 => altered.expected_trust_distribution_digest = digest("other-root"),
            10 => altered.expected_trust_generation += 1,
            11 => altered.decision.record_id = id("other-decision"),
            12 => altered.decision.selected_candidate_id = id("abstain"),
            13 => altered.decision.completeness.generator_code_digest = digest("other-code"),
            14 => altered.decision.support_digest = digest("other-support"),
            15 => altered.decision.policy_digest = digest("other-policy"),
            16 => altered.decision.run_snapshot_digest = digest("other-snapshot"),
            17 => altered.decision.objective_digest = digest("other-objective"),
            18 => altered.decision.episode_id = id("other-episode"),
            19 => altered.decision.completeness.generator_id = id("other-generator"),
            20 => {
                altered.decision.selected_propensity =
                    must(ProbabilityQ32::from_raw(/*raw*/ 1_u64 << 31))
            }
            21 => {
                altered.decision.candidate_ids.push(id("extra-action"));
                let ids = &altered.decision.candidate_ids;
                altered.decision.completeness.candidate_count += 1;
                altered.decision.completeness.candidates_digest = candidate_ids_digest_v2(ids);
                altered.decision.completeness.canonical_order_digest =
                    candidate_order_digest_v2(ids);
            }
            _ => unreachable!(),
        }
        assert_ne!(
            must(reserved_decision_signing_payload_v3(&altered)),
            payload
        );
        assert!(
            writer
                .append_reserved_decision_v3(altered, &evidence, /*now*/ 50)
                .is_err()
        );
        assert_eq!(persistent_state(&mut writer), before);
    }
    let old_payload = must(decision_signing_payload_v2(&request.decision));
    let old = sign(
        writer.verifier(),
        "generator",
        LearningEvidenceRoleV1::Generator,
        &old_payload,
    );
    must(writer.verifier().verify(
        LearningEvidenceRoleV1::Generator,
        &old,
        &old_payload,
        /*now*/ 50,
    ));
    assert!(matches!(
        writer.append_reserved_decision_v3(request, &old, /*now*/ 50),
        Err(ProductionLedgerError::Evidence(_))
    ));
    assert_eq!(persistent_state(&mut writer), before);
}

#[test]
fn valid_signature_cannot_replace_the_original_ancestor_or_generator() {
    let fixture = Fixture::new();
    let mut writer = fixture.writer();
    let mut next = trust();
    next.signers[1].roles = vec![LearningEvidenceRoleV1::Generator];
    rotate_fixture_trust(&mut writer, next, /*generation*/ 2);
    let request = reserved_request(&mut writer);
    let before = persistent_state(&mut writer);
    for change in 0..7 {
        let mut altered = request.clone();
        match change {
            0 => altered.reservation.reservation_record_id = id("other-reservation"),
            1 => altered.reservation.reservation_sequence += 1,
            2 => altered.reservation.reservation_event_digest = digest("other-event"),
            3 => altered.reservation.reservation_chain_digest = digest("other-chain"),
            4 => altered.reservation.input_context_digest = digest("other-context"),
            5 => altered.decision.run_snapshot_digest = digest("other-snapshot"),
            6 => altered.decision.policy_digest = digest("other-policy"),
            _ => unreachable!(),
        }
        let signed = sign_reserved(&writer, &altered);
        must(writer.verifier().verify(
            LearningEvidenceRoleV1::Generator,
            &signed,
            &must(reserved_decision_signing_payload_v3(&altered)),
            /*now*/ 60,
        ));
        assert!(matches!(
            writer.append_reserved_decision_v3(altered, &signed, /*now*/ 60),
            Err(ProductionLedgerError::Durable(
                DurableLedgerError::Semantic(LedgerError::ReservedDecisionBinding)
            ))
        ));
        assert_eq!(persistent_state(&mut writer), before);
    }
    let mut altered = request;
    altered.decision.completeness.generator_id = id("observer");
    let payload = must(reserved_decision_signing_payload_v3(&altered));
    let signed = sign(
        writer.verifier(),
        "observer",
        LearningEvidenceRoleV1::Generator,
        &payload,
    );
    must(writer.verifier().verify(
        LearningEvidenceRoleV1::Generator,
        &signed,
        &payload,
        /*now*/ 60,
    ));
    assert!(matches!(
        writer.append_reserved_decision_v3(altered, &signed, /*now*/ 60),
        Err(ProductionLedgerError::Durable(
            DurableLedgerError::Semantic(LedgerError::ReservedDecisionBinding)
        ))
    ));
    assert_eq!(persistent_state(&mut writer), before);
}

#[test]
fn post_head_race_and_withdrawn_reservation_do_not_commit_a_new_decision() {
    let fixture = Fixture::new();
    let mut writer = fixture.writer();
    let mut request = reserved_request(&mut writer);
    let evidence = sign_reserved(&writer, &request);
    let advanced = append_other_reservation(&mut writer);
    let before = persistent_state(&mut writer);
    assert!(matches!(
        writer.append_reserved_decision_v3(request.clone(), &evidence, /*now*/ 50),
        Err(ProductionLedgerError::Durable(DurableLedgerError::Conflict))
    ));
    request.expected_predecessor = advanced.chain_digest;
    assert!(matches!(
        writer.append_reserved_decision_v3(request.clone(), &evidence, /*now*/ 50),
        Err(ProductionLedgerError::Evidence(_))
    ));
    assert_eq!(persistent_state(&mut writer), before);
    // Fixture-only withdrawal through the original private owner commit.
    let revoked = must(writer.commit(
        advanced.chain_digest,
        LedgerEvent::Revocation(Revocation {
            record_id: id("withdraw-original"),
            target_record_id: request.reservation.reservation_record_id.clone(),
            authority_id: id("revoker"),
            reason_digest: digest("withdraw"),
        }),
    ));
    request.expected_predecessor = revoked.chain_digest;
    let signed = sign_reserved(&writer, &request);
    let before = persistent_state(&mut writer);
    assert!(matches!(
        writer.append_reserved_decision_v3(request.clone(), &signed, /*now*/ 50),
        Err(ProductionLedgerError::Durable(
            DurableLedgerError::Semantic(LedgerError::EpisodeRevoked(_))
        ))
    ));
    assert_eq!(
        must(writer.historical_reserved_decision_receipt_v3(&request, &signed)),
        None
    );
    assert_eq!(persistent_state(&mut writer), before);
}

#[test]
fn asserted_foreign_ledger_reservation_cannot_become_production_v3() {
    let fixture = Fixture::new();
    let mut writer = fixture.writer();
    let original_request = reserved_request(&mut writer);
    let original_snapshot = must(writer.snapshot());
    let LedgerEvent::AuthenticatedInputReservationV1(mut input) =
        original_snapshot.records()[0].event.clone()
    else {
        panic!("fixture must begin with the actual signed reservation");
    };
    input.context.ledger_binding = digest("foreign-ledger-binding");
    let other = Fixture::new();
    let mut target = other.writer();
    // Explicit malformed qualification input through the existing private raw
    // commit. This is not a successfully authenticated production reservation.
    let appended = must(target.commit(
        Digest32::ZERO,
        LedgerEvent::AuthenticatedInputReservationV1(input.clone()),
    ));
    let mut request = original_request;
    request.expected_predecessor = appended.chain_digest;
    request.reservation.reservation_sequence = appended.sequence.get();
    request.reservation.reservation_event_digest = appended.event_digest;
    request.reservation.reservation_chain_digest = appended.chain_digest;
    request.reservation.input_context_digest =
        must(input_reservation_context_digest_v1(&input.context));
    let signed = sign_reserved(&target, &request);
    let before = persistent_state(&mut target);
    assert!(matches!(
        target.append_reserved_decision_v3(request, &signed, /*now*/ 50),
        Err(ProductionLedgerError::Binding(
            "reserved Decision ledger owner"
        ))
    ));
    assert_eq!(persistent_state(&mut target), before);
}

#[test]
fn current_trust_rotation_cannot_rebind_original_reservation_or_erase_history() {
    let fixture = Fixture::new();
    let mut writer = fixture.writer();
    let request = reserved_request(&mut writer);
    let evidence = sign_reserved(&writer, &request);
    let verifier_digest = writer.verifier().trust_digest();
    rotate_fixture_trust(&mut writer, trust(), /*generation*/ 2);
    assert_eq!(writer.verifier().trust_digest(), verifier_digest);
    let before = persistent_state(&mut writer);
    assert!(matches!(
        writer.append_reserved_decision_v3(request.clone(), &evidence, /*now*/ 60),
        Err(ProductionLedgerError::Binding(
            "reserved Decision current trust"
        ))
    ));
    let mut rebound = request;
    rebound.expected_trust_distribution_digest = writer.trust_distribution_digest();
    rebound.expected_trust_generation = writer.trust_generation();
    let signed = sign_reserved(&writer, &rebound);
    assert!(matches!(
        writer.append_reserved_decision_v3(rebound, &signed, /*now*/ 60),
        Err(ProductionLedgerError::Durable(
            DurableLedgerError::Semantic(LedgerError::ReservedDecisionBinding)
        ))
    ));
    assert_eq!(persistent_state(&mut writer), before);

    let second = Fixture::new();
    let mut owner = second.writer();
    let request = reserved_request(&mut owner);
    let evidence = sign_reserved(&owner, &request);
    let appended =
        must(owner.append_reserved_decision_v3(request.clone(), &evidence, /*now*/ 50));
    let mut revoked = trust();
    revoked.signers[0].revoked_at = Some(55);
    rotate_fixture_trust(&mut owner, revoked, /*generation*/ 2);
    let before = persistent_state(&mut owner);
    let mut current = request.clone();
    current.expected_trust_distribution_digest = owner.trust_distribution_digest();
    current.expected_trust_generation = owner.trust_generation();
    let signed = sign_reserved(&owner, &current);
    assert!(matches!(
        owner.append_reserved_decision_v3(current, &signed, /*now*/ 60),
        Err(ProductionLedgerError::Evidence(
            SignedEvidenceError::Revoked
        ))
    ));
    assert_eq!(
        must(owner.historical_reserved_decision_receipt_v3(&request, &evidence)),
        Some(expected_history(
            &owner,
            &appended,
            HistoricalAppendStateV1::WitnessAcknowledged
        ))
    );
    assert_eq!(persistent_state(&mut owner), before);
}

#[cfg(unix)]
#[test]
fn reserved_decision_lost_ack_reconciles_only_the_original_signed_attempt() {
    let fixture = Fixture::new();
    // Match the exact signed distribution used by the current recovery fixture.
    let mut writer = fixture.writer_with_trust(activated_trust_until(
        /*expires_at*/ 100, /*now*/ 50,
    ));
    let request = reserved_request(&mut writer);
    let evidence = sign_reserved(&writer, &request);
    drop(writer);
    let mut writer = reopen(&fixture, /*readonly_witness*/ true);
    let committed =
        match writer.append_reserved_decision_v3(request.clone(), &evidence, /*now*/ 50) {
            Err(ProductionLedgerError::IndeterminateAfterLedgerCommit { receipt, .. }) => receipt,
            other => panic!("readonly original witness must fail after commit: {other:?}"),
        };
    assert!(matches!(
        writer.historical_reserved_decision_receipt_v3(&request, &evidence),
        Err(ProductionLedgerError::Durable(DurableLedgerError::Poisoned))
    ));
    drop(writer);
    let mut writer = reopen(&fixture, /*readonly_witness*/ false);
    let before = persistent_state(&mut writer);
    assert_eq!(
        must(writer.historical_reserved_decision_receipt_v3(&request, &evidence)),
        Some(expected_history(
            &writer,
            &committed,
            HistoricalAppendStateV1::LedgerCommittedUnacknowledged
        ))
    );
    assert_eq!(persistent_state(&mut writer), before);
    let mut resigned = evidence.clone();
    resigned.evidence_id = id("new-signature-attempt");
    resigned.signature = SigningKey::from_bytes(&[1; 32])
        .sign(&resigned.signing_bytes())
        .to_bytes();
    must(writer.verifier().verify(
        LearningEvidenceRoleV1::Generator,
        &resigned,
        &must(reserved_decision_signing_payload_v3(&request)),
        /*now*/ 50,
    ));
    assert!(matches!(
        writer.append_reserved_decision_v3(request.clone(), &resigned, /*now*/ 50),
        Err(ProductionLedgerError::WitnessLag)
    ));
    assert!(
        writer
            .historical_reserved_decision_receipt_v3(&request, &resigned)
            .is_err()
    );
    let mut rebased = request.clone();
    rebased.expected_predecessor = committed.chain_digest;
    let rebased_signature = sign_reserved(&writer, &rebased);
    assert!(matches!(
        writer.append_reserved_decision_v3(rebased, &rebased_signature, /*now*/ 50),
        Err(ProductionLedgerError::WitnessLag)
    ));
    assert!(matches!(
        writer.append_reserved_decision_v3(request.clone(), &evidence, /*now*/ 91),
        Err(ProductionLedgerError::Evidence(_))
    ));
    assert_eq!(persistent_state(&mut writer), before);
    let replay =
        must(writer.append_reserved_decision_v3(request.clone(), &evidence, /*now*/ 50));
    assert_eq!(
        replay,
        AppendReceipt {
            disposition: AppendDisposition::IdempotentReplay,
            ..committed
        }
    );
    let after = persistent_state(&mut writer);
    assert_eq!(after.0, before.0);
    assert_ne!(after.1, before.1);
    assert_eq!(
        must(writer.historical_reserved_decision_receipt_v3(&request, &evidence)),
        Some(expected_history(
            &writer,
            &replay,
            HistoricalAppendStateV1::WitnessAcknowledged
        ))
    );
    assert_eq!(persistent_state(&mut writer), after);
}

#[test]
fn expired_withdrawn_history_requires_exact_original_evidence_without_writes() {
    let fixture = Fixture::new();
    // Keep root trust current while the original Generator evidence expires.
    let mut writer = fixture.writer_with_trust(activated_trust_until(
        /*expires_at*/ 100, /*now*/ 50,
    ));
    let request = reserved_request(&mut writer);
    let evidence = sign_reserved(&writer, &request);
    let payload = must(reserved_decision_signing_payload_v3(&request));
    let observer = sign(
        writer.verifier(),
        "observer",
        LearningEvidenceRoleV1::Observer,
        &payload,
    );
    let mut invalid = evidence.clone();
    invalid.signature[0] ^= 1;
    let before = persistent_state(&mut writer);
    for bad in [&observer, &invalid] {
        assert!(matches!(
            writer.append_reserved_decision_v3(request.clone(), bad, /*now*/ 50),
            Err(ProductionLedgerError::Evidence(_))
        ));
    }
    assert_eq!(persistent_state(&mut writer), before);
    let appended =
        must(writer.append_reserved_decision_v3(request.clone(), &evidence, /*now*/ 50));
    // Fixture-only withdrawal; historical observation is not current eligibility.
    must(writer.commit(
        appended.chain_digest,
        LedgerEvent::Revocation(Revocation {
            record_id: id("withdraw-input"),
            target_record_id: request.reservation.reservation_record_id.clone(),
            authority_id: id("revoker"),
            reason_digest: digest("withdraw"),
        }),
    ));
    let before = persistent_state(&mut writer);
    assert!(matches!(
        writer.append_reserved_decision_v3(request.clone(), &evidence, /*now*/ 91),
        Err(ProductionLedgerError::Evidence(_))
    ));
    assert!(
        writer
            .historical_reserved_decision_receipt_v3(&request, &invalid)
            .is_err()
    );
    let mut changed_head = request.clone();
    changed_head.expected_predecessor = before.2.head_digest;
    assert!(
        writer
            .historical_reserved_decision_receipt_v3(&changed_head, &evidence)
            .is_err()
    );
    let mut wrong_type = request.clone();
    wrong_type.decision.record_id = request.reservation.reservation_record_id.clone();
    assert!(matches!(
        writer.historical_reserved_decision_receipt_v3(&wrong_type, &evidence),
        Err(ProductionLedgerError::Binding(
            "historical reserved Decision type"
        ))
    ));
    assert_eq!(
        must(writer.historical_reserved_decision_receipt_v3(&request, &evidence)),
        Some(expected_history(
            &writer,
            &appended,
            HistoricalAppendStateV1::WitnessAcknowledged
        ))
    );
    assert_eq!(persistent_state(&mut writer), before);
}

#[test]
fn reserved_decision_admission_keeps_current_root_distribution_for_new_appends_and_retries() {
    for append_before_expiry in [false, true] {
        let fixture = Fixture::new();
        let mut writer = fixture.writer_with_trust(activated_trust_until(
            /*expires_at*/ 60, /*now*/ 50,
        ));
        let request = reserved_request(&mut writer);
        let evidence = sign_reserved(&writer, &request);
        let admitted = if append_before_expiry {
            Some(must(writer.append_reserved_decision_v3(
                request.clone(),
                &evidence,
                /*now*/ 50,
            )))
        } else {
            None
        };
        let payload = must(reserved_decision_signing_payload_v3(&request));
        // The valid signature cannot extend the current root distribution's lifetime.
        must(writer.verifier().verify(
            LearningEvidenceRoleV1::Generator,
            &evidence,
            &payload,
            /*now*/ 60,
        ));
        let before = persistent_state(&mut writer);
        assert!(matches!(
            writer.append_reserved_decision_v3(request.clone(), &evidence, /*now*/ 60),
            Err(ProductionLedgerError::Binding(
                "learning trust is not current"
            ))
        ));
        assert_eq!(persistent_state(&mut writer), before);
        let expected = admitted.as_ref().map(|value| {
            expected_history(&writer, value, HistoricalAppendStateV1::WitnessAcknowledged)
        });
        assert_eq!(
            must(writer.historical_reserved_decision_receipt_v3(&request, &evidence)),
            expected
        );
        assert_eq!(persistent_state(&mut writer), before);
    }
}
