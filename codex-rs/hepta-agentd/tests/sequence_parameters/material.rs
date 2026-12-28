//! Literal source and independently published parameters for causal integration.
use super::artifacts::FixtureResult as _;
use super::*;
use codex_hepta_infer_core::sequence_feature_v3::*;
use codex_hepta_infer_core::shared_feature_v2::SharedFeatureIdentityV2;
use codex_hepta_infer_worker_host::*;
use codex_hepta_learning_artifacts::*;

pub(super) struct Case {
    pub published: artifacts::Published,
    pub parameters: Arc<Mutex<CellParameterBundleOwnerV1>>,
    receipt: CellParameterBundleReceiptV1,
    pub definition: CellDefinitionV1,
    pub scope: CellScopeV1,
    compatibility: CellCompatibilityBundleV1,
    sequence: Arc<ImmutableFeatureSequenceV3>,
    head_bytes_digest: Digest32,
}

impl Case {
    pub(super) fn new(value: &Fixture, expiry: u64, value_weight: i64) -> anyhow::Result<Self> {
        let base: Vec<u8> = [Q24, 0, Q24, 0]
            .into_iter()
            .flat_map(i64::to_be_bytes)
            .collect();
        let adapter: Vec<u8> = [Q24, 0, 0, Q24]
            .into_iter()
            .flat_map(i64::to_be_bytes)
            .collect();
        let identity = FeatureSequenceIdentityV3 {
            base: SharedFeatureIdentityV2 {
                principal_id: id("subject"),
                purpose_id: id("reader"),
                scope_id: id("scope"),
                generation: generation(/*value*/ 7),
                authority_epoch: 1,
                encoder_digest: Digest32::of_bytes(&base),
                tokenizer_digest: digest("tokenizer"),
                preprocessor_digest: digest("preprocessor"),
                normalizer_digest: digest("normalization"),
                quantization_digest: digest("q24"),
                source_frontier_digest: digest("source"),
                input_digest: digest("complete admitted source"),
            },
            modality: FeatureModalityV3::Text,
            preprocessing_digest: digest("sequence-preprocess"),
            adapter_digest: Digest32::of_bytes(&adapter),
        };
        let head = serde_json::to_vec(&serde_json::json!({
            "schema":"hepta.sequence-reader.head.v1", "cell_id":support::definition(value).cell_id.to_string(),
            "encoder_digest":identity.base.encoder_digest.to_string(), "tokenizer_digest":identity.base.tokenizer_digest.to_string(),
            "normalizer_digest":identity.base.normalizer_digest.to_string(), "quantization_digest":identity.base.quantization_digest.to_string(),
            "preprocessing_digest":identity.preprocessing_digest.to_string(), "adapter_digest":identity.adapter_digest.to_string(),
            "modality":"text", "attention":"causal", "query_q24":[Q24,0], "key_q24":[0,Q24],
            "value_q24":[value_weight,0], "local_q24":[0,Q24], "bias_q24":0
        })).fixture_result("literal numerical head")?;
        let published = artifacts::Published::new([&base, &adapter, &head])?;
        let sequence = Arc::new(
            ImmutableFeatureSequenceV3::build(
                identity.clone(),
                expiry,
                /*rows*/ 2,
                /*width*/ 2,
                Arc::from(vec![Q24, 0, 0, Q24]),
                Arc::from(vec![1, 1]),
                Arc::from(vec![FeatureCoordinatesV3::default(); 2]),
            )
            .fixture_result("explicit admitted-source fixture, no encoder forward")?,
        );
        let head_bytes_digest = Digest32::of_bytes(&head);
        // Independent host selection uses the actual published numerical bytes
        // before the immutable definition/compatibility record is fixed.
        let provider = SequenceReaderProviderV1::bind(
            LoadedSequenceHeadV1::load(published.file(/*index*/ 2)?, head_bytes_digest)
                .fixture_result("actual host selection")?,
            Arc::clone(&sequence),
            reader::runtime(),
            Self::config(),
        )
        .fixture_result("selected physical Reader")?;
        let mut definition = reader::definition(value, &provider);
        // This explicit source fixture names the actual external byte identities.
        definition.runtime.encoder_digest = identity.base.encoder_digest;
        let scope = CellScopeV1 {
            agent_id: id("agent.product"),
            cell_id: definition.cell_id.clone(),
            run_id: value.request.run_id.clone(),
            principal_digest: value.inputs.objective_profile.principal_scope_digest,
        };
        let (parameters, receipt) = published.parameters(&scope, &definition)?;
        let bundle = parameters
            .lock()
            .fixture_result("parameter owner")?
            .current()
            .fixture_result("current")?
            .clone();
        let output_schema = digest("fixture-scalar-axis-output");
        let layout = AgentdSequenceParameterLayoutV1 {
            weights_digest: provider.runtime().weights_digest,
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
        let compatibility = CellCompatibilityBundleV1 {
            artifact_id: bundle.bundle_id.clone(),
            generation: definition.runtime.generation,
            components: CellBundleComponentsV1 {
                base: bundle.shared_base.content_digest,
                organ_adapter: None,
                cell_adapter: Some(bundle.adapter.artifact.content_digest),
                heads: definition.runtime.head_digest,
                composition: layout
                    .composition_digest(&bundle, output_schema, definition.state_schema_digest)
                    .fixture_result("fixed layout")?,
                encoder: identity.base.encoder_digest,
                tokenizer: identity.base.tokenizer_digest,
                normalizer: identity.base.normalizer_digest,
                calibration: definition.runtime.calibration.calibration_artifact_digest,
                numeric_profile: identity.base.quantization_digest,
                output_schema,
                state_schema: definition.state_schema_digest,
                state_semantics: definition
                    .native
                    .digest()
                    .fixture_result("literal state policy")?,
            },
            // First compatibility publication at this already-admitted runtime
            // generation; no trained predecessor or learning success is claimed.
            training_lineage: None,
            rollback_predecessor: None,
        };
        definition.bundle_digest = compatibility
            .digest()
            .fixture_result("full compatibility binding")?;
        Ok(Self {
            published,
            parameters,
            receipt,
            definition,
            scope,
            compatibility,
            sequence,
            head_bytes_digest,
        })
    }

    fn config() -> SequenceReaderHostConfigV1 {
        SequenceReaderHostConfigV1 {
            model_id: id("reader-model"),
            maximum_attention_pairs: 3,
        }
    }

    pub(super) fn loaded(&self) -> anyhow::Result<AgentdCellParameterReaderV1> {
        self.load_selection(self.selection())?
            .fixture_result("original three-file parameter closure")
    }

    pub(super) fn selection(&self) -> AgentdCellParameterSelectionV1 {
        AgentdCellParameterSelectionV1 {
            receipt: self.receipt.clone(),
            scope: self.scope.clone(),
            definition: self.definition.clone(),
            compatibility: self.compatibility.clone(),
            output_schema_digest: self.compatibility.components.output_schema,
        }
    }

    pub(super) fn load_selection(
        &self,
        selected: AgentdCellParameterSelectionV1,
    ) -> anyhow::Result<Result<AgentdCellParameterReaderV1, AgentdCellParameterErrorV1>> {
        Ok(AgentdCellParameterReaderV1::load(
            AgentdCellParameterOwnersV1 {
                parameters: Arc::clone(&self.parameters),
                artifacts: Arc::clone(&self.published.artifacts),
            },
            selected,
            self.published.inputs()?,
            Box::new(|| 20),
        ))
    }

    pub(super) fn prepared(&self) -> anyhow::Result<PreparedSequenceParameterCellV1> {
        self.bind(self.loaded()?)
            .fixture_result("same original bytes decoded by actual head")
    }

    pub(super) fn bind(
        &self,
        loaded: AgentdCellParameterReaderV1,
    ) -> Result<PreparedSequenceParameterCellV1, SequenceParameterErrorV1> {
        PreparedSequenceParameterCellV1::bind(
            loaded,
            Arc::clone(&self.sequence),
            reader::runtime(),
            Self::config(),
            /*drive_index*/ 0,
        )
    }

    pub(super) fn ordinary(
        &self,
        root: &std::path::Path,
        value: &Fixture,
        expiry: u64,
        previous: Option<&SequenceReaderPlanContextV1>,
        capture: Arc<Mutex<Vec<CellWitnessedCheckpointV1>>>,
    ) -> anyhow::Result<(reader::Owners, SequenceReaderPlanContextV1)> {
        let provider = SequenceReaderProviderV1::bind(
            LoadedSequenceHeadV1::load(self.published.file(/*index*/ 2)?, self.head_bytes_digest)
                .fixture_result("same selected head")?,
            Arc::clone(&self.sequence),
            reader::runtime(),
            Self::config(),
        )
        .fixture_result("original provider for original control plan")?;
        Ok(reader::owners_with_provider(
            root,
            value,
            expiry,
            previous,
            capture,
            provider,
            self.definition.clone(),
        ))
    }
}

pub(super) fn stage(
    prepared: PreparedSequenceParameterCellV1,
    owners: reader::Owners,
) -> AgentdSequenceCellStageV1<
    FileAnchorWitnessStore,
    Box<dyn FnMut() -> u64 + Send>,
    support::Scorer,
> {
    let AgentdSequenceCellOwnersV1 {
        run,
        definition: _,
        provider: _,
        readout: _,
        host,
        control,
        context,
        attempt_file,
        resources,
        step,
        clock_micros,
        scorer,
    } = owners;
    prepared
        .into_stage(AgentdSequenceParameterStageOwnersV1 {
            run,
            host,
            control,
            context,
            attempt_file,
            resources,
            step,
            clock_micros,
            scorer,
        })
        .expect("real parameter-backed ordinary stage")
}
