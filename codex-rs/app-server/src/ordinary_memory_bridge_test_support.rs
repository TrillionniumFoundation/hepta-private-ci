#![cfg(test)]

use super::*;
use codex_core::config::Config;
use codex_extension_api::ExtensionData;
use codex_extension_api::ExtensionRegistryBuilder;
use codex_extension_api::ModelProviderAttemptLease;
use codex_extension_api::ModelProviderInvocationInput;
use codex_extension_api::ModelProviderPolicyContributor;
use codex_extension_api::ModelProviderPolicyDecision;
use codex_extension_api::ModelProviderPolicyFuture;
use codex_extension_api::ModelProviderTerminal;
use codex_hepta_contracts::AgentId;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_memory::CognitiveStore;
use codex_hepta_memory::ProductionAuthorityLease;
use codex_hepta_memory::ProductionAuthorityToken;
use codex_hepta_memory::ProductionAuthorityVerifier;
use codex_hepta_memory::ProductionDurableWriter;
use codex_hepta_paths::HeptaFleetRoot;
use pretty_assertions::assert_eq;
use std::sync::atomic::AtomicUsize;
use tokio::sync::Notify;
use tokio::sync::Semaphore;

pub(super) struct Policy {
    pub(super) calls: AtomicUsize,
    pub(super) terminals: AtomicUsize,
    entered: Notify,
    pub(super) release: Semaphore,
}

impl Policy {
    pub(super) fn new() -> Arc<Self> {
        Arc::new(Self {
            calls: AtomicUsize::new(/*v*/ 0),
            terminals: AtomicUsize::new(/*v*/ 0),
            entered: Notify::new(),
            release: Semaphore::new(/*permits*/ 0),
        })
    }
    pub(super) async fn wait_terminal(&self) {
        while self.terminals.load(Ordering::SeqCst) == 0 {
            self.entered.notified().await;
        }
    }
}

struct Contributor(Arc<Policy>);
impl ModelProviderPolicyContributor for Contributor {
    fn is_active(&self, _: &ExtensionData) -> bool {
        true
    }
    fn begin<'a>(
        &'a self,
        input: ModelProviderInvocationInput<'a>,
    ) -> ModelProviderPolicyFuture<'a, ModelProviderPolicyDecision> {
        assert_eq!(
            input.transport,
            codex_extension_api::ModelProviderTransport::Http
        );
        self.0.calls.fetch_add(/*val*/ 1, Ordering::SeqCst);
        let policy = Arc::clone(&self.0);
        Box::pin(async move {
            Ok(ModelProviderPolicyDecision::Allow {
                lease: Box::new(Lease(policy)),
            })
        })
    }
}
struct Lease(Arc<Policy>);
impl ModelProviderAttemptLease for Lease {
    fn finish(self: Box<Self>, _: ModelProviderTerminal) -> ModelProviderPolicyFuture<'static, ()> {
        Box::pin(async move {
            self.0.terminals.fetch_add(/*val*/ 1, Ordering::SeqCst);
            self.0.entered.notify_one();
            let permit = self.0.release.acquire().await.map_err(|_| {
                codex_extension_api::ModelProviderPolicyError::new(
                    "fixture_closed",
                    "fixture terminal gate closed",
                )
            })?;
            permit.forget();
            Ok(())
        })
    }
}

pub(super) fn extensions(
    policy: Arc<Policy>,
) -> Arc<codex_extension_api::ExtensionRegistry<Config>> {
    let mut builder = ExtensionRegistryBuilder::<Config>::new();
    builder.model_provider_policy_contributor(Arc::new(Contributor(policy)));
    Arc::new(builder.build())
}

struct Verifier(Arc<AtomicBool>);
impl ProductionAuthorityVerifier for Verifier {
    fn verify(&self, _: &ProductionAuthorityLease, _: &AgentId) -> Result<(), String> {
        if self.0.load(Ordering::SeqCst) {
            Err("authored fixture grant revoked".into())
        } else {
            Ok(())
        }
    }
}

pub(super) struct WriterFixture {
    pub(super) writer: Arc<ProductionDurableWriter>,
    pub(super) reader: CognitiveStore,
    pub(super) revoked: Arc<AtomicBool>,
    pub(super) authority: ProductionAuthorityLease,
    pub(super) verifier: Arc<dyn ProductionAuthorityVerifier>,
    pub(super) fleet: HeptaFleetRoot,
}

pub(super) async fn writer_fixture(temp: &tempfile::TempDir) -> anyhow::Result<WriterFixture> {
    let owner = AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12").unwrap();
    let path = temp.path().join("fleet");
    #[cfg(not(windows))]
    std::fs::create_dir_all(&path)?;
    #[cfg(windows)]
    drop(codex_utils_path::create_private_state_directory(&path)?);
    let fleet = HeptaFleetRoot::parse(path.canonicalize()?).unwrap();
    let reader = CognitiveStore::open(&fleet.layout().agent(&owner)).await?;
    let store = CognitiveStore::open(&fleet.layout().agent(&owner)).await?;
    let revoked = Arc::new(AtomicBool::new(/*v*/ false));
    let verifier: Arc<dyn ProductionAuthorityVerifier> = Arc::new(Verifier(Arc::clone(&revoked)));
    let lease_expires_at_unix_seconds = std::time::SystemTime::now()
        .duration_since(std::time::UNIX_EPOCH)?
        .as_secs()
        .checked_add(/*rhs*/ 3600)
        .ok_or_else(|| anyhow::anyhow!("authored fixture authority expiry overflow"))?;
    let authority = ProductionAuthorityLease::from_verified_parts(
        owner,
        Sha256Digest::for_bytes(b"authored test grant"),
        /*authority_epoch*/ 7,
        /*owner_epoch*/ 9,
        lease_expires_at_unix_seconds,
        ProductionAuthorityToken::from_verified_bytes(b"authored fixture token".to_vec()).unwrap(),
    )
    .unwrap();
    let writer = Arc::new(
        ProductionDurableWriter::open_with_live_verifier(
            store,
            authority.clone(),
            Arc::clone(&verifier),
            "ordinary-bridge-lease",
            /*generation*/ 1,
        )
        .await?,
    );
    Ok(WriterFixture {
        writer,
        reader,
        revoked,
        authority,
        verifier,
        fleet,
    })
}

pub(super) fn host(writer: &Arc<ProductionDurableWriter>) -> Arc<OrdinaryMemoryHostV1> {
    Arc::new(OrdinaryMemoryHostV1::new(Arc::new(
        writer.cognitive_mutation_capability().unwrap(),
    )))
}

pub(super) fn final_answer(id: &str, text: &str) -> serde_json::Value {
    let mut event = core_test_support::responses::ev_assistant_message(id, text);
    event["item"]["phase"] = serde_json::json!("final_answer");
    event
}
