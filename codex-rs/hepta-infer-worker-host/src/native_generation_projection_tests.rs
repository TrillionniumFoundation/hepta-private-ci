//! Nonconstant numerical fixtures. Original Cell/Unix owner paths are reused.
//! Their finite authority/model selections are fixtures, not deployed credentials.
use super::*;
use crate::model_worker::SequenceAttentionPolicyV3;
use crate::model_worker::SequenceCellHeadV3;
use crate::model_worker::SequenceHeadBindingV3;
use crate::model_worker::SequenceHeadParametersV3;
use codex_hepta_contracts::FinalUseBinding;
use codex_hepta_infer_core::durable_control::native::NativeDispatch;
use codex_hepta_infer_core::durable_control::native::NativeRequest;
use pretty_assertions::assert_eq;

#[path = "native_generation_projection_cases.rs"]
mod cases;
#[path = "native_generation_projection_journal_cases.rs"]
mod journal_cases;

fn encoder() -> issuer::Result<NativeProjectionEncoderV1> {
    let mut weights = vec![0; 256];
    weights[0] = Q;
    weights[129] = Q;
    NativeProjectionEncoderV1::new(32, 128, 2, weights, vec![0, 0])
}

fn numeric_template(
    query: &NativeGenerationStepQueryV1,
    encoder: &NativeProjectionEncoderV1,
) -> FeatureSequenceIdentityV3 {
    let mut template = identity(FeatureModalityV3::Text);
    template.base.principal_id = query.principal_id().clone();
    encoder.contract().bind_template(&mut template);
    template
}

fn head(
    id_value: &str,
    template: &FeatureSequenceIdentityV3,
    local: i64,
) -> issuer::Result<Arc<SequenceCellHeadV3>> {
    Ok(Arc::new(SequenceCellHeadV3::new(
        SequenceHeadBindingV3 {
            cell_id: id(id_value),
            encoder_digest: template.base.encoder_digest,
            tokenizer_digest: template.base.tokenizer_digest,
            normalizer_digest: template.base.normalizer_digest,
            quantization_digest: template.base.quantization_digest,
            preprocessing_digest: template.preprocessing_digest,
            adapter_digest: template.adapter_digest,
            modality: FeatureModalityV3::Text,
            attention: SequenceAttentionPolicyV3::Causal,
        },
        SequenceHeadParametersV3 {
            query_q24: vec![0, 0],
            key_q24: vec![0, 0],
            value_q24: vec![0, 0],
            local_q24: vec![local, 0],
            bias_q24: 0,
        },
    )?))
}
fn numeric_model(
    template: &FeatureSequenceIdentityV3,
    complete: bool,
) -> issuer::Result<NativeProjectionConsequenceModelV1> {
    let mut heads = vec![head("abstain", template, 0)?];
    if complete {
        heads.push(head("native:state:0:refine:0", template, Q)?);
        heads.push(head("native:state:0:refine:1", template, -Q)?);
    }
    NativeProjectionConsequenceModelV1::new(
        heads,
        id("real-q24-fixture"),
        id("value"),
        id("modeled-units"),
        FixedQ32::ONE,
        d("projection test axes"),
        d("projection test normalization: exact Q24; DP units; declared uncertainty"),
    )
}

struct NumericCellPort {
    inner: NativeCellHost,
    refuse: bool,
}
impl NativeProjectionCellPortV1 for NumericCellPort {
    type Witness = FileAnchorWitnessStore;
    fn source_frame<'a>(
        &'a mut self,
        _: &'a NativeGenerationNduPolicyV1,
        _: &'a NativeGenerationStepQueryV1,
        _: &'a NativeGenerationUseV1,
    ) -> NativeProjectionHostFutureV1<'a, NativeProjectionSourceFrameV1> {
        Box::pin(async move {
            Ok(NativeProjectionSourceFrameV1 {
                source_frontier: d("source-frontier"),
                expires_at_ms: self.inner.host.context.deadline_unix_ms,
            })
        })
    }
    fn dispatch_and_read<'a>(
        &'a mut self,
        _: &'a NativeGenerationNduPolicyV1,
        query: &'a NativeGenerationStepQueryV1,
        _: &'a NativeGenerationUseV1,
        encoded: &'a NativeEncodedQueryV1,
    ) -> NativeProjectionHostFutureV1<'a, NativeProjectionCellReadbackV1<FileAnchorWitnessStore>>
    {
        Box::pin(async move {
            if self.refuse {
                return Err("fixed Cell host refuses before original dispatch".into());
            }
            let base = provider(encoded.sequence().clone(), 528);
            self.inner.observe_source(query, base).await?;
            let base = provider(encoded.sequence().clone(), 528);
            let reader = CellSequenceReaderV1::bind(
                &base,
                CellSequenceReadoutV1::new(5, 0)?,
                d("source-frontier"),
            )?;
            let mut step = input(&reader, &self.inner.specs);
            let offset = query.decision().version * 1000;
            step.operation_id = id(&format!("native-cell-{}", query.decision().version));
            step.monotonic_micros = offset + 10;
            step.deadline_micros = offset + 1_000_000;
            let (view, _, _) = self
                .inner
                .latest
                .as_ref()
                .ok_or("actual Cell readback absent")?;
            NativeProjectionCellReadbackV1::from_original_cell(
                view.clone(),
                &reader,
                &self.inner.specs[0].definition,
                &step,
                encoded,
            )
        })
    }
}

fn fixture(
    refuse: bool,
    complete: bool,
) -> issuer::Result<(
    NativeGenerationNduPolicyV1,
    NativeProjectionStepProviderV1<NumericCellPort>,
    NativeGenerationStepQueryV1,
)> {
    let config = empty_config();
    let query = initial_query(&config, "projection-current")?;
    let encoder = encoder()?;
    let template = numeric_template(&query, &encoder);
    let host = Host::new(unix_ms()? + 60_000);
    // Manifest construction ONLY: this dummy is never an encoding proof, never
    // sent through the new producer and never used for its numerical receipt.
    let mut mask = vec![0; 32];
    mask[0] = 1;
    let dummy = sequence(
        template.clone(),
        vec![0; 64],
        mask,
        vec![FeatureCoordinatesV3::default(); 32],
        host.context.deadline_unix_ms,
    );
    let base = provider(dummy, 528);
    let reader = CellSequenceReaderV1::bind(
        &base,
        CellSequenceReadoutV1::new(5, 0)?,
        d("source-frontier"),
    )?;
    let mut specs = native_table(&reader, query.principal_id());
    for partition in &mut specs {
        partition.definition.runtime.encoder_digest = template.base.encoder_digest;
        partition.definition.runtime.input_feature_dimension = 64;
    }
    let utility = UtilityProfile {
        profile_id: id("projection-numeric-fixture"),
        axis_registry_digest: d("projection test axes"),
        normalization_manifest_digest: d(
            "projection test normalization: exact Q24; DP units; declared uncertainty",
        ),
        dimensions: vec![(id("value"), AxisDirection::Maximize)],
        risk_ceilings: vec![],
        resource_ceilings: vec![AxisLimit {
            axis: id("modeled-units"),
            maximum: FixedQ32::from_raw(3_i64 << 32),
        }],
        required_organs: RequiredOrganSet {
            organ_ids: vec![id("real-q24-fixture")],
        },
    };
    let model = numeric_model(&template, complete)?;
    let policy = NativeGenerationNduPolicyV1::new(
        query.profile_digest(),
        specs[0].definition.semantic_digest()?,
        specs[0].scope.clone(),
        template.clone(),
        utility.clone(),
        None,
        legacy_evaluation_policy(&utility)?,
    )?
    .with_projection(encoder.contract().clone(), model.digest())?;
    let cells = NumericCellPort {
        inner: NativeCellHost {
            host,
            specs,
            latest: None,
            committed: 0,
        },
        refuse,
    };
    Ok((
        policy,
        NativeProjectionStepProviderV1::new(cells, encoder, model),
        query,
    ))
}

fn final_use(
    control: &mut DurableInferenceControl,
    query: &NativeGenerationStepQueryV1,
) -> issuer::Result<NativeGenerationUseV1> {
    let hash = d("fixed numerical FinalUse test").to_string();
    control.reserve_native(
        NativeRequest {
            request_id: query.request_id().into(),
            principal_id: query.principal_id().to_string(),
            worker_generation: query.worker_generation(),
            model: query.model().into(),
            payload_digest: hash.clone(),
        },
        1,
    )?;
    let record = control.dispatch_native(
        query.request_id(),
        NativeDispatch {
            thread_id: "thread".into(),
            model_provider: "provider".into(),
            context_digest: hash.clone(),
            owner_context_digest: None,
            codex_payload_digest: Some(hash.clone()),
            codex_request_digest: Some(hash.clone()),
            app_server_version: Some("test".into()),
            protocol_id: Some("codex.app-server.v2".into()),
            codex_source_admission_digest: Some(hash.clone()),
            codex_home_digest: Some(hash.clone()),
            codex_connection_id: Some(1),
            codex_session_id: Some("session".into()),
            codex_deadline_ms: Some(unix_ms()? + 60_000),
            codex_authority_epoch: Some(1),
            codex_revocation_revision: Some(1),
            codex_revocation_head_sha256: Some(hash.clone()),
            codex_authority_witness_sha256: Some(hash),
        },
    )?;
    let bytes = *d("fixed numerical FinalUse test").as_array();
    Ok(NativeGenerationUseV1::FinalUse(
        NativeGenerationFinalUseV1::from_owner(
            FinalUseBinding {
                subject_id: query.principal_id().to_string(),
                destination_id: "destination".into(),
                request_sha256: bytes,
                scope_sha256: bytes,
                payload_sha256: bytes,
            },
            record,
            unix_ms()?,
        )?,
    ))
}

fn rounded_mean(values: &[i64]) -> i64 {
    let total: i128 = values.iter().map(|v| i128::from(*v)).sum();
    let d = values.len() as i128;
    let q = total.abs() / d;
    let r = total.abs() % d;
    let increment = if r * 2 > d || r * 2 == d && q % 2 == 1 {
        1_i128
    } else {
        0
    };
    ((q + increment) * total.signum()) as i64
}

#[path = "native_generation_projection_loop_tests.rs"]
mod native_loop;
