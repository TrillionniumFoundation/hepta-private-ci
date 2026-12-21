//! Existing controlled source grant is re-read for each use. This cold owner
//! cannot issue a grant or enter model-update consumption, even accidentally.
use super::*;
use codex_hepta_neuron::CellHeadTrainingAuthorizationReadbackV1 as Auth;
use codex_hepta_neuron::CellHeadTrainingErrorV1 as E;

pub(super) struct ReadOnlySourceAuthority {
    path: PathBuf,
    owners: TemporalCreditOwnerBindingV1,
    material: FrozenScalarCreditMaterialV1,
    use_digest: Digest32,
    pub source_reads: u32,
    pub denied_model_calls: u32,
}

impl ReadOnlySourceAuthority {
    pub fn new(path: PathBuf, owners: TemporalCreditOwnerBindingV1,
        material: FrozenScalarCreditMaterialV1, use_digest: Digest32) -> Self {
        Self { path, owners, material, use_digest, source_reads: 0, denied_model_calls: 0 }
    }
    fn deny_model(&mut self) -> E {
        self.denied_model_calls = self.denied_model_calls.saturating_add(1);
        E::ModelUpdateDenied
    }
}

impl TemporalCreditAuthorizationOwnerV1 for ReadOnlySourceAuthority {
    fn read_source_use(&mut self, usage: &TemporalCreditUseV1<'_>) -> Result<Auth, E> {
        self.source_reads = self.source_reads.checked_add(1).ok_or(E::AuthorizationUnavailable)?;
        if usage.owners() != &self.owners || usage.material() != &self.material || usage.digest() != self.use_digest {
            return Err(E::AuthorizationUnavailable);
        }
        let bytes = wire::bytes(&self.path).map_err(|_| E::AuthorizationUnavailable)?;
        let policy: authority_fixture::Policy = serde_json::from_slice(&bytes).map_err(|_| E::AuthorizationUnavailable)?;
        if policy.use_digest != usage.digest().into_array() || policy.source_revision == 0
            || source_fixture::NOW >= policy.expires_at {
            return Err(E::AuthorizationUnavailable);
        }
        if !policy.source_enabled { return Err(E::SourceUseDenied); }
        let owner = &self.owners.source_owner_id;
        let authorization = &self.owners.source_authorization_id;
        let authorization_digest = Digest32::of_parts(&[
            b"controlled.role.policy.v1", owner.as_str().as_bytes(), authorization.as_str().as_bytes(),
            &policy.source_revision.to_be_bytes(), &policy.expires_at.to_be_bytes(), usage.digest().as_array(),
        ]);
        Ok(Auth { owner_id: owner.clone(), authorization_id: authorization.clone(), revision: policy.source_revision,
            current_frontier: usage.material().request().source_frontier, authorization_digest, use_digest: usage.digest() })
    }
    fn read_model_update(&mut self, _usage: &TemporalCreditUseV1<'_>) -> Result<Auth, E> {
        Err(self.deny_model())
    }
    fn with_model_update<T>(&mut self, _usage: &TemporalCreditUseV1<'_>,
        _consume: impl FnOnce(Auth) -> Result<T, TemporalCreditTrainingErrorV1>) -> Result<T, TemporalCreditTrainingErrorV1> {
        Err(self.deny_model().into())
    }
}
