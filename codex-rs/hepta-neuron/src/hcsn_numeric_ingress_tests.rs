use std::sync::Arc;

use codex_hepta_types::ContractRegistryV1;
use codex_hepta_types::NumericProfileV1;
use codex_hepta_types::SignalUnitV1;
use pretty_assertions::assert_eq;

use super::*;
use crate::cell_test_support::checked;
use crate::cell_test_support::d;
use crate::cell_test_support::input;
use crate::cell_test_support::scope;

#[path = "hcsn_numeric_test_support.rs"]
mod support;
use support::*;

const Q: i64 = 1 << 24;

#[test]
fn registered_q32_conversion_reaches_real_staging_but_no_pending_or_dispatch() {
    let profile = profile();
    let fixture = Fixture::new();
    let definition = definition_for(&profile);
    let run = fixture.open(definition.clone());
    let before = (checked(run.snapshot(&scope("run1"))), fixture.bytes());
    let mut source = signal(NumericProfileV1::SignedQ32NearestTiesEven);
    source.values[..10].copy_from_slice(&[
        -(1 << 32),
        1 << 32,
        128,
        384,
        -128,
        -384,
        640,
        -640,
        257,
        -257,
    ]);
    let event = event(&profile, &source, d("source-fact"));
    let stage = staged(checked(profile.stage(&run, &event, /*now_micros*/ 11)));
    let mut expected = vec![0; 32];
    expected[..10].copy_from_slice(&[-Q, Q, 0, 2, 0, -2, 2, -2, 1, -1]);
    assert_eq!(stage.feature_request().feature_vector_q24, expected);
    assert_eq!(stage.input(), event.input());
    assert_eq!(stage.input().operation_id, input("run1").operation_id);
    assert_eq!(stage.conversion(), event.conversion());
    assert_eq!(stage.source_fact(), d("source-fact"));
    let error = stage.conversion().absolute_error_bound;
    assert_eq!(error.numerator * (2 * Q as u128), error.denominator);
    assert_eq!(
        stage.require_dispatch_ready(),
        Err(HcsnNumericIngressErrorV1::BackendContractMissing)
    );
    assert_eq!(
        (checked(run.snapshot(&scope("run1"))), fixture.bytes()),
        before
    );
    drop(stage);
    drop(run);
    let reopened = fixture.open(definition);
    let again = staged(checked(profile.stage(&reopened, &event, /*now_micros*/ 11)));
    assert_eq!(again.feature_request().feature_vector_q24, expected);
    assert_eq!(
        (checked(reopened.snapshot(&scope("run1"))), fixture.bytes()),
        before
    );
}

#[test]
fn registry_and_source_schema_are_required_without_widening_input_budget() {
    let full = registry();
    for (entries, profiles) in [
        (Vec::new(), full.numeric_profiles().to_vec()),
        (vec![normalization()], full.numeric_profiles().to_vec()),
        (full.entries().to_vec(), Vec::new()),
    ] {
        let incomplete = Arc::new(checked(ContractRegistryV1::new_with_numeric_profiles(
            entries, profiles,
        )));
        assert!(HcsnNumeric32ProfileV1::bind(incomplete, normalization().digest()).is_err());
    }
    let q24_only = Arc::new(checked(ContractRegistryV1::new_with_numeric_profiles(
        full.entries().to_vec(),
        full.numeric_profiles()
            .iter()
            .filter(|definition| definition.profile() == NumericProfileV1::SignedQ24NearestTiesEven)
            .cloned()
            .collect(),
    )));
    let profile = checked(HcsnNumeric32ProfileV1::bind(
        q24_only,
        normalization().digest(),
    ));
    let fixture = Fixture::new();
    let definition = definition_for(&profile);
    let run = fixture.open(definition.clone());
    let before = (checked(run.snapshot(&scope("run1"))), fixture.bytes());
    let mut empty = input("run1");
    empty.observation.clear();
    assert_eq!(
        profile.bind_input(
            empty.clone(),
            &signal(NumericProfileV1::SignedQ32NearestTiesEven),
            d("fact")
        ),
        Err(HcsnNumericIngressErrorV1::Numeric(
            NumericConversionError::UnregisteredProfile
        ))
    );
    let valid = signal(NumericProfileV1::SignedQ24NearestTiesEven);
    let mut invalid = Vec::new();
    let mut wrong = valid.clone();
    wrong.schema.unit = SignalUnitV1::Utility;
    invalid.push(wrong);
    let mut wrong = valid.clone();
    wrong.schema.shape = vec![16, 2];
    invalid.push(wrong);
    let mut wrong = valid.clone();
    wrong.schema.minimum_raw -= 1;
    invalid.push(wrong);
    let mut wrong = valid.clone();
    wrong.schema.normalization_digest = d("other-normalizer");
    invalid.push(wrong);
    let mut wrong = valid.clone();
    wrong.values.pop();
    invalid.push(wrong);
    let mut wrong = valid.clone();
    wrong.values.push(0);
    invalid.push(wrong);
    let mut wrong = valid.clone();
    wrong.values[0] = Q + 1;
    invalid.push(wrong);
    for source in invalid {
        assert!(
            profile
                .bind_input(empty.clone(), &source, d("fact"))
                .is_err()
        );
        assert_eq!(
            (checked(run.snapshot(&scope("run1"))), fixture.bytes()),
            before
        );
    }
    assert!(
        profile
            .bind_input(input("run1"), &valid, d("fact"))
            .is_err()
    );
    assert!(profile.bind_input(empty, &valid, Digest32::ZERO).is_err());
    let mut too_small = original_definition();
    too_small.max_input_bytes = 256;
    assert_eq!(
        HcsnRegisteredNumeric32KernelV1::bind_definition(too_small, profile),
        Err(HcsnNumericIngressErrorV1::InputBudget)
    );
    let mut original_runtime = definition.runtime.clone();
    let original = original_definition();
    original_runtime.encoder_digest = original.runtime.encoder_digest;
    original_runtime.native_config_digest = original.runtime.native_config_digest;
    assert_eq!(original_runtime, original.runtime);
    assert_ne!(definition.bundle_digest, original.bundle_digest);
    assert_ne!(
        definition.runtime.encoder_digest,
        original.runtime.encoder_digest
    );
    assert!(
        definition
            .native
            .validate_runtime(&original.runtime)
            .is_err()
    );
    assert!(
        original
            .native
            .validate_runtime(&definition.runtime)
            .is_err()
    );
    assert_eq!(
        (checked(run.snapshot(&scope("run1"))), fixture.bytes()),
        before
    );
}

#[test]
fn malformed_envelopes_and_stale_context_do_not_change_owner_or_witness() {
    let profile = profile();
    let fixture = Fixture::new();
    let run = fixture.open(definition_for(&profile));
    let before = (checked(run.snapshot(&scope("run1"))), fixture.bytes());
    let event = event(
        &profile,
        &signal(NumericProfileV1::SignedQ24NearestTiesEven),
        d("fact"),
    );
    let mut invalid = Vec::new();
    for index in [0, 8, 329, 360] {
        let mut changed = event.clone();
        changed.input.observation[index] ^= 1;
        invalid.push(changed);
    }
    let mut changed = event.clone();
    changed.input.observation[40..72].fill(0);
    invalid.push(changed);
    let mut changed = event.clone();
    changed.input.observation[72] = 255;
    invalid.push(changed);
    let mut changed = event.clone();
    changed.input.observation[73..81].copy_from_slice(&(Q + 1).to_be_bytes());
    invalid.push(changed);
    let mut changed = event.clone();
    changed.input.observation.pop();
    invalid.push(changed);
    let mut changed = event.clone();
    changed.input.observation.push(0);
    invalid.push(changed);
    let mut changed = event.clone();
    changed.input.source_frontier = d("stale");
    invalid.push(changed);
    let mut changed = event.clone();
    changed.input.scope.principal_digest = d("other-principal");
    invalid.push(changed);
    let mut changed = event.clone();
    changed.input.scope.run_id = crate::cell_test_support::id("other-run");
    invalid.push(changed);
    let mut changed = event.clone();
    changed.input.monotonic_micros = 12;
    invalid.push(changed);
    let mut changed = event.clone();
    changed.input.deadline_micros = 11;
    invalid.push(changed);
    let mut changed = event.clone();
    changed.input.candidates.pop();
    invalid.push(changed);
    for changed in invalid {
        assert!(profile.stage(&run, &changed, /*now_micros*/ 11).is_err());
        assert_eq!(
            (checked(run.snapshot(&scope("run1"))), fixture.bytes()),
            before
        );
    }
    // The same target schema in a different registry generation is not an alias.
    let registry = registry();
    let smaller = Arc::new(checked(ContractRegistryV1::new_with_numeric_profiles(
        registry.entries().to_vec(),
        registry
            .numeric_profiles()
            .iter()
            .filter(|entry| entry.profile() != NumericProfileV1::HnmfPpmTowardZero)
            .cloned()
            .collect(),
    )));
    let other = checked(HcsnNumeric32ProfileV1::bind(
        smaller,
        normalization().digest(),
    ));
    assert_ne!(other.digest(), profile.digest());
    assert!(other.stage(&run, &event, /*now_micros*/ 11).is_err());
    assert_eq!(
        (checked(run.snapshot(&scope("run1"))), fixture.bytes()),
        before
    );
}

#[test]
fn original_source_and_conversion_are_bound_even_when_q24_values_are_equal() {
    let profile = profile();
    let fixture = Fixture::new();
    let run = fixture.open(definition_for(&profile));
    let before = (checked(run.snapshot(&scope("run1"))), fixture.bytes());
    let mut source = signal(NumericProfileV1::SignedQ32NearestTiesEven);
    let first = event(&profile, &source, d("fact-a"));
    source.values[0] = 1; // Distinct original Q32 value still rounds to Q24 zero.
    let second = event(&profile, &source, d("fact-a"));
    let third = event(&profile, &source, d("fact-b"));
    let requests: Vec<_> = [&first, &second, &third]
        .into_iter()
        .map(|event| {
            staged(checked(profile.stage(&run, event, /*now_micros*/ 11))).feature_request()
        })
        .collect();
    assert_eq!(
        requests[0].feature_vector_q24,
        requests[1].feature_vector_q24
    );
    assert_eq!(
        requests[1].feature_vector_q24,
        requests[2].feature_vector_q24
    );
    assert_eq!(requests[0].request_id, requests[1].request_id);
    assert_eq!(requests[1].request_id, requests[2].request_id);
    assert_ne!(requests[0].input_digest, requests[1].input_digest);
    assert_ne!(requests[1].input_digest, requests[2].input_digest);
    assert_ne!(
        first.conversion().source_digest,
        second.conversion().source_digest
    );
    assert_eq!(
        (checked(run.snapshot(&scope("run1"))), fixture.bytes()),
        before
    );
}

#[test]
fn existing_pending_retries_require_exact_input_and_survive_cold_reopen() {
    let profile = profile();
    let fixture = Fixture::new();
    let definition = definition_for(&profile);
    let mut run = fixture.open(definition.clone());
    let source = signal(NumericProfileV1::SignedQ32NearestTiesEven);
    let first = event(&profile, &source, d("fact-a"));
    let changed = event(&profile, &source, d("fact-b"));
    let prepared = staged(checked(profile.stage(&run, &first, /*now_micros*/ 11)));
    // Existing public owner admission is invoked explicitly by this test, not
    // by the ingress API. No control/provider is constructed and no work runs.
    let pending = checked(run.admit_deferred_step(prepared.prepared, /*now_micros*/ 12));
    assert_eq!(pending.input(), first.input());
    let before = (checked(run.snapshot(&scope("run1"))), fixture.bytes());
    for (event, expected) in [
        (&first, CellExecutionError::InferencePending),
        (&changed, CellExecutionError::OperationConflict),
    ] {
        assert!(
            matches!(profile.stage(&run, event, /*now_micros*/ 13), Err(HcsnNumericIngressErrorV1::Cell(error)) if error == expected)
        );
        assert_eq!(
            (checked(run.snapshot(&scope("run1"))), fixture.bytes()),
            before
        );
    }
    drop(pending);
    drop(run);
    let reopened = fixture.open(definition);
    assert!(matches!(
        profile.stage(&reopened, &first, /*now_micros*/ 13),
        Err(HcsnNumericIngressErrorV1::Cell(
            CellExecutionError::InferencePending
        ))
    ));
    assert!(matches!(
        profile.stage(&reopened, &changed, /*now_micros*/ 13),
        Err(HcsnNumericIngressErrorV1::Cell(
            CellExecutionError::OperationConflict
        ))
    ));
    assert_eq!(
        (checked(reopened.snapshot(&scope("run1"))), fixture.bytes()),
        before
    );
}

#[test]
fn wrapper_preserves_checkpoint_semantics_but_rejects_old_body_lineage() {
    let profile = profile();
    let original = original_definition();
    let definition = definition_for(&profile);
    let tick = CellKernelTickV1 {
        scope_digest: scope("run1").digest(),
        objective_digest: d("objective"),
        ndu_digest: d("ndu"),
        body_digest: original.bundle_digest,
        input_digest: d("old-input"),
        sequence: 1,
        monotonic_micros: 10,
        drive_q24: vec![0; 32],
        prediction_q24: vec![0; 32],
    };
    let old_checkpoint = checked(original.native.step(&tick, /*previous*/ None)).0;
    let frontier = CellKernelFrontierV1 {
        scope: tick.scope_digest,
        objective: tick.objective_digest,
        body: definition.bundle_digest,
        sequence: 2,
        monotonic_micros: 10,
    };
    assert!(
        definition
            .native
            .validate_frontier(&frontier, Some(&old_checkpoint))
            .is_err()
    );
    let mut current = tick;
    current.body_digest = definition.bundle_digest;
    let checkpoint = checked(definition.native.step(&current, /*previous*/ None)).0;
    checked(
        definition
            .native
            .validate_frontier(&frontier, Some(&checkpoint)),
    );
    let decoded = checked(HcsnLeasedCheckpointV1::decode(
        &checkpoint.encode(),
        &original.native,
    ));
    assert_eq!(decoded, checkpoint);
    current.sequence = 2;
    current.monotonic_micros = 20;
    let next = checked(definition.native.step(&current, Some(&decoded))).0;
    assert_eq!(next.monotonic_micros(), 20);
    assert_eq!(next.origin_micros(), 10);
}
