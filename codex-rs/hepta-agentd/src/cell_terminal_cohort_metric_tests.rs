//! Synthetic qualification: original owners/files/signatures, no natural-media model training.
use super::*;
use crate::CellTerminalHeadErrorV1 as Error;
use crate::CellTerminalHeadPublicationErrorV1 as PublicationError;
use crate::CellTerminalHeldoutErrorV1 as MetricError;
use crate::*;
use codex_hepta_learning_ledger::*;
use codex_hepta_neuron::*;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use std::collections::BTreeMap;

#[path = "cell_terminal_cohort_test_support.rs"]
mod cohort_support;
#[path = "cell_terminal_head_test_support.rs"]
mod head_support;
#[path = "cell_terminal_cohort_publication_test_support.rs"]
mod publication_support;
#[path = "shared_terminal_runtime_test_support.rs"]
mod runtime;
#[path = "cell_decision_source_test_support.rs"]
mod source_support;
#[path = "cell_terminal_cohort_metric_test_support.rs"]
mod support;
use head_support::Q;
use source_support::d;
use source_support::definition;
use source_support::id;
use support::Heldout;
use support::Kind;
use support::MetricFixture;
use support::append_outcome;

#[tokio::test]
async fn complete_two_owner_holdout_uses_original_prior_bytes_and_selected_action_q48_loss() {
    for kind in [Kind::Disjoint, Kind::Reordered] {
        let mut f = MetricFixture::new(kind).await;
        let train =
            f.p.case
                .bound
                .fixture
                .learning
                .with_writer(|w| w.snapshot())
                .expect("lock")
                .expect("training snapshot");
        let heldout = f
            .heldout
            .learning
            .with_writer(|w| w.snapshot())
            .expect("lock")
            .expect("heldout snapshot");
        assert!(
            f.loaded
                .frozen
                .rows()
                .iter()
                .any(|row| row.features_q24 == f.heldout.frozen.rows()[0].features_q24)
        );
        let selected =
            f.p.case
                .bound
                .profile
                .contract
                .action_ids
                .iter()
                .position(|a| a == &id("read"))
                .expect("declared action row");
        let [w0, w1] = [
            f.loaded.head.weights_q24()[2 * selected],
            f.loaded.head.weights_q24()[2 * selected + 1],
        ];
        let bias = f.loaded.head.bias_q24()[selected];
        // Independent N2 real optimum (-1/4,1/3,2/3); do not assume exact solver words.
        let error_ninths = 9 * i128::from(w0 + Q / 4).pow(2)
            + i128::from(3 * w1 - Q).pow(2)
            + i128::from(3 * bias - 2 * Q).pow(2);
        assert!(error_ninths <= 9 * 64_i128.pow(2));
        let first = i64::try_from((2 * i128::from(w0) + i128::from(w1) + 2 * i128::from(bias)) / 2)
            .expect("raw affine result");
        let expected_sse = (i128::from(first) - 25_165_824).pow(2) as u128
            + (i128::from(bias) - 8_388_608).pow(2) as u128;
        let actual_candidate =
            encode_cell_head_payload_v1(&f.loaded.head).expect("actual published canonical bytes");
        let report = f
            .evaluate()
            .await
            .expect("real complete source-separated metric");
        assert_eq!(
            report.candidate_pin.payload_digest,
            Digest32::of_bytes(&actual_candidate)
        );
        assert_eq!(
            report.training_dataset_digest,
            f.p.dataset.snapshot.dataset_digest
        );
        assert_eq!(
            report.heldout_dataset_digest,
            f.heldout.dataset.snapshot.dataset_digest
        );
        assert_ne!(
            report.training_dataset_digest,
            report.heldout_dataset_digest
        );
        assert_ne!(report.training_source_digest, report.heldout_source_digest);
        assert_eq!(
            report.prior_pin.generation,
            Generation::new(7).expect("original prior generation")
        );
        assert_eq!(
            report.candidate_pin.generation,
            Generation::new(8).expect("trained critic generation")
        );
        let actual_prior = encode_cell_head_payload_v1(&f.p.case.bound.base)
            .expect("actual canonical prior bytes");
        assert_eq!(
            report.prior_pin.payload_digest,
            Digest32::of_bytes(&actual_prior)
        );
        assert_eq!(report.count, 2);
        assert_eq!(report.candidate_sse_q48, expected_sse);
        assert_eq!(report.prior_sse_q48, 703_687_441_776_640);
        assert_eq!(report.rows.len(), 2);
        for (decision, target, candidate) in [
            ("heldout-0.decision", 25_165_824, first),
            ("heldout-1.decision", 8_388_608, bias),
        ] {
            let row = report
                .rows
                .iter()
                .find(|row| row.decision_id == id(decision))
                .expect("each real Decision once");
            assert_eq!(
                (
                    row.action_id.clone(),
                    row.target_q24,
                    row.candidate_q24,
                    row.prior_q24
                ),
                (id("read"), target, candidate, 0)
            );
        }
        let actions: Vec<_> = report
            .per_action
            .iter()
            .map(|a| a.action_id.clone())
            .collect();
        assert_eq!(actions, f.p.case.bound.profile.contract.action_ids);
        for action in &report.per_action {
            if action.action_id == id("read") {
                assert_eq!(
                    (action.count, action.candidate_sse_q48, action.prior_sse_q48),
                    (2, report.candidate_sse_q48, report.prior_sse_q48)
                );
            } else {
                assert_eq!(
                    (action.count, action.candidate_sse_q48, action.prior_sse_q48),
                    (0, 0, 0)
                );
            }
        }
        assert_eq!(report.authority, AuthorityPosture::DENY_ALL);
        assert_eq!(
            f.evaluate()
                .await
                .expect("new current-source read")
                .metric_digest,
            report.metric_digest
        );
        assert_eq!(
            f.p.case
                .bound
                .fixture
                .learning
                .with_writer(|w| w.snapshot())
                .expect("lock")
                .expect("snapshot"),
            train
        );
        assert_eq!(
            f.heldout
                .learning
                .with_writer(|w| w.snapshot())
                .expect("lock")
                .expect("snapshot"),
            heldout
        );
        assert_eq!(f.p.case.bound.control.calls, 4);
        assert_eq!(
            f.p.owner
                .acknowledged_publication_receipt(&f.p.request)
                .expect("original ACK"),
            Some(f.receipt)
        );
    }
}

#[tokio::test]
async fn distinct_dataset_names_cannot_hide_decision_episode_or_physical_commit_overlap() {
    for kind in [Kind::SameCommit, Kind::SameEpisode, Kind::SameDecision] {
        let mut f = MetricFixture::new(kind).await;
        assert_ne!(
            f.p.dataset.snapshot.dataset_digest,
            f.heldout.dataset.snapshot.dataset_digest
        );
        assert!(matches!(f.evaluate().await, Err(MetricError::Binding(_))));
        assert!(matches!(
            f.evaluate().await,
            Err(MetricError::Publication(PublicationError::Closed))
        ));
    }
    let mut f = MetricFixture::new(Kind::Disjoint).await;
    let (dataset, bindings) = f.p.case.dataset("renamed-original-training-records");
    let same =
        f.p.case
            .freeze(&dataset, &bindings)
            .await
            .expect("new legitimate receipt, original complete rows");
    let b = &mut f.p.case.bound;
    assert!(matches!(
        b.host
            .evaluate_cell_terminal_cohort_holdout_v1(
                &mut f.loaded,
                &b.base,
                &same,
                &mut b.cell,
                &definition(),
                &b.fixture.learning,
                &b.fixture.learning,
                &f.p.owner
            )
            .await,
        Err(MetricError::Binding(_))
    ));
}

#[tokio::test]
async fn actual_prior_parameters_and_original_generation_are_required_and_fail_closed() {
    for candidate_as_prior in [false, true] {
        let mut f = MetricFixture::new(Kind::Disjoint).await;
        let bad = if candidate_as_prior {
            f.loaded.head.clone()
        } else {
            let original = &f.p.case.bound.base;
            let mut bias = original.bias_q24().to_vec();
            bias[0] += 1;
            let digest = canonical_cell_head_digest_v1(
                original.cell_id(),
                original.generation(),
                original.encoder_digest(),
                original.input_width(),
                original.action_width(),
                original.weights_q24(),
                &bias,
                original.abstain_threshold_q24(),
            );
            CellHeadV1::new(
                original.cell_id().clone(),
                original.generation(),
                original.encoder_digest(),
                digest,
                original.input_width(),
                original.action_width(),
                original.weights_q24().to_vec(),
                bias,
                original.abstain_threshold_q24(),
            )
            .expect("valid different canonical head")
        };
        let b = &mut f.p.case.bound;
        assert!(
            b.host
                .evaluate_cell_terminal_cohort_holdout_v1(
                    &mut f.loaded,
                    &bad,
                    &f.heldout.frozen,
                    &mut b.cell,
                    &definition(),
                    &b.fixture.learning,
                    &f.heldout.learning,
                    &f.p.owner
                )
                .await
                .is_err()
        );
        assert!(matches!(
            f.evaluate().await,
            Err(MetricError::Publication(PublicationError::Closed))
        ));
    }
}

#[tokio::test]
async fn either_owner_source_revocation_or_heldout_correction_closes_without_losing_ack() {
    #[derive(Clone, Copy)]
    enum Change {
        TrainingMemory,
        HeldoutMemory,
        HeldoutOutcome,
    }
    for change in [
        Change::TrainingMemory,
        Change::HeldoutMemory,
        Change::HeldoutOutcome,
    ] {
        let mut f = MetricFixture::new(Kind::Disjoint).await;
        match change {
            Change::TrainingMemory | Change::HeldoutMemory => {
                let source = if matches!(change, Change::TrainingMemory) {
                    &f.p.case.sources[&id("second.decision")]
                } else {
                    &f.heldout.sources[&id("heldout-1.decision")]
                };
                f.p.case
                    .bound
                    .fixture
                    .source
                    .revoke_shared_experience(&f.p.case.bound.access, source)
                    .await
                    .expect("actual owner revocation");
            }
            Change::HeldoutOutcome => {
                let mut correction = f.heldout.outcomes[1].clone();
                correction.watermark.correction_predecessor = Some(correction.outcome_id.clone());
                correction.record_id = id("heldout-correction.record");
                correction.outcome_id = id("heldout-correction.outcome");
                correction.value = Some(FixedQ32::from_raw(3 << 32));
                append_outcome(&f.heldout.learning, &f.heldout.signing, correction)
                    .expect("original Observer correction");
            }
        }
        assert!(f.evaluate().await.is_err());
        assert!(matches!(
            f.evaluate().await,
            Err(MetricError::Publication(PublicationError::Closed))
        ));
        assert_eq!(
            f.p.owner
                .acknowledged_publication_receipt(&f.p.request)
                .expect("durable historical ACK"),
            Some(f.receipt)
        );
        assert_eq!(f.p.owner.registry().records().len(), 1);
        assert_eq!(f.p.case.bound.control.calls, 4);
    }
}

#[tokio::test]
async fn final_owner_files_and_heldout_withdrawal_fail_closed_but_unrelated_notice_does_not() {
    let mut f = MetricFixture::new(Kind::Disjoint).await;
    for (name, digest) in [
        ("unrelated", d("another-dataset")),
        ("heldout", f.heldout.dataset.snapshot.dataset_digest),
    ] {
        let mut withdrawals = f.p.owner.withdrawal_registry().clone();
        withdrawals
            .append(artifacts::DatasetWithdrawalNoticeV1 {
                notice_id: id(name),
                dataset_digest: digest,
                source_tombstone_digest: d(name),
                authority_id: id("native-dataset-authority"),
                credential_chain_digest: d("withdrawal-fixture-credential"),
                signing_key_digest: d("withdrawal-fixture-key"),
                authority_epoch: 1,
                issued_at: now_ms().expect("clock"),
            })
            .expect("original fixture authority notice");
        f.p.owner
            .install_withdrawal_frontier(withdrawals)
            .expect("real owner prefix extension");
        if name == "unrelated" {
            f.evaluate()
                .await
                .expect("unrelated withdrawal remains eligible");
        } else {
            assert!(f.evaluate().await.is_err());
        }
    }
    assert!(matches!(
        f.evaluate().await,
        Err(MetricError::Publication(PublicationError::Closed))
    ));
    assert_eq!(
        f.p.owner
            .acknowledged_publication_receipt(&f.p.request)
            .expect("original ACK"),
        Some(f.receipt)
    );
    let mut f = MetricFixture::new(Kind::Disjoint).await;
    let (snapshot, _) = publication_support::paths(&f.p.root, &f.p.owner, &f.loaded.spec);
    let held = snapshot.with_extension("held");
    std::fs::rename(&snapshot, &held).expect("explicit actual-file fault");
    assert!(matches!(
        f.evaluate().await,
        Err(MetricError::Publication(PublicationError::Owner(_)))
    ));
    std::fs::rename(held, snapshot).expect("restore original file");
    assert!(matches!(
        f.evaluate().await,
        Err(MetricError::Publication(PublicationError::Closed))
    ));
}

#[tokio::test]
async fn pure_historical_output_range_error_preserves_only_a_fully_revalidated_cache() {
    let mut f = MetricFixture::new(Kind::NumericalRange).await;
    assert!(matches!(
        f.evaluate().await,
        Err(MetricError::Prediction(CellHeadHistoricalErrorV1::Head(
            CellHeadError::OutputRangeViolation
        )))
    ));
    // New independently signed data, with two further real historical commits.
    // No candidate replacement, forged feature receipt or re-publication.
    f.heldout = Heldout::new(&mut f.p, Kind::Disjoint, "recovery", 800).await;
    f.evaluate()
        .await
        .expect("current cache survives only the pure numerical failure");
    assert_eq!(
        f.p.owner
            .acknowledged_publication_receipt(&f.p.request)
            .expect("unchanged ACK"),
        Some(f.receipt)
    );
    assert_eq!(f.p.owner.registry().records().len(), 1);
    assert_eq!(f.p.case.bound.control.calls, 6);
}

#[tokio::test]
async fn final_clock_checks_both_original_datasets_and_the_shorter_heldout_relation() {
    let f = MetricFixture::new(Kind::ShortRelation).await;
    let training = current_dataset(&f.p.case.bound.fixture.learning, &f.loaded.frozen)
        .expect("original training records");
    let heldout =
        current_dataset(&f.heldout.learning, &f.heldout.frozen).expect("original heldout records");
    assert_eq!((training.records.len(), heldout.records.len()), (4, 4));
    let now = now_ms().expect("actual host clock after both owners");
    let train_end =
        f.p.relations
            .iter()
            .map(|r| r.evidence.expires_at)
            .min()
            .expect("original training relations");
    let heldout_end = f
        .heldout
        .relations
        .iter()
        .map(|r| r.evidence.expires_at)
        .min()
        .expect("original heldout relations");
    assert_eq!(heldout_end + 1, train_end);
    validate_final_datasets_at(
        &f.loaded.frozen,
        &f.heldout.frozen,
        &training,
        &heldout,
        now,
    )
    .expect("current original windows");
    validate_final_datasets_at(
        &f.loaded.frozen,
        &f.heldout.frozen,
        &training,
        &heldout,
        heldout_end,
    )
    .expect("original inclusive heldout evidence endpoint");
    assert!(matches!(
        validate_final_datasets_at(
            &f.loaded.frozen,
            &f.heldout.frozen,
            &training,
            &heldout,
            heldout_end + 1
        ),
        Err(MetricError::Source(Error::Source(
            CellDecisionSourceErrorV1::Source(SharedTerminalCellError::SourceRelation(
                DecisionReplayBindingErrorV1::Evidence(SignedEvidenceError::ValidityWindow)
            ))
        )))
    ));
    let before_freeze = f
        .loaded
        .frozen
        .data
        .frozen_at
        .max(f.heldout.frozen.data.frozen_at)
        - 1;
    assert!(
        validate_final_datasets_at(
            &f.loaded.frozen,
            &f.heldout.frozen,
            &training,
            &heldout,
            before_freeze
        )
        .is_err()
    );
}
