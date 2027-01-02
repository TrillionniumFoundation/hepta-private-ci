//! Cross-owner engineering qualification with explicit test keys and observations.
//! No case establishes real independent users, learned utility, or FinalUse effects.
use super::*;
use codex_hepta_learning_ledger::AuthenticatedOutcomeV1;
use codex_hepta_learning_ledger::LearningEvidenceRoleV1;
use codex_hepta_learning_ledger::OutcomeTerminalityV1;
use codex_hepta_learning_ledger::OutcomeWatermarkV1;
use codex_hepta_learning_ledger::SignedEvidenceError;
use codex_hepta_learning_ledger::outcome_signing_payload_v2;
use codex_hepta_memory::FederationConsumerAccess;
use codex_hepta_types::FixedQ32;
use std::sync::Arc;

#[path = "cross_owner_terminal_test_evaluation.rs"]
mod evaluation;
#[path = "cross_owner_terminal_test_fixture.rs"]
mod fixture;
#[path = "cross_owner_terminal_test_owners.rs"]
mod owners;
use fixture::Fixture;
use fixture::now_ms;
use owners::digest;
use owners::id;

#[cfg(unix)]
#[path = "cross_owner_terminal_use_tests.rs"]
mod final_use;

fn resign(f: &Fixture, request: &mut CrossOwnerTerminalReuseRequestV1) {
    let payload =
        cross_owner_terminal_reuse_payload_v1(&request.relation.binding).expect("payload");
    request.relation.producer = f.sign_a.sign(LearningEvidenceRoleV1::Generator, &payload);
    request.relation.recipient_producer =
        f.sign_b.sign(LearningEvidenceRoleV1::Generator, &payload);
    request.relation.evaluator = f.sign_b.sign(LearningEvidenceRoleV1::Evaluator, &payload);
    request.relation.selector = f.sign_b.sign(LearningEvidenceRoleV1::Selector, &payload);
}

#[tokio::test]
async fn two_actual_owners_use_immutable_model_after_separate_grants_then_b_revokes() {
    let f = Fixture::new().await;
    let bytes = f.ledger_bytes_before.clone();
    let admitted = f
        .prepare(f.request.clone())
        .await
        .expect("A to B admission");
    assert_eq!(admitted.authority(), AuthorityPosture::DENY_ALL);
    assert_eq!(admitted.publication_receipt(), &f.publication);
    assert_eq!(
        admitted.binding().artifact_digest,
        f.request.candidate.artifact().artifact_digest
    );
    let (snapshot, payload) = f.files();
    let mut preview = admitted
        .load_preview(snapshot, payload, &f.host_b, &f.policy, &f.a, &f.owner)
        .await
        .expect("actual original owner payload");
    let prediction = preview
        .predict(
            &f.host_b,
            &f.policy,
            &f.a,
            &f.owner,
            &id("native-qualified-state"),
            &id("read"),
        )
        .await
        .expect("read-only B use");
    assert_eq!(prediction.value, FixedQ32::ONE);
    assert_eq!(prediction.authority, AuthorityPosture::DENY_ALL);
    f.source
        .revoke_shared_experience(&f.access, &f.grant_a)
        .await
        .expect("A grant withdrawn");
    assert!(f.host_a.read_source(f.grant_a.policy_id()).await.is_err());
    preview
        .predict(
            &f.host_b,
            &f.policy,
            &f.a,
            &f.owner,
            &id("native-qualified-state"),
            &id("read"),
        )
        .await
        .expect("B retains its independent explicit grant");
    f.prepare(f.request.clone())
        .await
        .expect("new B admission still uses immutable A provenance");
    f.source
        .revoke_shared_experience(&f.access, &f.grant_b)
        .await
        .expect("B grant withdrawn");
    assert!(
        preview
            .predict(
                &f.host_b,
                &f.policy,
                &f.a,
                &f.owner,
                &id("native-qualified-state"),
                &id("read"),
            )
            .await
            .is_err()
    );
    assert!(f.prepare(f.request.clone()).await.is_err());
    assert_eq!(
        f.owner
            .acknowledged_publication_receipt(&f.request.original_publication)
            .expect("historical lookup"),
        Some(f.publication.clone())
    );
    drop(preview);
    assert_eq!(
        f.into_ledger_bytes(),
        bytes,
        "reuse never appends, renews, or repairs either ledger"
    );
}

#[tokio::test]
async fn receiver_policy_pins_owner_selector_workspace_and_failed_cache_does_not_revive() {
    let f = Fixture::new().await;
    let wrong_selector = CrossOwnerTerminalRecipientPolicyV1::new(
        f.grant_b.consumer().clone(),
        id("evaluator"),
        Arc::clone(&f.b),
    );
    assert!(
        f.host_b
            .prepare_cross_owner_terminal_reuse(
                f.grant_b.policy_id(),
                &wrong_selector,
                &f.a,
                &f.owner,
                f.request.clone(),
            )
            .await
            .is_err()
    );
    let wrong_workspace = CrossOwnerTerminalRecipientPolicyV1::new(
        FederationConsumerAccess::new(
            f.grant_b.consumer().agent_id().clone(),
            codex_hepta_contracts::Sha256Digest::for_bytes(b"other-workspace"),
        ),
        id("selector"),
        Arc::clone(&f.b),
    );
    assert!(
        f.host_b
            .prepare_cross_owner_terminal_reuse(
                f.grant_b.policy_id(),
                &wrong_workspace,
                &f.a,
                &f.owner,
                f.request.clone(),
            )
            .await
            .is_err()
    );
    let same_owner = CrossOwnerTerminalRecipientPolicyV1::new(
        f.grant_b.consumer().clone(),
        id("selector"),
        Arc::clone(&f.a),
    );
    let result = tokio::time::timeout(
        std::time::Duration::from_secs(2),
        f.host_b.prepare_cross_owner_terminal_reuse(
            f.grant_b.policy_id(),
            &same_owner,
            &f.a,
            &f.owner,
            f.request.clone(),
        ),
    )
    .await
    .expect("same owner must fail without self-deadlock");
    assert!(matches!(
        result,
        Err(CrossOwnerTerminalReuseErrorV1::Binding(
            "distinct time-domain owners"
        ))
    ));
    let admitted = f.prepare(f.request.clone()).await.expect("valid admission");
    let (snapshot, payload) = f.files();
    let mut preview = admitted
        .load_preview(snapshot, payload, &f.host_b, &f.policy, &f.a, &f.owner)
        .await
        .expect("load");
    assert!(
        preview
            .predict(
                &f.host_b,
                &wrong_selector,
                &f.a,
                &f.owner,
                &id("native-qualified-state"),
                &id("read"),
            )
            .await
            .is_err()
    );
    assert!(matches!(
        preview
            .predict(
                &f.host_b,
                &f.policy,
                &f.a,
                &f.owner,
                &id("native-qualified-state"),
                &id("read"),
            )
            .await,
        Err(CrossOwnerTerminalReuseErrorV1::Pin(
            codex_hepta_learning_artifacts::PinnedCandidateLoadError::Unavailable
        ))
    ));
}

#[tokio::test]
async fn valid_signatures_cannot_replace_model_provenance_publication_or_evaluation_identity() {
    let f = Fixture::new().await;
    let before = f.ledger_bytes_before.clone();
    for change in 0..9 {
        let mut request = f.request.clone();
        let binding = &mut request.relation.binding;
        match change {
            0 => binding.artifact_digest = digest("different-model"),
            1 => binding.payload_digest = digest("different-payload"),
            2 => binding.training_dataset_digest = digest("different-training-dataset"),
            3 => binding.training_source_use_digest = digest("different-training-lineage"),
            4 => binding.recipient_source_use_digest = digest("different-recipient"),
            5 => binding.publication_digest = digest("different-ACK"),
            6 => binding.artifact_storage_binding = digest("different-owner-storage"),
            7 => binding.artifact_trust_digest = digest("different-owner-trust"),
            _ => binding.qualification_digest = digest("different-independent-evaluation"),
        }
        resign(&f, &mut request);
        assert!(
            f.prepare(request).await.is_err(),
            "signed false identity {change}"
        );
    }
    let mut request = f.request.clone();
    request.qualification.temporal_execution_digest = digest("forged-estimator-execution");
    assert!(
        f.prepare(request).await.is_err(),
        "opaque product receipt seal remains required"
    );
    let mut request = f.request.clone();
    request.training_source = f.grant_b.clone();
    assert!(
        f.prepare(request).await.is_err(),
        "B grant cannot replace immutable A provenance"
    );
    let mut request = f.request.clone();
    request
        .evaluation_dataset
        .snapshot
        .source_record_digests
        .pop();
    assert!(
        f.prepare(request).await.is_err(),
        "full current evaluation dataset is required"
    );
    assert_eq!(f.into_ledger_bytes(), before);
}

#[tokio::test]
async fn corrected_b_evaluation_closes_selection_that_alone_is_still_live() {
    let f = Fixture::new().await;
    let admitted = f
        .prepare(f.request.clone())
        .await
        .expect("admission before correction");
    let (snapshot, payload) = f.files();
    let mut preview = admitted
        .load_preview(snapshot, payload, &f.host_b, &f.policy, &f.a, &f.owner)
        .await
        .expect("load");
    let now = now_ms() * 1_000;
    let corrected = AuthenticatedOutcomeV1 {
        record_id: id("evaluation-b-read.corrected-record"),
        outcome_id: id("evaluation-b-read.corrected"),
        episode_id: id("evaluation-b-read.episode"),
        observer: f.sign_b.principals[1].clone(),
        observed_at: Some(now - 20_000),
        value: Some(FixedQ32::ZERO),
        unit_profile_digest: digest("native-reward-units"),
        support_digest: digest("corrected-actual-evaluation-support"),
        watermark: OutcomeWatermarkV1 {
            latest_observable_at: now - 10_000,
            expected_delay_profile_digest: digest("native-delay-profile"),
            terminality: OutcomeTerminalityV1::Terminal,
            censoring_reason: None,
            correction_predecessor: Some(id("evaluation-b-read.outcome")),
            finalized_at: Some(now - 5_000),
        },
    };
    let evidence = f.sign_b.sign(
        LearningEvidenceRoleV1::Observer,
        &outcome_signing_payload_v2(&corrected),
    );
    f.b.with_writer(|writer| {
        let head = writer
            .witness_frontier()
            .expect("witness")
            .anchor
            .chain_digest;
        writer
            .append_outcome(head, corrected, &evidence, now)
            .expect("actual B correction")
    })
    .expect("B owner");
    f.request
        .selection
        .revalidate_current(&f.sign_b.verifier, now_ms() * 1_000)
        .expect("selection role token alone still passes");
    f.host_b
        .read_source(f.grant_b.policy_id())
        .await
        .expect("B grant is still current");
    assert!(matches!(
        f.prepare(f.request.clone()).await,
        Err(CrossOwnerTerminalReuseErrorV1::Ledger(_))
    ));
    assert!(
        preview
            .predict(
                &f.host_b,
                &f.policy,
                &f.a,
                &f.owner,
                &id("native-qualified-state"),
                &id("read"),
            )
            .await
            .is_err()
    );
    assert_eq!(
        f.owner
            .acknowledged_publication_receipt(&f.request.original_publication)
            .expect("historical publication fact"),
        Some(f.publication.clone())
    );
}

#[tokio::test]
async fn separate_clocks_expiry_and_cross_trust_signature_substitution_fail_closed() {
    let f = Fixture::new().await;
    f.prepare(f.request.clone())
        .await
        .expect("ms training and us evaluation both live");
    let payload =
        cross_owner_terminal_reuse_payload_v1(&f.request.relation.binding).expect("payload");
    let mut expired_a = f.request.clone();
    expired_a.relation.producer =
        f.sign_a
            .sign_until(LearningEvidenceRoleV1::Generator, &payload, now_ms() - 1);
    assert!(matches!(
        f.prepare(expired_a).await,
        Err(CrossOwnerTerminalReuseErrorV1::Evidence(
            SignedEvidenceError::ValidityWindow
        ))
    ));
    let mut expired_b = f.request.clone();
    expired_b.relation.recipient_producer = f.sign_b.sign_until(
        LearningEvidenceRoleV1::Generator,
        &payload,
        now_ms() * 1_000 - 1,
    );
    assert!(matches!(
        f.prepare(expired_b).await,
        Err(CrossOwnerTerminalReuseErrorV1::Evidence(
            SignedEvidenceError::ValidityWindow
        ))
    ));
    let mut substituted = f.request.clone();
    substituted.relation.recipient_producer = substituted.relation.producer.clone();
    assert!(matches!(
        f.prepare(substituted).await,
        Err(CrossOwnerTerminalReuseErrorV1::Evidence(
            SignedEvidenceError::ContextMismatch
        ))
    ));
}

#[tokio::test]
async fn preview_reads_actual_pinned_bytes_without_candidate_fallback() {
    let f = Fixture::new().await;
    let admitted = f.prepare(f.request.clone()).await.expect("admission");
    let (snapshot, _) = f.files();
    let wrong = f.root.path().join("wrong-payload");
    std::fs::write(&wrong, b"not the published model").expect("fixture bytes");
    assert!(
        admitted
            .load_preview(
                snapshot,
                std::fs::File::open(wrong).expect("wrong payload"),
                &f.host_b,
                &f.policy,
                &f.a,
                &f.owner,
            )
            .await
            .is_err()
    );
}

#[tokio::test]
async fn final_owner_boundary_samples_real_ms_and_micros_after_elapsed_work() {
    let f = Fixture::new().await;
    for microseconds in [false, true] {
        let mut request = f.request.clone();
        let payload = cross_owner_terminal_reuse_payload_v1(&request.relation.binding).unwrap();
        let (start_ms, start_us) = now_pair().expect("real initial clock");
        if microseconds {
            request.relation.evaluator = f.sign_b.sign_until(
                LearningEvidenceRoleV1::Evaluator,
                &payload,
                start_us + 100_000,
            );
            f.sign_b
                .verifier
                .verify(
                    LearningEvidenceRoleV1::Evaluator,
                    &request.relation.evaluator,
                    &payload,
                    start_us,
                )
                .expect("original B proof is live");
        } else {
            request.relation.producer =
                f.sign_a
                    .sign_until(LearningEvidenceRoleV1::Generator, &payload, start_ms + 100);
            f.sign_a
                .verifier
                .verify(
                    LearningEvidenceRoleV1::Generator,
                    &request.relation.producer,
                    &payload,
                    start_ms,
                )
                .expect("original A proof is live");
        }
        // This is real synchronous work inside final owner admission. Its
        // elapsed duration must not extend either original time domain.
        let mut callback_ran = false;
        let recipient = f.host_b.read_source(f.grant_b.policy_id()).await.unwrap();
        let result = with_owners(&f.a, &f.policy, |a, b, _, _| {
            validation::validate(
                &request,
                validation::ValidationContext {
                    recipient: &recipient,
                    recipient_policy: &f.policy,
                    ledger: a,
                    evaluation_ledger: b,
                    owner: &f.owner,
                    now: start_ms,
                    now_unix_micros: start_us,
                },
                || {
                    callback_ran = true;
                    std::thread::sleep(std::time::Duration::from_millis(150));
                    Ok(())
                },
            )
        });
        assert!(
            callback_ran,
            "the actual admission callback must run before the late clock check"
        );
        assert!(
            matches!(
                result,
                Err(CrossOwnerTerminalReuseErrorV1::Evidence(
                    SignedEvidenceError::ValidityWindow
                ))
            ),
            "final real-time check must reject elapsed authority"
        );
    }
    // Long original evidence still works after the negative controls.
    f.prepare(f.request.clone())
        .await
        .expect("unchanged current authority");
}

#[tokio::test]
async fn current_dataset_withdrawal_blocks_reuse_while_grant_selection_and_historical_ack_remain() {
    let mut f = Fixture::new().await;
    let before = f.ledger_bytes_before.clone();
    let admitted = f
        .prepare(f.request.clone())
        .await
        .expect("admission before withdrawal");
    let (snapshot, payload) = f.files();
    let mut preview = admitted
        .load_preview(snapshot, payload, &f.host_b, &f.policy, &f.a, &f.owner)
        .await
        .expect("actual published preview");
    let notice = |name: &str, dataset| codex_hepta_learning_artifacts::DatasetWithdrawalNoticeV1 {
        notice_id: id(name),
        dataset_digest: dataset,
        source_tombstone_digest: digest(&format!("{name}-qualification-tombstone")),
        authority_id: id("qualification-dataset-owner"),
        credential_chain_digest: digest("qualification-dataset-credential"),
        signing_key_digest: digest("qualification-dataset-key"),
        authority_epoch: 1,
        issued_at: now_ms(),
    };
    // This is the trusted in-process fixture's explicit withdrawal frontier,
    // not a remote authorization or a self-issued production grant.
    let mut frontier = f.owner.withdrawal_registry().clone();
    frontier
        .append(notice("unrelated-withdrawal", digest("unrelated-dataset")))
        .unwrap();
    f.owner
        .install_withdrawal_frontier(frontier.clone())
        .unwrap();
    preview
        .predict(
            &f.host_b,
            &f.policy,
            &f.a,
            &f.owner,
            &id("native-qualified-state"),
            &id("read"),
        )
        .await
        .expect("unrelated withdrawal is not denial");
    frontier
        .append(notice(
            "training-withdrawal",
            f.request.training_dataset.snapshot.dataset_digest,
        ))
        .unwrap();
    f.owner.install_withdrawal_frontier(frontier).unwrap();
    f.host_b
        .read_source(f.grant_b.policy_id())
        .await
        .expect("B grant remains current");
    f.request
        .selection
        .revalidate_current(
            &f.sign_b.verifier,
            now_pair().expect("actual selection clock").1,
        )
        .expect("opaque selection alone remains live");
    assert!(matches!(
        f.prepare(f.request.clone()).await,
        Err(CrossOwnerTerminalReuseErrorV1::Manifest(
            codex_hepta_learning_artifacts::ArtifactClosureError::WithdrawnDataset
        ))
    ));
    assert!(
        preview
            .predict(
                &f.host_b,
                &f.policy,
                &f.a,
                &f.owner,
                &id("native-qualified-state"),
                &id("read")
            )
            .await
            .is_err()
    );
    assert_eq!(
        f.owner
            .acknowledged_publication_receipt(&f.request.original_publication)
            .expect("historical fact survives withdrawal"),
        Some(f.publication.clone())
    );
    drop(preview);
    assert_eq!(f.into_ledger_bytes(), before);
}

/// Keep both test trust domains and both evaluation plans independent. These
/// synthetic ledger rows predefine outcomes for both actions. An ordinary
/// advisory decision is never recorded as an executed action or reward.
pub(crate) async fn observe_admitted_for_selection(
    prepared: &crate::PreparedAgentdIntelligenceRunV1,
    legal: &codex_hepta_intelligence::LegalActionCandidateSetV1,
) {
    use codex_hepta_intelligence::AdvisoryDecisionV1;
    use codex_hepta_intelligence_eval::EvaluationClaimScopeV1;
    use codex_hepta_types::Digest32;

    let envelope = &prepared.envelope;
    assert!(!envelope.authority.grants_any());
    assert!(!envelope.decision.authority.grants_any());
    assert!(!envelope.evaluation_receipt_digest.is_zero());
    assert_eq!(legal.candidate_set_digest, envelope.candidate_set_digest);
    assert_eq!(legal.state_digest, envelope.objective_digest);
    let [abstain, read] = legal.candidates.as_slice() else {
        panic!("this control requires exactly the two fixture actions");
    };
    assert_eq!(abstain.candidate_id, id("abstain"));
    assert_eq!(read.candidate_id, id("action.read"));
    let AdvisoryDecisionV1::Selected { candidate_id, .. } = &envelope.decision.decision else {
        panic!("expected a selected advisory decision");
    };
    assert_eq!(candidate_id, &read.candidate_id);

    // Test correlation only. Two fixed-width lowercase hex digests fit the
    // existing 128-byte ID and survive the selector's signed receipt intact.
    let evaluation = envelope.evaluation_receipt_digest;
    let envelope_id = envelope.envelope_digest;
    let f = Fixture::with_context(fixture::ObservationContext {
        objective_digest: envelope.objective_digest,
        run_snapshot_digest: envelope.snapshot_digest,
        read_action: read.candidate_id.clone(),
        selection_id: id(&format!("{evaluation}{envelope_id}")),
    })
    .await;
    let bytes = f.ledger_bytes_before.clone();
    let selection = f.request.selection.receipt();
    let (consumed, attached) = selection.selection_id.as_str().split_at(64);
    assert_eq!(consumed.parse::<Digest32>().expect("V2 use"), evaluation);
    assert_eq!(
        attached.parse::<Digest32>().expect("host envelope"),
        envelope_id
    );
    assert_eq!(selection.objective_digest, envelope.objective_digest);
    assert_eq!(
        f.request.candidate.artifact().sensor_core_digest,
        envelope.snapshot_digest
    );
    assert_eq!(
        f.request.qualification.claim_scope,
        EvaluationClaimScopeV1::SystemLongitudinal
    );
    assert_eq!(selection.authority, AuthorityPosture::DENY_ALL);

    // Re-check ledger, independent qualification, selection and current
    // recipient grant through the existing owner API before loading bytes.
    let admitted = f.prepare(f.request.clone()).await.expect("current reuse");
    assert_eq!(admitted.authority(), AuthorityPosture::DENY_ALL);
    assert_eq!(
        admitted.binding().artifact_digest,
        selection.candidate_artifact_digest
    );
    let (snapshot, payload) = f.files();
    let mut preview = admitted
        .load_preview(snapshot, payload, &f.host_b, &f.policy, &f.a, &f.owner)
        .await
        .expect("read-only preview");
    let sensor = id("native-qualified-state");
    for (action, expected) in [
        (candidate_id, FixedQ32::ONE),
        (&abstain.candidate_id, FixedQ32::ZERO),
    ] {
        let prediction = preview
            .predict(&f.host_b, &f.policy, &f.a, &f.owner, &sensor, action)
            .await
            .expect("explicit synthetic action preview");
        assert_eq!(&prediction.action_id, action);
        assert_eq!(prediction.artifact_id, selection.candidate_id);
        assert!(prediction.synthetic && prediction.learned);
        assert_eq!(prediction.value, expected);
        assert_eq!(prediction.authority, AuthorityPosture::DENY_ALL);
    }
    drop(preview);
    assert_eq!(f.into_ledger_bytes(), bytes);
    eprintln!(
        "B05_OBSERVE v3_selected=true receipt_pair=true snapshot_bound=true previews=2 synthetic=true deny_all=true ledgers_unchanged=true"
    );
}
