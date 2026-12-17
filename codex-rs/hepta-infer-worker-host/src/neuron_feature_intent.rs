//! Actual FinalUse entry for one durable Neuron-feature intent.
//!
//! This module consumes the host's real opaque token; it creates no issuer,
//! key, nonce store, clock or replacement authority. The new single-feature
//! domain is neither runtime.codex.turn_start nor neuron.microbatch.worker.v1.
//! The intent-only function performs bounded write/flush/fsync to the control
//! WAL. Its receipt is audit evidence, not permission to execute a Worker.
//! The separate dispatch child consumes a genuine token at an active-effect
//! boundary; it never accepts this intent receipt as an execution grant.

use codex_hepta_contracts::FinalUseAuthority;
use codex_hepta_contracts::FinalUseBinding;
use codex_hepta_contracts::FinalUseError;
use codex_hepta_contracts::VerifiedUseAuthorityRefV1;
use codex_hepta_contracts::VerifiedUseBoundaryV1;
use codex_hepta_contracts::VerifiedUseToken;
use codex_hepta_contracts::VerifiedUseTokenWitnessV1;
use codex_hepta_contracts::dispatch_final_use_with_witness;
use codex_hepta_infer_core::durable_control::DurableInferenceControl;
use codex_hepta_infer_core::durable_control::Error as ControlError;
use codex_hepta_infer_core::durable_control::neuron::NeuronFeatureDispatchEvidenceV1;
use codex_hepta_infer_core::durable_control::neuron::NeuronFeatureRecordV1;
use codex_hepta_infer_core::durable_control::neuron::NeuronFeatureStateV1;
use sha2::Digest;
use sha2::Sha256;

#[derive(Debug)]
pub enum NeuronFeatureIntentError {
    Control(ControlError),
    Authority(FinalUseError),
    Encoding,
}

impl std::fmt::Display for NeuronFeatureIntentError {
    fn fmt(&self, formatter: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        write!(formatter, "{self:?}")
    }
}

impl std::error::Error for NeuronFeatureIntentError {}

impl From<ControlError> for NeuronFeatureIntentError {
    fn from(value: ControlError) -> Self {
        Self::Control(value)
    }
}

/// Immutable signing request made from an actual Assigned owner record.
/// A plan is not authority and cannot be reconstructed from a terminal record.
#[derive(Clone, Debug)]
pub struct NeuronFeatureIntentPlanV1 {
    retained: NeuronFeatureRecordV1,
    expected: FinalUseBinding,
    expected_binding_sha256: [u8; 32],
}

impl NeuronFeatureIntentPlanV1 {
    pub fn from_owner(
        owner: &DurableInferenceControl,
        request_id: &str,
    ) -> Result<Self, NeuronFeatureIntentError> {
        let retained = owner
            .neuron_feature_record(request_id)?
            .ok_or(ControlError::RequestNotFound)?
            .clone();
        if retained.state() != NeuronFeatureStateV1::Assigned {
            return Err(ControlError::InvalidTransition.into());
        }
        let binding = retained.binding();
        let expected = FinalUseBinding {
            subject_id: binding.context().principal_id.clone(),
            destination_id: "neuron.feature.worker.v1".to_string(),
            request_sha256: *binding.intent_digest(retained.revision())?.as_array(),
            scope_sha256: *binding.scope_binding_digest()?.as_array(),
            payload_sha256: *binding.binding_digest()?.as_array(),
        };
        // Same serialization/domain used by the existing authority's witness.
        let encoded =
            serde_json::to_vec(&expected).map_err(|_| NeuronFeatureIntentError::Encoding)?;
        let mut hash = Sha256::new();
        hash.update(b"hepta.kernel.authority.verified-use-binding.final-use.v1\0");
        hash.update(encoded);
        Ok(Self {
            retained,
            expected,
            expected_binding_sha256: hash.finalize().into(),
        })
    }

    /// The real host must request and claim this exact binding with its
    /// configured owner (including mandatory controls where required).
    pub fn final_use_binding(&self) -> &FinalUseBinding {
        &self.expected
    }

    fn require_current(&self, owner: &DurableInferenceControl) -> Result<(), ControlError> {
        let request = self.retained.binding().request()?;
        let current = owner
            .neuron_feature_record(request.request_id.as_str())?
            .ok_or(ControlError::RequestNotFound)?;
        if current != &self.retained || current.state() != NeuronFeatureStateV1::Assigned {
            return Err(ControlError::StaleRevision);
        }
        Ok(())
    }
}

/// Proof of a committed intent and a completed authority check. Neither field
/// is accepted as a bearer capability, and recovery cannot recreate a token.
#[derive(Debug)]
pub struct NeuronFeatureIntentReceiptV1 {
    record: NeuronFeatureRecordV1,
    witness: VerifiedUseTokenWitnessV1,
}

impl NeuronFeatureIntentReceiptV1 {
    pub fn record(&self) -> &NeuronFeatureRecordV1 {
        &self.record
    }
    pub fn witness(&self) -> &VerifiedUseTokenWitnessV1 {
        &self.witness
    }
}

/// Consume a genuine token and persist one exact intent under the original
/// owner's revocation mutex. No model/adapter callback is accepted or run.
///
/// The token's nonce was already consumed by the actual authority. On any
/// subsequent refusal or uncertain WAL write, it is not refunded/recreated.
/// Physical Worker selection/currentness, its effect boundary and a measured
/// producer remain separate prerequisites; this receipt cannot bridge them.
pub fn prepare_neuron_feature_intent(
    owner: &mut DurableInferenceControl,
    authority: &FinalUseAuthority,
    plan: &NeuronFeatureIntentPlanV1,
    token: VerifiedUseToken,
) -> Result<NeuronFeatureIntentReceiptV1, NeuronFeatureIntentError> {
    plan.require_current(owner)?;
    let claim = NeuronFeatureClaimEvidenceV1::from_token(plan, &token)?;
    let (result, witness) =
        dispatch_final_use_with_witness(authority, token, &plan.expected, |witness| {
            plan.require_current(owner)?;
            let evidence = plan.dispatch_evidence(&claim, witness)?;
            let request = plan.retained.binding().request()?;
            owner
                .record_neuron_feature_dispatch(
                    request.request_id.as_str(),
                    plan.retained.revision(),
                    evidence,
                )
                .map_err(NeuronFeatureIntentError::Control)
        })
        .map_err(NeuronFeatureIntentError::Authority)?;
    Ok(NeuronFeatureIntentReceiptV1 {
        record: result?,
        witness,
    })
}

struct NeuronFeatureClaimEvidenceV1 {
    revision: u64,
    head: [u8; 32],
    witness: [u8; 32],
}

impl NeuronFeatureClaimEvidenceV1 {
    fn from_token(
        plan: &NeuronFeatureIntentPlanV1,
        token: &VerifiedUseToken,
    ) -> Result<Self, NeuronFeatureIntentError> {
        if token.claimed_authority_epoch() != plan.retained.binding().context().authority_epoch {
            return Err(NeuronFeatureIntentError::Authority(
                FinalUseError::EpochMismatch,
            ));
        }
        Ok(Self {
            revision: token.claimed_revocation_revision(),
            head: token.claimed_revocation_head_sha256(),
            witness: token.witness_sha256(),
        })
    }
}

impl NeuronFeatureIntentPlanV1 {
    // Shared by the original intent-only boundary and the new active-effect
    // boundary. This builds audit data only; the opaque token is consumed by
    // the actual FinalUse owner, not by this helper or the returned receipt.
    fn dispatch_evidence(
        &self,
        claim: &NeuronFeatureClaimEvidenceV1,
        witness: &VerifiedUseTokenWitnessV1,
    ) -> Result<NeuronFeatureDispatchEvidenceV1, NeuronFeatureIntentError> {
        let context = self.retained.binding().context();
        witness
            .validate()
            .map_err(|_| NeuronFeatureIntentError::Encoding)?;
        let VerifiedUseAuthorityRefV1::FinalUse(reference) = &witness.authority_ref else {
            return Err(NeuronFeatureIntentError::Authority(
                FinalUseError::BindingMismatch,
            ));
        };
        if witness.boundary != VerifiedUseBoundaryV1::DispatchEntry
            || reference.binding_sha256 != self.expected_binding_sha256
            || witness.authority_epoch != context.authority_epoch
            || reference.revocation_revision < claim.revision
            || witness.verified_at_unix_ms >= context.deadline_ms
            || witness.verified_at_unix_ms >= context.reservation_valid_until_ms
        {
            return Err(NeuronFeatureIntentError::Authority(
                FinalUseError::BindingMismatch,
            ));
        }
        let raw_witness =
            serde_json::to_vec(witness).map_err(|_| NeuronFeatureIntentError::Encoding)?;
        let entry_witness: [u8; 32] = Sha256::digest(raw_witness).into();
        Ok(NeuronFeatureDispatchEvidenceV1 {
            intent_digest: self
                .retained
                .binding()
                .intent_digest(self.retained.revision())?
                .to_string(),
            final_use_binding_sha256: hex(&reference.binding_sha256),
            signer_id: reference.signer_id.clone(),
            grant_id: reference.grant_id.clone(),
            authority_epoch: witness.authority_epoch,
            claim_revocation_revision: claim.revision,
            claim_revocation_head_sha256: hex(&claim.head),
            claim_witness_sha256: hex(&claim.witness),
            entry_revocation_revision: reference.revocation_revision,
            entry_witness_sha256: hex(&entry_witness),
            verified_at_unix_ms: witness.verified_at_unix_ms,
        })
    }
}

fn hex(bytes: &[u8; 32]) -> String {
    bytes.iter().map(|byte| format!("{byte:02x}")).collect()
}

#[path = "neuron_feature_dispatch.rs"]
mod dispatch;
pub use dispatch::CurrentNeuronFeatureAssignmentV1;
pub use dispatch::NeuronFeatureDispatchCauseV1;
pub use dispatch::NeuronFeatureDispatchErrorV1;
pub use dispatch::NeuronFeatureDispatchResultV1;
pub use dispatch::NeuronFeatureEffectCertaintyV1;
pub use dispatch::NeuronFeatureJournalOutcomeV1;
pub use dispatch::NeuronFeatureUsageObservationV1;
pub use dispatch::dispatch_neuron_feature_with_current_owners;

#[cfg(all(test, unix))]
#[path = "neuron_feature_intent_tests.rs"]
mod tests;
