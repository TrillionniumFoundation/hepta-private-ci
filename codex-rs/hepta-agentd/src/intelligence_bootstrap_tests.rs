//! Composition checks reuse existing signed qualification material and real
//! temporary Fleet, Memory, ledger and witness owners. No deployment is started.

use std::fs::OpenOptions;
use std::future::Future;
use std::path::Path;
use std::sync::Arc;
use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;
use std::task::Context;
use std::task::Waker;

use codex_hepta_contracts::AgentId;
use codex_hepta_fleet::AgentLifecycle;
use codex_hepta_fleet::AgentManifest;
use codex_hepta_fleet::FleetRegistry;
use codex_hepta_fleet::ResourceBudget;
use codex_hepta_fleet::WorkspaceBinding;
use codex_hepta_learning_ledger::ActivatedLearningTrustV1;
use codex_hepta_learning_ledger::DurableLedger;
use codex_hepta_learning_ledger::LedgerWitnessStore;
use codex_hepta_learning_ledger::LedgerWriter;
use codex_hepta_learning_ledger::RunStartRecordV1;
use codex_hepta_memory::CognitiveStore;
use codex_hepta_memory::FederationConsumerAccess;
use codex_hepta_paths::HeptaFleetRoot;

use crate::AgentdConfig;
use crate::AgentdError;
use crate::AgentdIdentity;
use crate::AgentdIntelligenceBootstrapV1;
use crate::AgentdIntelligenceInvocationProviderV1;
use crate::AgentdIntelligenceInvocationV1;
use crate::AgentdIntuitionPolicyPinsV2;
use crate::AgentdSharedReplayHostV1;
use crate::IntuitionPolicyLearningSink;
use crate::SharedTerminalRuntimeBootstrapV1;
use crate::SharedTerminalRuntimeErrorV1;
use crate::SharedTerminalRuntimeHandleV1;
use crate::SharedTerminalRuntimeRequestV1;
use crate::bootstrap_agentd_intelligence_v1;

#[path = "native_terminal_owners_test_support.rs"]
mod owners;

#[derive(Default)]
struct UncalledProvider(AtomicUsize);

impl AgentdIntelligenceInvocationProviderV1 for UncalledProvider {
    fn build(
        &self,
        _identity: &AgentdIdentity,
        _record: &RunStartRecordV1,
    ) -> Result<AgentdIntelligenceInvocationV1, AgentdError> {
        self.0.fetch_add(/*val*/ 1, Ordering::SeqCst);
        Err(AgentdError::Invalid("bootstrap invoked a provider".into()))
    }
}

enum TerminalBinding {
    Current,
    OtherAgent,
    NextGeneration,
}

struct Setup {
    root: tempfile::TempDir,
    config: AgentdConfig,
    bootstrap: AgentdIntelligenceBootstrapV1,
    handle: SharedTerminalRuntimeHandleV1,
    provider: Arc<UncalledProvider>,
    learning: Arc<IntuitionPolicyLearningSink>,
    signed: super::Fixture,
}

fn reopen(identity: &AgentdIdentity) -> Result<AgentdConfig, AgentdError> {
    AgentdConfig::load(
        identity.fleet_root.clone(),
        identity.agent_id.clone(),
        identity.spawn_generation,
        identity.home_root.clone(),
        identity.run_root.clone(),
        identity.home_root.clone(),
        identity.workspace.clone(),
    )
}

fn ledger(path: &Path, trust: ActivatedLearningTrustV1) -> Arc<IntuitionPolicyLearningSink> {
    std::fs::create_dir(path).expect("ledger directory");
    let create = |name| {
        OpenOptions::new()
            .create_new(true)
            .read(true)
            .write(true)
            .open(path.join(name))
            .expect("owner file")
    };
    let binding = owners::digest("bootstrap-ledger-binding");
    let durable = DurableLedger::create(create("ledger"), binding, /*max_records*/ 64)
        .expect("durable ledger");
    let witness =
        LedgerWitnessStore::create(create("witness"), binding).expect("independent witness");
    let directory = owners::open_directory(path).expect("directory handle");
    Arc::new(IntuitionPolicyLearningSink::new(
        LedgerWriter::from_durable(durable, witness, trust, &directory, &directory)
            .expect("activated production writer"),
    ))
}

impl Setup {
    async fn new(binding: TerminalBinding) -> Self {
        let root = tempfile::tempdir().expect("temporary root");
        let path = root.path().canonicalize().expect("canonical root");
        let fleet = HeptaFleetRoot::parse(path.join("fleet")).expect("fleet root");
        let registry = FleetRegistry::initialize(fleet.clone()).expect("fleet registry");
        let workspace = path.join("workspace");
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
            .expect("registration");
        registry
            .compare_and_transition(
                &agent_id,
                /*expected_generation*/ 0,
                AgentLifecycle::Starting,
            )
            .expect("starting");
        let config = AgentdConfig::load(
            path.join("fleet"),
            agent_id.clone(),
            /*spawn_generation*/ 1,
            record.layout.home_root().to_path_buf(),
            record.layout.run_root().to_path_buf(),
            record.layout.home_root().to_path_buf(),
            workspace,
        )
        .expect("live writer lock");
        let identity = config.identity();
        let (signed, trust) = super::signed::signed_fixture();
        let authority_file = path.join("authority.json");
        super::write_authority_file(
            &authority_file,
            &signed.owners,
            signed.request.snapshot.revocation_frontier_digest(),
        );
        let learning = ledger(&path.join("learning"), trust.clone());
        let source_id = AgentId::parse("00000000-0000-4000-8000-000000000031").expect("source");
        let source_workspace = path.join("source-workspace");
        std::fs::create_dir(&source_workspace).expect("source workspace");
        registry
            .register(
                AgentManifest::new(
                    source_id.clone(),
                    WorkspaceBinding::new(&source_workspace, &fleet)
                        .expect("source workspace binding"),
                    ResourceBudget::local_default(),
                )
                .expect("source manifest"),
            )
            .expect("complete source Fleet registration");
        let source = Arc::new(
            CognitiveStore::open(&fleet.layout().agent(&source_id))
                .await
                .expect("real Memory store"),
        );
        let replay = AgentdSharedReplayHostV1::new(
            source,
            FederationConsumerAccess::new(
                agent_id.clone(),
                codex_hepta_memory::workspace_binding_digest(&identity.workspace),
            ),
            "native.terminal".into(),
            agent_id.clone(),
        )
        .expect("consumer identity only, no Replay grant");
        let (terminal_agent, generation) = match binding {
            TerminalBinding::Current => (agent_id, 1),
            TerminalBinding::OtherAgent => (source_id, 1),
            TerminalBinding::NextGeneration => (agent_id, 2),
        };
        let (terminal, handle) = SharedTerminalRuntimeBootstrapV1::new(
            terminal_agent,
            generation,
            replay,
            Arc::clone(&learning),
            owners::artifact_owner(&path.join("artifacts"), owners::now_ms().expect("clock"))
                .expect("existing artifact qualification owner"),
            /*capacity*/ 1,
        )
        .expect("terminal owner");
        let provider = Arc::new(UncalledProvider::default());
        let pins = AgentdIntuitionPolicyPinsV2 {
            policy_profile_digest: owners::digest("bootstrap-profile"),
            policy_digest: signed.inputs.intuition_request.policy_digest,
            policy_generation: codex_hepta_intuition::PolicyGeneration::new(
                signed.inputs.intuition_request.policy_generation,
            )
            .expect("generation"),
            objective_class_digest: signed.inputs.intuition_request.objective_class_digest,
            model_artifact_digest: owners::digest("bootstrap-model"),
            scorer_contract_digest: owners::digest("bootstrap-scorer"),
            calibration_artifact_digest: signed
                .inputs
                .intuition_request
                .calibration
                .artifact_digest,
            ood_artifact_digest: signed.inputs.intuition_request.ood.artifact_digest,
            risk_rule_digest: owners::digest("bootstrap-risk"),
            rng_owner_digest: None,
        };
        Self {
            root,
            config,
            bootstrap: AgentdIntelligenceBootstrapV1 {
                authority_file,
                authority_verifier: super::authority_verifier(),
                evaluation_trust: trust,
                invocation_provider: provider.clone(),
                policy_pins: pins,
                learning: Arc::clone(&learning),
                shared_terminal: terminal,
            },
            handle,
            provider,
            learning,
            signed,
        }
    }
}

fn assert_writer_owned(identity: &AgentdIdentity) {
    let error = reopen(identity)
        .err()
        .expect("live writer must reject a duplicate");
    assert!(matches!(error, AgentdError::Invalid(message)
        if message.contains("already has a live writer lock")));
}

fn assert_empty(config: &mut AgentdConfig) {
    assert!(config.intelligence_product_runner().is_none());
    assert!(config.intelligence_invocation_provider().is_none());
    assert!(config.intuition_policy_host().is_none());
    assert!(config.take_shared_terminal_runtime().is_none());
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn bootstrap_installs_existing_signed_runner_and_same_ledger_owner() {
    let mut setup = Setup::new(TerminalBinding::Current).await;
    bootstrap_agentd_intelligence_v1(&mut setup.config, setup.bootstrap).expect("composition");
    let host = setup.config.intuition_policy_host().expect("policy host");
    assert!(host.is_product_ready());
    host.require_learning_sink(&setup.learning)
        .expect("same Arc owner");
    assert_eq!(setup.provider.0.load(Ordering::SeqCst), 0);
    let injected: Arc<dyn AgentdIntelligenceInvocationProviderV1> = setup.provider.clone();
    assert!(Arc::ptr_eq(
        &injected,
        &setup
            .config
            .intelligence_invocation_provider()
            .expect("provider")
    ));
    let outcome = setup
        .config
        .intelligence_product_runner()
        .expect("runner")
        .prepare_and_admit(
            &mut super::product_test_coordinator(),
            setup.signed.request,
            setup.signed.inputs,
        )
        .await
        .expect("existing signed preparation uses activated trust");
    let crate::AgentdIntelligenceAdmittedOutcomeV1::Ready {
        prepared,
        run_receipt,
    } = outcome
    else {
        panic!("expected existing signed preparation");
    };
    assert_eq!(run_receipt.phase, crate::RunPhase::ContextAttached);
    assert!(!prepared.envelope.authority.grants_any());
    assert!(
        setup
            .learning
            .with_writer(|writer| writer.snapshot())
            .expect("same sink")
            .expect("snapshot")
            .records()
            .is_empty()
    );
}

#[tokio::test]
async fn bootstrap_rejects_equal_trust_but_distinct_ledger_owner() {
    let mut setup = Setup::new(TerminalBinding::Current).await;
    let other = ledger(
        &setup.root.path().join("second-learning"),
        setup.bootstrap.evaluation_trust.clone(),
    );
    assert_eq!(
        setup.learning.trust_digest().expect("trust"),
        other.trust_digest().expect("trust")
    );
    assert!(!Arc::ptr_eq(&setup.learning, &other));
    let identity = setup.config.identity().clone();
    setup.bootstrap.learning = other;
    let error = bootstrap_agentd_intelligence_v1(&mut setup.config, setup.bootstrap)
        .expect_err("distinct owner rejected");
    assert!(error.to_string().contains("agentd.intuition.invalid_host"));
    assert_empty(&mut setup.config);
    assert_eq!(setup.config.identity(), &identity);
    assert_writer_owned(&identity);
    assert_eq!(setup.provider.0.load(Ordering::SeqCst), 0);
    assert!(matches!(
        setup
            .handle
            .call(SharedTerminalRuntimeRequestV1::Snapshot)
            .await,
        Err(SharedTerminalRuntimeErrorV1::Closed)
    ));
    assert_eq!(Arc::strong_count(&setup.learning), 1);
}

#[tokio::test]
async fn bootstrap_rejects_terminal_agent_and_generation_mismatches() {
    for binding in [TerminalBinding::OtherAgent, TerminalBinding::NextGeneration] {
        let mut setup = Setup::new(binding).await;
        let identity = setup.config.identity().clone();
        let error = bootstrap_agentd_intelligence_v1(&mut setup.config, setup.bootstrap)
            .expect_err("identity rejected");
        assert!(
            error
                .to_string()
                .contains("shared terminal runtime identity/generation")
        );
        assert_empty(&mut setup.config);
        assert_eq!(setup.config.identity(), &identity);
        assert_writer_owned(&identity);
        assert!(matches!(
            setup
                .handle
                .call(SharedTerminalRuntimeRequestV1::Snapshot)
                .await,
            Err(SharedTerminalRuntimeErrorV1::Closed)
        ));
        assert_eq!(setup.provider.0.load(Ordering::SeqCst), 0);
        assert_eq!(Arc::strong_count(&setup.learning), 1);
    }
}

#[tokio::test]
async fn bootstrap_rejects_policy_and_activated_evaluation_trust_mismatch() {
    let mut setup = Setup::new(TerminalBinding::Current).await;
    let (writer, _) = owners::learning(
        &setup.root.path().join("other-trust"),
        owners::WitnessMode::Writable,
        owners::now_ms().expect("clock"),
    )
    .expect("existing independent test trust owner");
    let other = Arc::new(IntuitionPolicyLearningSink::new(writer));
    assert_ne!(
        setup.learning.trust_digest().expect("trust"),
        other.trust_digest().expect("trust")
    );
    setup.bootstrap.learning = other;
    let error = bootstrap_agentd_intelligence_v1(&mut setup.config, setup.bootstrap)
        .expect_err("trust mismatch rejected");
    assert!(
        error
            .to_string()
            .contains("intelligence bootstrap policy: agentd.intuition.invalid_host")
    );
    assert_empty(&mut setup.config);
    assert_writer_owned(setup.config.identity());
    assert!(matches!(
        setup
            .handle
            .call(SharedTerminalRuntimeRequestV1::Snapshot)
            .await,
        Err(SharedTerminalRuntimeErrorV1::Closed)
    ));
    assert_eq!(setup.provider.0.load(Ordering::SeqCst), 0);
}

#[tokio::test]
async fn bootstrap_late_failure_preserves_config_and_drops_rejected_owners() {
    let mut setup = Setup::new(TerminalBinding::Current).await;
    let identity = setup.config.identity().clone();
    setup.bootstrap.authority_file = "relative-authority.json".into();
    let error = bootstrap_agentd_intelligence_v1(&mut setup.config, setup.bootstrap)
        .expect_err("invalid authority path rejected after policy preparation");
    assert!(error.to_string().contains("intelligence bootstrap runner"));
    assert_empty(&mut setup.config);
    assert_eq!(setup.config.identity(), &identity);
    assert_writer_owned(&identity);
    assert!(matches!(
        setup
            .handle
            .call(SharedTerminalRuntimeRequestV1::Snapshot)
            .await,
        Err(SharedTerminalRuntimeErrorV1::Closed)
    ));
    assert_eq!(Arc::strong_count(&setup.learning), 1);
    assert_eq!(setup.provider.0.load(Ordering::SeqCst), 0);
    drop(setup.config);
    drop(reopen(&identity).expect("explicit config drop releases writer"));
}

#[tokio::test]
async fn bootstrap_duplicate_install_preserves_existing_owners_and_rejects_new_ones() {
    let mut first = Setup::new(TerminalBinding::Current).await;
    let second = Setup::new(TerminalBinding::Current).await;
    let identity = first.config.identity().clone();
    bootstrap_agentd_intelligence_v1(&mut first.config, first.bootstrap).expect("first install");
    let runner = first
        .config
        .intelligence_product_runner()
        .expect("old runner");
    let policy = first.config.intuition_policy_host().expect("old policy");
    let provider = first
        .config
        .intelligence_invocation_provider()
        .expect("old provider");
    let error = bootstrap_agentd_intelligence_v1(&mut first.config, second.bootstrap)
        .expect_err("duplicate rejected");
    assert!(error.to_string().contains("empty owner slots"));
    assert!(Arc::ptr_eq(
        &runner,
        &first.config.intelligence_product_runner().expect("runner")
    ));
    assert!(Arc::ptr_eq(
        &policy,
        &first.config.intuition_policy_host().expect("policy")
    ));
    assert!(Arc::ptr_eq(
        &provider,
        &first
            .config
            .intelligence_invocation_provider()
            .expect("provider")
    ));
    assert_eq!(first.config.identity(), &identity);
    assert_writer_owned(&identity);
    assert_writer_owned(second.config.identity());
    assert!(matches!(
        second
            .handle
            .call(SharedTerminalRuntimeRequestV1::Snapshot)
            .await,
        Err(SharedTerminalRuntimeErrorV1::Closed)
    ));
    let mut pending = Box::pin(first.handle.call(SharedTerminalRuntimeRequestV1::Snapshot));
    assert!(
        pending
            .as_mut()
            .poll(&mut Context::from_waker(Waker::noop()))
            .is_pending()
    );
    drop(pending);
    drop(runner);
    drop(policy);
    drop(provider);
    drop(first.config);
    assert!(matches!(
        first
            .handle
            .call(SharedTerminalRuntimeRequestV1::Snapshot)
            .await,
        Err(SharedTerminalRuntimeErrorV1::Closed)
    ));
    assert_eq!(first.provider.0.load(Ordering::SeqCst), 0);
    assert_eq!(second.provider.0.load(Ordering::SeqCst), 0);
    assert_eq!(Arc::strong_count(&first.learning), 1);
    assert_eq!(Arc::strong_count(&second.learning), 1);
    drop(reopen(&identity).expect("explicit drop released first writer"));
}

#[tokio::test]
async fn bootstrap_cancelled_waiter_and_config_drop_release_owned_resources() {
    let mut setup = Setup::new(TerminalBinding::Current).await;
    bootstrap_agentd_intelligence_v1(&mut setup.config, setup.bootstrap).expect("composition");
    let identity = setup.config.identity().clone();
    assert_writer_owned(&identity);
    let mut request = Box::pin(setup.handle.call(SharedTerminalRuntimeRequestV1::Snapshot));
    assert!(
        request
            .as_mut()
            .poll(&mut Context::from_waker(Waker::noop()))
            .is_pending()
    );
    drop(request);
    drop(setup.config);
    assert!(matches!(
        setup
            .handle
            .call(SharedTerminalRuntimeRequestV1::Snapshot)
            .await,
        Err(SharedTerminalRuntimeErrorV1::Closed)
    ));
    assert!(
        setup
            .learning
            .with_writer(|writer| writer.snapshot())
            .expect("external owner retained")
            .expect("snapshot")
            .records()
            .is_empty()
    );
    assert_eq!(Arc::strong_count(&setup.learning), 1);
    let weak = Arc::downgrade(&setup.learning);
    drop(setup.learning);
    assert!(weak.upgrade().is_none(), "no leaked ledger owner");
    drop(reopen(&identity).expect("cancelled waiter did not retain the fleet writer"));
    assert_eq!(setup.provider.0.load(Ordering::SeqCst), 0);
}

#[tokio::test]
async fn bootstrap_rejects_same_verifier_under_a_different_activated_distribution() {
    use codex_hepta_learning_ledger::LearningEvidenceRoleV1;
    use codex_hepta_learning_ledger::LearningEvidenceTrustV1;
    use codex_hepta_learning_ledger::LearningTrustDistributionV1;
    use codex_hepta_learning_ledger::LearningTrustRootV1;
    use codex_hepta_learning_ledger::SignedLearningTrustDistributionV1;
    use codex_hepta_learning_ledger::TrustedLearningSignerV1;
    use codex_hepta_learning_ledger::activate_learning_trust;
    use codex_hepta_types::StableId;
    use ed25519_dalek::Signer;
    use ed25519_dalek::SigningKey;

    let mut setup = Setup::new(TerminalBinding::Current).await;
    let active = &setup.bootstrap.evaluation_trust;
    let bundle = &setup
        .signed
        .inputs
        .signed_evaluation
        .as_ref()
        .expect("signed fixture")
        .bundle;
    // Reuse the existing signed_fixture principals, roles and test keys. Only
    // the distribution ID changes; no new production principal is introduced.
    let signers = [
        (
            bundle.generator.clone(),
            SigningKey::from_bytes(&[31; 32]),
            LearningEvidenceRoleV1::Generator,
        ),
        (
            bundle.evaluator.clone(),
            SigningKey::from_bytes(&[47; 32]),
            LearningEvidenceRoleV1::Evaluator,
        ),
    ]
    .into_iter()
    .map(|(principal, key, role)| TrustedLearningSignerV1 {
        controller_id: principal.principal_id.clone(),
        principal,
        verifying_key: key.verifying_key().to_bytes(),
        roles: vec![role],
        revoked_at: None,
    })
    .collect();
    let definition = LearningEvidenceTrustV1 {
        scope_digest: active.verifier().scope_digest(),
        objective_digest: active.verifier().objective_digest(),
        authority_epoch: active.verifier().authority_epoch(),
        signers,
    };
    let now = active
        .effective_at()
        .checked_add(100)
        .expect("fixture activation time");
    let root_key = SigningKey::from_bytes(&[99; 32]);
    let root = LearningTrustRootV1 {
        root_id: active.root_id().clone(),
        scope_digest: active.verifier().scope_digest(),
        verifying_key: root_key.verifying_key().to_bytes(),
        valid_from: now - 200,
        expires_at: now + 120_000,
        revoked_at: None,
    };
    let mut redistribution = SignedLearningTrustDistributionV1 {
        distribution: LearningTrustDistributionV1 {
            distribution_id: StableId::new("bootstrap-redistribution").expect("distribution ID"),
            generation: active.generation(),
            effective_at: active.effective_at(),
            trust: definition,
        },
        root_id: root.root_id.clone(),
        issued_at: now - 150,
        expires_at: now + 60_000,
        signature: [0; 64],
    };
    redistribution.signature = root_key
        .sign(
            &redistribution
                .signing_bytes()
                .expect("distribution payload"),
        )
        .to_bytes();
    let alternate = activate_learning_trust(&root, redistribution, /*previous*/ None, now)
        .expect("same existing test root activates the alternate distribution");
    assert_eq!(alternate.root_digest(), active.root_digest());
    assert_eq!(
        alternate.verifier().trust_digest(),
        active.verifier().trust_digest()
    );
    assert_ne!(
        alternate.distribution_digest(),
        active.distribution_digest()
    );
    let before = setup
        .learning
        .with_writer(|writer| writer.witness_frontier())
        .expect("owner")
        .expect("witness frontier");
    setup.bootstrap.evaluation_trust = alternate;
    let error = bootstrap_agentd_intelligence_v1(&mut setup.config, setup.bootstrap)
        .expect_err("different activated distribution rejected");
    assert!(
        error
            .to_string()
            .contains("activated trust distribution mismatch")
    );
    assert_empty(&mut setup.config);
    assert_writer_owned(setup.config.identity());
    let after = setup
        .learning
        .with_writer(|writer| writer.witness_frontier())
        .expect("owner")
        .expect("witness frontier");
    assert_eq!(before, after);
    assert!(matches!(
        setup
            .handle
            .call(SharedTerminalRuntimeRequestV1::Snapshot)
            .await,
        Err(SharedTerminalRuntimeErrorV1::Closed)
    ));
    assert_eq!(setup.provider.0.load(Ordering::SeqCst), 0);
}
