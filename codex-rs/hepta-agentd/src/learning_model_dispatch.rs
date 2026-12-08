//! Shared real ModelUpdate lease and durable admission for registered learners.
//! Typed wrappers own source validation; no request chooses a module or role.
use crate::SemanticPredictionResultV1 as Result;
use crate::cognitive_current_cut_host::imported_observation::{ImportedCountRequestV1, ImportedObservationDatasetV1};
use codex_hepta_contracts::authority_lease::{AuthorityLease, AuthorityLeaseBinding, AuthorityLeaseRegistry, AuthorityLeaseVerifier, dispatch_authority_lease_with_witness};
use codex_hepta_memory::SharedReplayConsumerBudgetV1;
use codex_hepta_types::{Digest32, StableId};
use std::fs::File;
use std::os::unix::fs::DirBuilderExt;
use std::path::PathBuf;
use std::time::Duration;

pub(crate) struct LearningModelAttemptV1 {
    pub(crate) transaction_id: StableId,
    pub(crate) model_lease_id: String,
    pub(crate) directory: PathBuf,
    pub(crate) lease_lifetime_ms: u64,
    pub(crate) replay_budget: SharedReplayConsumerBudgetV1,
}

#[derive(Clone, Copy)]
enum Profile { Counts, ToolState }
impl Profile {
    fn domains(self) -> [&'static str; 5] {
        match self {
            Self::Counts => ["hepta.imported-count-update-intent.v1", "cell.imported-event-count.update.v1",
                "hepta.agentd.imported-count-research-candidate.v1", "hepta.imported-count-model-update-scope.v1", "hepta.imported-count-update-admitted.v1"],
            Self::ToolState => ["hepta.conditional-tool-state-update-intent.v1", "cell.conditional-tool-state.update.v1",
                "hepta.agentd.conditional-tool-state-research-candidate.v1", "hepta.conditional-tool-state-model-update-scope.v1", "hepta.conditional-tool-state-update-admitted.v1"],
        }
    }
}
/// Private registration: construction requires the corresponding typed data.
/// Tool construction will additionally require the actual opaque frozen Dataset.
pub(crate) struct RegisteredLearningUpdateV1<'a> {
    profile: Profile,
    request: &'a [u8],
    dataset: Digest32,
    descriptor: Vec<u8>,
    parameter_scope: &'a str,
}
impl<'a> RegisteredLearningUpdateV1<'a> {
    pub(crate) fn counts(request: &'a ImportedCountRequestV1, dataset: &ImportedObservationDatasetV1) -> Result<Self> {
        if request.dataset_digest() != dataset.digest() { return Err("actual count request and Dataset differ".into()); }
        Ok(Self { profile:Profile::Counts, request:request.bytes(), dataset:dataset.digest(),
            descriptor:dataset.original_descriptor()?, parameter_scope:request.parameter_scope() })
    }
    pub(crate) fn tool_state(preview: &'a crate::policy_tool_state_update::PolicyToolStateUpdatePreviewV1<'_>) -> Result<Self> {
        if preview.dataset_digest() != Digest32::of_bytes(preview.descriptor_bytes()) {
            return Err("complete original frozen Tool Dataset bytes differ".into());
        }
        Ok(Self { profile:Profile::ToolState, request:preview.request().bytes(), dataset:preview.dataset_digest(),
            descriptor:preview.descriptor_bytes().to_vec(), parameter_scope:preview.request().parameter_scope() })
    }
}

pub(crate) struct PreparedLearningModelV1 {
    profile: Profile,
    request: Digest32,
    dataset: Digest32,
    directory: PathBuf,
    verifier: AuthorityLeaseVerifier,
    lease: AuthorityLease,
    binding: AuthorityLeaseBinding,
}
impl PreparedLearningModelV1 {
    /// Durable intent/request/Dataset precede real authority issuance. Failure
    /// retains every original record and never authorizes automatic replay.
    pub(crate) fn prepare(
        data: RegisteredLearningUpdateV1<'_>, principal: &str, now: impl Fn() -> Result<u64>,
        admin: &AuthorityLeaseRegistry, attempt: &LearningModelAttemptV1, worker_limit: Duration,
    ) -> Result<Self> {
        if !attempt.directory.is_absolute() || !(30_000..=60_000).contains(&attempt.lease_lifetime_ms)
            || u128::from(attempt.replay_budget.maximum_elapsed_micros) <= worker_limit.as_micros()
            || admin.read_lease(&attempt.model_lease_id)?.is_some() {
            return Err("unused bounded native learning update attempt required".into());
        }
        let [intent_schema, operation_class, destination_id, scope_schema, _] = data.profile.domains();
        std::fs::DirBuilder::new().mode(0o700).create(&attempt.directory)?;
        File::open(attempt.directory.parent().ok_or("learning attempt parent missing")?)?.sync_all()?;
        let request = Digest32::of_bytes(data.request);
        let intent = serde_json::to_vec(&serde_json::json!({"schema":intent_schema,"transaction_id":attempt.transaction_id.as_str(),
            "dataset_sha256":data.dataset.to_string(),"request_sha256":request.to_string(),"request_bytes":data.request.len(),
            "parameter_scope":data.parameter_scope,"model_owner":admin.owner_id(),"model_lease_id":attempt.model_lease_id,
            "native_execution_custody_of_external_sources":false,"native_dataset_v3":false,"independent_science_n":0,"adoption_status":"NO_ADOPTION"}))?;
        for (name, bytes) in [("INTENT.json", intent.as_slice()), ("REQUEST-PREVIEW.json", data.request), ("DATASET.json", data.descriptor.as_slice())] {
            crate::cell_semantic_process::write_new(&attempt.directory.join(name), bytes)?;
        }
        File::open(&attempt.directory)?.sync_all()?;
        let binding = AuthorityLeaseBinding { principal_id:principal.into(), operation_class:operation_class.into(), destination_id:destination_id.into(),
            scope_sha256:Digest32::of_bytes(&serde_json::to_vec(&serde_json::json!([scope_schema, data.parameter_scope, data.dataset.to_string()]))?).into_array(),
            payload_sha256:request.into_array() };
        let issued = now()?;
        let lease = AuthorityLease { schema_version:1, lease_id:attempt.model_lease_id.clone(),
            authority_epoch:admin.frontier()?.authority_epoch, revision:1, binding:binding.clone(),
            issued_at_unix_ms:issued, expires_at_unix_ms:issued.checked_add(attempt.lease_lifetime_ms).ok_or("ModelUpdate expiry overflow")? };
        admin.put_lease(lease.clone(), 0)?;
        crate::cell_semantic_process::write_new(&attempt.directory.join("MODEL-LEASE.json"), &serde_json::to_vec(&lease)?)?;
        File::open(&attempt.directory)?.sync_all()?;
        Ok(Self { profile:data.profile, request, dataset:data.dataset, directory:attempt.directory.clone(),
            verifier:admin.verifier(), lease, binding })
    }
    pub(crate) fn lease(&self) -> &AuthorityLease { &self.lease }
    pub(crate) fn verify(&self) -> Result<()> {
        self.verifier.verify_use(&self.lease.lease_id, 1, &self.binding)?;
        Ok(())
    }
    pub(crate) fn check(&self, source_current: &impl Fn() -> Result<()>) -> Result<()> {
        source_current()?; self.verify()
    }
    pub(crate) fn admit(&self, source_current: &impl Fn() -> Result<()>) -> Result<Vec<u8>> {
        self.check(source_current)?;
        let token = self.verifier.verify_use(&self.lease.lease_id, 1, &self.binding)?;
        let [_, _, _, _, schema] = self.profile.domains();
        let (admitted, _) = dispatch_authority_lease_with_witness(&self.verifier, token, &self.binding, |witness| -> Result<Vec<u8>> {
            let admitted = serde_json::to_vec(&serde_json::json!({"schema":schema,
                "request_sha256":self.request.to_string(),"dataset_sha256":self.dataset.to_string(),
                "model_lease_sha256":Digest32::of_bytes(&serde_json::to_vec(&self.lease)?).to_string(),"verified_dispatch_witness":witness,
                "unknown_until_original_terminal":true,"adoption_status":"NO_ADOPTION"}))?;
            crate::cell_semantic_process::write_new(&self.directory.join("ADMITTED.json"), &admitted)?;
            File::open(&self.directory)?.sync_all()?;
            Ok(admitted)
        })?;
        admitted
    }
}
