// Same controlled owner, adapted only to this integration module.
//! Controlled qualification owner only. Never a production or user grant.
use super::source_fixture::id;
use super::source_fixture::Fixture;
use super::*;
use codex_hepta_neuron::CellHeadTrainingAuthorizationReadbackV1 as Auth;
use codex_hepta_neuron::CellHeadTrainingErrorV1 as E;
use codex_hepta_types::Digest32;
use serde::Deserialize;
use serde::Serialize;
use std::fs;
use std::path::PathBuf;
use std::sync::atomic::AtomicU64;
use std::sync::atomic::Ordering;
use std::sync::Arc;

#[derive(Serialize, Deserialize)]
pub(super) struct Policy {
    pub use_digest: [u8; 32],
    pub source_revision: u64,
    pub model_revision: u64,
    pub source_enabled: bool,
    pub model_enabled: bool,
    pub expires_at: u64,
}
pub(super) struct ControlledQualificationAuthority {
    path: PathBuf,
    clock: Arc<AtomicU64>,
    owners: TemporalCreditOwnerBindingV1,
    original: FrozenScalarCreditMaterialV1,
    approved_use: Option<Digest32>,
    pub source_reads: u32,
    pub model_reads: u32,
    pub consumer_entries: u32,
}
impl ControlledQualificationAuthority {
    pub fn unissued(
        path: PathBuf,
        clock: Arc<AtomicU64>,
        owners: &TemporalCreditOwnerBindingV1,
        material: &FrozenScalarCreditMaterialV1,
        f: &Fixture,
    ) -> Self {
        // This administrator owns the controlled creator's actual rows and
        // product-published artifact, not a digest submitted as permission.
        let input = material.borrowed_inputs();
        let operation = f.operation();
        assert_eq!(input.rows, f.rows);
        assert_eq!(input.source_payload, f.payload);
        assert_eq!(input.scope, &f.scope);
        assert_eq!(input.contract, operation.contract);
        assert_eq!(input.parameter, operation.parameter);
        assert_eq!(
            input.base_bundle_digest,
            f.bundles.current().unwrap().bundle_digest
        );
        assert_eq!(
            material.source_receipt().bundle_owner_head,
            f.bundles.head_digest()
        );
        assert_eq!(
            material.source_receipt().source_head_digest,
            f.head.head_digest()
        );
        assert_eq!(
            material.source_receipt().source_manifest_digest,
            f.head_manifest.manifest_digest
        );
        assert_eq!(owners.source_owner_id, id("controlled.rows.owner"));
        assert_eq!(owners.update_owner_id, id("controlled.model.owner"));
        Self {
            path,
            clock,
            owners: owners.clone(),
            original: material.clone(),
            approved_use: None,
            source_reads: 0,
            model_reads: 0,
            consumer_entries: 0,
        }
    }
    pub fn issue(&mut self, preview: &TemporalCreditPreviewV1) {
        assert_eq!(preview.owners(), &self.owners);
        assert_eq!(preview.material(), &self.original);
        let policy = Policy {
            use_digest: preview.digest().into_array(),
            source_revision: 1,
            model_revision: 1,
            source_enabled: true,
            model_enabled: true,
            expires_at: 10_000,
        };
        write_policy(&self.path, &policy);
        self.approved_use = Some(preview.digest());
    }
    fn observe(&mut self, usage: &TemporalCreditUseV1<'_>, source: bool) -> Result<Auth, E> {
        if source {
            self.source_reads += 1;
        } else {
            self.model_reads += 1;
        }
        if usage.owners() != &self.owners
            || usage.material() != &self.original
            || self.approved_use != Some(usage.digest())
        {
            return Err(E::AuthorizationUnavailable);
        }
        let bytes = fs::read(&self.path).map_err(|_| E::AuthorizationUnavailable)?;
        let policy: Policy =
            serde_json::from_slice(&bytes).map_err(|_| E::AuthorizationUnavailable)?;
        if policy.use_digest != usage.digest().into_array()
            || self.clock.load(Ordering::SeqCst) >= policy.expires_at
        {
            return Err(E::AuthorizationUnavailable);
        }
        let (enabled, revision, owner, authorization, frontier) = if source {
            (
                policy.source_enabled,
                policy.source_revision,
                &self.owners.source_owner_id,
                &self.owners.source_authorization_id,
                usage.material().request().source_frontier,
            )
        } else {
            (
                policy.model_enabled,
                policy.model_revision,
                &self.owners.update_owner_id,
                &self.owners.update_authorization_id,
                usage.material().source_receipt().source_head_digest,
            )
        };
        if !enabled {
            return Err(if source {
                E::SourceUseDenied
            } else {
                E::ModelUpdateDenied
            });
        }
        let authorization_digest = Digest32::of_parts(&[
            b"controlled.role.policy.v1",
            owner.as_str().as_bytes(),
            authorization.as_str().as_bytes(),
            &revision.to_be_bytes(),
            &policy.expires_at.to_be_bytes(),
            usage.digest().as_array(),
        ]);
        Ok(Auth {
            owner_id: owner.clone(),
            authorization_id: authorization.clone(),
            revision,
            current_frontier: frontier,
            authorization_digest,
            use_digest: usage.digest(),
        })
    }
}
impl TemporalCreditAuthorizationOwnerV1 for ControlledQualificationAuthority {
    fn read_source_use(&mut self, usage: &TemporalCreditUseV1<'_>) -> Result<Auth, E> {
        self.observe(usage, true)
    }
    fn read_model_update(&mut self, usage: &TemporalCreditUseV1<'_>) -> Result<Auth, E> {
        self.observe(usage, false)
    }
    fn with_model_update<T>(
        &mut self,
        usage: &TemporalCreditUseV1<'_>,
        consume: impl FnOnce(Auth) -> Result<T, TemporalCreditTrainingErrorV1>,
    ) -> Result<T, TemporalCreditTrainingErrorV1> {
        let current = self.observe(usage, false)?;
        self.consumer_entries += 1;
        consume(current)
    }
}
pub(super) fn write_policy(path: &PathBuf, policy: &Policy) {
    use std::io::Write;
    let mut file = fs::OpenOptions::new()
        .write(true)
        .create(true)
        .truncate(true)
        .open(path)
        .unwrap();
    file.write_all(&serde_json::to_vec(policy).unwrap())
        .unwrap();
    file.sync_all().unwrap();
    fs::File::open(path.parent().unwrap())
        .unwrap()
        .sync_all()
        .unwrap();
}
pub(super) fn revoke(path: &PathBuf, source: bool) {
    let mut policy: Policy = serde_json::from_slice(&fs::read(path).unwrap()).unwrap();
    if source {
        policy.source_revision += 1;
        policy.source_enabled = false;
    } else {
        policy.model_revision += 1;
        policy.model_enabled = false;
    }
    write_policy(path, &policy);
}
