//! Concrete numeric provider for the existing per-step Native gate.
//! The Cell port must use the ORIGINAL Cell/Reader owner, grants and readback.
//! There is no replacement physical executor or implicit Agentd permission.

use super::NativeGenerationBindingFutureV1;
use super::NativeGenerationNduPolicyV1;
use super::NativeGenerationStepInputsV1;
use super::NativeGenerationStepProviderV1;
use super::NativeGenerationStepQueryV1;
use super::NativeGenerationUseV1;
use super::Result;
use super::consequence::NativeProjectionConsequenceModelV1;
use super::consequence::NumericObservation;
use super::projection::NativeEncodedQueryV1;
use super::projection::NativeProjectionEncoderV1;
use super::projection::NativeProjectionWorkV1;
use crate::CellSequenceReaderV1;
use crate::GenerationCellObservationV1;
use codex_hepta_neuron::AnchorWitnessStore;
use codex_hepta_neuron::CellDefinitionV1;
use codex_hepta_neuron::CellOwnerJournalReadbackV1;
use codex_hepta_neuron::CellStepInputV1;
use codex_hepta_types::Digest32;
use std::future::Future;
use std::pin::Pin;
use std::sync::Arc;

#[derive(Clone, Copy, Debug)]
pub struct NativeProjectionSourceFrameV1 {
    pub source_frontier: Digest32,
    pub expires_at_ms: u64,
}

/// Only the original witnessed Cell readback constructor can build this value.
pub struct NativeProjectionCellReadbackV1<W: AnchorWitnessStore> {
    view: Arc<CellOwnerJournalReadbackV1<W>>,
    cell: GenerationCellObservationV1,
}

impl<W: AnchorWitnessStore> NativeProjectionCellReadbackV1<W> {
    pub fn from_original_cell(
        view: Arc<CellOwnerJournalReadbackV1<W>>,
        reader: &CellSequenceReaderV1<'_>,
        definition: &CellDefinitionV1,
        input: &CellStepInputV1,
        encoded: &NativeEncodedQueryV1,
    ) -> Result<Self> {
        let cell =
            GenerationCellObservationV1::from_cell_sequence(&view, reader, definition, input)?;
        if cell.source_identity() != encoded.sequence().identity()
            || cell.source_content_digest() != encoded.sequence().content_digest()
            || cell.source_expires_at_ms() != encoded.sequence().expires_at_ms()
        {
            return Err(
                "original Cell readback did not consume this exact encoded sequence".into(),
            );
        }
        Ok(Self { view, cell })
    }
}

pub type NativeProjectionHostFutureV1<'a, T> = Pin<Box<dyn Future<Output = Result<T>> + Send + 'a>>;

/// Deployment port, not a new owner. Required implementation uses existing
/// SequenceReaderProviderV1 + CellSequenceReaderV1 +
/// SequenceReaderHostV2::dispatch_prepared_cell, then relinquishes the original
/// writer and opens CellOwnerJournalReadbackV1. Actual failed Cell/model costs
/// remain in those original journals. A missing port is not runnable.
/// No method accepts a fabricated Cell receipt or an Agentd receipt digest.
pub trait NativeProjectionCellPortV1: Send {
    type Witness: AnchorWitnessStore + Send + Sync + 'static;
    fn source_frame<'a>(
        &'a mut self,
        policy: &'a NativeGenerationNduPolicyV1,
        query: &'a NativeGenerationStepQueryV1,
        use_at: &'a NativeGenerationUseV1,
    ) -> NativeProjectionHostFutureV1<'a, NativeProjectionSourceFrameV1>;

    fn dispatch_and_read<'a>(
        &'a mut self,
        policy: &'a NativeGenerationNduPolicyV1,
        query: &'a NativeGenerationStepQueryV1,
        use_at: &'a NativeGenerationUseV1,
        encoded: &'a NativeEncodedQueryV1,
    ) -> NativeProjectionHostFutureV1<'a, NativeProjectionCellReadbackV1<Self::Witness>>;
}

struct Prepared<W: AnchorWitnessStore> {
    encoded: NativeEncodedQueryV1,
    readback: NativeProjectionCellReadbackV1<W>,
    observed: NumericObservation,
}

/// Immutable weights and action/axis map; current request is encoded once.
/// FinalUse rechecks the SAME live Cell lease and recomputes the original NDU
/// evaluator against its fresh owner-bound objective. It does not re-run or
/// silently mutate the frozen numeric model between admission and effect.
pub struct NativeProjectionStepProviderV1<H: NativeProjectionCellPortV1> {
    host: H,
    encoder: NativeProjectionEncoderV1,
    model: NativeProjectionConsequenceModelV1,
    prepared: Option<Prepared<H::Witness>>,
}

impl<H: NativeProjectionCellPortV1> NativeProjectionStepProviderV1<H> {
    pub fn new(
        host: H,
        encoder: NativeProjectionEncoderV1,
        model: NativeProjectionConsequenceModelV1,
    ) -> Self {
        Self {
            host,
            encoder,
            model,
            prepared: None,
        }
    }

    pub fn work(&self) -> &NativeProjectionWorkV1 {
        self.encoder.work()
    }

    /// Releases only this provider's shared readback. Any active Native gate
    /// retains its own original lease; exclusive borrowing prevents overlap.
    pub fn release_current(&mut self) {
        self.prepared = None;
    }

    async fn prepare(
        &mut self,
        policy: &NativeGenerationNduPolicyV1,
        query: &NativeGenerationStepQueryV1,
        use_at: &NativeGenerationUseV1,
    ) -> Result<()> {
        // Drop old shared lease BEFORE the existing Cell owner writes a new step.
        self.prepared = None;
        if policy.projection_contract() != Some(self.encoder.contract())
            || policy.consequence_model_digest() != Some(self.model.digest())
        {
            return Err("native policy lacks this exact byte projection contract".into());
        }
        let frame = self.host.source_frame(policy, query, use_at).await?;
        let encoded = self.encoder.encode(
            query,
            policy.source_template(),
            frame.source_frontier,
            frame.expires_at_ms,
            super::super::super::unix_time_ms()?,
        )?;
        let observed = self.model.observe(
            policy,
            query,
            &encoded,
            super::super::super::unix_time_ms()?,
            self.encoder.work_mut(),
        )?;
        let readback = self
            .host
            .dispatch_and_read(policy, query, use_at, &encoded)
            .await?;
        readback.cell.require_current(&readback.view)?;
        encoded.require_query(query, super::super::super::unix_time_ms()?)?;
        self.prepared = Some(Prepared {
            encoded,
            readback,
            observed,
        });
        Ok(())
    }

    fn evaluate(
        &self,
        policy: &NativeGenerationNduPolicyV1,
        query: &NativeGenerationStepQueryV1,
        use_at: &NativeGenerationUseV1,
    ) -> Result<NativeGenerationStepInputsV1> {
        if policy.consequence_model_digest() != Some(self.model.digest()) {
            return Err("native immutable numeric model differs from the fixed policy".into());
        }
        let prepared = self
            .prepared
            .as_ref()
            .ok_or("native projection has no current observation")?;
        prepared.encoded.require_query(query, use_at.now_ms())?;
        prepared
            .readback
            .cell
            .require_current(&prepared.readback.view)?;
        let objective = policy.objective_digest(query, &prepared.readback.cell, use_at)?;
        let contributions = self.model.contributions(
            &prepared.observed,
            objective,
            prepared.encoded.sequence().identity().base.generation,
        )?;
        let numeric_evidence = serde_json::json!({
            "profile": "native-fixed-q24-projection-consequences.v1",
            "encoding": prepared.encoded.evidence(), "model": prepared.observed.evidence(),
            "source_mode": "same-query immutable numeric observation; fresh owner-bound NDU evaluation",
            "new_numeric_forward_for_final_use": false,
            "semantic_model_validation": serde_json::Value::Null,
        });
        NativeGenerationStepInputsV1::evaluate_projected_current(
            policy,
            query,
            use_at,
            prepared.readback.view.clone(),
            prepared.readback.cell.clone(),
            contributions,
            prepared.encoded.clone(),
            numeric_evidence,
        )
    }
}

impl<H: NativeProjectionCellPortV1> NativeGenerationStepProviderV1
    for NativeProjectionStepProviderV1<H>
{
    fn produce<'a>(
        &'a mut self,
        policy: &'a NativeGenerationNduPolicyV1,
        query: &'a NativeGenerationStepQueryV1,
        use_at: &'a NativeGenerationUseV1,
    ) -> NativeGenerationBindingFutureV1<'a> {
        Box::pin(async move {
            match use_at {
                NativeGenerationUseV1::FinalUse(_) => {
                    // Missing/stale admission is explicit failure, never an
                    // opportunistic second Cell commit or a new physical effect.
                    self.prepared
                        .as_ref()
                        .ok_or("native final use lacks prior numeric admission")?
                        .encoded
                        .require_query(query, use_at.now_ms())?;
                }
                NativeGenerationUseV1::Admission { .. }
                | NativeGenerationUseV1::LocalSeal { .. } => {
                    self.prepare(policy, query, use_at).await?
                }
            }
            self.evaluate(policy, query, use_at)
        })
    }
}
