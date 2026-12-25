//! Synthetic independent credentials, real owner files and the normal daemon queue.
//! No model, socket dispatcher, payment or final-use request is exercised.

use std::fs::File;
use std::fs::OpenOptions;
use std::path::Path;
use std::sync::Arc;
use std::sync::Mutex;

use codex_hepta_contracts::AgentId;
use codex_hepta_fleet::AgentLifecycle;
use codex_hepta_fleet::AgentManifest;
use codex_hepta_fleet::FleetRegistry;
use codex_hepta_fleet::ResourceBudget;
use codex_hepta_fleet::WorkspaceBinding;
use codex_hepta_intelligence::OutcomeCreditClosureRequestV2;
use codex_hepta_intelligence::OutcomeCreditHistoryReceiptV1;
use codex_hepta_learning_ledger::*;
use codex_hepta_memory::CognitiveStore;
use codex_hepta_memory::FederationConsumerAccess;
use codex_hepta_paths::HeptaFleetRoot;
use codex_hepta_types::Digest32;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;
use tokio::task::JoinHandle;
use tokio_util::sync::CancellationToken;

use crate::AgentdConfig;
use crate::AgentdIdentity;
use crate::AgentdIntuitionPolicyHostV1;
use crate::AgentdIntuitionPolicyPinsV2;
use crate::AgentdSharedReplayHostV1;
use crate::AgentdState;
use crate::IntuitionPolicyLearningSink;
use crate::SharedTerminalRuntimeBootstrapV1;
use crate::SharedTerminalRuntimeHandleV1;
use crate::SharedTerminalRuntimeReplyV1 as Reply;
use crate::SharedTerminalRuntimeRequestV1 as Request;

use super::super::support::artifact_owner;
use super::super::support::digest;
use super::super::support::id;

#[derive(Clone, Copy)]
pub(super) enum WitnessAccess {
    Writable,
    #[cfg(unix)]
    ReadOnly,
}

pub(super) struct DurableCase {
    pub root: tempfile::TempDir,
    pub identity: AgentdIdentity,
    pub registry: FleetRegistry,
    pub created_at: u64,
    pub principals: Vec<AuthenticatedPrincipalV1>,
    keys: [SigningKey; 3],
    initial_config: Mutex<Option<AgentdConfig>>,
}

impl DurableCase {
    pub fn new() -> Self {
        let root = tempfile::tempdir().expect("durable credit root");
        let canonical = root.path().canonicalize().expect("canonical root");
        let fleet_path = canonical.join("fleet");
        let fleet = HeptaFleetRoot::parse(fleet_path.clone()).expect("fleet path");
        let registry = FleetRegistry::initialize(fleet.clone()).expect("Fleet store");
        let source_workspace = canonical.join("source-workspace");
        std::fs::create_dir(&source_workspace).expect("source workspace");
        let source_id = AgentId::parse("00000000-0000-4000-8000-000000000051").expect("source");
        registry
            .register(
                AgentManifest::new(
                    source_id,
                    WorkspaceBinding::new(&source_workspace, &fleet)
                        .expect("independent source workspace binding"),
                    ResourceBudget::local_default(),
                )
                .expect("source manifest"),
            )
            .expect("register Memory source before creating its store");
        let workspace = canonical.join("workspace");
        std::fs::create_dir(&workspace).expect("workspace");
        let agent_id = AgentId::parse("00000000-0000-4000-8000-000000000052").expect("agent");
        let record = registry
            .register(
                AgentManifest::new(
                    agent_id.clone(),
                    WorkspaceBinding::new(&workspace, &fleet).expect("workspace binding"),
                    ResourceBudget::local_default(),
                )
                .expect("manifest"),
            )
            .expect("register");
        let starting = registry
            .compare_and_transition(
                &agent_id,
                record.lifecycle.generation,
                AgentLifecycle::Starting,
            )
            .expect("starting");
        let config = AgentdConfig::load(
            fleet_path,
            agent_id,
            starting.generation,
            record.layout.home_root().to_path_buf(),
            record.layout.run_root().to_path_buf(),
            record.layout.home_root().to_path_buf(),
            workspace,
        )
        .expect("normal config");
        let identity = config.identity().clone();
        let created_at = now();
        let keys = [
            SigningKey::from_bytes(&[11; 32]),
            SigningKey::from_bytes(&[22; 32]),
            SigningKey::from_bytes(&[44; 32]),
        ];
        let principals = ["generator", "observer", "allocator"]
            .iter()
            .zip(&keys)
            .map(|(name, key)| AuthenticatedPrincipalV1 {
                principal_id: id(name),
                credential_chain_digest: digest(&format!("{name}-credential")),
                signing_key_digest: Digest32::of_bytes(&key.verifying_key().to_bytes()),
                scope_digest: digest("native-scope"),
                authority_epoch: 7,
                authenticated_at: created_at - 1_000,
                expires_at: created_at + 60_000,
            })
            .collect();
        Self {
            root,
            identity,
            registry,
            created_at,
            principals,
            keys,
            initial_config: Mutex::new(Some(config)),
        }
    }

    fn trust(&self) -> ActivatedLearningTrustV1 {
        let roles = [
            LearningEvidenceRoleV1::Generator,
            LearningEvidenceRoleV1::Observer,
            LearningEvidenceRoleV1::CreditAllocator,
        ];
        let trust = LearningEvidenceTrustV1 {
            scope_digest: digest("native-scope"),
            objective_digest: digest("native-objective"),
            authority_epoch: 7,
            signers: self
                .principals
                .iter()
                .zip(&self.keys)
                .zip(roles)
                .map(|((principal, key), role)| TrustedLearningSignerV1 {
                    principal: principal.clone(),
                    controller_id: id(&format!("{}-controller", principal.principal_id)),
                    verifying_key: key.verifying_key().to_bytes(),
                    roles: vec![role],
                    revoked_at: None,
                })
                .collect(),
        };
        let root_key = SigningKey::from_bytes(&[99; 32]);
        let root = LearningTrustRootV1 {
            root_id: id("credit-runtime-root"),
            scope_digest: digest("native-scope"),
            verifying_key: root_key.verifying_key().to_bytes(),
            valid_from: self.created_at - 10_000,
            expires_at: self.created_at + 120_000,
            revoked_at: None,
        };
        let mut signed = SignedLearningTrustDistributionV1 {
            distribution: LearningTrustDistributionV1 {
                distribution_id: id("credit-runtime-distribution"),
                generation: 1,
                effective_at: self.created_at - 500,
                trust,
            },
            root_id: root.root_id.clone(),
            issued_at: self.created_at - 600,
            expires_at: self.created_at + 60_000,
            signature: [0; 64],
        };
        signed.signature = root_key
            .sign(&signed.signing_bytes().expect("distribution payload"))
            .to_bytes();
        activate_learning_trust(&root, signed, /*previous*/ None, now())
            .expect("normal current trust admission")
    }

    pub fn sign(
        &self,
        role: LearningEvidenceRoleV1,
        payload: &[u8],
        expires_at: u64,
    ) -> SignedLearningEvidenceV1 {
        let index = match role {
            LearningEvidenceRoleV1::Generator => 0,
            LearningEvidenceRoleV1::Observer => 1,
            LearningEvidenceRoleV1::CreditAllocator => 2,
            _ => panic!("unsupported fixture role"),
        };
        let mut evidence = SignedLearningEvidenceV1 {
            evidence_id: id(&format!("credit-history-{role:?}")),
            principal_id: self.principals[index].principal_id.clone(),
            role,
            trust_digest: self.trust().verifier().trust_digest(),
            scope_digest: digest("native-scope"),
            objective_digest: digest("native-objective"),
            authority_epoch: 7,
            issued_at: self.created_at - 50,
            expires_at,
            payload_digest: Digest32::of_bytes(payload),
            signature: [0; 64],
        };
        evidence.signature = self.keys[index].sign(&evidence.signing_bytes()).to_bytes();
        evidence
    }

    fn writer(&self, access: WitnessAccess) -> LedgerWriter {
        let path = self.root.path().join("learning");
        let create = !path.exists();
        if create {
            std::fs::create_dir(&path).expect("learning directory");
        }
        let file = |name: &str| {
            OpenOptions::new()
                .read(true)
                .write(true)
                .create_new(create)
                .open(path.join(name))
                .expect("owner file")
        };
        let witness = if create {
            assert!(matches!(access, WitnessAccess::Writable));
            LedgerWitnessStore::create(file("witness"), digest("credit-runtime-ledger"))
                .expect("witness create")
        } else {
            let witness_file = match access {
                WitnessAccess::Writable => file("witness"),
                #[cfg(unix)]
                WitnessAccess::ReadOnly => {
                    File::open(path.join("witness")).expect("read-only witness")
                }
            };
            LedgerWitnessStore::recover(witness_file, digest("credit-runtime-ledger"))
                .expect("witness recovery")
        };
        let ledger = if create {
            DurableLedger::create(file("ledger"), digest("credit-runtime-ledger"), 64)
                .expect("ledger create")
        } else {
            let frontier = witness.frontier().expect("original witness frontier");
            let recovery = if frontier.anchor.sequence == 0 {
                LedgerRecovery::Unacknowledged
            } else {
                LedgerRecovery::Acknowledged(frontier.anchor)
            };
            DurableLedger::recover(
                file("ledger"),
                digest("credit-runtime-ledger"),
                64,
                recovery,
            )
            .expect("same owner ledger recovery")
        };
        let directory = directory(&path);
        LedgerWriter::from_durable(ledger, witness, self.trust(), &directory, &directory)
            .expect("one normal product writer")
    }

    pub async fn start(&self, access: WitnessAccess, artifact_directory: &str) -> RuntimeCase {
        // Retain the original Starting config and its real writer lock until
        // the first owner is attached. A later launch obtains a new Fleet
        // generation; historical evidence never supplies current admission.
        let initial = self
            .initial_config
            .lock()
            .expect("initial config owner")
            .take();
        let config = if let Some(config) = initial {
            config
        } else {
            let record = self
                .registry
                .load_agent(&self.identity.agent_id)
                .expect("registered owner before restart");
            assert_eq!(record.lifecycle.lifecycle, AgentLifecycle::Stopped);
            let starting = self
                .registry
                .compare_and_transition(
                    &self.identity.agent_id,
                    record.lifecycle.generation,
                    AgentLifecycle::Starting,
                )
                .expect("next normal Starting generation");
            AgentdConfig::load(
                self.identity.fleet_root.clone(),
                self.identity.agent_id.clone(),
                starting.generation,
                self.identity.home_root.clone(),
                self.identity.run_root.clone(),
                self.identity.home_root.clone(),
                self.identity.workspace.clone(),
            )
            .expect("reopen config for the current Starting generation")
        };
        let identity = config.identity().clone();
        let learning = Arc::new(IntuitionPolicyLearningSink::new(self.writer(access)));
        let pins = AgentdIntuitionPolicyPinsV2 {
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
        };
        let host = Arc::new(
            AgentdIntuitionPolicyHostV1::new_product(
                identity.agent_id.clone(),
                identity.spawn_generation,
                Arc::new(self.trust().verifier().clone()),
                pins,
                Arc::clone(&learning),
            )
            .expect("same writer product host"),
        );
        let source_id = AgentId::parse("00000000-0000-4000-8000-000000000051").expect("source");
        let source_record = self
            .registry
            .load_agent(&source_id)
            .expect("registered Memory source");
        let source = Arc::new(
            CognitiveStore::open(&source_record.layout)
                .await
                .expect("Memory source owner"),
        );
        let consumer = Arc::new(
            CognitiveStore::open(&identity.layout)
                .await
                .expect("Memory consumer owner"),
        );
        let replay = AgentdSharedReplayHostV1::new(
            source,
            FederationConsumerAccess::new(
                identity.agent_id.clone(),
                codex_hepta_memory::workspace_binding_digest(&identity.workspace),
            ),
            "native.terminal".into(),
            identity.agent_id.clone(),
        )
        .expect("existing Replay host");
        let (bootstrap, handle) = SharedTerminalRuntimeBootstrapV1::new(
            identity.agent_id.clone(),
            identity.spawn_generation,
            replay,
            Arc::clone(&learning),
            artifact_owner(&self.root.path().join(artifact_directory), now()),
            1,
        )
        .expect("normal bounded bootstrap");
        let mut config = config
            .with_intuition_policy_host(Arc::clone(&host))
            .expect("attach policy")
            .with_shared_terminal_runtime(bootstrap)
            .expect("same Arc and identity");
        let owner = config
            .take_shared_terminal_runtime()
            .expect("sole owner transfer");
        assert!(config.take_shared_terminal_runtime().is_none());
        let state = Arc::new(
            AgentdState::new(identity.clone(), self.registry.clone(), 16)
                .expect("actual daemon state"),
        );
        state
            .intuition_policy
            .set(host)
            .map_err(|_| "duplicate owner")
            .expect("state policy");
        state
            .attach_cognitive_store(consumer)
            .expect("consumer Memory");
        state
            .mark_runtime_prerequisites_ready()
            .expect("runtime prerequisites");
        self.registry
            .compare_and_transition(
                &identity.agent_id,
                identity.spawn_generation,
                AgentLifecycle::Running,
            )
            .expect("Running only after current owners are attached");
        state
            .refresh_generation()
            .expect("current Fleet generation");
        let cancellation = CancellationToken::new();
        let task = tokio::spawn(owner.run(Arc::clone(&state), cancellation.clone()));
        RuntimeCase {
            state,
            learning,
            handle,
            cancellation,
            task,
            registry: self.registry.clone(),
            _config: config,
        }
    }
}

pub(super) struct RuntimeCase {
    pub state: Arc<AgentdState>,
    pub learning: Arc<IntuitionPolicyLearningSink>,
    pub handle: SharedTerminalRuntimeHandleV1,
    cancellation: CancellationToken,
    task: JoinHandle<Result<(), crate::AgentdError>>,
    registry: FleetRegistry,
    _config: AgentdConfig,
}

impl RuntimeCase {
    pub fn bytes(&self) -> (Vec<u8>, Vec<u8>) {
        self.learning
            .with_writer(
                codex_hepta_learning_ledger::LedgerWriter::durable_file_bytes_for_qualification,
            )
            .expect("same learning owner lock")
            .expect("same locked owner bytes")
    }

    pub fn ready(&self) {
        self.state
            .mark_app_server_ready()
            .expect("app-server readiness");
    }

    pub async fn history(
        &self,
        decision: &ProductionDecisionV2,
        evidence: &SignedLearningEvidenceV1,
        closure: &OutcomeCreditClosureRequestV2,
    ) -> Result<OutcomeCreditHistoryReceiptV1, crate::SharedTerminalRuntimeErrorV1> {
        match self
            .handle
            .call(Request::HistoricalOutcomeCredit {
                decision_predecessor: Digest32::ZERO,
                decision: Box::new(decision.clone()),
                decision_evidence: Box::new(evidence.clone()),
                closure: Box::new(closure.clone()),
            })
            .await?
        {
            Reply::HistoricalOutcomeCredit(receipt) => Ok(*receipt),
            _ => panic!("unexpected history reply"),
        }
    }

    pub async fn stop(self) {
        let agent_id = self._config.identity().agent_id.clone();
        let current = self
            .registry
            .load_agent(&agent_id)
            .expect("registered current owner at shutdown");
        assert_eq!(current.lifecycle.lifecycle, AgentLifecycle::Running);
        let draining = self
            .registry
            .compare_and_transition(
                &agent_id,
                current.lifecycle.generation,
                AgentLifecycle::Draining,
            )
            .expect("normal current-generation drain");
        self.state
            .refresh_generation()
            .expect("close admission before owner shutdown");
        self.cancellation.cancel();
        self.task
            .await
            .expect("owner join")
            .expect("owner shutdown");
        // Release the actual state, ledger/host Arcs and process writer lock
        // before the supervisor records Stopped and a later config may load.
        drop(self.state);
        drop(self.learning);
        drop(self.handle);
        drop(self._config);
        self.registry
            .compare_and_transition(&agent_id, draining.generation, AgentLifecycle::Stopped)
            .expect("Stopped after the former owner has exited");
    }
}

pub(super) fn now() -> u64 {
    crate::authbus_ingress::now_ms().expect("actual owner clock")
}

fn directory(path: &Path) -> File {
    #[cfg(windows)]
    {
        use std::os::windows::fs::OpenOptionsExt;
        OpenOptions::new()
            .read(true)
            .write(true)
            .custom_flags(0x0200_0000 | 0x0020_0000)
            .open(path)
            .expect("directory")
    }
    #[cfg(not(windows))]
    {
        File::open(path).expect("directory")
    }
}
