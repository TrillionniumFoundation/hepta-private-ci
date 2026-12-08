//! Original registry ModelUpdate for the separate bounded dual training profile.
//! No old primal/source-statistics grant or Replay/ParentUse purpose is upgraded.
use codex_hepta_contracts::authority_lease::AuthorityLease;
use codex_hepta_contracts::authority_lease::AuthorityLeaseBinding;
use codex_hepta_contracts::authority_lease::AuthorityLeaseError;
use codex_hepta_contracts::authority_lease::AuthorityLeaseVerifier;
use codex_hepta_neuron::CELL_HEAD_DUAL_FEATURE_BINDING_PROFILE_V1;
use codex_hepta_neuron::CELL_HEAD_DUAL_FEATURE_INPUT_RECIPE_V1;
use codex_hepta_neuron::CELL_HEAD_STRICT_DUAL_SOURCE_TRAINING_PROFILE_V1;
use codex_hepta_neuron::CellHeadDualTrainingInputsV1;
use codex_hepta_neuron::CellHeadDualTrainingOwnerBindingV1;
use codex_hepta_neuron::CellHeadDualTrainingPreviewV1;
use codex_hepta_neuron::CellHeadDualTrainingUseV1;
use codex_hepta_neuron::CellHeadSourceGrantRowKindV1;
use codex_hepta_neuron::CellHeadTrainingAuthorizationReadbackV1 as Observation;
use codex_hepta_neuron::CellHeadTrainingErrorV1 as E;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

/// Read/verify-only adapter to the selected original registry. It holds no
/// issuer and consumes one fresh opaque token around each synchronous callback.
pub struct CellHeadDualModelUpdateLeaseV1 {
    verifier: AuthorityLeaseVerifier,
    lease_id: StableId,
    revision: u64,
}
impl CellHeadDualModelUpdateLeaseV1 {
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
    pub fn read_model_update(
        &self,
        usage: &CellHeadDualTrainingUseV1<'_>,
    ) -> Result<Observation, E> {
        self.check_owner(usage.owners())?;
        let binding = binding(usage.owners(), usage.inputs(), usage.digest())?;
        let token = self
            .verifier
            .verify_use(self.lease_id.as_str(), self.revision, &binding)
            .map_err(authority_error)?;
        observe(usage, token.lease())
    }
    /// The observation belongs to the very token consumed at entry. Original
    /// verifier entry semantics remain unchanged; journal postchecks re-read it.
    pub fn with_model_update<T>(
        &self,
        usage: &CellHeadDualTrainingUseV1<'_>,
        consume: impl FnOnce(Observation) -> T,
    ) -> Result<T, E> {
        self.check_owner(usage.owners())?;
        let binding = binding(usage.owners(), usage.inputs(), usage.digest())?;
        let token = self
            .verifier
            .verify_use(self.lease_id.as_str(), self.revision, &binding)
            .map_err(authority_error)?;
        let observation = observe(usage, token.lease())?;
        self.verifier
            .with_verified_use(token, &binding, || consume(observation))
            .map_err(authority_error)
    }
    fn check_owner(&self, owners: &CellHeadDualTrainingOwnerBindingV1) -> Result<(), E> {
        if owners.update_owner_id.as_str() != self.verifier.owner_id()
            || owners.update_authorization_id != self.lease_id
        {
            return Err(E::ModelUpdateDenied);
        }
        Ok(())
    }
}
/// Exact descriptive scope from a real journal preview, never an issued lease.
pub fn cell_head_dual_model_update_binding_v1(
    preview: &CellHeadDualTrainingPreviewV1,
) -> Result<AuthorityLeaseBinding, E> {
    binding(preview.owners(), preview.inputs(), preview.digest())
}
fn binding(
    owners: &CellHeadDualTrainingOwnerBindingV1,
    inputs: &CellHeadDualTrainingInputsV1,
    use_digest: Digest32,
) -> Result<AuthorityLeaseBinding, E> {
    let r = &inputs.request;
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
        "hepta.cell-head-training.strict-dual-source.model-update.scope.v1",
        [
            CELL_HEAD_STRICT_DUAL_SOURCE_TRAINING_PROFILE_V1,
            CELL_HEAD_DUAL_FEATURE_BINDING_PROFILE_V1,
            CELL_HEAD_DUAL_FEATURE_INPUT_RECIPE_V1,
        ],
        [
            owners.training_owner_id.as_str(),
            owners.attempt_id.as_str(),
            owners.update_owner_id.as_str(),
            owners.update_authorization_id.as_str(),
        ],
        r.scope().digest().into_array(),
        [
            inputs.binding.spec.artifact_digest.into_array(),
            head.head_digest().into_array(),
            head.encoder_digest().into_array(),
            inputs.binding.binding_digest.into_array(),
            inputs.binding.spec.source_profile_digest.into_array(),
            r.base_binding_digest().into_array(),
            r.dataset_digest().into_array(),
            r.source_frontier().into_array(),
            r.credit_profile_digest().into_array(),
            r.action_mask().digest().into_array(),
            Digest32::of_bytes(&inputs.material_observations).into_array(),
        ],
        [
            r.from_generation().get(),
            r.candidate_generation().get(),
            r.dataset_bytes(),
            r.budget().maximum_dataset_bytes,
            r.budget().maximum_steps,
            r.budget().maximum_elapsed_micros,
            r.budget().maximum_working_bytes,
            inputs.owner_budget.maximum_material_bytes,
            inputs.owner_budget.maximum_frame_payload_bytes,
            inputs.material_observations.len() as u64,
            inputs.binding.spec.feature_input_width as u64,
            r.action_mask().input_width() as u64,
            r.action_mask().action_width() as u64,
            u64::from(r.action_mask().scalar_count()),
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
        principal_id: r.scope().principal_digest.to_string(),
        operation_class: if r.objective_profile()
            == codex_hepta_neuron::CELL_HEAD_GATED_MARGIN_PROGRAM_PROFILE_V1
        {
            "cell.head.program.budgeted-strict-dual-source.gated-margin.v1"
        } else {
            "cell.head.fit.budgeted-strict-dual-source.action-only.v1"
        }
        .into(),
        destination_id: "hepta.neuron.cell-head-dual-source-training".into(),
        scope_sha256: Digest32::of_bytes(&scope).into_array(),
        payload_sha256: use_digest.into_array(),
    })
}
fn observe(
    usage: &CellHeadDualTrainingUseV1<'_>,
    lease: &AuthorityLease,
) -> Result<Observation, E> {
    let owners = usage.owners();
    let bytes = serde_json::to_vec(&(
        "hepta.cell-head-training.strict-dual-source.model-update.lease.v1",
        owners.update_owner_id.as_str(),
        lease,
    ))
    .map_err(|_| E::InvalidInput)?;
    let current = serde_json::to_vec(&(
        "hepta.cell-head-training.strict-dual-source.model-update.current-lease.v1",
        owners.update_owner_id.as_str(),
        lease.lease_id.as_str(),
        lease.authority_epoch,
        lease.revision,
    ))
    .map_err(|_| E::InvalidInput)?;
    Ok(Observation {
        owner_id: owners.update_owner_id.clone(),
        authorization_id: owners.update_authorization_id.clone(),
        revision: lease.revision,
        current_frontier: Digest32::of_bytes(&current),
        authorization_digest: Digest32::of_bytes(&bytes),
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
