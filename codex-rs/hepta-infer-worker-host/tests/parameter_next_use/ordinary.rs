//! Actual parameter/source/runtime composition, without executing a task.
//! All keys, source admission, definition calibration and clock are fixtures.
use super::*;
use codex_hepta_agentd::AgentdCellParameterSelectionV1;
use codex_hepta_agentd::AgentdSequenceParameterLayoutV1;
use codex_hepta_infer_core::sequence_feature_v3::FeatureCoordinatesV3;
use codex_hepta_infer_core::sequence_feature_v3::FeatureModalityV3;
use codex_hepta_infer_core::sequence_feature_v3::FeatureSequenceIdentityV3;
use codex_hepta_infer_core::sequence_feature_v3::ImmutableFeatureSequenceV3;
use codex_hepta_infer_core::shared_feature_v2::SharedFeatureIdentityV2;
use codex_hepta_infer_worker_host::CellSequenceReaderV1;
use codex_hepta_infer_worker_host::CellSequenceReadoutV1;
use codex_hepta_infer_worker_host::LoadedSequenceHeadV1;
use codex_hepta_infer_worker_host::PreparedSequenceParameterCellV1;
use codex_hepta_infer_worker_host::SequenceParameterErrorV1;
use codex_hepta_infer_worker_host::SequenceReaderHostConfigV1;
use codex_hepta_infer_worker_host::SequenceReaderProviderV1;
use codex_hepta_infer_worker_host::SequenceReaderRuntimeV1;
use std::fs::File;
use std::sync::Mutex;

struct Fixture {
    owners: AgentdCellParameterOwnersV1,
    origin: AgentdCellParameterReaderV1,
    sequence: Arc<ImmutableFeatureSequenceV3>,
    runtime: SequenceReaderRuntimeV1,
    config: SequenceReaderHostConfigV1,
}

fn fixture(root: &Path) -> Result<Fixture> {
    let [base, adapter] = definition::external_payloads();
    let mut artifacts = artifacts::Artifacts::new(root, &base, &adapter)?;
    let scope = scope(CELL);
    let parameters = Arc::new(Mutex::new(checked(CellParameterBundleOwnerV1::new(
        scope.digest(),
    ))?));
    let bytes = serde_json::to_vec_pretty(&definition::head(Q / 2))?;
    let manifests = artifacts.publish_head(/*generation*/ 1, &bytes)?;
    let artifact = checked(LoadedSequenceHeadV1::load(
        artifacts.file(&manifests[2])?,
        Digest32::of_bytes(&bytes),
    ))?;
    let raw_weights = artifact.head().digest();
    let sequence = Arc::new(checked(ImmutableFeatureSequenceV3::build(
        FeatureSequenceIdentityV3 {
            base: SharedFeatureIdentityV2 {
                principal_id: id("fixture-principal"),
                purpose_id: id("fixture-reader"),
                scope_id: id("fixture-source-scope"),
                generation: generation(/*value*/ 1),
                authority_epoch: 1,
                encoder_digest: Digest32::of_bytes(&base),
                tokenizer_digest: digest("fixture-tokenizer"),
                preprocessor_digest: digest("fixture-preprocessor"),
                normalizer_digest: digest("fixture-normalizer"),
                quantization_digest: digest("fixture-q24"),
                source_frontier_digest: digest("fixture-source-frontier"),
                input_digest: digest("fixture-admitted-source"),
            },
            modality: FeatureModalityV3::Text,
            preprocessing_digest: digest("fixture-sequence-preprocess"),
            adapter_digest: Digest32::of_bytes(&adapter),
        },
        /*expires_at_ms*/ 1_000,
        /*rows*/ 2,
        /*width*/ 2,
        Arc::from(vec![Q, 0, 0, Q]),
        Arc::from(vec![1, 1]),
        Arc::from(vec![FeatureCoordinatesV3::default(); 2]),
    ))?);
    // Explicit fixture bootstrap pin; this is not deployment qualification.
    let selected = Digest32::of_reader(
        &mut File::open("/proc/self/exe")?,
        /*maximum_bytes*/ 2 * 1024 * 1024 * 1024,
    )?;
    let runtime = checked(SequenceReaderRuntimeV1::bootstrap(selected))?;
    let config = SequenceReaderHostConfigV1 {
        model_id: id("fixture-model"),
        maximum_attention_pairs: 3,
    };
    let provider = checked(SequenceReaderProviderV1::bind(
        artifact,
        Arc::clone(&sequence),
        runtime.clone(),
        config.clone(),
    ))?;
    let reader = checked(CellSequenceReaderV1::bind(
        &provider,
        checked(CellSequenceReadoutV1::new(
            /*width*/ 5, /*drive_index*/ 0,
        ))?,
        sequence.identity().base.source_frontier_digest,
    ))?;
    let manifest = checked(validate_artifact_manifest_v2(
        manifests[2].clone(),
        /*now*/ 20,
    ))?
    .manifest_digest;
    let mut definition = definition::definition(raw_weights, /*n*/ 1, &base, manifest)?;
    let actual = reader.runtime();
    definition.native.model_digest = reader.head_digest();
    definition.runtime.model_id = actual.model_id.clone();
    definition.runtime.model_manifest_digest = actual.model_manifest_digest;
    definition.runtime.head_digest = reader.head_digest();
    definition.runtime.weights_digest = actual.weights_digest;
    definition.runtime.tokenizer_digest = actual.tokenizer_digest;
    definition.runtime.preprocessor_digest = actual.preprocessor_digest;
    definition.runtime.quantization_digest = actual.quantization_digest;
    definition.runtime.runtime_digest = actual.runtime_digest;
    definition.runtime.device_digest = actual.device_digest;
    definition.runtime.native_config_digest = checked(definition.native.digest())?;
    let (bundle, receipt) = parameters::append(&parameters, &scope, &definition, &manifests)?;
    let mut compatibility = definition::bind(&mut definition, &bundle, &base, &adapter)?;
    let identity = sequence.identity();
    let layout = AgentdSequenceParameterLayoutV1 {
        weights_digest: raw_weights,
        input_width: 2,
        output_width: 5,
        drive_index: 0,
        source_encodings: [
            identity.base.encoder_digest,
            identity.base.tokenizer_digest,
            identity.base.normalizer_digest,
            identity.base.quantization_digest,
            identity.preprocessing_digest,
            identity.adapter_digest,
        ],
    };
    compatibility.components.composition = checked(layout.composition_digest(
        &bundle,
        compatibility.components.output_schema,
        compatibility.components.state_schema,
    ))?;
    definition.bundle_digest = checked(compatibility.digest())?;
    checked(definition.semantic_digest())?;
    let owners = AgentdCellParameterOwnersV1 {
        parameters: Arc::clone(&parameters),
        artifacts: Arc::clone(&artifacts.owner),
    };
    let origin = checked(AgentdCellParameterReaderV1::load(
        AgentdCellParameterOwnersV1 {
            parameters,
            artifacts: Arc::clone(&artifacts.owner),
        },
        AgentdCellParameterSelectionV1 {
            receipt,
            scope,
            definition,
            output_schema_digest: compatibility.components.output_schema,
            compatibility,
        },
        artifacts.inputs(&manifests)?,
        Box::new(|| 20),
    ))?;
    Ok(Fixture {
        owners,
        origin,
        sequence,
        runtime,
        config,
    })
}

#[test]
fn independently_selected_next_use_binds_actual_reader_and_rejects_changed_readout() -> Result<()> {
    for drive_index in [0, 1] {
        let directory = tempfile::tempdir()?;
        let root = directory.path().join("artifact-owner");
        let Fixture {
            owners,
            origin,
            sequence,
            runtime,
            config,
        } = fixture(&root)?;
        let original = origin.bundle().clone();
        let mut target = origin.scope().clone();
        target.run_id = id("fixture-ordinary-next-run");
        let (verifier, signed) = select(
            &root,
            &owners,
            &origin,
            &target,
            &origin.bundle().head.artifact.artifact_id,
        )?;
        let next = checked(AgentdCellParameterNextUseV1::bind(
            origin, target, verifier, signed,
        ))?;
        let prepared = PreparedSequenceParameterCellV1::bind_next_use(
            next,
            sequence,
            runtime,
            config,
            drive_index,
        );
        if drive_index == 0 {
            checked(prepared)?;
        } else {
            assert!(matches!(prepared, Err(SequenceParameterErrorV1::Binding)));
        }
        let parameters = owners
            .parameters
            .lock()
            .map_err(|_| "fixture parameter mutex")?;
        assert_eq!(parameters.current(), Some(&original));
        assert_eq!(parameters.records().len(), 1);
    }
    Ok(())
}
