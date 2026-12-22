use codex_hepta_neuron::NeuronRuntimeOutputV1;
use codex_hepta_types::CellRoleContractErrorV1;
use codex_hepta_types::CellRoleV1;
use codex_hepta_types::CellStepStatusV1;
use codex_hepta_types::Digest32;
use crate::CellAdapterContextV1;
use crate::CellRoleAdapterErrorV1;
use crate::CellRoleStepV1;
use crate::adapter_context::step_receipt;
use crate::adapter_context::digest_bytes;
use crate::adapter_context::digest_u64s;

fn validate_representation_output(
    output: &NeuronRuntimeOutputV1,
) -> Result<(), CellRoleAdapterErrorV1> {
    for (label, digest) in [
        ("signal runtime", output.signal.model_runtime_digest),
        ("temporal state", output.signal.temporal_state_digest),
        ("checkpoint after", output.tick.checkpoint_after),
        ("activation", output.tick.activation_digest),
        ("threshold", output.tick.threshold_digest),
        ("eligibility", output.tick.eligibility_digest),
    ] {
        if digest.is_zero() {
            return Err(CellRoleAdapterErrorV1::EmptyDigest(label));
        }
    }
    if output.signal.authority.grants_any() {
        return Err(CellRoleAdapterErrorV1::Contract(
            CellRoleContractErrorV1::AuthorityGrant,
        ));
    }
    if output.tick.confidence_ppm > 1_000_000
        || output.tick.ood_ppm > 1_000_000
        || output.signal.activation_sparsity_ppm > 1_000_000
        || output.signal.ood_ppm > 1_000_000
    {
        return Err(CellRoleAdapterErrorV1::Contract(
            CellRoleContractErrorV1::InvalidPpm,
        ));
    }
    Ok(())
}

/// Typed representation result backed by the existing `hepta-neuron` model
/// port/runtime receipt.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct RepresentationResultV1 {
    pub representation_digest: Digest32,
    pub temporal_state_digest: Digest32,
    pub model_runtime_digest: Digest32,
    pub confidence_ppm: u32,
    pub ood_ppm: u32,
    pub abstain: bool,
}

pub struct RepresentationAdapterV1;

impl RepresentationAdapterV1 {
    pub const OWNER_MODULE: &'static str = "hepta.neuron::NeuronModelPort";

    pub fn adapt(
        context: &CellAdapterContextV1,
        output: &NeuronRuntimeOutputV1,
    ) -> Result<CellRoleStepV1<RepresentationResultV1>, CellRoleAdapterErrorV1> {
        validate_representation_output(output)?;
        let model_runtime_digest = output
            .model_runtime
            .semantic_digest()
            .map_err(|_| CellRoleAdapterErrorV1::EmptyDigest("model runtime"))?;
        let signal_digest = digest_u64s(
            b"hepta.cell-role.representation-output.v1",
            &output
                .signal
                .signals_q24
                .iter()
                .map(|value| *value as u64)
                .collect::<Vec<_>>(),
        );
        let representation_digest = digest_bytes(
            b"hepta.cell-role.representation-binding.v1",
            &[
                signal_digest.as_array(),
                output.signal.model_runtime_digest.as_array(),
                output.signal.temporal_state_digest.as_array(),
                output.tick.tick_id.as_str().as_bytes(),
                output.tick.checkpoint_before.as_array(),
                output.tick.checkpoint_after.as_array(),
                output.tick.activation_digest.as_array(),
                output.tick.threshold_digest.as_array(),
                output.tick.eligibility_digest.as_array(),
                &output.tick.prediction_error_q24.to_be_bytes(),
                &output.tick.confidence_ppm.to_be_bytes(),
                &output.tick.ood_ppm.to_be_bytes(),
                &[u8::from(output.tick.abstain)],
                output.signal.signal_set_id.as_str().as_bytes(),
                &output.signal.activation_sparsity_ppm.to_be_bytes(),
                &output.signal.ood_ppm.to_be_bytes(),
                &[u8::from(output.signal.abstain)],
                model_runtime_digest.as_array(),
            ],
        );
        let result = RepresentationResultV1 {
            representation_digest,
            temporal_state_digest: output.signal.temporal_state_digest,
            model_runtime_digest: output.signal.model_runtime_digest,
            confidence_ppm: output.tick.confidence_ppm,
            ood_ppm: output.tick.ood_ppm,
            abstain: output.tick.abstain || output.signal.abstain,
        };
        let status = if result.abstain {
            CellStepStatusV1::Abstained
        } else {
            CellStepStatusV1::Accepted
        };
        let receipt = step_receipt(
            context,
            CellRoleV1::Representation,
            context.state_predecessor_digest,
            result.representation_digest,
            1_000_000_u32.saturating_sub(result.confidence_ppm),
            result.ood_ppm,
            status,
        )?;
        Ok(CellRoleStepV1 { result, receipt })
    }
}

