//! Actual parameter-head arithmetic; host/source authority remains a test fixture.
use super::*;

#[test]
fn explicit_bank_executes_every_ordered_head_on_the_original_features() {
    let order = [6, 0, 4, 2, 1, 5, 3];
    for gain in [1, 2] {
        let source = sequence(
            identity(FeatureModalityV3::Text),
            vec![gain * Q, 0, 0, Q],
            vec![1, 1],
            vec![FeatureCoordinatesV3::default(); 2],
            unix_ms().expect("clock") + 60_000,
        );
        let provider = bank_provider(source, &order, /*cap*/ 21).expect("bank");
        let request = provider.request(id("request"));
        let observed = SequenceReaderBackend {
            provider: &provider,
        }
        .execute_feature(&request, provider.runtime())
        .expect("actual bounded reader arithmetic");
        // query/key/value are zero; the two-row average of local/2 is w/4.
        let expected: Vec<_> = order
            .iter()
            .map(|index| (*index as i64 + 1) * gain * Q / 32)
            .collect();
        assert_eq!(
            (
                observed.observation.drive_q24,
                observed.observation.prediction_q24,
                observed.observation.head_digest,
                observed.runtime
            ),
            (
                expected,
                vec![0; 7],
                request.head_digest,
                provider.runtime().clone()
            )
        );
        assert_eq!(request.expected_output_width, 7);
        assert_eq!(
            observed.observation.transient_allocation_bytes,
            4 * 2 * 7 * 8
        );
    }
}

#[test]
fn bank_order_and_total_budget_have_distinct_complete_final_use_bindings() {
    let expiry = unix_ms().expect("clock") + 60_000;
    let source = sequence(
        identity(FeatureModalityV3::Text),
        vec![Q, 0, 0, Q],
        vec![1, 1],
        vec![FeatureCoordinatesV3::default(); 2],
        expiry,
    );
    let original = bank_provider(Arc::clone(&source), &[0, 1], /*cap*/ 6).expect("bank");
    let reordered = bank_provider(Arc::clone(&source), &[1, 0], /*cap*/ 6).expect("reordered bank");
    let larger_budget =
        bank_provider(Arc::clone(&source), &[0, 1], /*cap*/ 7).expect("other budget");
    let single = provider(source, /*cap*/ 3);
    assert_ne!(
        original.runtime().weights_digest,
        reordered.runtime().weights_digest
    );
    assert_ne!(original.artifact_digest(), reordered.artifact_digest());
    assert_eq!(
        original.runtime().weights_digest,
        larger_budget.runtime().weights_digest
    );
    let context = context(expiry);
    let original_plan = original.freeze_plan(&context).expect("plan");
    for changed in [reordered, larger_budget, single] {
        assert_ne!(
            original.runtime().model_manifest_digest,
            changed.runtime().model_manifest_digest
        );
        assert_ne!(original.source_binding(), changed.source_binding());
        assert_ne!(
            original_plan.final_use_binding(),
            changed
                .freeze_plan(&context)
                .expect("changed plan")
                .final_use_binding()
        );
    }
}

#[test]
fn bank_bounds_duplicate_members_and_incompatible_heads_are_rejected_at_binding() {
    let source = sequence(
        identity(FeatureModalityV3::Text),
        vec![Q, 0, 0, Q],
        vec![1, 1],
        vec![FeatureCoordinatesV3::default(); 2],
        unix_ms().expect("clock") + 60_000,
    );
    for order in [vec![], vec![0], (0..33).collect()] {
        assert!(matches!(
            bank_provider(Arc::clone(&source), &order, /*cap*/ 99),
            Err(SequenceProviderErrorV1::WorkLimit)
        ));
    }
    for cap in [0, 5, 2_000_001] {
        assert!(matches!(
            bank_provider(Arc::clone(&source), &[0, 1], cap),
            Err(SequenceProviderErrorV1::WorkLimit)
        ));
    }
    assert!(matches!(
        bank_provider(Arc::clone(&source), &[0, 0], /*cap*/ 6),
        Err(SequenceProviderErrorV1::IncompatibleSource)
    ));
    let all: Vec<_> = (0..32).collect();
    assert_eq!(
        bank_provider(Arc::clone(&source), &all, /*cap*/ 96)
            .expect("exact maximum")
            .output_width(),
        32
    );
    assert!(matches!(
        bank_provider(Arc::clone(&source), &all, /*cap*/ 95),
        Err(SequenceProviderErrorV1::WorkLimit)
    ));
    let mut other_identity = source.identity().clone();
    other_identity.adapter_digest = d("unselected adapter");
    let artifacts = vec![
        loaded(&bank_artifact_bytes(
            source.identity(),
            /*width*/ 2,
            /*index*/ 0,
        )),
        loaded(&bank_artifact_bytes(
            &other_identity,
            /*width*/ 2,
            /*index*/ 1,
        )),
    ];
    assert!(matches!(
        SequenceReaderProviderV1::bind_head_bank(
            artifacts,
            source,
            runtime_profile(),
            SequenceReaderHostConfigV1 {
                model_id: id("reader-model"),
                maximum_attention_pairs: 6
            },
        ),
        Err(SequenceProviderErrorV1::IncompatibleSource)
    ));
}

#[test]
fn cell_readout_requires_an_explicit_matching_bank_instead_of_scalar_relabelling() {
    let source = sequence(
        identity(FeatureModalityV3::Text),
        vec![Q, 0, 0, Q],
        vec![1, 1],
        vec![FeatureCoordinatesV3::default(); 2],
        unix_ms().expect("clock") + 60_000,
    );
    let single = provider(Arc::clone(&source), /*cap*/ 3);
    let bank = bank_provider(source, &[0, 1, 2, 3, 4, 5, 6], /*cap*/ 21).expect("bank");
    assert!(CellSequenceReadoutV1::head_bank(/*width*/ 4).is_err());
    assert!(CellSequenceReadoutV1::head_bank(/*width*/ 33).is_err());
    for (provider, readout) in [
        (
            &single,
            CellSequenceReadoutV1::head_bank(/*width*/ 7).expect("readout"),
        ),
        (
            &bank,
            CellSequenceReadoutV1::new(/*width*/ 7, /*drive_index*/ 0).expect("readout"),
        ),
        (
            &bank,
            CellSequenceReadoutV1::head_bank(/*width*/ 5).expect("readout"),
        ),
    ] {
        assert!(matches!(
            CellSequenceReaderV1::bind(provider, readout, d("source-frontier")),
            Err(SequenceProviderErrorV1::InvalidPlan)
        ));
    }
    let readout = CellSequenceReaderV1::bind(
        &bank,
        CellSequenceReadoutV1::head_bank(/*width*/ 7).expect("readout"),
        d("source-frontier"),
    )
    .expect("explicit whole-bank Cell");
    assert_eq!(readout.output_width(), 7);
    assert_eq!(
        readout.runtime().weights_digest,
        bank.runtime().weights_digest
    );
    assert_ne!(
        readout.head_digest(),
        bank.request(id("request")).head_digest
    );
}
