//! Independent fixture host configuration for the process-reopen regression.
//! No model, current owner, Memory grant or Ledger writer is serialized.

use std::fs::File;
use std::path::Path;
use std::path::PathBuf;
use std::sync::Arc;

use codex_hepta_contracts::AgentId;
use codex_hepta_fleet::AgentLifecycle;
use codex_hepta_fleet::FleetRegistry;
use codex_hepta_learning_artifacts::ArtifactPublicationReceiptV1;
use codex_hepta_learning_artifacts::RegistryHeadWitnessV1;
use codex_hepta_learning_artifacts::SignedCurrentArtifactHeadV1;
use codex_hepta_memory::CognitiveStore;
use codex_hepta_memory::FederationConsumerAccess;
use codex_hepta_paths::HeptaFleetRoot;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Generation;
use serde::Deserialize;
use serde::Serialize;
use tokio::task::JoinHandle;
use tokio_util::sync::CancellationToken;

use crate::AgentdConfig;
use crate::AgentdError;
use crate::AgentdIntuitionPolicyHostV1;
use crate::AgentdIntuitionPolicyPinsV2;
use crate::AgentdSharedReplayHostV1;
use crate::AgentdState;
use crate::CognitiveRetrievalLearningSink;
use crate::IntuitionPolicyLearningSink;
use crate::SharedTerminalRuntimeBootstrapV1;
use crate::SharedTerminalRuntimeHandleV1;
use crate::cognitive_retrieval_learning::tests::activated_trust;
use crate::intuition_policy::shared_terminal_runtime_tests::support::digest;
use crate::intuition_policy::shared_terminal_runtime_tests::support::id;
use crate::intuition_policy::shared_terminal_runtime_tests::support::owners;

use super::super::support::recover_writer;
use super::now;

/// This separate host file is written by the publishing test process from the
/// actual independently signed head, never decoded from the HRTART01 package.
#[derive(Serialize, Deserialize)]
pub(super) struct HostPins {
    pub producer_pid: u32,
    pub root: PathBuf,
    pub retrieval_root: PathBuf,
    pub source_path: PathBuf,
    pub configured_at: u64,
    pub policy_id: String,
    pub operation_id: String,
    pub snapshot: PathBuf,
    pub payload: PathBuf,
    pub floor: HostFloor,
    pub ack: HostAck,
}

#[derive(Serialize, Deserialize)]
pub(super) struct HostAck {
    operation_id: String,
    admission_digest: String,
    registry_head_digest: String,
    witness_digest: String,
    state_digest: String,
    acknowledged_at: u64,
}

impl From<&ArtifactPublicationReceiptV1> for HostAck {
    fn from(value: &ArtifactPublicationReceiptV1) -> Self {
        assert_eq!(value.authority, AuthorityPosture::DENY_ALL);
        Self {
            operation_id: value.operation_id.to_string(),
            admission_digest: value.admission_digest.to_string(),
            registry_head_digest: value.registry_head_digest.to_string(),
            witness_digest: value.witness_digest.to_string(),
            state_digest: value.state_digest.to_string(),
            acknowledged_at: value.acknowledged_at,
        }
    }
}

impl HostAck {
    pub fn receipt(&self) -> ArtifactPublicationReceiptV1 {
        ArtifactPublicationReceiptV1 {
            operation_id: id(&self.operation_id),
            admission_digest: self.admission_digest.parse().expect("original admission"),
            registry_head_digest: self
                .registry_head_digest
                .parse()
                .expect("original registry"),
            witness_digest: self.witness_digest.parse().expect("original witness"),
            state_digest: self.state_digest.parse().expect("original state"),
            acknowledged_at: self.acknowledged_at,
            authority: AuthorityPosture::DENY_ALL,
        }
    }
}

#[derive(Serialize, Deserialize)]
pub(super) struct HostFloor {
    withdrawal_scope_digest: String,
    binding: String,
    registry_id: String,
    generation: u64,
    head_digest: String,
    predecessor_head_digest: String,
    authority_epoch: u64,
    signer_id: String,
    signing_key_digest: String,
    issued_at: u64,
    expires_at: u64,
    signature: Vec<u8>,
}

impl From<&SignedCurrentArtifactHeadV1> for HostFloor {
    fn from(value: &SignedCurrentArtifactHeadV1) -> Self {
        let witness = &value.witness;
        Self {
            withdrawal_scope_digest: value.withdrawal_scope_digest.to_string(),
            binding: value.binding.to_string(),
            registry_id: witness.registry_id.to_string(),
            generation: witness.generation.get(),
            head_digest: witness.head_digest.to_string(),
            predecessor_head_digest: witness.predecessor_head_digest.to_string(),
            authority_epoch: witness.authority_epoch,
            signer_id: witness.signer_id.to_string(),
            signing_key_digest: witness.signing_key_digest.to_string(),
            issued_at: witness.issued_at,
            expires_at: witness.expires_at,
            signature: value.signature.to_vec(),
        }
    }
}

impl HostFloor {
    fn signed(&self) -> SignedCurrentArtifactHeadV1 {
        SignedCurrentArtifactHeadV1 {
            withdrawal_scope_digest: self
                .withdrawal_scope_digest
                .parse()
                .expect("original scope"),
            binding: self.binding.parse().expect("original storage"),
            witness: RegistryHeadWitnessV1 {
                registry_id: id(&self.registry_id),
                generation: Generation::new(self.generation).expect("original generation"),
                head_digest: self.head_digest.parse().expect("original head"),
                predecessor_head_digest: self
                    .predecessor_head_digest
                    .parse()
                    .expect("original predecessor"),
                authority_epoch: self.authority_epoch,
                signer_id: id(&self.signer_id),
                signing_key_digest: self.signing_key_digest.parse().expect("original signer"),
                issued_at: self.issued_at,
                expires_at: self.expires_at,
            },
            signature: self
                .signature
                .clone()
                .try_into()
                .expect("original signature"),
        }
    }
}

pub(super) enum Floor {
    Original,
    Missing,
}

pub(super) struct Running {
    pub source: Arc<CognitiveStore>,
    pub handle: SharedTerminalRuntimeHandleV1,
    pub state: Arc<AgentdState>,
    pub learning: Arc<IntuitionPolicyLearningSink>,
    pub retrieval: Arc<CognitiveRetrievalLearningSink>,
    config: AgentdConfig,
    cancellation: CancellationToken,
    task: JoinHandle<Result<(), AgentdError>>,
}

impl Running {
    pub async fn open(pins: &HostPins, floor: Floor) -> Self {
        assert_ne!(std::process::id(), pins.producer_pid);
        let fleet_path = pins.root.join("fleet");
        let registry = FleetRegistry::open_existing(
            HeptaFleetRoot::parse(fleet_path.clone()).expect("original Fleet path"),
        )
        .expect("original Fleet, without initialization");
        let agent = AgentId::parse("00000000-0000-4000-8000-000000000032").expect("consumer");
        let source_agent = AgentId::parse("00000000-0000-4000-8000-000000000031").expect("source");
        let source_record = registry
            .load_agent(&source_agent)
            .expect("original source registration");
        assert!(
            pins.source_path.is_file(),
            "do not recreate a missing source database"
        );
        let source = Arc::new(
            CognitiveStore::open(&source_record.layout)
                .await
                .expect("original source DB"),
        );
        assert_eq!(source.owner_agent_id(), &source_agent);
        assert_eq!(source.path(), pins.source_path.as_path());
        let signing =
            owners::signing_with_objective(pins.configured_at, digest("native-objective"))
                .expect("independent unchanged fixture trust");
        let learning = Arc::new(IntuitionPolicyLearningSink::new(recover_writer(
            &pins.root.join("learning"),
            "ledger",
            "witness",
            digest("native-ledger-binding"),
            signing.activated_trust.clone(),
        )));
        let retrieval = Arc::new(CognitiveRetrievalLearningSink::new(recover_writer(
            &pins.retrieval_root,
            "learning.ledger",
            "learning.witness",
            digest("retrieval-ledger-distinct-from-learning"),
            activated_trust(),
        )));
        let mut record = registry.load_agent(&agent).expect("original consumer");
        assert_eq!(record.lifecycle.lifecycle, AgentLifecycle::Running);
        for requested in [
            AgentLifecycle::Draining,
            AgentLifecycle::Stopped,
            AgentLifecycle::Starting,
        ] {
            record.lifecycle = registry
                .compare_and_transition(&agent, record.lifecycle.generation, requested)
                .expect("supervisor restart");
        }
        let generation = record.lifecycle.generation;
        let host = Arc::new(
            AgentdIntuitionPolicyHostV1::new_product(
                agent.clone(),
                generation,
                Arc::clone(&signing.verifier),
                AgentdIntuitionPolicyPinsV2 {
                    policy_profile_digest: digest("native-policy-profile"),
                    policy_digest: digest("native-policy"),
                    policy_generation: codex_hepta_intuition::PolicyGeneration::new(1)
                        .expect("policy generation"),
                    objective_class_digest: digest("native-objective-class"),
                    model_artifact_digest: digest("native-model"),
                    scorer_contract_digest: digest("native-scorer"),
                    calibration_artifact_digest: digest("native-calibration"),
                    ood_artifact_digest: digest("native-ood"),
                    risk_rule_digest: digest("native-risk-rule"),
                    rng_owner_digest: None,
                },
                Arc::clone(&learning),
            )
            .expect("fresh product host with original trust"),
        );
        let config = AgentdConfig::load(
            fleet_path,
            agent.clone(),
            generation,
            record.layout.home_root().to_path_buf(),
            record.layout.run_root().to_path_buf(),
            record.layout.home_root().to_path_buf(),
            pins.root.join("workspace"),
        )
        .expect("fresh real configuration");
        let replay = AgentdSharedReplayHostV1::new(
            Arc::clone(&source),
            FederationConsumerAccess::new(
                agent.clone(),
                codex_hepta_memory::workspace_binding_digest(&config.identity().workspace),
            ),
            "native.terminal".into(),
            agent.clone(),
        )
        .expect("current source owner");
        let floor = match floor {
            Floor::Original => Some(pins.floor.signed()),
            Floor::Missing => None,
        };
        let artifacts = owners::reopen_artifact_owner(
            &pins.root.join("artifacts"),
            pins.configured_at,
            now(),
            floor,
        )
        .expect("original artifact files and independently supplied floor");
        let (bootstrap, handle) = SharedTerminalRuntimeBootstrapV1::new(
            agent.clone(),
            generation,
            replay,
            Arc::clone(&learning),
            artifacts,
            1,
        )
        .expect("new process-local runtime");
        let bootstrap = bootstrap.with_retrieval_history();
        let mut config = config
            .with_intuition_policy_host(Arc::clone(&host))
            .expect("host")
            .with_shared_terminal_runtime(bootstrap)
            .expect("runtime");
        let owner = config
            .take_shared_terminal_runtime()
            .expect("single owner transfer");
        let identity = config.identity().clone();
        let state =
            Arc::new(AgentdState::new(identity.clone(), registry.clone(), 16).expect("new state"));
        state
            .intuition_policy
            .set(host)
            .map_err(|_| ())
            .expect("one host");
        state
            .cognitive_retrieval_learning
            .set(Arc::clone(&retrieval))
            .map_err(|_| ())
            .expect("one retrieval writer");
        state
            .attach_cognitive_store(Arc::new(
                CognitiveStore::open(&identity.layout)
                    .await
                    .expect("consumer DB"),
            ))
            .expect("consumer attachment");
        state
            .mark_runtime_prerequisites_ready()
            .expect("stores ready");
        state.mark_app_server_ready().expect("App Server ready");
        registry
            .compare_and_transition(&agent, generation, AgentLifecycle::Running)
            .expect("running");
        state.refresh_generation().expect("current generation");
        let cancellation = CancellationToken::new();
        let task = tokio::spawn(owner.run(Arc::clone(&state), cancellation.clone()));
        Self {
            source,
            handle,
            state,
            learning,
            retrieval,
            config,
            cancellation,
            task,
        }
    }

    pub async fn close(self) {
        self.cancellation.cancel();
        self.task
            .await
            .expect("join fresh actor")
            .expect("actor stopped");
        drop((
            self.handle,
            self.state,
            self.learning,
            self.retrieval,
            self.config,
            self.cancellation,
        ));
        Arc::try_unwrap(self.source)
            .unwrap_or_else(|_| panic!("all source handles dropped"))
            .close()
            .await;
    }
}

pub(super) fn write_new(path: &Path, value: &impl Serialize) {
    use std::io::Write;
    let mut file = std::fs::OpenOptions::new()
        .create_new(true)
        .write(true)
        .open(path)
        .expect("new host test file");
    file.write_all(&serde_json::to_vec(value).expect("host test JSON"))
        .expect("host test write");
    file.sync_all().expect("host test sync");
    owners::open_directory(path.parent().expect("host parent"))
        .expect("host directory")
        .sync_all()
        .expect("host parent sync");
}

pub(super) fn read_pins(path: &Path) -> HostPins {
    use std::io::Read;
    let mut file = File::open(path).expect("original independent host pins");
    assert!(file.metadata().expect("host metadata").len() <= 16 * 1024);
    let mut bytes = Vec::new();
    (&mut file)
        .take(16 * 1024 + 1)
        .read_to_end(&mut bytes)
        .expect("bounded host read");
    assert!(bytes.len() <= 16 * 1024);
    serde_json::from_slice(&bytes).expect("host pins")
}
