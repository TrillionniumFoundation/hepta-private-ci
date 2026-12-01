//! Synthetic test credentials, actual durable owners and Fleet/Memory stores.

use std::fs::File;
use std::fs::OpenOptions;
use std::path::Path;
use std::sync::Arc;

use codex_hepta_contracts::AgentId;
use codex_hepta_fleet::AgentLifecycle;
use codex_hepta_fleet::AgentManifest;
use codex_hepta_fleet::FleetRegistry;
use codex_hepta_fleet::ResourceBudget;
use codex_hepta_fleet::WorkspaceBinding;
use codex_hepta_learning_artifacts::*;
use codex_hepta_learning_ledger::*;
use codex_hepta_memory::CognitiveStore;
use codex_hepta_memory::FederationConsumerAccess;
use codex_hepta_paths::HeptaFleetRoot;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::ProbabilityQ32;
use codex_hepta_types::StableId;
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
use crate::shared_terminal_runtime::SharedTerminalRuntimeOwnerV1;

pub(crate) fn id(value: &str) -> StableId {
    StableId::new(value).expect("test stable ID")
}

pub(crate) fn digest(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}

pub(crate) enum WitnessMode {
    Writable,
    ReadOnly,
}

pub(super) struct Signing {
    pub now: u64,
    pub verifier: Arc<LearningEvidenceVerifierV1>,
    pub principals: Vec<AuthenticatedPrincipalV1>,
    keys: [SigningKey; 3],
}

impl Signing {
    pub fn sign(&self, role: LearningEvidenceRoleV1, payload: &[u8]) -> SignedLearningEvidenceV1 {
        self.sign_until(role, payload, self.now + 30_000)
    }

    pub fn sign_until(
        &self,
        role: LearningEvidenceRoleV1,
        payload: &[u8],
        expires_at: u64,
    ) -> SignedLearningEvidenceV1 {
        let index = match role {
            LearningEvidenceRoleV1::Generator => 0,
            LearningEvidenceRoleV1::Observer => 1,
            LearningEvidenceRoleV1::Evaluator => 2,
            _ => panic!("unsupported test role"),
        };
        let principal = &self.principals[index];
        let mut evidence = SignedLearningEvidenceV1 {
            evidence_id: id(&format!("native-evidence-{role:?}")),
            principal_id: principal.principal_id.clone(),
            role,
            trust_digest: self.verifier.trust_digest(),
            scope_digest: principal.scope_digest,
            objective_digest: self.verifier.objective_digest(),
            authority_epoch: principal.authority_epoch,
            issued_at: self.now - 50,
            expires_at,
            payload_digest: Digest32::of_bytes(payload),
            signature: [0; 64],
        };
        evidence.signature = self.keys[index].sign(&evidence.signing_bytes()).to_bytes();
        evidence
    }
}

pub(super) fn open_directory(path: &Path) -> File {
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

pub(super) fn learning(
    path: &Path,
    mode: WitnessMode,
    now: u64,
) -> (Arc<IntuitionPolicyLearningSink>, Signing) {
    std::fs::create_dir(path).expect("ledger directory");
    let keys = [
        SigningKey::from_bytes(&[11; 32]),
        SigningKey::from_bytes(&[22; 32]),
        SigningKey::from_bytes(&[33; 32]),
    ];
    let names = ["generator", "observer", "evaluator"];
    let roles = [
        LearningEvidenceRoleV1::Generator,
        LearningEvidenceRoleV1::Observer,
        LearningEvidenceRoleV1::Evaluator,
    ];
    let principals: Vec<_> = names
        .iter()
        .zip(&keys)
        .map(|(name, key)| AuthenticatedPrincipalV1 {
            principal_id: id(name),
            credential_chain_digest: digest(&format!("{name}-credential")),
            signing_key_digest: Digest32::of_bytes(&key.verifying_key().to_bytes()),
            scope_digest: digest("native-scope"),
            authority_epoch: 7,
            authenticated_at: now - 1_000,
            expires_at: now + 60_000,
        })
        .collect();
    let trust = LearningEvidenceTrustV1 {
        scope_digest: digest("native-scope"),
        objective_digest: digest("native-objective"),
        authority_epoch: 7,
        signers: principals
            .iter()
            .zip(&keys)
            .zip(roles)
            .map(|((principal, key), role)| TrustedLearningSignerV1 {
                principal: principal.clone(),
                controller_id: id(&format!("{}-controller", principal.principal_id.as_str())),
                verifying_key: key.verifying_key().to_bytes(),
                roles: vec![role],
                revoked_at: None,
            })
            .collect(),
    };
    let root_key = SigningKey::from_bytes(&[99; 32]);
    let root = LearningTrustRootV1 {
        root_id: id("native-learning-root"),
        scope_digest: digest("native-scope"),
        verifying_key: root_key.verifying_key().to_bytes(),
        valid_from: now - 10_000,
        expires_at: now + 120_000,
        revoked_at: None,
    };
    let mut distribution = SignedLearningTrustDistributionV1 {
        distribution: LearningTrustDistributionV1 {
            distribution_id: id("native-learning-distribution"),
            generation: 1,
            effective_at: now - 500,
            trust,
        },
        root_id: root.root_id.clone(),
        issued_at: now - 600,
        expires_at: now + 60_000,
        signature: [0; 64],
    };
    distribution.signature = root_key
        .sign(&distribution.signing_bytes().expect("distribution"))
        .to_bytes();
    let activated =
        activate_learning_trust(&root, distribution, None, now).expect("activated trust");
    let verifier = Arc::new(activated.verifier().clone());
    let create = |name: &str| {
        OpenOptions::new()
            .create_new(true)
            .read(true)
            .write(true)
            .open(path.join(name))
            .expect("owned file")
    };
    let binding = digest("native-ledger-binding");
    let ledger = DurableLedger::create(create("ledger"), binding, 64).expect("ledger");
    let writable = LedgerWitnessStore::create(create("witness"), binding).expect("witness");
    let witness = match mode {
        WitnessMode::Writable => writable,
        WitnessMode::ReadOnly => {
            drop(writable);
            LedgerWitnessStore::recover(
                File::open(path.join("witness")).expect("read-only witness"),
                binding,
            )
            .expect("readable independent witness")
        }
    };
    let parent = open_directory(path);
    let writer = LedgerWriter::from_durable(ledger, witness, activated, &parent, &parent)
        .expect("sole writer");
    (
        Arc::new(IntuitionPolicyLearningSink::new(writer)),
        Signing {
            now,
            verifier,
            principals,
            keys,
        },
    )
}

pub(super) fn artifact_owner(path: &Path, now: u64) -> LearningArtifactOwnerService {
    std::fs::create_dir(path).expect("artifact directory");
    let key = SigningKey::from_bytes(&[9; 32]);
    let withdrawals = DatasetWithdrawalRegistry::new_scoped(DatasetWithdrawalScopeV1 {
        authority_domain_id: id("native-dataset-authority"),
        registry_id: id("native-withdrawals"),
        scope_id: id("native-scope"),
    });
    let scope = withdrawals.scope_digest().expect("withdrawal scope");
    let signer = TrustedArtifactSignerV1 {
        signer_id: id("native-artifact-authority"),
        verifying_key: key.verifying_key().to_bytes(),
        minimum_authority_epoch: 1,
        maximum_authority_epoch: 1,
        valid_from: now - 1_000,
        expires_at: now + 120_000,
        revoked_at: None,
    };
    let trust = ArtifactOwnerTrustV1 {
        registry_id: id("native-artifacts"),
        withdrawal_scope_digest: scope,
        minimum_registry_generation: Generation::new(1).expect("generation"),
        genesis_predecessor_head_digest: Digest32::ZERO,
        minimum_authority_epoch: 1,
        writer_signers: vec![signer.clone()],
        head_signers: vec![signer],
    };
    let mut writer_lease = SignedArtifactWriterLeaseV1 {
        lease_id: id("native-writer-lease"),
        producer_id: id("native-cell-producer"),
        registry_id: trust.registry_id.clone(),
        withdrawal_scope_digest: scope,
        signer_id: id("native-artifact-authority"),
        signing_key_digest: Digest32::of_bytes(&key.verifying_key().to_bytes()),
        authority_epoch: 1,
        lease_generation: 1,
        issued_at: now - 100,
        expires_at: now + 60_000,
        signature: [0; 64],
    };
    writer_lease.signature = key.sign(&writer_lease.signing_bytes()).to_bytes();
    LearningArtifactOwnerService::open(LearningArtifactOwnerServiceConfigV1 {
        root: path.to_path_buf(),
        trust,
        writer_lease,
        required_current_head: None,
        withdrawal_registry: withdrawals,
        storage_binding: digest("native-artifact-binding"),
        now,
    })
    .expect("artifact owner")
}

pub(crate) struct Fixture {
    pub root: tempfile::TempDir,
    pub registry: FleetRegistry,
    pub identity: AgentdIdentity,
    pub config: AgentdConfig,
    pub state: Arc<AgentdState>,
    pub learning: Arc<IntuitionPolicyLearningSink>,
    pub(super) signing: Signing,
    pub source: Arc<CognitiveStore>,
    pub handle: SharedTerminalRuntimeHandleV1,
    pub cancellation: CancellationToken,
    pub owner: Option<SharedTerminalRuntimeOwnerV1>,
}

impl Fixture {
    pub async fn new(mode: WitnessMode) -> Self {
        let root = tempfile::tempdir().expect("temporary root");
        let canonical = root.path().canonicalize().expect("canonical root");
        let fleet_path = canonical.join("fleet");
        let fleet = HeptaFleetRoot::parse(fleet_path.clone()).expect("fleet root");
        let registry = FleetRegistry::initialize(fleet.clone()).expect("fleet");
        let workspace = canonical.join("workspace");
        std::fs::create_dir(&workspace).expect("workspace");
        let agent_id = AgentId::parse("00000000-0000-4000-8000-000000000032").expect("agent");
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
        registry
            .compare_and_transition(&agent_id, 0, AgentLifecycle::Starting)
            .expect("starting");
        let config = AgentdConfig::load(
            fleet_path,
            agent_id.clone(),
            1,
            record.layout.home_root().to_path_buf(),
            record.layout.run_root().to_path_buf(),
            record.layout.home_root().to_path_buf(),
            workspace,
        )
        .expect("real config");
        let identity = config.identity().clone();
        let now = crate::authbus_ingress::now_ms().expect("native millisecond clock");
        let (learning, signing) = learning(&canonical.join("learning"), mode, now);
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
                agent_id.clone(),
                1,
                Arc::clone(&signing.verifier),
                pins,
                Arc::clone(&learning),
            )
            .expect("product intuition owner"),
        );
        let source_id =
            AgentId::parse("00000000-0000-4000-8000-000000000031").expect("source owner");
        let source = Arc::new(
            CognitiveStore::open(&fleet.layout().agent(&source_id))
                .await
                .expect("source Memory"),
        );
        let consumer_store = Arc::new(
            CognitiveStore::open(&identity.layout)
                .await
                .expect("consumer Memory"),
        );
        let replay = AgentdSharedReplayHostV1::new(
            Arc::clone(&source),
            FederationConsumerAccess::new(
                agent_id.clone(),
                codex_hepta_memory::workspace_binding_digest(&identity.workspace),
            ),
            "native.terminal".into(),
            agent_id,
        )
        .expect("Replay host");
        let (bootstrap, handle) = SharedTerminalRuntimeBootstrapV1::new(
            identity.agent_id.clone(),
            1,
            replay,
            Arc::clone(&learning),
            artifact_owner(&canonical.join("artifacts"), now),
            1,
        )
        .expect("native bootstrap");
        let mut config = config
            .with_intuition_policy_host(Arc::clone(&host))
            .expect("attach product host")
            .with_shared_terminal_runtime(bootstrap)
            .expect("attach same owner");
        let owner = config
            .take_shared_terminal_runtime()
            .expect("one owner transfer");
        assert!(config.take_shared_terminal_runtime().is_none());
        let state = Arc::new(
            AgentdState::new(identity.clone(), registry.clone(), 16).expect("actual Agentd state"),
        );
        state
            .intuition_policy
            .set(host)
            .map_err(|_| "duplicate host")
            .expect("attach state host");
        state
            .attach_cognitive_store(consumer_store)
            .expect("attach Memory");
        state
            .mark_runtime_prerequisites_ready()
            .expect("runtime stores and revocation baseline");
        registry
            .compare_and_transition(&identity.agent_id, 1, AgentLifecycle::Running)
            .expect("running");
        state.refresh_generation().expect("current generation");
        Self {
            root,
            registry,
            identity,
            config,
            state,
            learning,
            signing,
            source,
            handle,
            cancellation: CancellationToken::new(),
            owner: Some(owner),
        }
    }

    pub fn start(&mut self) -> JoinHandle<Result<(), crate::AgentdError>> {
        tokio::spawn(
            self.owner
                .take()
                .expect("owner starts once")
                .run(Arc::clone(&self.state), self.cancellation.clone()),
        )
    }
}

pub(super) fn decision(name: &str) -> ProductionDecisionV2 {
    let candidates = vec![id("read"), id("abstain")];
    ProductionDecisionV2 {
        record_id: id(&format!("{name}.decision")),
        episode_id: id(&format!("{name}.episode")),
        run_snapshot_digest: digest("native-run-snapshot"),
        objective_digest: digest("native-objective"),
        policy_digest: digest("native-policy"),
        candidate_ids: candidates.clone(),
        selected_candidate_id: id("read"),
        selected_propensity: ProbabilityQ32::ONE,
        completeness: CandidateSetCompletenessReceiptV1 {
            set_id: id(&format!("{name}.candidate-set")),
            state_digest: digest("native-state"),
            generator_id: id("generator"),
            generator_code_digest: digest("native-generator-code"),
            grammar_digest: digest("native-grammar"),
            hard_filter_digest: digest("native-hard-filter"),
            truncation_digest: digest("native-truncation"),
            candidates_digest: candidate_ids_digest_v2(&candidates),
            candidate_count: 2,
            omitted_count_bound: 0,
            canonical_order_digest: candidate_order_digest_v2(&candidates),
            complete_for_generator: true,
        },
        support_digest: digest("original-production-support"),
    }
}
