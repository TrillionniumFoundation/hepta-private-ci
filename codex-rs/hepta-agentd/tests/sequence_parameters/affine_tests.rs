//! Real original ArtifactOwner/CAS admission; no native execution is claimed.
use super::*;
use codex_hepta_infer_core::NeuronModelRuntimeTupleV1;
use codex_hepta_infer_core::sequence_feature_v3::*;
use codex_hepta_infer_core::shared_feature_v2::SharedFeatureIdentityV2;
use codex_hepta_infer_worker_host::AffineParameterProfileV1;
use codex_hepta_infer_worker_host::AffineReadoutKindV1;
use codex_hepta_infer_worker_host::OwnedAffineParametersV1;
use codex_hepta_learning_artifacts::CellBundleComponentsV1;
use codex_hepta_learning_artifacts::CellCompatibilityBundleV1;
use codex_hepta_learning_artifacts::CellParameterBundleOwnerV1;
use serde_json::json;

fn encodings() -> [Digest32; 6] {
    [
        "base",
        "tokenizer",
        "normalizer",
        "q24",
        "preprocess",
        "adapter",
    ]
    .map(digest)
}

fn document() -> serde_json::Value {
    json!({
        "schema":"hepta.affine-parameters.v1", "profile":"signed_wire",
        "encoding":"u64le-q24-offset-weight8-input1", "cell_id":"cell.agentd",
        "features":2, "heads":2, "state_width":5, "coordinates":[0,4],
        "units":[digest("value-unit").to_string(),digest("cost-unit").to_string()],
        "source_encodings":encodings().map(|d| d.to_string()),
        "image_digest":digest("native-image").to_string(),
        "compiler_digest":digest("compiler").to_string(),
        "device_digest":digest("linux-x64").to_string(),
        "weights":[9*Q24,7*Q24,8*Q24,8*Q24,10*Q24,9*Q24]
    })
}

fn decode(
    value: &serde_json::Value,
) -> Result<AffineParameterProfileV1, AgentdCellParameterErrorV1> {
    let bytes = serde_json::to_vec(value).expect("head bytes");
    AffineParameterProfileV1::decode(&bytes, Digest32::of_bytes(&bytes))
}

fn case() -> (
    artifacts::Published,
    AgentdCellParameterReaderV1,
    Arc<ImmutableFeatureSequenceV3>,
    NeuronModelRuntimeTupleV1,
) {
    let (published, reader, source, runtime, _) = case_with_parameters();
    (published, reader, source, runtime)
}

fn case_with_parameters() -> (
    artifacts::Published,
    AgentdCellParameterReaderV1,
    Arc<ImmutableFeatureSequenceV3>,
    NeuronModelRuntimeTupleV1,
    Arc<Mutex<CellParameterBundleOwnerV1>>,
) {
    let bytes = serde_json::to_vec(&document()).expect("head bytes");
    let profile = decode(&document()).expect("strict head");
    let published = artifacts::Published::new([b"base", b"adapter", &bytes]);
    let (value, _) = signed::signed_fixture();
    let mut d = support::definition(&value);
    let runtime = profile.runtime(id("affine-model"));
    d.native.model_digest = runtime.weights_digest;
    let r = &mut d.runtime;
    r.model_id = runtime.model_id.clone();
    r.model_manifest_digest = runtime.model_manifest_digest;
    r.head_digest = runtime.weights_digest;
    r.weights_digest = runtime.weights_digest;
    r.tokenizer_digest = runtime.tokenizer_digest;
    r.preprocessor_digest = runtime.preprocessor_digest;
    r.quantization_digest = runtime.quantization_digest;
    r.runtime_digest = runtime.runtime_digest;
    r.device_digest = runtime.device_digest;
    r.encoder_digest = encodings()[0];
    r.native_config_digest = d.native.digest().expect("native identity");
    let scope = CellScopeV1 {
        agent_id: id("agent.product"),
        cell_id: d.cell_id.clone(),
        run_id: value.request.run_id.clone(),
        principal_digest: value.inputs.objective_profile.principal_scope_digest,
    };
    let (parameters, receipt) = published.parameters(&scope, &d);
    let bundle = parameters
        .lock()
        .expect("owner")
        .current()
        .expect("CURRENT")
        .clone();
    let e = encodings();
    let compatibility = CellCompatibilityBundleV1 {
        artifact_id: bundle.bundle_id.clone(),
        generation: d.runtime.generation,
        components: CellBundleComponentsV1 {
            base: bundle.shared_base.content_digest,
            organ_adapter: None,
            cell_adapter: Some(bundle.adapter.artifact.content_digest),
            heads: runtime.weights_digest,
            composition: profile.composition_digest(bundle.bundle_digest, d.state_schema_digest),
            encoder: e[0],
            tokenizer: e[1],
            normalizer: e[2],
            numeric_profile: e[3],
            calibration: d.runtime.calibration.calibration_artifact_digest,
            output_schema: profile.output_schema_digest(),
            state_schema: d.state_schema_digest,
            state_semantics: d.native.digest().expect("state semantics"),
        },
        training_lineage: None,
        rollback_predecessor: None,
    };
    d.bundle_digest = compatibility.digest().expect("compatibility");
    let source = Arc::new(
        ImmutableFeatureSequenceV3::build(
            FeatureSequenceIdentityV3 {
                base: SharedFeatureIdentityV2 {
                    principal_id: id("subject"),
                    purpose_id: id("reader"),
                    scope_id: id("scope"),
                    generation: d.runtime.generation,
                    authority_epoch: 1,
                    encoder_digest: e[0],
                    tokenizer_digest: e[1],
                    normalizer_digest: e[2],
                    quantization_digest: e[3],
                    preprocessor_digest: digest("base-preprocess"),
                    source_frontier_digest: digest("source"),
                    input_digest: digest("admitted-source"),
                },
                modality: FeatureModalityV3::Text,
                preprocessing_digest: e[4],
                adapter_digest: e[5],
            },
            /*expires_at_ms*/ 1000,
            /*rows*/ 1,
            /*width*/ 2,
            Arc::from(vec![Q24, -Q24]),
            Arc::from(vec![1]),
            Arc::from(vec![FeatureCoordinatesV3::default()]),
        )
        .expect("literal admitted source; no encoder execution"),
    );
    let reader = AgentdCellParameterReaderV1::load(
        AgentdCellParameterOwnersV1 {
            parameters: Arc::clone(&parameters),
            artifacts: Arc::clone(&published.artifacts),
        },
        AgentdCellParameterSelectionV1 {
            receipt,
            scope,
            definition: d,
            output_schema_digest: compatibility.components.output_schema,
            compatibility,
        },
        published.inputs(),
        Box::new(|| 20),
    )
    .expect("real original CAS closure");
    (published, reader, source, runtime, parameters)
}

#[test]
fn affine_owner_supplies_exact_native_weights_and_preserves_source_identity() {
    let (_published, reader, source, runtime) = case();
    let mut owned =
        OwnedAffineParametersV1::bind(reader, Arc::clone(&source), runtime).expect("admit");
    let (profile, retained) = owned.current_material().expect("original CURRENT");
    let expected: Vec<u8> = [9u64, 7, 8, 8, 10, 9]
        .into_iter()
        .flat_map(|w| (w * Q24 as u64).to_le_bytes())
        .collect();
    assert_eq!(
        (
            profile.kind(),
            profile.shape(),
            profile.outputs(),
            profile.native_weights(),
            retained
        ),
        (
            AffineReadoutKindV1::SignedWire,
            (2, 2),
            &[(0, digest("value-unit")), (4, digest("cost-unit"))][..],
            expected,
            source.as_ref()
        )
    );
}

#[test]
fn affine_rejects_last_weight_l1_overflow_encoding_coordinates_units_and_shape() {
    let mut cases = Vec::new();
    for (field, value) in [
        ("encoding", json!("i64")),
        ("profile", json!("signed")),
        ("heads", json!(17)),
        ("features", json!(0)),
        ("coordinates", json!([0, 0])),
        (
            "units",
            json!([digest("value-unit").to_string(), Digest32::ZERO.to_string()]),
        ),
        (
            "weights",
            json!([9 * Q24, 7 * Q24, 8 * Q24, 8 * Q24, 10 * Q24, 16 * Q24 + 1]),
        ),
        (
            "weights",
            json!([9 * Q24, 7 * Q24, 8 * Q24, 8 * Q24, 10 * Q24, 14 * Q24 + 1]),
        ),
        (
            "weights",
            json!([9 * Q24, 7 * Q24, 8 * Q24, 8 * Q24, 10 * Q24]),
        ),
        (
            "weights",
            json!([true, 7 * Q24, 8 * Q24, 8 * Q24, 10 * Q24, 9 * Q24]),
        ),
        ("grant", json!("unexpected")),
    ] {
        let mut d = document();
        d[field] = value;
        cases.push(d);
    }
    for value in cases {
        assert!(matches!(
            decode(&value),
            Err(AgentdCellParameterErrorV1::Binding)
        ));
    }
    let mut boundary = document();
    boundary["weights"][5] = json!(14 * Q24);
    decode(&boundary).expect("exact L1 8Q");
    boundary["profile"] = json!("unit_interval");
    boundary["weights"][5] = json!(16 * Q24);
    decode(&boundary).expect("independent unit-interval scores have a different output contract");
}

#[test]
fn affine_rejects_source_range_encoder_and_selected_runtime_drift() {
    for variant in 0..3 {
        let (_published, reader, source, mut runtime) = case();
        let mut identity = source.identity().clone();
        let mut values = source.values_q24().to_vec();
        match variant {
            0 => values[1] = Q24 + 1,
            1 => identity.base.normalizer_digest = digest("different-normalizer"),
            _ => runtime.runtime_digest = digest("different-runtime"),
        }
        let changed = Arc::new(
            ImmutableFeatureSequenceV3::build(
                identity,
                source.expires_at_ms(),
                /*rows*/ 1,
                /*width*/ 2,
                Arc::from(values),
                Arc::from(vec![1]),
                Arc::from(vec![FeatureCoordinatesV3::default()]),
            )
            .expect("valid V3, incompatible affine"),
        );
        assert!(matches!(
            OwnedAffineParametersV1::bind(reader, changed, runtime),
            Err(AgentdCellParameterErrorV1::Binding)
        ));
    }
}

#[test]
fn affine_retains_original_owner_and_never_refreshes_to_new_current() {
    let (published, reader, source, runtime) = case();
    let mut owned = OwnedAffineParametersV1::bind(reader, source, runtime).expect("admit");
    published.advance_current();
    assert!(owned.current_material().is_err());
    assert!(matches!(
        owned.current_material(),
        Err(AgentdCellParameterErrorV1::Invalidated)
    ));
    let (published, reader, source, runtime) = case();
    published.advance_current();
    assert!(OwnedAffineParametersV1::bind(reader, source, runtime).is_err());
}

#[test]
fn affine_exact_cas_pin_and_metadata_changes_affect_selected_identity() {
    let bytes = serde_json::to_vec(&document()).expect("bytes");
    let original = decode(&document()).expect("original");
    for (field, value) in [
        ("coordinates", json!([4, 0])),
        ("image_digest", json!(digest("other-image").to_string())),
        (
            "units",
            json!([
                digest("other-unit").to_string(),
                digest("cost-unit").to_string()
            ]),
        ),
    ] {
        let mut changed = document();
        changed[field] = value;
        let raw = serde_json::to_vec(&changed).expect("changed bytes");
        assert!(AffineParameterProfileV1::decode(&raw, Digest32::of_bytes(&bytes)).is_err());
        assert_ne!(
            decode(&changed)
                .expect("separate valid profile")
                .runtime(id("model")),
            original.runtime(id("model"))
        );
    }
    let duplicate =
        String::from_utf8(bytes)
            .expect("JSON")
            .replacen('{', "{\"heads\":2,", /*count*/ 1);
    assert!(
        AffineParameterProfileV1::decode(
            duplicate.as_bytes(),
            Digest32::of_bytes(duplicate.as_bytes())
        )
        .is_err()
    );
}

#[test]
fn affine_synchronous_material_keeps_original_owners_and_objects() {
    let (published, reader, source, runtime, parameters) = case_with_parameters();
    let mut owned =
        OwnedAffineParametersV1::bind(reader, Arc::clone(&source), runtime).expect("admit");
    let (profile_address, expected_schema) = {
        let (profile, retained) = owned.current_material().expect("original material");
        assert!(std::ptr::eq(retained, source.as_ref()));
        (std::ptr::from_ref(profile), profile.output_schema_digest())
    };
    let mut calls = 0;
    let schema = owned
        .with_current_material(|profile, retained| {
            calls += 1;
            assert!(matches!(
                parameters.try_lock(),
                Err(std::sync::TryLockError::WouldBlock)
            ));
            assert!(matches!(
                published.artifacts.try_lock(),
                Err(std::sync::TryLockError::WouldBlock)
            ));
            assert!(std::ptr::eq(std::ptr::from_ref(profile), profile_address));
            assert!(std::ptr::eq(retained, source.as_ref()));
            profile.output_schema_digest()
        })
        .expect("original synchronous owner boundary");
    assert_eq!(schema, expected_schema);
    assert_eq!(calls, 1);
    assert!(parameters.try_lock().is_ok());
    published.advance_current();
    assert!(matches!(
        owned.with_current_material(|_, _| calls += 1),
        Err(AgentdCellParameterErrorV1::Closure(_))
    ));
    assert_eq!(calls, 1);
}
