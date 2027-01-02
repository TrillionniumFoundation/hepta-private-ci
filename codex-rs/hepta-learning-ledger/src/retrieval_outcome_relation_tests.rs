use super::*;
use pretty_assertions::assert_eq;

#[path = "retrieval_outcome_relation_test_support.rs"]
mod support;
use support::*;

#[test]
fn two_real_owners_preserve_signed_outcome_and_three_distinct_contexts_without_writes() {
    let fixture = RelationFixture::new(true, OutcomeTerminalityV1::Terminal, |_| {});
    let bytes = fixture.bytes();
    let retrieval_records = must(fixture.retrieval.records());
    let learning_records = must(fixture.learning.records());
    let view = must(fixture.verify(50));
    assert_eq!(
        (
            view.retrieval().record(),
            view.decision_record(),
            view.outcome_record()
        ),
        (
            &retrieval_records[0],
            &learning_records[0],
            &learning_records[1]
        ),
    );
    assert_eq!(view.retrieval().assignment(), &fixture.assignment);
    assert_eq!(
        (
            view.learning_ledger_binding_digest(),
            view.capture_digest(),
            view.relation_digest(),
            view.verified_at(),
        ),
        (
            binding(),
            Digest32::of_bytes(&fixture.claims.capture),
            fixture.claims.relation_evidence.payload_digest,
            50,
        ),
    );
    assert_eq!(
        (view.retrieval().witness(), view.learning_witness()),
        (
            must(fixture.retrieval.witness_frontier()),
            must(fixture.learning.witness_frontier())
        ),
    );
    let LedgerEvent::AuthenticatedOutcomeV2(outcome) = &view.outcome_record().event else {
        panic!("expected original signed Outcome");
    };
    assert_eq!(outcome.value, Some(FixedQ32::from_raw(-7)));
    assert_eq!(fixture.bytes(), bytes);
}

#[test]
fn unrelated_owner_tails_and_complete_reopen_keep_the_original_relation() {
    let mut fixture = RelationFixture::new(true, OutcomeTerminalityV1::Terminal, |_| {});
    let mut other = fixture.assignment.clone();
    other.record_id = id("unrelated-assignment");
    other.episode_id = id("unrelated-retrieval-episode");
    must(fixture.retrieval.append_retrieval_assignment_current(other));
    let mut original = decision();
    original.record_id = id("unrelated-decision");
    original.episode_id = id("unrelated-run");
    let signed = sign(
        fixture.learning.verifier(),
        "generator",
        LearningEvidenceRoleV1::Generator,
        &must(decision_signing_payload_v2(&original)),
    );
    must(fixture.learning.append_decision(
        fixture.outcome_append.chain_digest,
        original,
        &signed,
        50,
    ));
    let bytes = fixture.bytes();
    let expected = must(fixture.verify(50)).outcome_record().clone();
    let fixture = fixture.reopen();
    let view = must(fixture.verify(50));
    assert_eq!(view.outcome_record(), &expected);
    assert_eq!(view.retrieval().witness().anchor.sequence, 2);
    assert_eq!(view.learning_witness().anchor.sequence, 3);
    assert_eq!(fixture.bytes(), bytes);
}

#[test]
fn empty_exposure_pending_and_censored_are_not_replaced_with_reward() {
    for terminality in [
        OutcomeTerminalityV1::Pending,
        OutcomeTerminalityV1::Censored,
    ] {
        let fixture = RelationFixture::new(false, terminality, |_| {});
        let bytes = fixture.bytes();
        let view = must(fixture.verify(50));
        assert_eq!(view.retrieval().assignment(), &fixture.assignment);
        let LedgerEvent::AuthenticatedOutcomeV2(outcome) = &view.outcome_record().event else {
            panic!("expected signed Outcome");
        };
        assert_eq!(
            (
                outcome.value,
                outcome.observed_at,
                &outcome.censoring_reason
            ),
            (
                None,
                None,
                &fixture.claims.outcome.watermark.censoring_reason
            ),
        );
        assert!(!view.retrieval().assignment().context_exposed);
        assert_eq!(view.retrieval().assignment().published_context_digest, None);
        assert_eq!(fixture.bytes(), bytes);
    }
}

#[test]
fn wrong_or_swapped_configured_owners_cannot_accept_a_matching_support_hash() {
    let fixture = RelationFixture::new(true, OutcomeTerminalityV1::Terminal, |_| {});
    let foreign_files = Fixture::new();
    let foreign = owner_writer(&foreign_files, digest("foreign-ledger"), false);
    let bytes = fixture.bytes();
    assert!(
        fixture
            .learning
            .current_retrieval_outcome_relation(&foreign, fixture.claims.request(), 50,)
            .is_err()
    );
    assert!(
        foreign
            .current_retrieval_outcome_relation(&fixture.retrieval, fixture.claims.request(), 50,)
            .is_err()
    );
    assert!(
        fixture
            .retrieval
            .current_retrieval_outcome_relation(&fixture.learning, fixture.claims.request(), 50,)
            .is_err()
    );
    assert_eq!(fixture.bytes(), bytes);
}

#[test]
fn signed_self_consistent_claims_still_require_the_original_assignment() {
    let mutations: [fn(&mut FixtureCapture); 10] = [
        |c| c.learning_ledger_binding_digest = digest("other-learning-ledger").to_string(),
        |c| {
            c.retrieval.selector.ledger_binding_digest =
                digest("other-retrieval-ledger").to_string()
        },
        |c| c.retrieval.selector.event_digest = digest("other-event").to_string(),
        |c| c.retrieval.selector.chain_digest = digest("other-chain").to_string(),
        |c| {
            c.retrieval.selector.record_id =
                format!("retrieval-assignment-v2:{}", digest("other-record"))
        },
        |c| c.retrieval.selector.owner_generation += 1,
        |c| {
            c.retrieval.selector.context_exposed = false;
            c.retrieval.selector.published_context_digest = None;
        },
        |c| c.native_use.started_revision = c.native_use.dispatch_revision,
        |c| c.native_use.terminal_revision = c.native_use.started_revision,
        |c| c.retrieval.witness_chain_digest = digest("unobserved-chain").to_string(),
    ];
    for mutate in mutations {
        let fixture = RelationFixture::new(true, OutcomeTerminalityV1::Terminal, mutate);
        let bytes = fixture.bytes();
        // The real learning owner admitted this Observer-signed Outcome.
        // A current source join independently rejects forged coordinates.
        assert!(fixture.verify(50).is_err());
        assert_eq!(fixture.bytes(), bytes);
    }
}

#[test]
fn later_witness_height_does_not_substitute_for_the_original_chain_prefix() {
    let mut fixture = RelationFixture::new(true, OutcomeTerminalityV1::Terminal, |c| {
        c.retrieval.witness_sequence = 2;
        c.retrieval.witness_chain_digest = digest("forged-higher-witness").to_string();
    });
    let mut other = fixture.assignment.clone();
    other.record_id = id("second-assignment");
    other.episode_id = id("second-episode");
    must(fixture.retrieval.append_retrieval_assignment_current(other));
    let bytes = fixture.bytes();
    assert!(fixture.verify(50).is_err());
    assert_eq!(fixture.bytes(), bytes);
}

#[test]
fn transport_truncation_unknown_fields_and_noncanonical_json_never_write() {
    let fixture = RelationFixture::new(true, OutcomeTerminalityV1::Terminal, |_| {});
    let original = &fixture.claims.capture;
    let mut whitespace = original.clone();
    whitespace.push(b' ');
    let mut trailing = original.clone();
    trailing.push(0);
    let mut unknown = CAPTURE_DOMAIN.to_vec();
    unknown.extend_from_slice(b"{\"unexpected\":true,");
    unknown.extend_from_slice(&original[CAPTURE_DOMAIN.len() + 1..]);
    let mut duplicate = CAPTURE_DOMAIN.to_vec();
    duplicate.extend_from_slice(b"{\"schema_version\":2,");
    duplicate.extend_from_slice(&original[CAPTURE_DOMAIN.len() + 1..]);
    let bytes = fixture.bytes();
    for capture in [
        vec![],
        original[..original.len() - 1].to_vec(),
        whitespace,
        trailing,
        unknown,
        duplicate,
        vec![0; 32 * 1024 + 1],
    ] {
        let mut request = fixture.claims.request();
        request.capture_bytes = &capture;
        assert!(
            fixture
                .learning
                .current_retrieval_outcome_relation(&fixture.retrieval, request, 50)
                .is_err()
        );
        assert_eq!(fixture.bytes(), bytes);
    }
}

#[test]
fn both_original_signatures_and_their_current_validity_are_required() {
    let mutations: [fn(&mut Claims); 6] = [
        |c| c.outcome_evidence.signature[0] ^= 1,
        |c| c.relation_evidence.signature[0] ^= 1,
        |c| c.relation_evidence.role = LearningEvidenceRoleV1::Evaluator,
        |c| c.relation_evidence.authority_epoch += 1,
        |c| c.outcome_predecessor = digest("another-predecessor"),
        |c| c.outcome.value = Some(FixedQ32::from_raw(100)),
    ];
    for mutate in mutations {
        let mut fixture = RelationFixture::new(true, OutcomeTerminalityV1::Terminal, |_| {});
        mutate(&mut fixture.claims);
        let bytes = fixture.bytes();
        assert!(fixture.verify(50).is_err());
        assert_eq!(fixture.bytes(), bytes);
    }
    let fixture = RelationFixture::new(true, OutcomeTerminalityV1::Terminal, |_| {});
    let bytes = fixture.bytes();
    assert!(matches!(
        fixture.verify(91),
        Err(ProductionLedgerError::Evidence(
            SignedEvidenceError::ValidityWindow
        )),
    ));
    // Exact history remains available; it grants no bypass of expiry.
    assert_eq!(
        must(fixture.learning.historical_outcome_receipt(
            fixture.claims.outcome_predecessor,
            &fixture.claims.outcome,
            &fixture.claims.outcome_evidence,
        ))
        .expect("historical fact")
        .state,
        HistoricalAppendStateV1::WitnessAcknowledged,
    );
    assert_eq!(fixture.bytes(), bytes);
}

#[test]
fn revoking_any_selected_source_refuses_the_old_relation_without_new_writes() {
    for target in 0..3 {
        let mut fixture = RelationFixture::new(true, OutcomeTerminalityV1::Terminal, |_| {});
        must(fixture.verify(50));
        let (writer, record_id) = match target {
            0 => (&mut fixture.retrieval, fixture.assignment.record_id.clone()),
            1 => (&mut fixture.learning, decision().record_id),
            2 => (
                &mut fixture.learning,
                fixture.claims.outcome.record_id.clone(),
            ),
            _ => unreachable!(),
        };
        let head = must(writer.witness_frontier()).anchor.chain_digest;
        must(writer.commit(
            head,
            LedgerEvent::Revocation(crate::Revocation {
                record_id: id("withdraw-selected-source"),
                target_record_id: record_id,
                authority_id: id("fixture-authority"),
                reason_digest: digest("withdrawn"),
            }),
        ));
        let bytes = fixture.bytes();
        assert!(fixture.verify(50).is_err());
        let fixture = fixture.reopen();
        assert!(fixture.verify(50).is_err());
        assert_eq!(fixture.bytes(), bytes);
    }
}

#[test]
fn a_durable_correction_retires_only_the_old_outcome_relation() {
    let mut fixture = RelationFixture::new(true, OutcomeTerminalityV1::Terminal, |_| {});
    let mut corrected = fixture.claims.outcome.clone();
    corrected.record_id = id("corrected-outcome-record");
    corrected.outcome_id = id("corrected-outcome");
    corrected.value = Some(FixedQ32::from_raw(5));
    corrected.watermark.correction_predecessor = Some(fixture.claims.outcome.outcome_id.clone());
    let payload = outcome_signing_payload_v2(&corrected);
    let signed = sign(
        fixture.learning.verifier(),
        "observer",
        LearningEvidenceRoleV1::Observer,
        &payload,
    );
    let predecessor = fixture.outcome_append.chain_digest;
    let appended = must(fixture.learning.append_outcome(
        predecessor,
        corrected.clone(),
        &signed,
        50,
    ));
    let bytes = fixture.bytes();
    assert!(fixture.verify(50).is_err());
    fixture.claims.relation_evidence = sign(
        fixture.learning.verifier(),
        "observer",
        LearningEvidenceRoleV1::Observer,
        &relation_payload(
            Digest32::of_bytes(&fixture.claims.capture),
            Digest32::of_bytes(&payload),
        ),
    );
    fixture.claims.outcome = corrected;
    fixture.claims.outcome_evidence = signed;
    fixture.claims.outcome_predecessor = predecessor;
    let view = must(fixture.verify(50));
    assert_eq!(view.outcome_record().event_digest, appended.event_digest);
    assert_eq!(fixture.bytes(), bytes);
}

#[test]
fn current_trust_rotation_cannot_be_bypassed_by_an_historical_append_receipt() {
    let mut fixture = RelationFixture::new(true, OutcomeTerminalityV1::Terminal, |_| {});
    let key = trust_root_key();
    let root = LearningTrustRootV1 {
        root_id: id("learning-root"),
        scope_digest: digest("scope"),
        verifying_key: key.verifying_key().to_bytes(),
        valid_from: 1,
        expires_at: 200,
        revoked_at: None,
    };
    let mut current = trust();
    for signer in &mut current.signers {
        if signer.principal.principal_id == id("observer") {
            signer.revoked_at = Some(60);
        }
    }
    let mut signed = SignedLearningTrustDistributionV1 {
        distribution: LearningTrustDistributionV1 {
            distribution_id: id("rotated-distribution"),
            generation: 2,
            effective_at: 60,
            trust: current,
        },
        root_id: root.root_id.clone(),
        issued_at: 55,
        expires_at: 95,
        signature: [0; 64],
    };
    signed.signature = key.sign(&must(signed.signing_bytes())).to_bytes();
    must(fixture.learning.rotate_trust(&root, signed, 60));
    let bytes = fixture.bytes();
    assert!(fixture.verify(60).is_err());
    assert!(
        must(fixture.learning.historical_outcome_receipt(
            fixture.claims.outcome_predecessor,
            &fixture.claims.outcome,
            &fixture.claims.outcome_evidence,
        ))
        .is_some()
    );
    assert_eq!(fixture.bytes(), bytes);
}

#[test]
fn a_real_unacknowledged_outcome_is_not_repaired_or_promoted_by_relation_reads() {
    let mut fixture = RelationFixture::new(true, OutcomeTerminalityV1::Terminal, |_| {});
    let LedgerWriter {
        backend,
        witness,
        trust,
        outcome_clock,
        procedure_profiles,
    } = fixture.learning;
    drop(witness);
    let mut witness = must(LedgerWitnessStore::recover(
        fixture.learning_files.file("witness"),
        binding(),
    ));
    // Recovery must first synchronize the real owner. Inject only the later append.
    witness.use_append_file_for_test(must(File::open(
        fixture.learning_files.root.join("witness"),
    )));
    fixture.learning = LedgerWriter {
        backend,
        witness,
        trust,
        outcome_clock,
        procedure_profiles,
    };
    let mut corrected = fixture.claims.outcome.clone();
    corrected.record_id = id("unacknowledged-outcome-record");
    corrected.outcome_id = id("unacknowledged-outcome");
    corrected.watermark.correction_predecessor = Some(fixture.claims.outcome.outcome_id.clone());
    let payload = outcome_signing_payload_v2(&corrected);
    let signed = sign(
        fixture.learning.verifier(),
        "observer",
        LearningEvidenceRoleV1::Observer,
        &payload,
    );
    let predecessor = fixture.outcome_append.chain_digest;
    let actual = fixture
        .learning
        .append_outcome(predecessor, corrected.clone(), &signed, 50);
    let append = match actual {
        Err(ProductionLedgerError::IndeterminateAfterLedgerCommit { receipt, .. }) => receipt,
        other => panic!("expected actual readonly witness failure: {other:?}"),
    };
    fixture.claims.relation_evidence = sign(
        fixture.learning.verifier(),
        "observer",
        LearningEvidenceRoleV1::Observer,
        &relation_payload(
            Digest32::of_bytes(&fixture.claims.capture),
            Digest32::of_bytes(&payload),
        ),
    );
    fixture.claims.outcome = corrected;
    fixture.claims.outcome_evidence = signed;
    fixture.claims.outcome_predecessor = predecessor;
    let bytes = fixture.bytes();
    assert!(fixture.verify(50).is_err());
    let fixture = fixture.reopen();
    assert_eq!(
        must(fixture.learning.witness_frontier()).anchor.sequence + 1,
        append.sequence.get()
    );
    assert!(matches!(
        fixture.verify(50),
        Err(ProductionLedgerError::WitnessLag)
    ));
    assert_eq!(fixture.bytes(), bytes);
}

#[test]
fn every_original_terminal_digest_and_revision_is_validated_before_joining() {
    for field in 0..21 {
        let fixture = RelationFixture::new(true, OutcomeTerminalityV1::Terminal, |c| {
            let bytes = &mut c.terminal_v1_bytes;
            let mut offset = b"hepta.agentd.native-terminal-capture.v1\0".len();
            for _ in 0..12 {
                let length = u64::from_be_bytes(must(bytes[offset..offset + 8].try_into()));
                offset += 8 + usize::try_from(length).expect("bounded fixture string");
            }
            if field < 14 {
                let start = offset + field * 32;
                bytes[start..start + 32].fill(0);
            } else {
                let start = offset + 14 * 32 + (field - 14) * 8;
                bytes[start..start + 8].fill(0);
            }
        });
        let bytes = fixture.bytes();
        assert!(
            fixture.verify(50).is_err(),
            "accepted terminal field {field}"
        );
        assert_eq!(fixture.bytes(), bytes);
    }
}

#[test]
fn original_terminal_strings_tags_and_trailing_bytes_are_strict() {
    let mutations: [fn(&mut FixtureCapture); 7] = [
        |c| c.terminal_v1_bytes.push(0),
        |c| {
            let start = b"hepta.agentd.native-terminal-capture.v1\0".len();
            c.terminal_v1_bytes[start..start + 8].copy_from_slice(&u64::MAX.to_be_bytes());
        },
        |c| {
            let start = b"hepta.agentd.native-terminal-capture.v1\0".len() + 8;
            c.terminal_v1_bytes[start] = 0xff;
        },
        |c| {
            let last = c.terminal_v1_bytes.len() - 2;
            c.terminal_v1_bytes[last] = 3;
        },
        |c| {
            let last = c.terminal_v1_bytes.len() - 1;
            c.terminal_v1_bytes[last] = 4;
        },
        |c| {
            let last = c.terminal_v1_bytes.len() - 1;
            c.terminal_v1_bytes[last] = 5;
        },
        |c| {
            let option = c.terminal_v1_bytes.len() - 11;
            c.terminal_v1_bytes[option] = 2;
        },
    ];
    for mutate in mutations {
        let fixture = RelationFixture::new(true, OutcomeTerminalityV1::Terminal, mutate);
        let bytes = fixture.bytes();
        assert!(fixture.verify(50).is_err());
        assert_eq!(fixture.bytes(), bytes);
    }
}
