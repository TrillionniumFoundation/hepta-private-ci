//! Explicit model-update leases for the original budgeted raw training owner.
//!
//! This is only the model-update half of the training authorization contract.
//! A host must separately supply authenticated source use and row provenance.
//! Memory Replay, an artifact writer lease, selection and FinalUse do not grant
//! this operation. An administrator must explicitly issue the exact new lease
//! after reviewing the original journal's preview; this adapter cannot issue it.
//! The enclosing source owner must already permit preview preprocessing. The
//! source check during admission cannot retroactively authorize those reads.

use codex_hepta_contracts::authority_lease::AuthorityLease;
use codex_hepta_contracts::authority_lease::AuthorityLeaseBinding;
use codex_hepta_contracts::authority_lease::AuthorityLeaseError;
use codex_hepta_contracts::authority_lease::AuthorityLeaseVerifier;
use codex_hepta_neuron::CellHeadTrainingAuthorizationReadbackV1;
use codex_hepta_neuron::CellHeadTrainingErrorV1 as E;
use codex_hepta_neuron::budgeted_cell_head_training::CELL_HEAD_BUDGETED_RAW_TRAINING_PROFILE_V1;
use codex_hepta_neuron::budgeted_cell_head_training::CellHeadTrainingInputsV1;
use codex_hepta_neuron::budgeted_cell_head_training::CellHeadTrainingOwnerBindingV1;
use codex_hepta_neuron::budgeted_cell_head_training::CellHeadTrainingPreviewV1;
use codex_hepta_neuron::budgeted_cell_head_training::CellHeadTrainingUseV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

/// A least-authority connection to the original durable `kernel.authority`
/// owner. The retained verifier cannot issue, replace or revoke any lease.
///
/// Production composition must open that owner with protected time and an
/// independently durable anti-rollback frontier. Passing a compatibility clock
/// or a fixture frontier does not turn it into externally attested authority.
pub struct CellHeadModelUpdateLeaseV1 {
    verifier: AuthorityLeaseVerifier,
    lease_id: StableId,
    revision: u64,
}

impl CellHeadModelUpdateLeaseV1 {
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

    /// Observe the current exact lease for durable admission. The opaque token
    /// is dropped here; this observation is not the later fitting capability.
    pub fn read_model_update(
        &self,
        usage: &CellHeadTrainingUseV1<'_>,
    ) -> Result<CellHeadTrainingAuthorizationReadbackV1, E> {
        self.check_owner(usage.owners())?;
        let binding = binding(usage.owners(), usage.inputs(), usage.digest())?;
        let token = self
            .verifier
            .verify_use(self.lease_id.as_str(), self.revision, &binding)
            .map_err(authority_error)?;
        observe(usage, token.lease())
    }

    /// Reverify the complete actual use and consume a fresh opaque owner token
    /// around the supplied fit-and-persist closure. No numeric work runs on a
    /// denied, revoked, expired, replaced, foreign-owner or misbound lease.
    ///
    /// The original owner linearizes ConsumerEntry and releases its revocation
    /// mutex before this bounded synchronous consumer runs. This authorizes its
    /// start, not immunity to later withdrawal. Completion still retains the
    /// attempt after a later revoke; publication/adoption remain separate uses.
    /// The host must meter admission, solving and durable I/O end to end.
    pub fn with_model_update<T>(
        &self,
        usage: &CellHeadTrainingUseV1<'_>,
        consume: impl FnOnce(CellHeadTrainingAuthorizationReadbackV1) -> Result<T, E>,
    ) -> Result<T, E> {
        self.check_owner(usage.owners())?;
        let binding = binding(usage.owners(), usage.inputs(), usage.digest())?;
        let token = self
            .verifier
            .verify_use(self.lease_id.as_str(), self.revision, &binding)
            .map_err(authority_error)?;
        // Observe this token's exact snapshot, not a second racy read_lease.
        // with_verified_use checks that entire snapshot against current owner
        // state and fresh trusted time immediately before actual entry.
        let observation = observe(usage, token.lease())?;
        self.verifier
            .with_verified_use(token, &binding, || consume(observation))
            .map_err(authority_error)?
    }

    fn check_owner(&self, owners: &CellHeadTrainingOwnerBindingV1) -> Result<(), E> {
        if owners.update_owner_id.as_str() != self.verifier.owner_id()
            || owners.update_authorization_id != self.lease_id
        {
            return Err(E::ModelUpdateDenied);
        }
        Ok(())
    }
}

/// Descriptive exact binding for an administrator's explicit issuance. Only
/// the original journal constructs `preview` from the actual learner inputs.
/// This function does not issue a lease, read permissions or admit an attempt.
/// A caller-provided copy of its output cannot be supplied to the fitting port.
pub fn cell_head_model_update_binding_v1(
    preview: &CellHeadTrainingPreviewV1,
) -> Result<AuthorityLeaseBinding, E> {
    binding(preview.owners(), preview.inputs(), preview.digest())
}

fn binding(
    owners: &CellHeadTrainingOwnerBindingV1,
    inputs: &CellHeadTrainingInputsV1,
    use_digest: Digest32,
) -> Result<AuthorityLeaseBinding, E> {
    let request = &inputs.request;
    let source = &inputs.supervision;
    let head = inputs.parent.head();
    let scope = serde_json::to_vec(&(
        "hepta.cell-head-training.budgeted-raw.model-update.scope.v1",
        CELL_HEAD_BUDGETED_RAW_TRAINING_PROFILE_V1,
        [
            owners.training_owner_id.as_str(),
            owners.attempt_id.as_str(),
            owners.source_owner_id.as_str(),
            owners.source_authorization_id.as_str(),
            owners.update_owner_id.as_str(),
            owners.update_authorization_id.as_str(),
        ],
        request.scope.digest().into_array(),
        source.source_scope.digest().into_array(),
        [
            inputs.binding.spec.artifact_digest.into_array(),
            head.encoder_digest().into_array(),
            inputs.binding.binding_digest.into_array(),
            source.route_policy_digest.into_array(),
            source.action_semantics_digest.into_array(),
            source.target_recipe_digest.into_array(),
            request.trainable_mask_digest.into_array(),
        ],
        [
            request.from_generation.get(),
            request.candidate_generation.get(),
            request.budget.maximum_dataset_bytes,
            request.budget.maximum_steps,
            request.budget.maximum_elapsed_micros,
            request.budget.maximum_working_bytes,
        ],
        [
            inputs.owner_budget.maximum_observation_bytes,
            inputs.owner_budget.maximum_frame_payload_bytes,
        ],
    ))
    .map_err(|_| E::InvalidInput)?;
    Ok(AuthorityLeaseBinding {
        principal_id: request.scope.principal_digest.to_string(),
        operation_class: "cell.head.fit.budgeted-raw.action-only.v1".to_owned(),
        destination_id: "hepta.neuron.cell-head-training".to_owned(),
        scope_sha256: Digest32::of_bytes(&scope).into_array(),
        // The original owner computes this over all six owner identities,
        // both owner budgets, complete request, parent bytes, binding, target
        // law, plan and rows. A prior unbudgeted lease cannot authorize this use.
        payload_sha256: use_digest.into_array(),
    })
}

fn observe(
    usage: &CellHeadTrainingUseV1<'_>,
    lease: &AuthorityLease,
) -> Result<CellHeadTrainingAuthorizationReadbackV1, E> {
    let owners = usage.owners();
    let authorization = serde_json::to_vec(&(
        "hepta.cell-head-training.budgeted-raw.model-update.lease.v1",
        owners.update_owner_id.as_str(),
        lease,
    ))
    .map_err(|_| E::InvalidInput)?;
    // This is the lease's epoch/revision projection, not the whole store's
    // append frontier. Unrelated lease mutations do not invalidate this use.
    // Exact full-lease identity and liveness are checked by the original owner.
    let frontier = serde_json::to_vec(&(
        "hepta.cell-head-training.budgeted-raw.model-update.current-lease.v1",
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
