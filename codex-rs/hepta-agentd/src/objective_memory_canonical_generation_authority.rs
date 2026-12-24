//! Explicit fixture label facts, issued by the real durable authority writer.
//! The frontier store is a test service; time and every lease use original APIs.

use std::sync::Arc;
use std::sync::Mutex;
use std::time::SystemTime;
use std::time::UNIX_EPOCH;

use anyhow::Result;
use codex_hepta_contracts::AuthorityFrontierStore;
use codex_hepta_contracts::AuthorityTrustError;
use codex_hepta_contracts::authority_lease::AuthorityLeaseFrontier;
use codex_hepta_contracts::authority_lease::AuthorityLeaseRegistry;
use codex_hepta_contracts::authority_lease::AuthorityLeaseScopeSnapshotV1;
use codex_hepta_contracts::authority_lease::AuthorityLeaseScopeV1;
use codex_hepta_learning_ledger::RunStartRecordV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use crate::AgentdInitialMemorySourceV1;
use crate::AgentdMemoryClassificationBindingV1;
use crate::AgentdMemoryClassificationOwnerV1;
use crate::AgentdMemoryClassificationRecordV1;
use crate::AgentdMemoryClassificationV1;
use crate::AgentdOwnedMemoryCandidatesV1;
use crate::issue_memory_classification_record_v1;

struct Frontier(Mutex<AuthorityLeaseFrontier>);
impl AuthorityFrontierStore<AuthorityLeaseFrontier> for Frontier {
    fn load(&self, _: &str) -> Result<AuthorityLeaseFrontier, AuthorityTrustError> {
        self.0
            .lock()
            .map(|value| *value)
            .map_err(|_| AuthorityTrustError::Unavailable)
    }
    fn compare_and_set(
        &self,
        _: &str,
        expected: &AuthorityLeaseFrontier,
        next: &AuthorityLeaseFrontier,
    ) -> Result<(), AuthorityTrustError> {
        let mut value = self
            .0
            .lock()
            .map_err(|_| AuthorityTrustError::Unavailable)?;
        if *value != *expected {
            return Err(AuthorityTrustError::Conflict);
        }
        *value = *next;
        Ok(())
    }
}

pub(super) struct ClassificationFixture {
    pub(super) registry: Arc<AuthorityLeaseRegistry>,
    pub(super) owner: Arc<AgentdMemoryClassificationOwnerV1>,
    pub(super) records: Vec<AgentdMemoryClassificationRecordV1>,
    scope: Digest32,
    domain: Digest32,
    _directory: tempfile::TempDir,
}

impl ClassificationFixture {
    pub(super) fn new(
        source: &AgentdInitialMemorySourceV1,
        memory: &AgentdOwnedMemoryCandidatesV1,
        run: &RunStartRecordV1,
        scope: Digest32,
        domain: Digest32,
        secret: bool,
    ) -> Result<Self> {
        let principal = source.require_admission_memory(memory)?;
        let epoch = run.snapshot.authority_epoch;
        let directory = tempfile::tempdir()?;
        let frontier = Arc::new(Frontier(Mutex::new(
            AuthorityLeaseFrontier::for_empty_epoch(epoch)?,
        )));
        let registry = Arc::new(AuthorityLeaseRegistry::open_state_dir_with_frontier_store(
            &directory.path().join("authority"),
            "canonical-memory-qualification".into(),
            frontier,
        )?);
        let now = u64::try_from(SystemTime::now().duration_since(UNIX_EPOCH)?.as_millis())?;
        let expiry = now
            .checked_add(30_000)
            .ok_or_else(|| anyhow::anyhow!("clock overflow"))?
            .min(run.authentication.expires_at_ms)
            .min(run.admission.deadline_unix_micros / 1_000);
        anyhow::ensure!(expiry > now, "the original signed publication expired");
        let policy = Digest32::of_bytes(b"qualification.explicit-known-two-record-labels.v1");
        anyhow::ensure!(
            memory.observation().candidates.len() == 2,
            "original two fixture rows"
        );
        let mut records = Vec::new();
        for (index, item) in memory.observation().candidates.iter().enumerate() {
            anyhow::ensure!(
                matches!(
                    item.content.as_str(),
                    "lemon canonical first source"
                        | "lemon canonical actual body: \"猫\"\\reference"
                ),
                "only the explicitly authored qualification texts have labels"
            );
            let content = Digest32::of_bytes(item.content.as_bytes());
            anyhow::ensure!(
                content.to_string() == item.content_sha256,
                "actual stored content pin"
            );
            let mut evidence = b"qualification.explicit-content-label.v1\0".to_vec();
            evidence.extend_from_slice(item.memory_id.as_str().as_bytes());
            evidence.extend_from_slice(&item.revision.to_le_bytes());
            evidence.extend_from_slice(content.as_array());
            evidence.push(u8::from(secret && index == 0));
            let record = AgentdMemoryClassificationRecordV1::new(
                StableId::new(format!(
                    "classification:{}:{}",
                    run.snapshot.run_id, item.memory_id
                ))?,
                AgentdMemoryClassificationBindingV1 {
                    memory_id: StableId::new(item.memory_id.as_str())?,
                    memory_revision: item.revision,
                    content_digest: content,
                    principal: principal.clone(),
                    scope_digest: scope,
                    authority_domain_digest: domain,
                    policy_digest: policy,
                    evidence_digest: Digest32::of_bytes(&evidence),
                    classification: if secret && index == 0 {
                        AgentdMemoryClassificationV1::ContainsSecret
                    } else {
                        AgentdMemoryClassificationV1::ContextEligible
                    },
                },
                now,
                expiry,
            )?;
            issue_memory_classification_record_v1(&registry, epoch, &record)?;
            records.push(record);
        }
        let owner = AgentdMemoryClassificationOwnerV1::pin(
            &registry,
            principal,
            epoch,
            scope,
            domain,
            policy,
            records.clone(),
        )?;
        Ok(Self {
            registry,
            owner,
            records,
            scope,
            domain,
            _directory: directory,
        })
    }

    pub(super) fn context_cut(&self) -> Result<AuthorityLeaseScopeSnapshotV1> {
        Ok(self
            .registry
            .verifier()
            .read_scope_snapshot(&AuthorityLeaseScopeV1 {
                operation_class: "context-admission-v2".into(),
                destination_id: self.domain.to_string(),
                scope_sha256: *self.scope.as_array(),
            })?)
    }
}
