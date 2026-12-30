//! Actual signed ledger and Cell owner boundaries with synthetic task outcomes.
use codex_hepta_learning_ledger::*;
use codex_hepta_neuron::*;
use std::assert_eq;

use super::*;

use super::test_support as support;
use support::Fixture;
use support::budget;
use support::digest;
use support::id;

#[cfg(target_os = "linux")]
#[test]
fn signed_owner_targets_reach_real_bias_bytes_after_original_cell_fences() {
    let fixture = Fixture::new(&[
        FixedQ32::ONE,
        FixedQ32::from_raw(2 << 32),
        FixedQ32::from_raw(3 << 32),
    ]);
    let mut port = fixture.port();
    let owner = fixture.cell_owner();
    let snapshot = owner
        .snapshot(&fixture.profile.scope)
        .expect("Cell snapshot");
    let ledger = std::fs::read(fixture.root.path().join("ledger/ledger")).expect("ledger bytes");
    let request = port.request(id("proposal:terminal-head"), budget());
    let prepared =
        prepare_terminal_head_update_v1(&fixture.definition, &owner, &mut port, &request)
            .expect("bounded owner update")
            .expect("prepared candidate");
    assert_eq!(prepared.head().bias_q24(), &[7, 2 << 24, 11, 128]);
    assert_eq!(prepared.head().weights_q24(), fixture.head.weights_q24());
    assert_eq!(
        prepared.candidate().changed_parameters,
        vec![id("parameter:read-bias")]
    );
    assert_eq!(prepared.payload(), prepared.head().canonical_bytes());
    assert_eq!(
        Digest32::of_bytes(prepared.payload()),
        prepared.candidate().candidate_artifact_digest
    );
    assert_eq!(
        Digest32::of_bytes(prepared.credit_profile_bytes()),
        request.credit_profile_digest
    );
    assert_eq!(prepared.dataset(), fixture.frozen.dataset());
    assert_eq!(
        prepared.original_definition_digest(),
        fixture
            .definition
            .semantic_digest()
            .expect("exact definition")
    );
    assert_eq!(
        prepared.runtime_digest(),
        fixture.definition.runtime.runtime_digest
    );
    assert_eq!(
        prepared.device_digest(),
        fixture.definition.runtime.device_digest
    );
    assert_eq!(
        prepared.normalization_digest(),
        fixture.definition.runtime.normalization_digest
    );
    assert_eq!(prepared.artifact_id(), &id("candidate:head"));
    assert_eq!(prepared.producer_id(), &id("native-cell-producer"));
    assert_eq!(
        owner
            .snapshot(&fixture.profile.scope)
            .expect("unchanged Cell"),
        snapshot
    );
    assert_eq!(
        std::fs::read(fixture.root.path().join("ledger/ledger")).expect("ledger bytes"),
        ledger
    );
    assert_eq!(prepared.candidate().authority, AuthorityPosture::DENY_ALL);
    let attempt = port.last_attempt().expect("actual attempt");
    assert_eq!(
        attempt.disposition,
        TerminalHeadAttemptDispositionV1::Prepared
    );
    assert_eq!(attempt.executed_steps, 1);
    assert!(attempt.work_checkpoints >= 8);
    assert!(attempt.elapsed_micros.expect("measured elapsed") > 0);
    let memory = attempt.memory_after.as_ref().expect("measured memory");
    assert_eq!(
        prepared.candidate().peak_working_bytes,
        memory.vm_peak_kib * 1024
    );
    assert!(memory.vm_hwm_kib > 0);
    let loaded = decode_cell_head_canonical_v1(
        prepared.payload(),
        prepared.candidate().candidate_artifact_digest,
    )
    .expect("strict actual decode");
    for features in [vec![0, 0], vec![-8 << 24, 8 << 24], vec![7 << 24, -3 << 24]] {
        let old = evaluate(&fixture.head, &features);
        let new = evaluate(&loaded, &features);
        assert_eq!(old.action_logits_q24[1], 0);
        assert_eq!(new.action_logits_q24[1], 2 << 24);
        assert_eq!(old.action_logits_q24[0], new.action_logits_q24[0]);
    }
}

#[cfg(target_os = "linux")]
#[test]
fn no_update_keeps_generation_and_records_real_attempt_cost() {
    let fixture = Fixture::new(&[FixedQ32::ZERO, FixedQ32::ZERO]);
    let mut port = fixture.port();
    let request = port.request(id("proposal:retained"), budget());
    assert!(
        prepare_terminal_head_update_v1(
            &fixture.definition,
            &fixture.cell_owner(),
            &mut port,
            &request
        )
        .expect("retained")
        .is_none()
    );
    assert!(port.prepared.is_none());
    let attempt = port.last_attempt().expect("retained attempt");
    assert_eq!(
        attempt.disposition,
        TerminalHeadAttemptDispositionV1::Retained
    );
    assert_eq!(attempt.executed_steps, 1);
    assert!(attempt.elapsed_micros.expect("elapsed") > 0);
    assert!(
        attempt
            .memory_after
            .as_ref()
            .expect("actual memory")
            .charged_upper_bound_bytes
            > 0
    );
    assert_eq!(port.base, fixture.head);
}

#[cfg(target_os = "linux")]
#[test]
fn insufficient_actual_process_budget_and_changed_binding_release_no_payload() {
    let fixture = Fixture::new(&[FixedQ32::ONE]);
    let mut port = fixture.port();
    let mut limited = budget();
    limited.maximum_working_bytes = 1;
    let request = port.request(id("proposal:memory-limited"), limited);
    assert!(
        prepare_terminal_head_update_v1(
            &fixture.definition,
            &fixture.cell_owner(),
            &mut port,
            &request
        )
        .is_err()
    );
    assert!(port.prepared.is_none());
    let attempt = port.last_attempt().expect("rejected measured attempt");
    assert_eq!(
        attempt.disposition,
        TerminalHeadAttemptDispositionV1::Rejected
    );
    assert_eq!(attempt.executed_steps, 0);
    assert!(
        attempt
            .memory_before
            .as_ref()
            .expect("real kernel meter")
            .charged_upper_bound_bytes
            > 1
    );
    let mut changed = port.request(id("proposal:changed-rows-size"), budget());
    changed.dataset_bytes += 1;
    assert!(
        prepare_terminal_head_update_v1(
            &fixture.definition,
            &fixture.cell_owner(),
            &mut port,
            &changed
        )
        .is_err()
    );
    assert!(port.prepared.is_none());
    assert_eq!(
        port.last_attempt().expect("binding rejection").disposition,
        TerminalHeadAttemptDispositionV1::Rejected
    );
}

#[cfg(target_os = "linux")]
#[test]
fn nonexact_real_outcome_is_rejected_with_attempt_cost_instead_of_rounded() {
    let fixture = Fixture::new(&[FixedQ32::from_raw((1 << 32) + 1)]);
    let mut port = fixture.port();
    let request = port.request(id("proposal:nonexact"), budget());
    assert!(
        prepare_terminal_head_update_v1(
            &fixture.definition,
            &fixture.cell_owner(),
            &mut port,
            &request
        )
        .is_err()
    );
    let attempt = port.last_attempt().expect("numeric rejection");
    assert_eq!(
        attempt.disposition,
        TerminalHeadAttemptDispositionV1::Rejected
    );
    assert_eq!(attempt.executed_steps, 1);
    assert!(attempt.memory_after.is_some());
    assert!(port.prepared.is_none());
}

#[test]
fn owner_projection_rejects_a_later_signed_correction() {
    let mut fixture = Fixture::new(&[FixedQ32::ONE]);
    let now = support::owners::now_ms().expect("clock");
    let original = fixture
        .frozen
        .current_plan(&fixture.ledger, now)
        .expect("current owner projection");
    assert_eq!(original.samples.len(), 1);
    assert_eq!(original.samples[0].action_id, id("read"));
    assert_eq!(original.samples[0].target, FixedQ32::ONE);
    let corrected = AuthenticatedOutcomeV1 {
        record_id: id("head-0.corrected-record"),
        outcome_id: id("head-0.corrected"),
        episode_id: id("head-0.episode"),
        observer: fixture.signing.principals[1].clone(),
        observed_at: Some(now - 20),
        value: Some(FixedQ32::ZERO),
        unit_profile_digest: digest("native-reward-units"),
        support_digest: digest("corrected-observation"),
        watermark: OutcomeWatermarkV1 {
            latest_observable_at: now - 10,
            expected_delay_profile_digest: digest("native-delay-profile"),
            terminality: OutcomeTerminalityV1::Terminal,
            censoring_reason: None,
            correction_predecessor: Some(id("head-0.outcome")),
            finalized_at: Some(now - 5),
        },
    };
    let evidence = fixture
        .signing
        .sign(
            LearningEvidenceRoleV1::Observer,
            &outcome_signing_payload_v2(&corrected),
        )
        .expect("Observer correction signature");
    let head = fixture
        .ledger
        .witness_frontier()
        .expect("frontier")
        .anchor
        .chain_digest;
    fixture
        .ledger
        .append_outcome(head, corrected, &evidence, now)
        .expect("actual owner correction");
    assert!(fixture.frozen.current_plan(&fixture.ledger, now).is_err());
    assert!(
        TerminalHeadUpdatePortV1::new(
            &fixture.ledger,
            fixture.frozen.clone(),
            fixture.head.clone(),
            fixture.profile.clone(),
            fixture.policy.clone()
        )
        .is_err()
    );
}

#[test]
fn mismatched_action_mapping_and_head_pin_are_rejected() {
    let fixture = Fixture::new(&[FixedQ32::ONE]);
    let mut changed = fixture.profile.clone();
    changed.action_index = 0;
    assert!(
        TerminalHeadUpdatePortV1::new(
            &fixture.ledger,
            fixture.frozen.clone(),
            fixture.head.clone(),
            changed,
            fixture.policy.clone()
        )
        .is_err()
    );
    let mut port = fixture.port();
    let mut definition = fixture.definition.clone();
    definition.runtime.head_digest = digest("different-head");
    let request = port.request(id("proposal:wrong-head"), budget());
    assert!(
        prepare_terminal_head_update_v1(&definition, &fixture.cell_owner(), &mut port, &request)
            .is_err()
    );
    assert!(port.last_attempt().is_none());
    assert!(port.prepared.is_none());
}

#[test]
fn unchanged_bundle_label_cannot_replace_the_owner_admitted_definition() {
    let fixture = Fixture::new(&[FixedQ32::ONE]);
    let owner = fixture.cell_owner();
    enum Field {
        Runtime,
        Device,
        Normalization,
    }
    for field in [Field::Runtime, Field::Device, Field::Normalization] {
        let mut changed = fixture.definition.clone();
        match field {
            Field::Runtime => changed.runtime.runtime_digest = digest("substituted-runtime"),
            Field::Device => changed.runtime.device_digest = digest("substituted-device"),
            Field::Normalization => {
                changed.runtime.normalization_digest = digest("substituted-normalization")
            }
        }
        assert_eq!(changed.bundle_digest, fixture.definition.bundle_digest);
        let mut port = fixture.port();
        let request = port.request(id("proposal:substituted-definition"), budget());
        assert!(prepare_terminal_head_update_v1(&changed, &owner, &mut port, &request).is_err());
        assert!(port.prepared.is_none());
        assert!(port.last_attempt().is_none());
    }
}

struct IdentityFeatures;
impl SharedEncoderDriver for IdentityFeatures {
    fn encode(
        &mut self,
        request: &SharedEncoderRequestV1,
    ) -> Result<SharedEncoderOutputV1, SharedEncoderDriverError> {
        Ok(SharedEncoderOutputV1 {
            request_id: request.request_id.clone(),
            generation: request.generation,
            encoder_digest: request.encoder_digest,
            input_digest: request.input_digest,
            feature_digest: canonical_shared_encoder_feature_digest_v1(&request.input_features_q24),
            feature_vector_q24: request.input_features_q24.clone(),
        })
    }
}

fn evaluate(head: &CellHeadV1, features: &[i64]) -> CellHeadOutputV1 {
    let mut owner =
        SharedEncoderOwnerV1::new(head.encoder_digest(), head.generation(), IdentityFeatures)
            .expect("actual encoder owner");
    let batch = owner
        .encode_for_cells(
            &SharedEncoderRequestV1 {
                request_id: id("evaluation"),
                generation: head.generation(),
                encoder_digest: head.encoder_digest(),
                input_digest: canonical_shared_encoder_input_digest_v1(features),
                input_features_q24: features.to_vec(),
            },
            &[head.cell_id().clone()],
        )
        .expect("bound batch");
    head.evaluate(&batch).expect("actual head forward")
}
