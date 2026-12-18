//! Only local qualification keys/consent. No fixture is a production issuer.
use super::*;
use crate::CognitiveStore;
use crate::FederationConsumerAccess;
use crate::MemoryDraft;
use crate::ProductionAuthorityLease;
use crate::ProductionAuthorityToken;
use crate::ProductionAuthorityVerifier;
use crate::SharedExperiencePurposeV1;
use crate::cognitive_test_support::agent_id;
use crate::cognitive_test_support::layout;
use crate::cognitive_test_support::memory_revision;
use crate::cognitive_test_support::source;
use crate::cognitive_test_support::workspace;
use codex_hepta_contracts::AgentId;
use codex_hepta_contracts::FinalUseGrant;
use codex_hepta_contracts::FinalUseRevocations;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;
use sha2::Digest;
use std::collections::BTreeSet;

pub(super) struct Fixture {
    pub(super) temp: tempfile::TempDir,
    pub(super) store: CognitiveStore,
    pub(super) writer: Option<Arc<ProductionDurableWriter>>,
    pub(super) final_use: Option<FinalUseAuthority>,
    pub(super) issuer: SigningKey,
    pub(super) request: SharedExperienceGrantV1,
    pub(super) access: CognitiveAccess,
}

fn authority(owner: AgentId, generation: u64) -> ProductionAuthorityLease {
    let now = super::super::super::now_unix_seconds().unwrap();
    ProductionAuthorityLease::from_verified_parts(
        owner,
        Sha256Digest::for_bytes(format!("fixture writer grant {generation}").as_bytes()),
        1,
        generation,
        now + 3600,
        ProductionAuthorityToken::from_verified_bytes(
            format!("fixture writer token {generation}").into_bytes(),
        )
        .unwrap(),
    )
    .unwrap()
}

async fn open_writer(store: CognitiveStore, generation: u64) -> Arc<ProductionDurableWriter> {
    let authority = authority(store.owner_agent_id().clone(), generation);
    open_bound_writer(store, authority, generation).await
}

#[cfg(test)]
async fn open_bound_writer(
    store: CognitiveStore,
    authority: ProductionAuthorityLease,
    generation: u64,
) -> Arc<ProductionDurableWriter> {
    let expected = authority.clone();
    let verifier: Arc<dyn ProductionAuthorityVerifier> = Arc::new(
        move |candidate: &ProductionAuthorityLease, owner: &AgentId| {
            if candidate == &expected && owner == &expected.agent_id {
                Ok(())
            } else {
                Err("fixture actual owner mismatch".into())
            }
        },
    );
    Arc::new(
        ProductionDurableWriter::open_with_live_verifier(
            store,
            authority,
            verifier,
            "replay-operation-lease",
            generation,
        )
        .await
        .unwrap(),
    )
}

#[cfg(test)]
fn final_use(temp: &tempfile::TempDir, issuer: &SigningKey) -> FinalUseAuthority {
    use std::os::unix::fs::PermissionsExt;
    let path = temp.path().join("fixture-final-use");
    std::fs::create_dir_all(&path).unwrap();
    std::fs::set_permissions(&path, std::fs::Permissions::from_mode(0o700)).unwrap();
    FinalUseAuthority::open_state_dir(
        &path,
        "fixture-replay-issuer".into(),
        issuer.verifying_key().to_bytes(),
        FinalUseRevocations {
            authority_epoch: 1,
            revision: 1,
            revoked_grant_ids: BTreeSet::new(),
        },
    )
    .unwrap()
}

impl Fixture {
    pub(super) async fn new(owner_suffix: u8) -> Self {
        let temp = tempfile::tempdir().unwrap();
        let owner = agent_id(owner_suffix);
        let store = CognitiveStore::open(&layout(&temp, &owner)).await.unwrap();
        let access = CognitiveAccess::agent_private(owner);
        let citation = store
            .append_source(
                &access,
                &source(
                    CognitiveScope::AgentPrivate,
                    "replay-original-event",
                    "actual fixture observation",
                ),
            )
            .await
            .unwrap();
        let memory = store
            .remember_memory(
                &access,
                &MemoryDraft {
                    stable_key: "replay-fixture".into(),
                    revision: memory_revision(
                        CognitiveScope::AgentPrivate,
                        "verified fixture material",
                        citation,
                    ),
                },
            )
            .await
            .unwrap();
        let request = SharedExperienceGrantV1 {
            memory_id: memory.id.memory_id,
            memory_revision: 1,
            consumer: FederationConsumerAccess::new(
                agent_id(211),
                workspace("actual fixture consumer workspace"),
            ),
            purpose: SharedExperiencePurposeV1::Replay {
                parameter_scope: "fixture.action-only.fixed-parent".into(),
                artifact_consumer: agent_id(212),
            },
            expires_at_unix_seconds: super::super::super::now_unix_seconds().unwrap() as i64 + 600,
        };
        let issuer = SigningKey::from_bytes(&[77; 32]);
        let final_use = final_use(&temp, &issuer);
        let writer = open_writer(store.clone(), 1).await;
        Self {
            temp,
            store,
            writer: Some(writer),
            final_use: Some(final_use),
            issuer,
            request,
            access,
        }
    }

    pub(super) fn capability(&self) -> ProductionReplayGrantCapability {
        self.writer
            .as_ref()
            .unwrap()
            .replay_grant_capability(self.final_use.as_ref().unwrap().clone())
            .unwrap()
    }

    pub(super) fn signed(&self, binding: &FinalUseBinding, id: &str) -> SignedFinalUseGrant {
        let now = std::time::SystemTime::now()
            .duration_since(std::time::UNIX_EPOCH)
            .unwrap()
            .as_millis() as u64;
        let grant = FinalUseGrant {
            schema_version: 1,
            signer_id: "fixture-replay-issuer".into(),
            authority_epoch: 1,
            grant_id: id.into(),
            nonce: sha2::Sha256::digest(id.as_bytes()).into(),
            binding: binding.clone(),
            not_before_unix_ms: now - 1000,
            expires_at_unix_ms: now + 30000,
        };
        let signature = self
            .issuer
            .sign(&grant.signing_bytes().unwrap())
            .to_bytes()
            .to_vec();
        SignedFinalUseGrant { grant, signature }
    }

    /// Release the real old fence, close/reopen SQLite and FinalUse state, then
    /// acquire the actual successor writer. Not a production rollback-oracle test.
    pub(super) async fn handoff(&mut self) {
        let previous = self.writer.take().unwrap();
        let generation = previous.generation() + 1;
        let owner = previous.owner_agent_id().clone();
        previous.release().await.unwrap();
        drop(previous);
        self.reopen_bound(authority(owner, generation), generation)
            .await;
    }

    /// Pending work forbids release. A process restart reopens the unchanged
    /// active authority/generation; it does not invent a terminal owner fence.
    pub(super) async fn restart_pending(&mut self) {
        let previous = self.writer.take().unwrap();
        let generation = previous.generation();
        let authority = previous.authority().clone();
        drop(previous);
        self.reopen_bound(authority, generation).await;
    }

    async fn reopen_bound(&mut self, authority: ProductionAuthorityLease, generation: u64) {
        drop(self.final_use.take());
        self.store.pool.close().await;
        self.store = CognitiveStore::open(&layout(&self.temp, &authority.agent_id))
            .await
            .unwrap();
        self.writer = Some(open_bound_writer(self.store.clone(), authority, generation).await);
        self.final_use = Some(final_use(&self.temp, &self.issuer));
    }
}

pub(super) fn new_ticket(preparation: ReplayGrantPreparationV1) -> PreparedReplayGrantV1 {
    match preparation {
        ReplayGrantPreparationV1::New(ticket) => ticket,
        ReplayGrantPreparationV1::Existing(_) => panic!("expected first preparation"),
    }
}
