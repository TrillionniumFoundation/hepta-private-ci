//! Typed authorized execution of one completely bound Q24 feature request.
//! V2 selects an authority domain; numeric requests and receipts keep V1 Q24
//! semantics. This module does not quantize HCSN F64 or issue an acceptance.

use codex_hepta_contracts::SignedFinalUseGrant;
use codex_hepta_infer_core::NeuronFeatureReceiptV1;
use codex_hepta_infer_core::NeuronFeatureRequestV1;
use codex_hepta_infer_core::NeuronFeatureTerminalStatusV1;
use codex_hepta_infer_core::NeuronModelRuntimeTupleV1;
use codex_hepta_infer_core::verify_neuron_feature_receipt_v1;

use super::NeuronBatchHeadResultV1;
use super::NeuronBatchHeadV1;
use super::NeuronFeaturePlanV2;
use super::NeuronFrozenFeatureV1;
use super::NeuronHostResourceSampleV1;
use super::NeuronMicrobatchBackendV1;
use super::NeuronMicrobatchErrorV1;
use super::NeuronMicrobatchExecutionV1;
use super::NeuronMicrobatchWorkerV1;

/// One observed Q24 execution against the complete frozen request/runtime.
/// Implementations must execute the selected runtime and return its actual
/// receipt; the caller's expected tuple is not an observation. Errors and
/// non-success receipts leave the original durable dispatch intent unresolved.
/// This verifier checks reported identities, not independent backend honesty.
pub trait NeuronFeatureBackendV2 {
    fn execute_feature(
        &mut self,
        request: &NeuronFeatureRequestV1,
        runtime: &NeuronModelRuntimeTupleV1,
    ) -> Result<NeuronFeatureReceiptV1, NeuronMicrobatchErrorV1>;
}

/// Returned only after the existing Worker terminal metric is durable.
/// The complete receipt is returned intact for the owning feature journal;
/// this method does not persist that feature payload. Its receipt digest is
/// distinct from the Worker execution digest. Neither field grants authority
/// or proves independent model quality or complete cost.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct NeuronFeatureExecutionV2 {
    pub execution: NeuronMicrobatchExecutionV1,
    pub feature_receipt: NeuronFeatureReceiptV1,
}

impl NeuronMicrobatchWorkerV1 {
    /// Execute V2 through the original signed claim/effect fence, live deadline
    /// and epoch checks, durable intent, no-replay state and terminal append.
    /// There is no unsigned V2 route or public conversion to a V1 plan.
    pub fn run_feature_authorized<B: NeuronFeatureBackendV2>(
        &mut self,
        now_unix_ms: u64,
        plan: &NeuronFeaturePlanV2,
        signed: &SignedFinalUseGrant,
        backend: &mut B,
        resources: NeuronHostResourceSampleV1,
    ) -> Result<NeuronFeatureExecutionV2, NeuronMicrobatchErrorV1> {
        let mut adapter = FeatureBackendAdapter {
            plan,
            backend,
            receipt: None,
        };
        let execution =
            self.run_authorized(now_unix_ms, &plan.plan, signed, &mut adapter, resources)?;
        let feature_receipt = adapter
            .receipt
            .ok_or(NeuronMicrobatchErrorV1::BackendOutputMismatch)?;
        Ok(NeuronFeatureExecutionV2 {
            execution,
            feature_receipt,
        })
    }
}

/// Private projection into the existing durable Worker, never a public V1
/// backend wrapper. A validated receipt is retained before returning its
/// bounded numeric projection; a failed terminal append cannot expose it.
struct FeatureBackendAdapter<'a, B> {
    plan: &'a NeuronFeaturePlanV2,
    backend: &'a mut B,
    receipt: Option<NeuronFeatureReceiptV1>,
}

impl<B: NeuronFeatureBackendV2> NeuronMicrobatchBackendV1 for FeatureBackendAdapter<'_, B> {
    fn execute_batch(
        &mut self,
        snapshot: &NeuronFrozenFeatureV1,
        heads: &[NeuronBatchHeadV1],
    ) -> Result<Vec<NeuronBatchHeadResultV1>, NeuronMicrobatchErrorV1> {
        if snapshot.semantic_digest() != self.plan.plan.snapshot.semantic_digest()
            || heads != self.plan.plan.heads.as_slice()
        {
            return Err(NeuronMicrobatchErrorV1::InvalidPlan);
        }
        let receipt = self
            .backend
            .execute_feature(&self.plan.request, &self.plan.runtime)?;
        if receipt.runtime_tuple != self.plan.runtime
            || receipt.drive_q24.len() > self.plan.request.expected_output_width
            || receipt.prediction_q24.len() > self.plan.request.expected_output_width
        {
            return Err(NeuronMicrobatchErrorV1::BackendOutputMismatch);
        }
        verify_neuron_feature_receipt_v1(&self.plan.request, &receipt)
            .map_err(|_| NeuronMicrobatchErrorV1::BackendOutputMismatch)?;
        if receipt.status != NeuronFeatureTerminalStatusV1::Succeeded {
            return Err(NeuronMicrobatchErrorV1::BackendRejected);
        }
        let output = NeuronBatchHeadResultV1 {
            request_id: self.plan.request.request_id.clone(),
            head_digest: receipt.head_digest,
            drive_q24: receipt.drive_q24.clone(),
            prediction_q24: receipt.prediction_q24.clone(),
            elapsed_micros: receipt.latency_micros,
        };
        self.receipt = Some(receipt);
        Ok(vec![output])
    }
}
