//! Exercise the real signed RPC owner and durable journals with a controlled
//! process driver. No production verifier, fence, or persistence path is skipped.

use std::path::PathBuf;
use std::sync::Mutex as StdMutex;

use anyhow::Context as _;
use base64::Engine as _;
use base64::engine::general_purpose::STANDARD;
use codex_hepta_fleet::AgentManifest;
use codex_hepta_fleet::ResourceBudget;
use codex_hepta_fleet::WorkspaceBinding;
use codex_hepta_memory::H7ArtifactSigner;
use codex_hepta_memory::H7QualificationRuntime;
use codex_hepta_memory::H7SignedArtifactEnvelope;
use codex_hepta_memory::H7SignedArtifactTransition;
use codex_hepta_memory::H7TrajectoryEvent;
use pretty_assertions::assert_eq;
use tempfile::TempDir;

use super::*;
use crate::AdoptSpec;
use crate::Adoption;
use crate::H7H89ProductionGrantSigner;
use crate::ManagedProcess;
use crate::ProcessDriverError;
use crate::ProcessIdentity;
use crate::ProcessObservation;
use crate::ProcessState;
use crate::ProductionMutationStatus;
use crate::SpawnSpec;
use crate::SpawnedProcess;
use crate::TickReport;
use crate::release_transaction::DurableReleaseTransaction;
use crate::release_transaction::ReleaseTransactionPhase;
use crate::release_transaction::read_release_transaction;
use crate::signed_intent::SignedIntentStatus;
use crate::signed_intent::SignedSupervisorIntent;
use crate::signed_intent::read_intent;

const AGENT_ID: &str = "018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12";
const EPOCH: &str = "019153a4-3088-4e03-a56a-9b1964f75dd3";

#[derive(Clone, Copy)]
enum DrainBehavior {
    Accept,
    FailAfterDurableAdmission,
}

#[derive(Clone, Debug, Eq, PartialEq)]
struct DrainEvidence {
    intent: SignedSupervisorIntent,
    transaction: DurableReleaseTransaction,
    lifecycle: AgentLifecycle,
}

struct ObservedDriver {
    registry: FleetRegistry,
    behavior: DrainBehavior,
    observed: Arc<StdMutex<Vec<DrainEvidence>>>,
}

struct ObservedProcess {
    registry: FleetRegistry,
    agent_id: AgentId,
    run_root: PathBuf,
    behavior: DrainBehavior,
    observed: Arc<StdMutex<Vec<DrainEvidence>>>,
}

impl ProcessDriver for ObservedDriver {
    type Process = ObservedProcess;

    fn spawn(
        &mut self,
        spec: &SpawnSpec,
    ) -> Result<SpawnedProcess<Self::Process>, ProcessDriverError> {
        Ok(SpawnedProcess {
            identity: ProcessIdentity::new(/*system_id*/ 7001, "signed-outcome-fixture")
                .map_err(|error| ProcessDriverError::new(error.to_string()))?,
            process: ObservedProcess {
                registry: self.registry.clone(),
                agent_id: spec.agent_id.clone(),
                run_root: spec.run_root.clone(),
                behavior: self.behavior,
                observed: Arc::clone(&self.observed),
            },
        })
    }

    fn adopt(&mut self, _spec: &AdoptSpec) -> Result<Adoption<Self::Process>, ProcessDriverError> {
        Ok(Adoption::Missing)
    }
}

impl ManagedProcess for ObservedProcess {
    fn poll(&mut self, _max_logs: usize) -> Result<ProcessObservation, ProcessDriverError> {
        Ok(ProcessObservation {
            state: ProcessState::Running {
                healthy: true,
                drained: false,
            },
            logs: Vec::new(),
        })
    }

    fn request_drain(&mut self) -> Result<(), ProcessDriverError> {
        let error = |message: String| ProcessDriverError::new(message);
        let intent = read_intent(&self.run_root)
            .map_err(|cause| error(cause.to_string()))?
            .ok_or_else(|| error("signed intent absent at driver boundary".to_string()))?;
        let transaction = read_release_transaction(&self.run_root)
            .map_err(|cause| error(cause.to_string()))?
            .ok_or_else(|| error("release transaction absent at driver boundary".to_string()))?;
        let lifecycle = self
            .registry
            .load_agent(&self.agent_id)
            .map_err(|cause| error(cause.to_string()))?
            .lifecycle
            .lifecycle;
        self.observed
            .lock()
            .map_err(|_| error("drain evidence lock poisoned".to_string()))?
            .push(DrainEvidence {
                intent,
                transaction,
                lifecycle,
            });
        match self.behavior {
            DrainBehavior::Accept => Ok(()),
            DrainBehavior::FailAfterDurableAdmission => Err(error(
                "injected drain failure after durable admission".to_string(),
            )),
        }
    }

    fn request_stop(&mut self) -> Result<(), ProcessDriverError> {
        Err(ProcessDriverError::new("unexpected stop"))
    }

    fn kill(&mut self) -> Result<(), ProcessDriverError> {
        Err(ProcessDriverError::new("unexpected kill"))
    }
}

struct Fixture {
    temporary: Option<TempDir>,
    state: Arc<DaemonState<ObservedDriver>>,
    before: SupervisordAgentStatus,
    grant: H7H89ProductionGrant,
    envelope: H7SignedArtifactEnvelope,
    run_root: PathBuf,
    observed: Arc<StdMutex<Vec<DrainEvidence>>>,
}

impl Fixture {
    async fn new(behavior: DrainBehavior) -> anyhow::Result<Self> {
        let temporary = tempfile::tempdir().context("temporary fleet")?;
        let root = HeptaFleetRoot::parse(temporary.path().join("fleet")).context("fleet root")?;
        let registry = FleetRegistry::initialize(root.clone()).context("registry")?;
        let instance = SingleInstanceLock::acquire(registry.layout().supervisor_lock())
            .context("fleet lock")?;
        let runtime_modules = crate::DurableRuntimeModuleSupervisorV1::open(
            registry.layout().runtime_module_supervisor_state(),
        )
        .context("runtime-module owner")?;
        let workspace = temporary.path().join("workspace");
        std::fs::create_dir(&workspace).context("workspace")?;
        let agent_id = AgentId::parse(AGENT_ID).context("AgentId")?;
        let record = registry
            .register(
                AgentManifest::new(
                    agent_id.clone(),
                    WorkspaceBinding::new(workspace.canonicalize().context("workspace")?, &root)
                        .context("binding")?,
                    ResourceBudget::local_default(),
                )
                .context("manifest")?,
            )
            .context("register")?;
        for (name, bytes) in [
            ("signed-source", b"#!/bin/sh\nexit 0\n".as_slice()),
            ("signed-target", b"#!/bin/sh\nexit 1\n".as_slice()),
        ] {
            let program = temporary.path().join(name);
            std::fs::write(&program, bytes).context("release source bytes")?;
            let release_id = ReleaseId::parse(name).context("release ID")?;
            registry
                .install_release(release_id.clone(), &program, Vec::new())
                .context("install immutable release")?;
            registry
                .allow_release(&agent_id, &release_id)
                .context("admit release")?;
        }
        let observed = Arc::new(StdMutex::new(Vec::new()));
        let driver = ObservedDriver {
            registry: registry.clone(),
            behavior,
            observed: Arc::clone(&observed),
        };
        let config = SupervisorConfig::local_default();
        let now = Instant::now();
        let (mut supervisor, recovered) =
            Supervisor::recover(registry.clone(), driver, config, now).context("recover")?;
        assert_eq!(recovered, TickReport::default());
        let release = registry
            .resolve_release(
                &agent_id,
                &ReleaseId::parse("signed-source").context("source")?,
            )
            .context("resolve current release")?;
        supervisor
            .start_release(
                &agent_id,
                AgentRelease::try_from(release).context("release")?,
                now,
            )
            .context("start")?;
        assert_eq!(supervisor.tick(now), TickReport::default());
        let control_revision = supervisor
            .snapshot(&agent_id)
            .context("snapshot")?
            .control_revision;

        let now_seconds = unix_seconds_now();
        let mut qualification = H7QualificationRuntime::new();
        qualification
            .append_trajectory_event(
                H7TrajectoryEvent::new(
                    "signed-outcome-trajectory",
                    /*event_seq*/ 1,
                    "reload",
                    /*reward_bps*/ 100,
                    /*safety_ok*/ true,
                    /*authority_epoch*/ 1,
                    /*owner_epoch*/ 1,
                    /*generation*/ 1,
                    codex_hepta_contracts::Sha256Digest::for_bytes(b"signed-outcome-fence"),
                )
                .context("trajectory event")?,
            )
            .context("trajectory append")?;
        qualification
            .evaluate_trajectory("signed-outcome-trajectory")
            .context("trajectory evaluation")?;
        let artifact = qualification
            .propose_artifact(
                "signed-outcome-artifact",
                "signed-outcome-trajectory",
                /*generation*/ 1,
            )
            .context("qualified artifact")?;
        // Two independent fixture authorities are pinned out of band. The
        // supervisor receives verifiers, never either signing key.
        let h7 = H7ArtifactSigner::from_seed("fixture-h7", /*signer_epoch*/ 1, [7; 32])
            .context("H7 authority")?;
        let envelope = h7
            .sign(
                &artifact,
                /*ope*/ None,
                H7SignedArtifactTransition::Reload,
                /*expected_runtime_generation*/ 0,
                /*predecessor_artifact_sha256*/ None,
                now_seconds,
                now_seconds + 600,
            )
            .context("H7 envelope")?;
        let issuer = H7H89ProductionGrantSigner::from_seed(
            "fixture-operator",
            /*signer_epoch*/ 4,
            [9; 32],
        )
        .context("operator authority")?;
        let verifier = H7H89ProductionGrantVerifier::new_with_h7_verifier(
            issuer.signer_id(),
            issuer.signer_epoch(),
            issuer.verifying_key(),
            h7.verifier(),
        )
        .context("pinned verifiers")?;
        let state = Arc::new(DaemonState {
            registry,
            supervisor: Mutex::new(supervisor),
            runtime_modules: tokio::sync::Mutex::new(runtime_modules),
            supervisor_epoch: SupervisorEpoch::parse(EPOCH)
                .map_err(|error| anyhow::anyhow!("daemon epoch: {error}"))?,
            production_grant_verifier: Some(verifier),
            observed_faults: AtomicU64::default(),
            _instance: instance,
        });
        let before = agent_status(&state, &agent_id)
            .await
            .context("current status")?;
        assert_eq!(before.lifecycle, AgentLifecycle::Running);
        let grant = issuer
            .sign(
                &agent_id,
                "signed-source",
                "signed-target",
                H7H89ProductionTransition::Upgrade,
                &envelope,
                control_revision,
                before.lifecycle_generation,
                authority_epoch_for_supervisor_epoch(state.supervisor_epoch.as_str()),
                now_seconds,
                now_seconds + 600,
            )
            .context("independent production grant")?;
        Ok(Self {
            temporary: Some(temporary),
            state,
            before,
            grant,
            envelope,
            run_root: record.layout.run_root().to_path_buf(),
            observed,
        })
    }

    async fn invoke(&self, grant: H7H89ProductionGrant) -> SupervisordPayload {
        handle_request(
            Arc::clone(&self.state),
            SupervisordMethod::SignedUpgrade {
                fence: self.before.control_fence.clone(),
                grant,
                h7_envelope: self.envelope.clone(),
            },
        )
        .await
    }

    fn observe(
        &self,
        payload: &SupervisordPayload,
    ) -> anyhow::Result<Option<SignedSupervisorIntent>> {
        let intent = read_intent(&self.run_root).context("read actual signed journal")?;
        let calls = self
            .observed
            .lock()
            .map_err(|_| anyhow::anyhow!("drain evidence lock poisoned"))?
            .len();
        let code = match payload {
            SupervisordPayload::Error { code, .. } => code.as_str(),
            SupervisordPayload::MutationAccepted { .. } => "mutation_accepted",
            _ => "unexpected_payload",
        };
        eprintln!(
            "SIGNED_OUTCOME_OBSERVATION code={code} intent={:?} driver_calls={calls}",
            intent.as_ref().map(|value| value.status)
        );
        Ok(intent)
    }
}

impl Drop for Fixture {
    fn drop(&mut self) {
        if (std::thread::panicking()
            || std::env::var_os("HEPTA_KEEP_SIGNED_OUTCOME_TEST_ROOTS").is_some())
            && let Some(temporary) = self.temporary.take()
        {
            eprintln!("SIGNED_OUTCOME_ROOT={}", temporary.keep().display());
        }
    }
}

#[tokio::test]
async fn signed_upgrade_reaches_durable_queue_with_current_borrowed_slot() -> anyhow::Result<()> {
    let fixture = Fixture::new(DrainBehavior::Accept).await?;
    let payload = fixture.invoke(fixture.grant.clone()).await;
    let intent = fixture
        .observe(&payload)?
        .context("durable queued intent")?;
    let evidence = fixture
        .observed
        .lock()
        .map_err(|_| anyhow::anyhow!("drain evidence lock poisoned"))?
        .clone();
    assert_eq!(evidence.len(), 1);
    assert_eq!(
        (evidence[0].intent.status, evidence[0].lifecycle),
        (SignedIntentStatus::Prepared, AgentLifecycle::Draining)
    );
    assert_eq!(
        intent,
        evidence[0]
            .intent
            .with_status(SignedIntentStatus::Queued)
            .context("queued expectation")?
    );
    let post = agent_status(&fixture.state, &fixture.before.agent_id)
        .await
        .context("post status")?;
    let owner_state = fixture
        .state
        .supervisor
        .lock(SupervisorLockClass::Read)
        .await
        .production_mutation_state(&fixture.before.agent_id)
        .context("owner state")?
        .context("intent")?;
    assert_eq!(owner_state.receipt.status, ProductionMutationStatus::Queued);
    assert_eq!(
        payload,
        SupervisordPayload::MutationAccepted {
            operation: SupervisordMutation::Upgrade,
            accepted_state_digest: fixture.before.control_fence.state_digest.clone(),
            agent: post,
            production_receipt: Some(owner_state.receipt),
        }
    );
    Ok(())
}

#[tokio::test]
async fn signed_upgrade_driver_failure_after_prepared_reports_indeterminate() -> anyhow::Result<()>
{
    let fixture = Fixture::new(DrainBehavior::FailAfterDurableAdmission).await?;
    let payload = fixture.invoke(fixture.grant.clone()).await;
    let intent = fixture
        .observe(&payload)?
        .context("durable failure intent")?;
    let evidence = fixture
        .observed
        .lock()
        .map_err(|_| anyhow::anyhow!("drain evidence lock poisoned"))?
        .clone();
    assert_eq!(evidence.len(), 1);
    assert_eq!(
        (
            evidence[0].intent.status,
            evidence[0].transaction.grant_sha256.clone(),
            evidence[0].transaction.phase,
            evidence[0].lifecycle,
        ),
        (
            SignedIntentStatus::Prepared,
            Some(fixture.grant.digest().clone()),
            ReleaseTransactionPhase::Prepared,
            AgentLifecycle::Draining,
        )
    );
    assert_eq!(
        intent,
        evidence[0]
            .intent
            .with_status(SignedIntentStatus::RecoveryRequired)
            .context("recovery expectation")?
    );
    let post = agent_status(&fixture.state, &fixture.before.agent_id)
        .await
        .context("post status")?;
    assert_eq!(
        payload,
        SupervisordPayload::Error {
            code: "operation_indeterminate".to_string(),
            message: "signed operation outcome is indeterminate; refresh before retry".to_string(),
            actual: Some(post.clone()),
        }
    );
    // A lost/failed result never authorizes a second mutation with the old
    // fence. The real owner rejects it before reaching the process again.
    assert_eq!(
        fixture.invoke(fixture.grant.clone()).await,
        SupervisordPayload::Error {
            code: "stale_control_fence".to_string(),
            message: "selected Agent changed; refresh before retry".to_string(),
            actual: Some(post),
        }
    );
    assert_eq!(
        fixture
            .observed
            .lock()
            .map_err(|_| anyhow::anyhow!("drain evidence lock poisoned"))?
            .len(),
        1
    );
    Ok(())
}

#[tokio::test]
async fn rejected_signed_grant_does_not_publish_or_advance_control() -> anyhow::Result<()> {
    let fixture = Fixture::new(DrainBehavior::FailAfterDurableAdmission).await?;
    let mut invalid = fixture.grant.clone();
    invalid.signature_base64 = STANDARD.encode([0_u8; 64]);
    let payload = fixture.invoke(invalid).await;
    assert_eq!(fixture.observe(&payload)?, None);
    assert_eq!(
        agent_status(&fixture.state, &fixture.before.agent_id)
            .await
            .context("status")?,
        fixture.before
    );
    assert_eq!(
        payload,
        SupervisordPayload::Error {
            code: "production_authority_rejected".to_string(),
            message: "signed production authority grant was rejected".to_string(),
            actual: Some(fixture.before.clone()),
        }
    );
    assert!(
        fixture
            .observed
            .lock()
            .map_err(|_| anyhow::anyhow!("drain evidence lock poisoned"))?
            .is_empty()
    );
    Ok(())
}

#[tokio::test]
async fn unreadable_existing_signed_intent_preserves_indeterminate_outcome() -> anyhow::Result<()> {
    let fixture = Fixture::new(DrainBehavior::Accept).await?;
    let path = fixture
        .run_root
        .join(crate::signed_intent::SIGNED_INTENT_FILE);
    let unavailable_history = b"incomplete existing signed intent";
    std::fs::write(&path, unavailable_history).context("inject unreadable prior witness")?;
    let payload = fixture.invoke(fixture.grant.clone()).await;
    assert!(read_intent(&fixture.run_root).is_err());
    assert_eq!(
        std::fs::read(&path).context("retain prior witness")?,
        unavailable_history
    );
    assert_eq!(
        payload,
        SupervisordPayload::Error {
            code: "operation_indeterminate".to_string(),
            message: "signed operation outcome is indeterminate; refresh before retry".to_string(),
            actual: Some(fixture.before.clone()),
        }
    );
    assert!(
        fixture
            .observed
            .lock()
            .map_err(|_| anyhow::anyhow!("drain evidence lock poisoned"))?
            .is_empty()
    );
    Ok(())
}

#[test]
fn recovery_rpc_preserves_indeterminate_after_real_publication_failure() -> anyhow::Result<()> {
    use crate::release_transaction::ReleaseTransactionKind;
    use crate::release_transaction::write_release_transaction;
    use crate::signed_intent::write_intent;
    use codex_hepta_contracts::Sha256Digest;

    let runtime = tokio::runtime::Builder::new_current_thread()
        .enable_all()
        .build()
        .context("current-thread RPC runtime")?;
    for (point, expected_intent) in [
        (
            "release_transaction.publication_ack",
            SignedIntentStatus::RecoveryRequired,
        ),
        (
            "signed_intent.file_sync",
            SignedIntentStatus::RecoveryRequired,
        ),
        (
            "signed_intent.publication_ack",
            SignedIntentStatus::RolledBack,
        ),
    ] {
        let temporary = tempfile::tempdir().context("temporary recovery fleet")?;
        let root = HeptaFleetRoot::parse(temporary.path().join("fleet"))?;
        let registry = FleetRegistry::initialize(root.clone())?;
        let instance = SingleInstanceLock::acquire(registry.layout().supervisor_lock())?;
        let runtime_modules = crate::DurableRuntimeModuleSupervisorV1::open(
            registry.layout().runtime_module_supervisor_state(),
        )?;
        let workspace = temporary.path().join("workspace");
        std::fs::create_dir(&workspace)?;
        let agent_id = AgentId::parse(AGENT_ID)?;
        registry.register(AgentManifest::new(
            agent_id.clone(),
            WorkspaceBinding::new(workspace.canonicalize()?, &root)?,
            ResourceBudget::local_default(),
        )?)?;
        let source = ReleaseId::parse("recovery-source")?;
        let target = ReleaseId::parse("recovery-target")?;
        for release in [&source, &target] {
            let program = temporary.path().join(release.as_str());
            std::fs::write(&program, b"#!/bin/sh\nexit 0\n")?;
            registry.install_release(release.clone(), &program, Vec::new())?;
            registry.allow_release(&agent_id, release)?;
        }
        registry.compare_and_set_release_state(
            &agent_id,
            /*expected_generation*/ 0,
            Some(source.clone()),
            /*previous*/ None,
        )?;
        let starting = registry.compare_and_transition(
            &agent_id,
            /*expected_generation*/ 0,
            AgentLifecycle::Starting,
        )?;
        registry.compare_and_transition(&agent_id, starting.generation, AgentLifecycle::Failed)?;
        let record = registry.load_agent(&agent_id)?;
        let epoch = SupervisorEpoch::parse(EPOCH)
            .map_err(|error| anyhow::anyhow!("daemon epoch: {error}"))?;
        let authority_epoch = authority_epoch_for_supervisor_epoch(epoch.as_str());
        let source_binding = registry.resolve_release_binding(&agent_id, &source)?;
        let target_binding = registry.resolve_release_binding(&agent_id, &target)?;
        let intent = SignedSupervisorIntent::new(
            Sha256Digest::for_bytes(b"recovery-publication-grant"),
            agent_id.to_string(),
            H7H89ProductionTransition::Upgrade,
            source.to_string(),
            target.to_string(),
            /*expected_control_revision*/ 0,
            record.lifecycle.generation,
            authority_epoch,
            SignedIntentStatus::RecoveryRequired,
        )?;
        write_intent(record.layout.run_root(), &intent)?;
        let transaction = DurableReleaseTransaction::new(
            agent_id.to_string(),
            ReleaseTransactionKind::Upgrade,
            source.to_string(),
            target.to_string(),
            /*rollback_predecessor*/ None,
            Some(source_binding.clone()),
            Some(target_binding),
            record.release_state.generation,
            record.lifecycle.generation,
        )?
        .with_authority(intent.grant_sha256.clone(), authority_epoch)?
        .with_phase(ReleaseTransactionPhase::RecoveryRequired)?;
        write_release_transaction(record.layout.run_root(), &transaction)?;
        let observed = Arc::new(StdMutex::new(Vec::new()));
        let (supervisor, recovered) = Supervisor::recover(
            registry.clone(),
            ObservedDriver {
                registry: registry.clone(),
                behavior: DrainBehavior::Accept,
                observed: Arc::clone(&observed),
            },
            SupervisorConfig::local_default(),
            Instant::now(),
        )?;
        assert_eq!(recovered, TickReport::default());
        let issuer = H7H89ProductionGrantSigner::from_seed(
            "recovery-publication-authority",
            /*signer_epoch*/ 4,
            [9; 32],
        )?;
        let verifier = H7H89ProductionGrantVerifier::new(
            issuer.signer_id(),
            issuer.signer_epoch(),
            issuer.verifying_key(),
        )?;
        let state = Arc::new(DaemonState {
            registry: registry.clone(),
            supervisor: Mutex::new(supervisor),
            runtime_modules: tokio::sync::Mutex::new(runtime_modules),
            supervisor_epoch: epoch,
            production_grant_verifier: Some(verifier),
            observed_faults: AtomicU64::default(),
            _instance: instance,
        });
        let before = runtime.block_on(agent_status(&state, &agent_id))?;
        let now = unix_seconds_now();
        let decision = issuer.sign_recovery(
            &agent_id,
            intent.grant_sha256.clone(),
            intent.intent_sha256.clone(),
            transaction.transaction_sha256.clone(),
            source.to_string(),
            Sha256Digest::parse(source_binding.manifest_sha256).map_err(anyhow::Error::msg)?,
            Sha256Digest::parse(source_binding.agentd_program_sha256)
                .map_err(anyhow::Error::msg)?,
            source_binding
                .matrixd_program_sha256
                .map(Sha256Digest::parse)
                .transpose()
                .map_err(anyhow::Error::msg)?,
            crate::ProductionRecoveryOutcome::RolledBack,
            record.lifecycle.generation,
            authority_epoch,
            now,
            now + 600,
        )?;
        let payload = crate::durability::with_qualification_fault(point, ErrorKind::Other, || {
            runtime.block_on(handle_request(
                Arc::clone(&state),
                SupervisordMethod::ResolveProductionRecovery {
                    fence: before.control_fence.clone(),
                    decision: decision.clone(),
                },
            ))
        });
        assert!(
            matches!(&payload, SupervisordPayload::Error { code, .. } if code == "operation_indeterminate"),
            "{point}: {payload:?}"
        );
        let terminal = read_release_transaction(record.layout.run_root())?
            .context("actually published terminal transaction")?;
        assert_eq!(terminal.phase, ReleaseTransactionPhase::RolledBack);
        assert_eq!(
            terminal.recovery_decision_sha256.as_ref(),
            Some(decision.digest())
        );
        assert_eq!(
            read_intent(record.layout.run_root())?
                .context("retained signed intent")?
                .status,
            expected_intent,
        );
        assert_eq!(
            runtime.block_on(async {
                state
                    .supervisor
                    .lock(SupervisorLockClass::Read)
                    .await
                    .snapshot(&agent_id)
                    .map(|snapshot| snapshot.control_revision)
            }),
            Some(0),
        );
        assert!(observed.lock().expect("driver observations").is_empty());
        drop(state);

        let (reopened, recovered) = Supervisor::recover(
            registry.clone(),
            ObservedDriver {
                registry: registry.clone(),
                behavior: DrainBehavior::Accept,
                observed: Arc::clone(&observed),
            },
            SupervisorConfig::local_default(),
            Instant::now(),
        )?;
        assert_eq!(recovered, TickReport::default());
        assert!(!reopened.production_recovery_required(&agent_id)?);
        assert_eq!(
            read_intent(record.layout.run_root())?
                .context("cold-reconciled signed intent")?
                .status,
            SignedIntentStatus::RolledBack,
        );
        assert_eq!(
            registry.load_agent(&agent_id)?.release_state,
            record.release_state
        );
        assert!(observed.lock().expect("driver observations").is_empty());
    }
    Ok(())
}
