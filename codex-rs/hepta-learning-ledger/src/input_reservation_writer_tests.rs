//! Reuse original production files, signed trust and witness failure helpers.
//! Test keys attest fixture claims, never an external user's source permission.

use super::*;
use crate::InputReservationContextV1;
use crate::Revocation;
use pretty_assertions::assert_eq;

#[path = "reserved_decision_writer_tests.rs"]
mod reserved_decision_writer_tests;

fn reservation(writer: &LedgerWriter) -> ProductionInputReservationV1 {
    ProductionInputReservationV1 {
        record_id: id("reservation-record"),
        episode_id: id("episode"),
        context: InputReservationContextV1 {
            ledger_binding: binding(),
            predecessor_chain_digest: must(writer.witness_frontier()).anchor.chain_digest,
            run_start_owner: id("run-owner"),
            run_start_sequence: 1,
            run_start_record_digest: digest("run-record"),
            run_start_chain_digest: digest("run-chain"),
            run_start_authentication_digest: digest("run-auth"),
            capture_scope_digest: digest("capture-scope"),
            capture_sequence: 1,
            capture_record_digest: digest("capture-record"),
            capture_chain_digest: digest("capture-chain"),
            request_bytes: 32,
            request_digest: digest("request"),
            run_context_bytes: 64,
            run_context_digest: digest("context"),
            run_snapshot_digest: digest("snapshot"),
            objective_digest: digest("objective"),
            policy_digest: digest("policy"),
            input_profile_digest: digest("hepta.agentd.durable-invocation-input.v1"),
            budget_digest: digest("budget"),
            lifecycle_fence_digest: digest("fence"),
            // Run authority differs from the fixture Learning Generator's 7.
            authority_epoch: 19,
            lifecycle_generation: 3,
        },
        expected_trust_distribution_digest: writer.trust_distribution_digest(),
        expected_trust_generation: writer.trust_generation(),
    }
}

fn sign_reservation(
    writer: &LedgerWriter,
    request: &ProductionInputReservationV1,
) -> SignedLearningEvidenceV1 {
    sign(
        writer.verifier(),
        "generator",
        LearningEvidenceRoleV1::Generator,
        &must(input_reservation_signing_payload_v1(request)),
    )
}

fn fresh(outcome: InputReservationAppendOutcomeV1) -> FreshAcknowledgedInputReservationV1 {
    match outcome {
        InputReservationAppendOutcomeV1::Fresh(value) => value,
        InputReservationAppendOutcomeV1::Historical(_) => {
            panic!("new append must return fresh ACK")
        }
    }
}

#[test]
fn signed_reservation_is_fresh_only_on_original_acknowledged_append() {
    let fixture = Fixture::new();
    let mut writer = fixture.writer();
    let request = reservation(&writer);
    let evidence = sign_reservation(&writer, &request);
    let admitted = fresh(must(writer.append_input_reservation_v1(
        request.clone(),
        &evidence,
        /*now*/ 50,
    )));
    let p = principal("generator");
    let expected = crate::AuthenticatedInputReservationRecordV1 {
        record_id: request.record_id.clone(),
        episode_id: request.episode_id.clone(),
        context: request.context.clone(),
        generator_id: p.principal_id,
        generator_controller_id: id("generator-controller"),
        generator_credential_chain_digest: p.credential_chain_digest,
        generator_signing_key_digest: p.signing_key_digest,
        generator_scope_digest: p.scope_digest,
        generator_authority_epoch: p.authority_epoch,
        trust_distribution_digest: request.expected_trust_distribution_digest,
        trust_generation: request.expected_trust_generation,
        authentication_digest: signed_evidence_digest(&evidence),
    };
    assert_eq!(admitted.record(), &expected);
    assert_eq!(admitted.witness(), must(writer.witness_frontier()));
    assert_eq!(admitted.append().disposition, AppendDisposition::Appended);
    let before = persistent_state(&mut writer);
    let mut expected_retry = admitted.append().clone();
    expected_retry.disposition = AppendDisposition::IdempotentReplay;
    match must(writer.append_input_reservation_v1(request.clone(), &evidence, /*now*/ 50)) {
        InputReservationAppendOutcomeV1::Historical(value) => assert_eq!(value, expected_retry),
        InputReservationAppendOutcomeV1::Fresh(_) => panic!("exact replay cannot mint fresh ACK"),
    }
    assert_eq!(persistent_state(&mut writer), before);
    drop(writer);
    let mut writer = reopen(&fixture, /*readonly_witness*/ false);
    assert_eq!(persistent_state(&mut writer), before);
    assert_eq!(
        must(writer.historical_input_reservation_receipt_v1(&request, &evidence)),
        Some(expected_history(
            &writer,
            admitted.append(),
            HistoricalAppendStateV1::WitnessAcknowledged
        ))
    );
    assert_eq!(persistent_state(&mut writer), before);
}

#[cfg(unix)]
#[test]
fn reservation_witness_failure_and_exact_recovery_never_mint_fresh_ack() {
    let fixture = Fixture::new();
    drop(fixture.writer());
    let mut writer = reopen(&fixture, /*readonly_witness*/ true);
    let request = reservation(&writer);
    let evidence = sign_reservation(&writer, &request);
    let committed =
        match writer.append_input_reservation_v1(request.clone(), &evidence, /*now*/ 50) {
            Err(ProductionLedgerError::IndeterminateAfterLedgerCommit { receipt, .. }) => receipt,
            other => panic!("real readonly witness must fail after ledger commit: {other:?}"),
        };
    let poisoned = persistent_state(&mut writer);
    assert_eq!(poisoned.3, Err(DurableLedgerError::Poisoned));
    assert!(matches!(
        writer.historical_input_reservation_receipt_v1(&request, &evidence),
        Err(ProductionLedgerError::Durable(DurableLedgerError::Poisoned))
    ));
    drop(writer);
    let mut writer = reopen(&fixture, /*readonly_witness*/ false);
    let before = persistent_state(&mut writer);
    assert_eq!(
        must(writer.historical_input_reservation_receipt_v1(&request, &evidence)),
        Some(expected_history(
            &writer,
            &committed,
            HistoricalAppendStateV1::LedgerCommittedUnacknowledged
        ))
    );
    assert_eq!(persistent_state(&mut writer), before);
    let mut unrelated = request.clone();
    unrelated.record_id = id("unrelated-record");
    unrelated.episode_id = id("unrelated-episode");
    unrelated.context.predecessor_chain_digest = committed.chain_digest;
    let unrelated_evidence = sign_reservation(&writer, &unrelated);
    assert!(matches!(
        writer.append_input_reservation_v1(unrelated, &unrelated_evidence, /*now*/ 50),
        Err(ProductionLedgerError::WitnessLag)
    ));
    assert_eq!(persistent_state(&mut writer), before);
    assert!(matches!(
        writer.append_input_reservation_v1(request.clone(), &evidence, /*now*/ 91),
        Err(ProductionLedgerError::Evidence(_))
    ));
    assert_eq!(persistent_state(&mut writer), before);
    let replay =
        match must(writer.append_input_reservation_v1(request.clone(), &evidence, /*now*/ 50)) {
            InputReservationAppendOutcomeV1::Historical(value) => value,
            InputReservationAppendOutcomeV1::Fresh(_) => {
                panic!("witness repair must remain historical")
            }
        };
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
    assert_eq!(must(writer.witness_frontier()).anchor.sequence, 1);
    assert_eq!(
        must(writer.historical_input_reservation_receipt_v1(&request, &evidence)),
        Some(expected_history(
            &writer,
            &replay,
            HistoricalAppendStateV1::WitnessAcknowledged
        ))
    );
}

#[test]
fn every_reservation_request_field_is_bound_before_any_write() {
    let fixture = Fixture::new();
    let mut writer = fixture.writer();
    let request = reservation(&writer);
    let original = must(input_reservation_signing_payload_v1(&request));
    let evidence = sign_reservation(&writer, &request);
    let before = persistent_state(&mut writer);
    for change in 0..27 {
        let mut changed = request.clone();
        let c = &mut changed.context;
        match change {
            0 => changed.record_id = id("other-record"),
            1 => changed.episode_id = id("other-episode"),
            2 => c.ledger_binding = digest("other-ledger"),
            3 => c.predecessor_chain_digest = digest("other-head"),
            4 => c.run_start_owner = id("other-owner"),
            5 => c.run_start_sequence += 1,
            6 => c.run_start_record_digest = digest("other-record"),
            7 => c.run_start_chain_digest = digest("other-chain"),
            8 => c.run_start_authentication_digest = digest("other-auth"),
            9 => c.capture_scope_digest = digest("other-scope"),
            10 => c.capture_sequence += 1,
            11 => c.capture_record_digest = digest("other-capture"),
            12 => c.capture_chain_digest = digest("other-capture-chain"),
            13 => c.request_bytes += 1,
            14 => c.request_digest = digest("other-request"),
            15 => c.run_context_bytes += 1,
            16 => c.run_context_digest = digest("other-context"),
            17 => c.run_snapshot_digest = digest("other-snapshot"),
            18 => c.objective_digest = digest("other-objective"),
            19 => c.policy_digest = digest("other-policy"),
            20 => c.input_profile_digest = digest("other-profile"),
            21 => c.budget_digest = digest("other-budget"),
            22 => c.lifecycle_fence_digest = digest("other-fence"),
            23 => c.authority_epoch += 1,
            24 => c.lifecycle_generation += 1,
            25 => changed.expected_trust_distribution_digest = digest("other-distribution"),
            26 => changed.expected_trust_generation += 1,
            _ => unreachable!(),
        }
        match input_reservation_signing_payload_v1(&changed) {
            Ok(bytes) => assert_ne!(bytes, original),
            Err(_) => assert_eq!(change, 20), // The sole accepted input profile is fixed.
        }
        assert!(
            writer
                .append_input_reservation_v1(changed, &evidence, /*now*/ 50)
                .is_err()
        );
        assert_eq!(persistent_state(&mut writer), before);
    }
}

#[test]
fn reservation_requires_current_generator_signature_and_original_evidence() {
    let fixture = Fixture::new();
    // Keep root trust current while the original Generator evidence expires.
    let mut writer = fixture.writer_with_trust(activated_trust_until(
        /*expires_at*/ 100, /*now*/ 50,
    ));
    let request = reservation(&writer);
    let payload = must(input_reservation_signing_payload_v1(&request));
    let evidence = sign_reservation(&writer, &request);
    let before = persistent_state(&mut writer);
    let observer = sign(
        writer.verifier(),
        "observer",
        LearningEvidenceRoleV1::Observer,
        &payload,
    );
    let mut invalid = evidence.clone();
    invalid.signature[0] ^= 1;
    for signed in [&observer, &invalid] {
        assert!(matches!(
            writer.append_input_reservation_v1(request.clone(), signed, /*now*/ 50),
            Err(ProductionLedgerError::Evidence(_))
        ));
    }
    assert!(matches!(
        writer.append_input_reservation_v1(request.clone(), &evidence, /*now*/ 91),
        Err(ProductionLedgerError::Evidence(_))
    ));
    assert_eq!(persistent_state(&mut writer), before);
    let admitted = fresh(must(writer.append_input_reservation_v1(
        request.clone(),
        &evidence,
        /*now*/ 50,
    )));
    let before = persistent_state(&mut writer);
    let mut resigned = evidence.clone();
    resigned.evidence_id = id("different-evidence");
    resigned.signature = SigningKey::from_bytes(&[1; 32])
        .sign(&resigned.signing_bytes())
        .to_bytes();
    must(writer.verifier().verify(
        LearningEvidenceRoleV1::Generator,
        &resigned,
        &payload,
        /*now*/ 50,
    ));
    assert!(
        writer
            .historical_input_reservation_receipt_v1(&request, &resigned)
            .is_err()
    );
    assert_eq!(
        must(writer.historical_input_reservation_receipt_v1(&request, &evidence)),
        Some(expected_history(
            &writer,
            admitted.append(),
            HistoricalAppendStateV1::WitnessAcknowledged
        ))
    );
    assert_eq!(persistent_state(&mut writer), before);
}

#[test]
fn root_distribution_rotation_and_revocation_preserve_only_original_history() {
    let fixture = Fixture::new();
    let mut writer = fixture.writer();
    let request = reservation(&writer);
    let evidence = sign_reservation(&writer, &request);
    let admitted = fresh(must(writer.append_input_reservation_v1(
        request.clone(),
        &evidence,
        /*now*/ 50,
    )));
    let original_trust = writer.verifier().trust_digest();
    for generation in 2..=3 {
        let root_key = trust_root_key();
        let root = LearningTrustRootV1 {
            root_id: id("learning-root"),
            scope_digest: digest("scope"),
            verifying_key: root_key.verifying_key().to_bytes(),
            valid_from: 1,
            expires_at: 200,
            revoked_at: None,
        };
        let mut next = trust();
        if generation == 3 {
            next.signers[0].revoked_at = Some(55);
        }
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
        signed.signature = root_key.sign(&must(signed.signing_bytes())).to_bytes();
        must(writer.rotate_trust(&root, signed, /*now*/ 60));
        if generation == 2 {
            assert_eq!(writer.verifier().trust_digest(), original_trust);
        }
        let before = persistent_state(&mut writer);
        assert!(matches!(
            writer.append_input_reservation_v1(request.clone(), &evidence, /*now*/ 60),
            Err(ProductionLedgerError::Binding(
                "input reservation owner or trust"
            ))
        ));
        let mut fresh_request = reservation(&writer);
        fresh_request.record_id = id("new-record");
        fresh_request.episode_id = id("new-episode");
        let new_evidence = sign_reservation(&writer, &fresh_request);
        if generation == 3 {
            assert!(matches!(
                writer.append_input_reservation_v1(fresh_request, &new_evidence, /*now*/ 60),
                Err(ProductionLedgerError::Evidence(
                    SignedEvidenceError::Revoked
                ))
            ));
        }
        assert_eq!(
            must(writer.historical_input_reservation_receipt_v1(&request, &evidence)),
            Some(expected_history(
                &writer,
                admitted.append(),
                HistoricalAppendStateV1::WitnessAcknowledged
            ))
        );
        assert_eq!(persistent_state(&mut writer), before);
    }
}

#[test]
fn reservation_withdrawal_and_new_identity_cannot_release_the_episode() {
    let fixture = Fixture::new();
    let mut writer = fixture.writer();
    let request = reservation(&writer);
    let evidence = sign_reservation(&writer, &request);
    let admitted = fresh(must(writer.append_input_reservation_v1(
        request.clone(),
        &evidence,
        /*now*/ 50,
    )));
    // Fixture-only raw fact through the original private commit, not a new public revoke API.
    must(writer.commit(
        admitted.append().chain_digest,
        LedgerEvent::Revocation(Revocation {
            record_id: id("withdrawal"),
            target_record_id: request.record_id.clone(),
            authority_id: id("revoker"),
            reason_digest: digest("withdraw"),
        }),
    ));
    let before = persistent_state(&mut writer);
    let mut replacement = reservation(&writer);
    replacement.record_id = id("replacement");
    replacement.context.lifecycle_generation += 1;
    let signed = sign_reservation(&writer, &replacement);
    assert!(matches!(
        writer.append_input_reservation_v1(replacement, &signed, /*now*/ 50),
        Err(ProductionLedgerError::Durable(
            DurableLedgerError::Semantic(LedgerError::InputReservationAlreadyExists(_))
        ))
    ));
    let old = decision();
    let signed = sign(
        writer.verifier(),
        "generator",
        LearningEvidenceRoleV1::Generator,
        &must(decision_signing_payload_v2(&old)),
    );
    assert!(matches!(
        writer.append_decision(before.2.head_digest, old, &signed, /*now*/ 50),
        Err(ProductionLedgerError::Durable(
            DurableLedgerError::Semantic(LedgerError::InputReservationAlreadyExists(_))
        ))
    ));
    assert_eq!(
        must(writer.historical_input_reservation_receipt_v1(&request, &evidence)),
        Some(expected_history(
            &writer,
            admitted.append(),
            HistoricalAppendStateV1::WitnessAcknowledged
        ))
    );
    assert_eq!(persistent_state(&mut writer), before);
}

#[test]
fn original_authenticated_decision_rejects_signed_reservation() {
    let fixture = Fixture::new();
    let mut writer = fixture.writer();
    let old = decision();
    let signed = sign(
        writer.verifier(),
        "generator",
        LearningEvidenceRoleV1::Generator,
        &must(decision_signing_payload_v2(&old)),
    );
    must(writer.append_decision(Digest32::ZERO, old, &signed, /*now*/ 50));
    let before = persistent_state(&mut writer);
    let request = reservation(&writer);
    let evidence = sign_reservation(&writer, &request);
    assert!(matches!(
        writer.append_input_reservation_v1(request, &evidence, /*now*/ 50),
        Err(ProductionLedgerError::Durable(
            DurableLedgerError::Semantic(LedgerError::EpisodeAlreadyExists(_))
        ))
    ));
    assert_eq!(persistent_state(&mut writer), before);
}

#[test]
fn fresh_reservation_accepts_original_empty_segmented_witness_topology() {
    let fixture = Fixture::new();
    let owner_file = must(
        OpenOptions::new()
            .create_new(true)
            .read(true)
            .write(true)
            .open(fixture.root.join("segment-owner")),
    );
    let ledger = must(SegmentedLedger::create(
        owner_file,
        fixture.file("ledger"),
        binding(),
        crate::LedgerSegmentLimits {
            records: 64,
            bytes: 4096,
        },
    ));
    let witness = must(LedgerWitnessStore::create(
        fixture.file("witness"),
        binding(),
    ));
    let directory = fixture.directory();
    let mut writer = must(LedgerWriter::from_segmented(
        ledger,
        witness,
        activated_trust(),
        &directory,
        &directory,
    ));
    assert_eq!(must(writer.backend.frontier()).segment, Some(0));
    assert_eq!(
        must(writer.witness_frontier()),
        LedgerWitnessFrontier::empty()
    );
    let request = reservation(&writer);
    let evidence = sign_reservation(&writer, &request);
    let admitted = fresh(must(writer.append_input_reservation_v1(
        request.clone(),
        &evidence,
        /*now*/ 50,
    )));
    assert_eq!(admitted.witness(), must(writer.backend.frontier()));
    assert_eq!(admitted.witness().segment, Some(0));
    assert_eq!(
        must(writer.historical_input_reservation_receipt_v1(&request, &evidence)),
        Some(expected_history(
            &writer,
            admitted.append(),
            HistoricalAppendStateV1::WitnessAcknowledged
        ))
    );
}

#[test]
fn reservation_admission_keeps_current_root_distribution_for_new_appends_and_retries() {
    for append_before_expiry in [false, true] {
        let fixture = Fixture::new();
        let mut writer = fixture.writer_with_trust(activated_trust_until(
            /*expires_at*/ 60, /*now*/ 50,
        ));
        let request = reservation(&writer);
        let evidence = sign_reservation(&writer, &request);
        let admitted = if append_before_expiry {
            Some(fresh(must(writer.append_input_reservation_v1(
                request.clone(),
                &evidence,
                /*now*/ 50,
            ))))
        } else {
            None
        };
        let payload = must(input_reservation_signing_payload_v1(&request));
        // The Generator evidence remains valid; only its root distribution has expired.
        must(writer.verifier().verify(
            LearningEvidenceRoleV1::Generator,
            &evidence,
            &payload,
            /*now*/ 60,
        ));
        let before = persistent_state(&mut writer);
        assert!(matches!(
            writer.append_input_reservation_v1(request.clone(), &evidence, /*now*/ 60),
            Err(ProductionLedgerError::Binding(
                "learning trust is not current"
            ))
        ));
        assert_eq!(persistent_state(&mut writer), before);
        let expected = admitted.as_ref().map(|value| {
            expected_history(
                &writer,
                value.append(),
                HistoricalAppendStateV1::WitnessAcknowledged,
            )
        });
        assert_eq!(
            must(writer.historical_input_reservation_receipt_v1(&request, &evidence)),
            expected
        );
        assert_eq!(persistent_state(&mut writer), before);
    }
}
