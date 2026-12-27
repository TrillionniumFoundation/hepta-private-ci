//! Signed FinalUse entry for the scoped Stem feature adapter.
//!
//! The request binding includes the selected Worker identity while dispatching
//! through the current worker's aggregate memory checks and lifecycle fence.
//! A caller must independently select the protected authority and model loader.
//! The two non-WAL execution methods are test-only; production dispatch uses
//! the separate durable V2 owner. Public proposal and content checks remain.

use super::Error;
use super::InferenceWorker;
use super::ModelDriver;
use super::NeuronFeatureDriver;
use super::NeuronFeatureRequest;
use super::ResourceGrant;
use super::WorkerRequest;
use super::canonical_neuron_feature_payload_digest;
use super::parse_digest32;
use super::validate_neuron_feature_request;
use super::validate_request;
#[cfg(test)]
use codex_hepta_contracts::FinalUseAuthority;
use codex_hepta_contracts::FinalUseBinding;
#[cfg(test)]
use codex_hepta_contracts::VerifiedUseToken;
use codex_hepta_infer_core::BoundStemNeuronRequestV1;
use codex_hepta_infer_core::NeuronFeatureReceiptV1;
use codex_hepta_infer_core::StemAccessContextV1;
use codex_hepta_infer_core::StemFeatureRefV1;
use codex_hepta_infer_core::StemHeadBindingV1;
use codex_hepta_infer_core::bind_stem_feature_request_v1;
use codex_hepta_types::Digest32;

/// Independently claimed Final-use token evidence coupled to an observed
/// typed Worker receipt. It carries zero signing or production authority.
///
/// These are content commitments, not an Ed25519 signature, genuine CAS load
/// proof, independently authenticated principal or successful NDU result.
/// A host MUST retain the actual signer/authority receipts separately.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct StemFinalUseEntryEvidenceV1 {
    pub claimed_authority_epoch: u64,
    pub claimed_revocation_revision: u64,
    pub claimed_revocation_head_digest: Digest32,
    pub verified_token_witness_digest: Digest32,
    pub final_use_binding_digest: Digest32,
    pub worker_receipt_digest: Digest32,
    pub linked_evidence_digest: Digest32,
}

fn stem_final_use_entry_evidence_digest_v1(
    evidence: &StemFinalUseEntryEvidenceV1,
    stem_feature_ref_digest: Digest32,
    scoped_input_digest: Digest32,
) -> Digest32 {
    let epoch_bytes = evidence.claimed_authority_epoch.to_be_bytes();
    let revision_bytes = evidence.claimed_revocation_revision.to_be_bytes();
    Digest32::of_parts(&[
        b"hepta.infer-worker.stem-final-use-entry-evidence.v1",
        &epoch_bytes,
        &revision_bytes,
        evidence.claimed_revocation_head_digest.as_array(),
        evidence.verified_token_witness_digest.as_array(),
        evidence.final_use_binding_digest.as_array(),
        evidence.worker_receipt_digest.as_array(),
        stem_feature_ref_digest.as_array(),
        scoped_input_digest.as_array(),
    ])
}

/// Verify the content join of the claimed token witness, signed binding
/// identity and the digest carried by a typed Worker receipt. This does not
/// independently verify the signature, receipt body, installed source or host
/// policy. Callers must also validate the receipt against its original request.
/// Missing or inconsistent commitments fail closed.
pub fn validate_stem_final_use_entry_evidence_v1(
    bound: &BoundStemFeatureExecutionV1,
) -> Result<(), Error> {
    let evidence = bound
        .final_use_entry_evidence
        .as_ref()
        .ok_or(Error::FinalUseDenied)?;
    if bound.authority.grants_any()
        || bound.worker_receipt.authority.grants_any()
        || evidence.claimed_authority_epoch == 0
        || evidence.claimed_revocation_revision == 0
        || evidence.claimed_revocation_head_digest.is_zero()
        || evidence.verified_token_witness_digest.is_zero()
        || evidence.final_use_binding_digest.is_zero()
        || evidence.worker_receipt_digest.is_zero()
        || bound.final_use_binding_digest != Some(evidence.final_use_binding_digest)
        || bound.worker_receipt.receipt_digest != evidence.worker_receipt_digest
        || evidence.linked_evidence_digest
            != stem_final_use_entry_evidence_digest_v1(
                evidence,
                bound.stem_feature_ref_digest,
                bound.scoped_input_digest,
            )
    {
        return Err(Error::FinalUseDenied);
    }
    Ok(())
}

/// Exact scoped Stem feature binding plus the typed inference-control receipt.
/// The existing receipt status, including Indeterminate, is preserved.
/// The ref digest and all input identity data remain caller/host supplied and
/// are NOT an independent signature or external model-load attestation.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct BoundStemFeatureExecutionV1 {
    pub stem_feature_ref_digest: Digest32,
    /// The domain-separated Scope/Principal/Generation-bound input digest
    /// actually incorporated into the Worker payload and receipt.
    pub scoped_input_digest: Digest32,
    pub worker_receipt: NeuronFeatureReceiptV1,
    /// Hash witness for the exact signed final-use binding. This is NOT a
    /// signed execution receipt or an NDU acceptance decision.
    pub final_use_binding_digest: Option<Digest32>,
    pub final_use_entry_evidence: Option<StemFinalUseEntryEvidenceV1>,
    pub authority: codex_hepta_types::AuthorityPosture,
}

/// Domain-separated raw-input + scoped feature reference digest.
///
/// This value (not the unscoped source input digest) is used in the existing
/// Worker payload hash. Thus an authorization for one Scope, Principal, lease
/// or Stem generation cannot be reused with another caller-declared binding.
/// Cryptographic authentication of the source and principal remains the
/// independent authority owner's responsibility.
fn scoped_stem_worker_input_digest_v1(bound: &BoundStemNeuronRequestV1) -> Digest32 {
    Digest32::of_parts(&[
        b"hepta.infer-worker.scoped-stem-input.v1",
        bound.request.input_digest.as_array(),
        bound.feature_ref_digest.as_array(),
    ])
}

#[cfg(test)]
impl<D: ModelDriver + NeuronFeatureDriver> InferenceWorker<D> {
    /// Dispatch a previously authorized and still-current shared Stem feature
    /// through the real loaded Head driver and typed Neuron receipt boundary.
    ///
    /// This function never invents a lease, reservation, resource grant or
    /// payload digest. `authorization` must be supplied by the independent
    /// inference.control owner and must exactly bind the prepared payload.
    ///
    /// An externally authenticated Stem artifact load, principal/Scope
    /// identity, current generation and final-use authority are REQUIRED
    /// outside this boundary. `StemAccessContextV1` alone is not proof.
    pub(crate) fn run_bound_stem_feature_receipt_v1(
        &mut self,
        now_ms: u64,
        source: &StemFeatureRefV1,
        access: &StemAccessContextV1,
        selected_head: StemHeadBindingV1,
        feature_vector_q24: &[i64],
        authorization: WorkerRequest,
    ) -> Result<BoundStemFeatureExecutionV1, Error> {
        self.validate_current_grant(now_ms)?;
        if access.now_ms != now_ms
            || source.authority_epoch != self.grant.authority_epoch
            || access.authority_epoch != self.grant.authority_epoch
            || source.stem_generation.get() != self.generation
            || access.stem_generation.get() != self.generation
        {
            return Err(Error::InvalidGrant);
        }
        let bound: BoundStemNeuronRequestV1 =
            bind_stem_feature_request_v1(source, access, selected_head, feature_vector_q24)
                .map_err(|_| Error::FeatureContract)?;
        if bound.authority.grants_any() {
            return Err(Error::FeatureContract);
        }
        let model_id = bound.request.model_id.to_string();
        if authorization.request_id != bound.request.request_id.to_string() {
            return Err(Error::FeatureContract);
        }
        // Validate against the *loaded* Head artifact before admitting work,
        // rather than accepting caller-declared Head/manifest matches.
        let loaded = self.models.get(&model_id).ok_or(Error::ModelNotLoaded)?;
        if loaded.manifest.weights_digest != bound.request.weights_digest.to_string()
            || authorization.model_digest != loaded.manifest.model_digest
            || authorization.reservation_model_digest != loaded.manifest.model_digest
        {
            return Err(Error::ModelMismatch);
        }
        // The ordinary Worker request does not carry Scope/Principal fields.
        // Bind them into its existing input-digest slot before comparing the
        // independently issued lease payload. Otherwise a request authorized
        // for Scope A could be replayed under a caller-declared Scope B when
        // the raw input bytes happened to match.
        let scoped_input_digest = scoped_stem_worker_input_digest_v1(&bound);
        let request = NeuronFeatureRequest {
            authorization,
            encoder_digest: bound.request.encoder_digest.to_string(),
            head_digest: bound.request.head_digest.to_string(),
            weights_digest: bound.request.weights_digest.to_string(),
            input_digest: scoped_input_digest.to_string(),
            feature_vector_q24: bound.request.feature_vector_q24,
            expected_output_width: bound.request.expected_output_width,
        };
        validate_request(now_ms, &request.authorization)?;
        validate_neuron_feature_request(&request)?;
        // Do NOT recalculate, overwrite, forge or repair the supplied owner
        // authorization to make it match the request.
        let payload = canonical_neuron_feature_payload_digest(&request);
        if request.authorization.payload_digest != payload
            || request.authorization.lease_payload_digest != payload
        {
            return Err(Error::PayloadMismatch);
        }
        let receipt = self.run_neuron_features_receipt(now_ms, &model_id, request)?;
        if receipt.authority.grants_any() {
            return Err(Error::FeatureContract);
        }
        Ok(BoundStemFeatureExecutionV1 {
            stem_feature_ref_digest: bound.feature_ref_digest,
            scoped_input_digest,
            worker_receipt: receipt,
            final_use_binding_digest: None,
            final_use_entry_evidence: None,
            authority: codex_hepta_types::AuthorityPosture::DENY_ALL,
        })
    }
}

/// A complete caller-bound proposal consumed at a signed final-use effect
/// boundary. The caller cannot manufacture `VerifiedUseToken` merely by
/// populating this structure. Every field is revalidated against current
/// loaded Head/ResourceGrant state immediately before effect entry.
pub struct VerifiedStemFeatureDispatchV1<'a> {
    pub source: &'a StemFeatureRefV1,
    pub access: &'a StemAccessContextV1,
    pub selected_head: StemHeadBindingV1,
    pub feature_vector_q24: &'a [i64],
    pub authorization: WorkerRequest,
}

/// Canonical exact source/request payload digest used by the existing Worker
/// path. A final-use issuer must sign the resulting expected binding, not
/// replace a missing or mismatched lease payload.
fn stem_final_use_request_digest_v2(
    authorization: &WorkerRequest,
    grant: &ResourceGrant,
    worker_id: &str,
    ref_digest: Digest32,
) -> Digest32 {
    // V2 additionally fences the independently selected physical Worker.
    // Same Scope, weights, reservation and resource grant MUST NOT allow a
    // signed token prepared for Worker A to enter Worker B.
    let mut raw = b"hepta.infer-worker.stem-final-use-request.v2".to_vec();
    for field in [
        worker_id,
        &authorization.request_id,
        &authorization.reservation_id,
        &authorization.model_digest,
        &authorization.payload_digest,
        &authorization.lease_payload_digest,
        &authorization.reservation_model_digest,
        &grant.grant_id,
        &grant.semantic_digest,
    ] {
        raw.extend_from_slice(&(field.len() as u32).to_be_bytes());
        raw.extend_from_slice(field.as_bytes());
    }
    for field in [
        authorization.maximum_tokens,
        authorization.reservation_maximum_tokens,
    ] {
        raw.extend_from_slice(&field.to_be_bytes());
    }
    for field in [
        authorization.deadline_ms,
        grant.authority_epoch,
        grant.generation,
        grant.expires_at_ms,
    ] {
        raw.extend_from_slice(&field.to_be_bytes());
    }
    raw.push(u8::from(authorization.cancelled));
    raw.extend_from_slice(ref_digest.as_array());
    Digest32::of_bytes(&raw)
}

impl<D: ModelDriver + NeuronFeatureDriver> InferenceWorker<D> {
    /// Create a proposal for an **independent** FinalUseAuthority issuer.
    ///
    /// This checks the current runtime grant and loaded Head and binds the
    /// full scoped Stem feature, request identity, reservation, lease bytes,
    /// deadline, selected Worker identity and exact Worker payload. A proposal
    /// grants no authority. A changed Worker ID requires a new issuer proposal.
    /// Before effect the worker recomputes all fields from current state.
    ///
    /// The trusted host must authenticate the selected Worker ID and prevent
    /// concurrent Worker instances from sharing that ID. This binding distinguishes
    /// different trusted IDs; it does not itself establish physical instance
    /// uniqueness.
    pub fn expected_stem_final_use_binding_v1(
        &self,
        now_ms: u64,
        source: &StemFeatureRefV1,
        access: &StemAccessContextV1,
        selected_head: StemHeadBindingV1,
        feature_vector_q24: &[i64],
        authorization: &WorkerRequest,
    ) -> Result<FinalUseBinding, Error> {
        self.validate_current_grant(now_ms)?;
        if access.now_ms != now_ms
            || source.authority_epoch != self.grant.authority_epoch
            || access.authority_epoch != self.grant.authority_epoch
            || source.stem_generation.get() != self.generation
            || access.stem_generation.get() != self.generation
        {
            return Err(Error::InvalidGrant);
        }
        let bound = bind_stem_feature_request_v1(source, access, selected_head, feature_vector_q24)
            .map_err(|_| Error::FeatureContract)?;
        if bound.authority.grants_any()
            || authorization.request_id != bound.request.request_id.to_string()
        {
            return Err(Error::FeatureContract);
        }
        let head_id = bound.request.model_id.to_string();
        let loaded = self.models.get(&head_id).ok_or(Error::ModelNotLoaded)?;
        if loaded.manifest.weights_digest != bound.request.weights_digest.to_string()
            || authorization.model_digest != loaded.manifest.model_digest
            || authorization.reservation_model_digest != loaded.manifest.model_digest
        {
            return Err(Error::ModelMismatch);
        }
        if authorization.maximum_tokens > loaded.manifest.maximum_tokens
            || authorization.maximum_tokens > authorization.reservation_maximum_tokens
        {
            return Err(Error::TokenLimit);
        }
        let request = NeuronFeatureRequest {
            authorization: authorization.clone(),
            encoder_digest: bound.request.encoder_digest.to_string(),
            head_digest: bound.request.head_digest.to_string(),
            weights_digest: bound.request.weights_digest.to_string(),
            input_digest: scoped_stem_worker_input_digest_v1(&bound).to_string(),
            feature_vector_q24: bound.request.feature_vector_q24,
            expected_output_width: bound.request.expected_output_width,
        };
        validate_request(now_ms, &request.authorization)?;
        validate_neuron_feature_request(&request)?;
        if authorization.cancelled {
            return Err(Error::FinalUseDenied);
        }
        let payload = canonical_neuron_feature_payload_digest(&request);
        if authorization.payload_digest != payload || authorization.lease_payload_digest != payload
        {
            return Err(Error::PayloadMismatch);
        }
        Ok(FinalUseBinding {
            subject_id: source.principal_id.to_string(),
            destination_id: format!("neuron.head:{head_id}"),
            request_sha256: stem_final_use_request_digest_v2(
                authorization,
                &self.grant,
                &self.worker_id,
                bound.feature_ref_digest,
            )
            .into_array(),
            scope_sha256: bound.feature_ref_digest.into_array(),
            payload_sha256: parse_digest32(&payload)?.into_array(),
        })
    }

    /// Single-use independently verified entry point for the shared Stem.
    ///
    /// The `authority` MUST come from a protected host/pinned
    /// issuer composition; passing an attacker-created authority is not
    /// authentication. `with_verified_effect` verifies token ownership
    /// (same authority instance), the exact binding, current revocation and
    /// expiry, and holds an active effect fence across the Worker call.
    /// No signing key or grant issuance exists in this Worker.
    #[cfg(test)]
    pub(crate) fn run_verified_stem_feature_receipt_v1(
        &mut self,
        authority: &FinalUseAuthority,
        verified_use: VerifiedUseToken,
        now_ms: u64,
        proposed: VerifiedStemFeatureDispatchV1<'_>,
    ) -> Result<BoundStemFeatureExecutionV1, Error> {
        let VerifiedStemFeatureDispatchV1 {
            source,
            access,
            selected_head,
            feature_vector_q24,
            authorization,
        } = proposed;
        let binding = self.expected_stem_final_use_binding_v1(
            now_ms,
            source,
            access,
            selected_head.clone(),
            feature_vector_q24,
            &authorization,
        )?;
        if verified_use.claimed_authority_epoch() != self.grant.authority_epoch {
            return Err(Error::FinalUseDenied);
        }
        let claimed_authority_epoch = verified_use.claimed_authority_epoch();
        let claimed_revocation_revision = verified_use.claimed_revocation_revision();
        let claimed_revocation_head_digest =
            Digest32::from_array(verified_use.claimed_revocation_head_sha256());
        let verified_token_witness_digest = Digest32::from_array(verified_use.witness_sha256());
        if claimed_revocation_revision == 0
            || claimed_revocation_head_digest.is_zero()
            || verified_token_witness_digest.is_zero()
        {
            return Err(Error::FinalUseDenied);
        }
        let binding_digest =
            Digest32::of_bytes(&serde_json::to_vec(&binding).map_err(|_| Error::FinalUseDenied)?);
        let outcome = authority
            .with_verified_effect(verified_use, &binding, || {
                self.run_bound_stem_feature_receipt_v1(
                    now_ms,
                    source,
                    access,
                    selected_head,
                    feature_vector_q24,
                    authorization,
                )
            })
            .map_err(|_| Error::FinalUseDenied)?;
        let mut receipt = outcome?;
        receipt.final_use_binding_digest = Some(binding_digest);
        let mut evidence = StemFinalUseEntryEvidenceV1 {
            claimed_authority_epoch,
            claimed_revocation_revision,
            claimed_revocation_head_digest,
            verified_token_witness_digest,
            final_use_binding_digest: binding_digest,
            worker_receipt_digest: receipt.worker_receipt.receipt_digest,
            linked_evidence_digest: Digest32::ZERO,
        };
        evidence.linked_evidence_digest = stem_final_use_entry_evidence_digest_v1(
            &evidence,
            receipt.stem_feature_ref_digest,
            receipt.scoped_input_digest,
        );
        receipt.final_use_entry_evidence = Some(evidence);
        validate_stem_final_use_entry_evidence_v1(&receipt)?;
        Ok(receipt)
    }
}

#[cfg(test)]
#[path = "model_worker_stem_final_use_tests.rs"]
mod tests;
