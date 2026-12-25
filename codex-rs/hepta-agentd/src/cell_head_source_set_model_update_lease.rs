//! Explicit model authority for the original strict SourceSet training attempt.
//!
//! This adapter grants no source permission. The host must independently obtain
//! every training/retention grant before preprocessing and validate actual row
//! provenance. Raw fits, Memory Replay, artifact writing and FinalUse are other
//! operations. Only an administrator may issue this exact new lease after
//! inspecting the original journal's preview; this verifier cannot issue it.

use codex_hepta_contracts::authority_lease::AuthorityLease;
use codex_hepta_contracts::authority_lease::AuthorityLeaseBinding;
use codex_hepta_contracts::authority_lease::AuthorityLeaseError;
use codex_hepta_contracts::authority_lease::AuthorityLeaseVerifier;
use codex_hepta_neuron::CELL_HEAD_STRICT_SOURCE_SET_TRAINING_PROFILE_V1;
use codex_hepta_neuron::CellHeadSourceGrantRowKindV1;
use codex_hepta_neuron::CellHeadSourceSetTrainingInputsV1;
use codex_hepta_neuron::CellHeadSourceSetTrainingOwnerBindingV1;
use codex_hepta_neuron::CellHeadSourceSetTrainingPreviewV1;
use codex_hepta_neuron::CellHeadSourceSetTrainingUseV1;
use codex_hepta_neuron::CellHeadTrainingAuthorizationReadbackV1;
use codex_hepta_neuron::CellHeadTrainingErrorV1 as E;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

/// Read/verify-only connection to the original durable model authority owner.
/// Production must supply protected time and an independently durable frontier.
/// The numerical source contexts do not identify users or substitute for grants.
/// Each opaque token is consumed once; the underlying lease is not a globally
/// single-use work counter. The host must route this attempt to its one original
/// witnessed journal, whose durable admission forbids a cold refit.
pub struct CellHeadSourceSetModelUpdateLeaseV1 {
    verifier: AuthorityLeaseVerifier,
    lease_id: StableId,
    revision: u64,
}

impl CellHeadSourceSetModelUpdateLeaseV1 {
    pub fn new(
        verifier: AuthorityLeaseVerifier,
        lease_id: StableId,
        revision: u64,
    ) -> Result<Self, E> {
        if revision == 0 {
            return Err(E::InvalidInput);
        }
        Ok(Self {
            verifier,
            lease_id,
            revision,
        })
    }

    /// Observe a current exact lease for admission; discard its opaque token.
    /// This public readback is not the capability for a later fit.
    pub fn read_model_update(
        &self,
        usage: &CellHeadSourceSetTrainingUseV1<'_>,
    ) -> Result<CellHeadTrainingAuthorizationReadbackV1, E> {
        self.check_owner(usage.owners())?;
        let binding = binding(usage.owners(), usage.inputs(), usage.digest())?;
        let token = self
            .verifier
            .verify_use(self.lease_id.as_str(), self.revision, &binding)
            .map_err(authority_error)?;
        observe(usage, token.lease())
    }

    /// Consume a fresh original-owner token around the actual fit and persist.
    /// ConsumerEntry checks trusted current time and the entire lease snapshot.
    /// It releases the revocation mutex before invoking this bounded synchronous
    /// consumer. Later revocation does not erase work already entered; admission,
    /// preprocessing, durable I/O, publication and FinalUse need their own bounds.
    pub fn with_model_update<T>(
        &self,
        usage: &CellHeadSourceSetTrainingUseV1<'_>,
        consume: impl FnOnce(CellHeadTrainingAuthorizationReadbackV1) -> Result<T, E>,
    ) -> Result<T, E> {
        self.check_owner(usage.owners())?;
        let binding = binding(usage.owners(), usage.inputs(), usage.digest())?;
        let token = self
            .verifier
            .verify_use(self.lease_id.as_str(), self.revision, &binding)
            .map_err(authority_error)?;
        // Read this token's snapshot, never a second potentially racy read_lease.
        let observation = observe(usage, token.lease())?;
        self.verifier
            .with_verified_use(token, &binding, || consume(observation))
            .map_err(authority_error)?
    }

    fn check_owner(&self, owners: &CellHeadSourceSetTrainingOwnerBindingV1) -> Result<(), E> {
        if owners.update_owner_id.as_str() != self.verifier.owner_id()
            || owners.update_authorization_id != self.lease_id
        {
            return Err(E::ModelUpdateDenied);
        }
        Ok(())
    }
}

/// Exact descriptive binding for an administrator, not a permission or token.
/// Only the original strict journal constructs this preview from actual private
/// learner data. Cold JSON and caller-provided bindings cannot enter this API.
pub fn cell_head_source_set_model_update_binding_v1(
    preview: &CellHeadSourceSetTrainingPreviewV1,
) -> Result<AuthorityLeaseBinding, E> {
    binding(preview.owners(), preview.inputs(), preview.digest())
}

fn binding(
    owners: &CellHeadSourceSetTrainingOwnerBindingV1,
    inputs: &CellHeadSourceSetTrainingInputsV1,
    use_digest: Digest32,
) -> Result<AuthorityLeaseBinding, E> {
    let request = &inputs.request;
    let head = inputs.parent.head();
    let grants: Vec<_> = owners
        .sources
        .iter()
        .map(|grant| {
            (
                grant.owner_id.as_str(),
                grant.authorization_id.as_str(),
                grant.frozen_frontier.into_array(),
                grant
                    .rows
                    .iter()
                    .map(|row| {
                        (
                            match row.kind {
                                CellHeadSourceGrantRowKindV1::Training => 0_u8,
                                CellHeadSourceGrantRowKindV1::Retention => 1_u8,
                            },
                            row.row_id.into_array(),
                            row.context_digest.into_array(),
                        )
                    })
                    .collect::<Vec<_>>(),
            )
        })
        .collect();
    let scope = serde_json::to_vec(&(
        "hepta.cell-head-training.strict-source-set.model-update.scope.v1",
        CELL_HEAD_STRICT_SOURCE_SET_TRAINING_PROFILE_V1,
        [
            owners.training_owner_id.as_str(),
            owners.attempt_id.as_str(),
            owners.update_owner_id.as_str(),
            owners.update_authorization_id.as_str(),
        ],
        request.scope.digest().into_array(),
        [
            inputs.binding.spec.artifact_digest.into_array(),
            head.head_digest().into_array(),
            head.encoder_digest().into_array(),
            inputs.binding.binding_digest.into_array(),
            inputs.binding.spec.source_profile_digest.into_array(),
            request.base_bundle_digest.into_array(),
            request.dataset_digest.into_array(),
            request.source_frontier.into_array(),
            request.credit_profile_digest.into_array(),
            request.trainable_mask_digest.into_array(),
            Digest32::of_bytes(&inputs.material_observations).into_array(),
        ],
        [
            request.from_generation.get(),
            request.candidate_generation.get(),
            request.dataset_bytes,
            request.budget.maximum_dataset_bytes,
            request.budget.maximum_steps,
            request.budget.maximum_elapsed_micros,
            request.budget.maximum_working_bytes,
            inputs.owner_budget.maximum_material_bytes,
            inputs.owner_budget.maximum_frame_payload_bytes,
            inputs.material_observations.len() as u64,
            inputs.binding.spec.source_input_width as u64,
        ],
        inputs
            .binding
            .spec
            .candidate_ids
            .iter()
            .map(StableId::as_str)
            .collect::<Vec<_>>(),
        grants,
    ))
    .map_err(|_| E::InvalidInput)?;
    Ok(AuthorityLeaseBinding {
        principal_id: request.scope.principal_digest.to_string(),
        operation_class: "cell.head.fit.budgeted-strict-source-set.action-only.v1".to_owned(),
        destination_id: "hepta.neuron.cell-head-source-set-training".to_owned(),
        scope_sha256: Digest32::of_bytes(&scope).into_array(),
        // The journal's complete use binds all original owners/grants/cover,
        // both owner budgets, the full request and parent, all supervision,
        // scalar rows, normalized moments, strict groups and the numerical plan.
        // The material hash above explicitly commits solver/retention limits.
        payload_sha256: use_digest.into_array(),
    })
}

fn observe(
    usage: &CellHeadSourceSetTrainingUseV1<'_>,
    lease: &AuthorityLease,
) -> Result<CellHeadTrainingAuthorizationReadbackV1, E> {
    let owners = usage.owners();
    let authorization = serde_json::to_vec(&(
        "hepta.cell-head-training.strict-source-set.model-update.lease.v1",
        owners.update_owner_id.as_str(),
        lease,
    ))
    .map_err(|_| E::InvalidInput)?;
    // A projection of this lease, not the registry's global append frontier.
    // Unrelated mutations need not invalidate it; the owner checks full identity.
    let frontier = serde_json::to_vec(&(
        "hepta.cell-head-training.strict-source-set.model-update.current-lease.v1",
        owners.update_owner_id.as_str(),
        lease.lease_id.as_str(),
        lease.authority_epoch,
        lease.revision,
    ))
    .map_err(|_| E::InvalidInput)?;
    Ok(CellHeadTrainingAuthorizationReadbackV1 {
        owner_id: owners.update_owner_id.clone(),
        authorization_id: owners.update_authorization_id.clone(),
        revision: lease.revision,
        current_frontier: Digest32::of_bytes(&frontier),
        authorization_digest: Digest32::of_bytes(&authorization),
        use_digest: usage.digest(),
    })
}

fn authority_error(error: AuthorityLeaseError) -> E {
    match error {
        AuthorityLeaseError::InvalidTrust
        | AuthorityLeaseError::AntiRollbackViolation
        | AuthorityLeaseError::Unavailable
        | AuthorityLeaseError::UnsafeStateDirectory
        | AuthorityLeaseError::StateLocked
        | AuthorityLeaseError::CapacityExceeded
        | AuthorityLeaseError::RevisionOverflow => E::AuthorizationUnavailable,
        AuthorityLeaseError::InvalidLease
        | AuthorityLeaseError::InvalidRevocation
        | AuthorityLeaseError::InvalidPrune
        | AuthorityLeaseError::BindingMismatch
        | AuthorityLeaseError::EpochMismatch
        | AuthorityLeaseError::RevisionMismatch
        | AuthorityLeaseError::LeaseNotFound
        | AuthorityLeaseError::Revoked
        | AuthorityLeaseError::NotYetValid
        | AuthorityLeaseError::Expired => E::ModelUpdateDenied,
    }
}
