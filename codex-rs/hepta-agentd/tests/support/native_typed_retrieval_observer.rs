//! Explicit fixture authority over the original opaque turn and signed owners.
//! Censored evidence tests custody; it makes no utility or calibration claim.
use crate::TestResult;
use crate::owners;
use crate::owners::digest;
use crate::owners::id;
use codex_hepta_agentd::NativeTerminalDecisionV1;
use codex_hepta_agentd::SignedNativeTerminalOutcomeV1;
use codex_hepta_agentd::native_typed_retrieval_outcome_relation_payload_v3;
use codex_hepta_infer_worker_host::native_app_server::*;
use codex_hepta_learning_ledger::AuthenticatedOutcomeV1;
use codex_hepta_learning_ledger::LearningEvidenceRoleV1;
use codex_hepta_learning_ledger::OutcomeTerminalityV1;
use codex_hepta_learning_ledger::OutcomeWatermarkV1;
use codex_hepta_learning_ledger::outcome_signing_payload_v2;
use codex_hepta_memory::SharedExperienceUseV1;
use codex_hepta_neuron::FileAnchorWitnessStore;
use codex_hepta_neuron::JournalScope;
use codex_hepta_types::Generation;
use std::fs::OpenOptions;
use std::fs::Permissions;
use std::os::unix::fs::OpenOptionsExt;
use std::os::unix::fs::PermissionsExt;
use std::path::Path;
use std::sync::Arc;
use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;
use std::time::Duration;
use tokio::net::UnixListener;
use tokio_util::sync::CancellationToken;

pub(super) struct Authority {
    signing: Arc<owners::Signing>,
    original: NativeTerminalDecisionV1,
    source: SharedExperienceUseV1,
    calls: Arc<AtomicUsize>,
}

impl NativeObservedOutcomeAuthorityV1 for Authority {
    async fn observe(
        &self,
        _: &NativeObserverRequestV1,
        _: &NativeObserverPayloadV1,
        _: &NativeObservedTurnV1,
    ) -> TestResult<SignedNativeTerminalOutcomeV1> {
        Err("fixture requires explicit typed retrieval profile".into())
    }

    async fn observe_typed_retrieval(
        &self,
        _: &NativeObserverRequestV1,
        payload: &NativeTypedRetrievalObserverPayloadV3,
        observed: &NativeObservedTurnV1,
    ) -> TestResult<SignedNativeTerminalOutcomeV1> {
        self.calls.fetch_add(1, Ordering::SeqCst);
        let binding = payload.binding()?;
        if binding.terminal.decision_record_id != self.original.decision.record_id
            || binding.terminal.observation.run_id != self.original.decision.episode_id
            || binding.terminal.source_policy_id.to_string() != self.source.policy_id().as_str()
            || observed.output_payload() != serde_json::to_vec(&payload.output)?
            || !payload.output.succeeded()
        {
            return Err("fixture original Decision/source/physical output differs".into());
        }
        let now = owners::now_ms()?;
        let outcome = AuthenticatedOutcomeV1 {
            record_id: id("typed-physical-outcome-record")?,
            outcome_id: id("typed-physical-outcome")?,
            episode_id: binding.terminal.observation.run_id.clone(),
            observer: self.signing.principals[1].clone(),
            observed_at: None,
            value: None,
            unit_profile_digest: digest("typed-physical-units"),
            support_digest: binding.outcome_support_digest()?,
            watermark: OutcomeWatermarkV1 {
                latest_observable_at: now,
                expected_delay_profile_digest: digest("typed-physical-delay"),
                terminality: OutcomeTerminalityV1::Censored,
                censoring_reason: Some(id("independent-utility-not-measured")?),
                correction_predecessor: None,
                finalized_at: Some(now),
            },
        };
        Ok(SignedNativeTerminalOutcomeV1 {
            outcome_evidence: self.signing.sign(
                LearningEvidenceRoleV1::Observer,
                &outcome_signing_payload_v2(&outcome),
            )?,
            relation_evidence: self.signing.sign(
                LearningEvidenceRoleV1::Observer,
                &native_typed_retrieval_outcome_relation_payload_v3(&binding, &outcome)?,
            )?,
            outcome,
        })
    }
}

pub(super) struct Observer {
    pub client: UnixNativeTerminalObserverV1,
    pub config: UnixNativeObserverConfigV1,
    pub calls: Arc<AtomicUsize>,
    cancellation: CancellationToken,
    task: tokio::task::JoinHandle<TestResult<()>>,
}

impl Observer {
    pub fn start(
        root: &Path,
        observations: Arc<NativeTurnObservationOwnerV1>,
        signing: Arc<owners::Signing>,
        original: NativeTerminalDecisionV1,
        source: SharedExperienceUseV1,
    ) -> TestResult<Self> {
        let config = UnixNativeObserverConfigV1 {
            socket: root.join("observer.sock"),
            uid: rustix::process::geteuid().as_raw(),
            principal_id: signing.principals[1].principal_id.clone(),
            timeout: Duration::from_secs(5),
        };
        let client = UnixNativeTerminalObserverV1::new(config.clone())?;
        let listener = UnixListener::bind(&config.socket)?;
        std::fs::set_permissions(&config.socket, Permissions::from_mode(0o600))?;
        let create = |name: &str| {
            OpenOptions::new()
                .read(true)
                .write(true)
                .create_new(true)
                .mode(0o600)
                .open(root.join(name))
        };
        let file = create("observer.attempts")?;
        let witness = FileAnchorWitnessStore::open(
            create("observer.witness")?,
            JournalScope {
                scope_digest: client.endpoint_digest(),
                objective_digest: original.decision.objective_digest,
            },
            Generation::new(1)?,
            /*max_records*/ 8,
        )?;
        std::fs::File::open(root)?.sync_all()?;
        let calls = Arc::new(AtomicUsize::new(0));
        let server = UnixNativeTerminalObserverServerV1::new(
            listener,
            config.clone(),
            config.uid,
            observations,
            Authority {
                signing,
                original,
                source,
                calls: Arc::clone(&calls),
            },
            NativeObserverAttemptStorageV1 {
                file,
                witness: Box::new(witness),
                maximum_attempts: 8,
            },
        )?;
        let cancellation = CancellationToken::new();
        let task = tokio::spawn(server.serve(cancellation.clone()));
        Ok(Self {
            client,
            config,
            calls,
            cancellation,
            task,
        })
    }

    pub async fn shutdown(self) -> TestResult<()> {
        self.cancellation.cancel();
        self.task.await??;
        Ok(())
    }
}
