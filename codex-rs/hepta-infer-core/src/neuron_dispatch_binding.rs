//! Exact owner-selected inputs for one Neuron feature reservation.
//!
//! The context is a declaration to be checked by the trusted host. Neither
//! construction nor replay authenticates a Worker, NDU snapshot, grant or clock.

use codex_hepta_types::Digest32;
use serde::Deserialize;
use serde::Serialize;

use super::super::Error;
use super::super::validate_digest;
use super::super::validate_identity;
use super::wire::RequestWire;
use super::wire::RuntimeWire;
use crate::NeuronFeatureRequestV1;
use crate::NeuronFeatureRequestViewV1;
use crate::NeuronModelRuntimeTupleV1;

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct NeuronFeatureOwnerContextV1 {
    pub reservation_id: String,
    pub principal_id: String,
    /// Revision of the real assignment owner, distinct from this journal revision.
    pub owner_revision: u64,
    pub worker_id: String,
    /// Physical Worker generation; the request retains its logical generation.
    pub worker_generation: u64,
    pub scope_digest: String,
    pub ndu_snapshot_digest: String,
    pub authority_epoch: u64,
    pub maximum_tokens: u32,
    pub quota_units: u64,
    pub deadline_ms: u64,
    pub reservation_valid_until_ms: u64,
}

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct NeuronFeatureBindingV1 {
    schema_version: u32,
    request: RequestWire,
    runtime: RuntimeWire,
    context: NeuronFeatureOwnerContextV1,
}

impl NeuronFeatureBindingV1 {
    pub fn new(
        request: &NeuronFeatureRequestV1,
        runtime: &NeuronModelRuntimeTupleV1,
        context: NeuronFeatureOwnerContextV1,
    ) -> Result<Self, Error> {
        validate_feature_contract(request, runtime)?;
        validate_context(&context)?;
        Ok(Self {
            schema_version: 1,
            request: RequestWire::from_request(request),
            runtime: RuntimeWire::from_runtime(runtime),
            context,
        })
    }

    pub fn request(&self) -> Result<NeuronFeatureRequestV1, Error> {
        self.request.decode()
    }

    pub fn runtime(&self) -> Result<NeuronModelRuntimeTupleV1, Error> {
        self.runtime.decode()
    }

    pub fn context(&self) -> &NeuronFeatureOwnerContextV1 {
        &self.context
    }

    /// Complete request, runtime and owner-context digest in a new domain.
    /// This does not reinterpret a native App Server or microbatch identity.
    pub fn binding_digest(&self) -> Result<Digest32, Error> {
        self.validate()?;
        let bytes =
            serde_json::to_vec(self).map_err(|_| Error::CorruptJournal("neuron binding"))?;
        let mut encoded = b"hepta.inference.neuron-feature-owner-binding.v1\0".to_vec();
        encoded.extend_from_slice(&bytes);
        Ok(Digest32::of_bytes(&encoded))
    }

    pub fn intent_digest(&self, expected_revision: u64) -> Result<Digest32, Error> {
        if expected_revision == 0 {
            return Err(Error::StaleRevision);
        }
        let mut bytes = b"hepta.inference.neuron-feature-dispatch-intent.v1\0".to_vec();
        bytes.extend_from_slice(self.binding_digest()?.as_array());
        bytes.extend_from_slice(&expected_revision.to_be_bytes());
        Ok(Digest32::of_bytes(&bytes))
    }

    pub fn scope_binding_digest(&self) -> Result<Digest32, Error> {
        self.validate()?;
        let bytes = serde_json::to_vec(&(
            &self.context.principal_id,
            &self.context.scope_digest,
            &self.context.ndu_snapshot_digest,
            self.context.authority_epoch,
        ))
        .map_err(|_| Error::CorruptJournal("neuron scope"))?;
        let mut encoded = b"hepta.inference.neuron-feature-owner-scope.v1\0".to_vec();
        encoded.extend_from_slice(&bytes);
        Ok(Digest32::of_bytes(&encoded))
    }

    pub(super) fn request_id(&self) -> Result<String, Error> {
        Ok(self.request()?.request_id.to_string())
    }

    pub(super) fn validate(&self) -> Result<(), Error> {
        if self.schema_version != 1 {
            return Err(Error::CorruptJournal("neuron binding schema"));
        }
        validate_context(&self.context)?;
        validate_feature_contract(&self.request()?, &self.runtime()?)
    }

    pub(super) fn validate_time(&self, now_ms: u64) -> Result<(), Error> {
        if now_ms >= self.context.deadline_ms || now_ms >= self.context.reservation_valid_until_ms {
            return Err(Error::InvalidTime);
        }
        Ok(())
    }
}

fn validate_feature_contract(
    request: &NeuronFeatureRequestV1,
    runtime: &NeuronModelRuntimeTupleV1,
) -> Result<(), Error> {
    crate::neuron_feature_request_digest_v1(request).map_err(|_| Error::AssignmentMismatch)?;
    crate::neuron_feature::validate_runtime_tuple(
        &NeuronFeatureRequestViewV1::from(request),
        runtime,
    )
    .map_err(|_| Error::AssignmentMismatch)
}

fn validate_context(context: &NeuronFeatureOwnerContextV1) -> Result<(), Error> {
    for value in [
        &context.reservation_id,
        &context.principal_id,
        &context.worker_id,
    ] {
        validate_identity(value, "neuron owner")?;
    }
    validate_digest(&context.scope_digest, "neuron scope")?;
    validate_digest(&context.ndu_snapshot_digest, "neuron NDU snapshot")?;
    if context.owner_revision == 0
        || context.worker_generation == 0
        || context.authority_epoch == 0
        || context.maximum_tokens == 0
        || context.maximum_tokens > super::super::MAX_TOKENS
        || context.quota_units == 0
        || context.deadline_ms == 0
        || context.reservation_valid_until_ms < context.deadline_ms
    {
        return Err(Error::InvalidTransition);
    }
    Ok(())
}
