//! Qualification keys with real Memory, run lifecycle and ledger owners.
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_learning_ledger::AuthenticatedOutcomeV1;
use codex_hepta_learning_ledger::LearningEvidenceRoleV1;
use codex_hepta_learning_ledger::OutcomeTerminalityV1;
use codex_hepta_learning_ledger::OutcomeWatermarkV1;
use codex_hepta_learning_ledger::decision_signing_payload_v2;
use codex_hepta_learning_ledger::outcome_signing_payload_v2;
use codex_hepta_memory::*;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;

use crate::NativeTerminalBoundaryV1;
use crate::NativeTerminalCaptureBindingV1;
use crate::NativeTerminalDecisionV1;
use crate::NativeTerminalObservationV1;
use crate::NativeTerminalPhysicalStatusV1;
use crate::PreparedNativeTerminalCaptureV1;
use crate::SharedTerminalRuntimeReplyV1 as Reply;
use crate::SharedTerminalRuntimeRequestV1 as Request;
use crate::SignedNativeTerminalOutcomeV1;
use crate::native_terminal_outcome_relation_payload_v1;

use super::super::support::Fixture;
use super::super::support::WitnessMode;
use super::super::support::decision;
use super::super::support::digest;
use super::super::support::id;

pub(crate) struct Capture {
    pub fixture: Fixture,
    pub source: SharedExperienceUseV1,
    pub access: CognitiveAccess,
    pub grant: SharedExperienceGrantV1,
    pub original: NativeTerminalDecisionV1,
    pub observation: NativeTerminalObservationV1,
}

async fn run_method(fixture: &Fixture, method: crate::AgentdMethod) -> crate::AgentRunReceipt {
    let response = fixture
        .state
        .response(1, fixture.identity.spawn_generation, method)
        .await
        .expect("actual run control");
    let crate::AgentdPayload::RunReceipt(receipt) = response.payload else {
        panic!("run control did not return its actual receipt");
    };
    receipt
}

impl Capture {
    pub async fn new() -> Self {
        let fixture = Fixture::new(WitnessMode::Writable).await;
        fixture.state.mark_app_server_ready().expect("ready");
        let access = CognitiveAccess::agent_private(fixture.source.owner_agent_id().clone());
        let now = crate::authbus_ingress::now_ms().expect("clock");
        let seconds = i64::try_from(now / 1_000).expect("Unix seconds");
        let citation = fixture
            .source
            .append_source(
                &access,
                &SourceDraft {
                    scope: CognitiveScope::AgentPrivate,
                    kind: LedgerSourceKind::PersistedToolResult,
                    event_key: "native.qualification.observations".into(),
                    content: b"qualification observations for fixed terminal actions".to_vec(),
                    observed_at_unix_seconds: seconds,
                },
            )
            .await
            .expect("source");
        let memory = fixture
            .source
            .remember_memory(
                &access,
                &MemoryDraft {
                    stable_key: "native.qualification.replay".into(),
                    revision: MemoryRevisionDraft {
                        scope: CognitiveScope::AgentPrivate,
                        content: "qualification observations for fixed terminal actions".into(),
                        verification: MemoryVerification::Verified,
                        lifecycle: MemoryLifecycleState::Active,
                        valid_from_unix_seconds: seconds,
                        valid_to_unix_seconds: None,
                        citations: vec![citation],
                    },
                },
            )
            .await
            .expect("Memory");
        let grant = SharedExperienceGrantV1 {
            memory_id: memory.id.memory_id,
            memory_revision: memory.id.revision,
            consumer: FederationConsumerAccess::new(
                fixture.identity.agent_id.clone(),
                codex_hepta_memory::workspace_binding_digest(&fixture.identity.workspace),
            ),
            purpose: SharedExperiencePurposeV1::Replay {
                parameter_scope: "native.terminal".into(),
                artifact_consumer: fixture.identity.agent_id.clone(),
            },
            expires_at_unix_seconds: seconds + 3_600,
        };
        let first_revision = 0;
        let source = fixture
            .source
            .grant_shared_experience(&access, &grant, first_revision)
            .await
            .expect("explicit fixture Replay grant");

        let request = decision("native-capture");
        let evidence = fixture.signing.sign(
            LearningEvidenceRoleV1::Generator,
            &decision_signing_payload_v2(&request).expect("Decision payload"),
        );
        fixture
            .learning
            .append_decision(
                Digest32::ZERO,
                request.clone(),
                evidence.clone(),
                crate::authbus_ingress::now_ms().expect("clock"),
            )
            .expect("existing production sink ACK");
        let original = NativeTerminalDecisionV1 {
            predecessor: Digest32::ZERO,
            decision: request,
            evidence,
        };
        let observation =
            Self::observe_terminal(&fixture, &original, || b"fixture physical output".to_vec())
                .await;
        Self {
            fixture,
            source,
            access,
            grant,
            original,
            observation,
        }
    }

    pub async fn observe_terminal(
        fixture: &Fixture,
        original: &NativeTerminalDecisionV1,
        operation: impl FnOnce() -> Vec<u8>,
    ) -> NativeTerminalObservationV1 {
        let now = crate::authbus_ingress::now_ms().expect("clock");
        let generation = fixture
            .state
            .current_generation()
            .expect("Fleet generation");
        let mut material = b"hepta:agentd:objective-fence:v1\0".to_vec();
        material.extend_from_slice(fixture.identity.agent_id.as_str().as_bytes());
        material.extend_from_slice(&fixture.identity.spawn_generation.to_be_bytes());
        material.extend_from_slice(&generation.to_be_bytes());
        let snapshot = crate::AgentRunSnapshot {
            run_id: original.decision.episode_id.to_string(),
            request_digest: digest("capture-request").to_string(),
            objective_digest: original.decision.objective_digest.to_string(),
            body_digest: digest("capture-body").to_string(),
            artifact_set_digest: digest("capture-artifacts").to_string(),
            authority_epoch: 7,
            generation,
            fence_digest: Sha256Digest::for_bytes(&material).as_str().to_string(),
            deadline_ms: now + 30_000,
        };
        let admitted = run_method(
            fixture,
            crate::AgentdMethod::RunStart {
                snapshot: snapshot.clone(),
            },
        )
        .await;
        let context = digest("capture-context");
        let envelope = digest("capture-envelope");
        let attached = run_method(
            fixture,
            crate::AgentdMethod::RunAttachContext {
                expected_revision: admitted.revision,
                attachment: crate::AgentContextAttachment {
                    run_id: snapshot.run_id.clone(),
                    request_digest: snapshot.request_digest,
                    objective_digest: snapshot.objective_digest,
                    body_digest: snapshot.body_digest,
                    artifact_set_digest: snapshot.artifact_set_digest,
                    authority_epoch: snapshot.authority_epoch,
                    generation,
                    fence_digest: snapshot.fence_digest,
                    deadline_ms: snapshot.deadline_ms,
                    context_digest: context.to_string(),
                    compilation_receipt_digest: envelope.to_string(),
                },
            },
        )
        .await;
        let dispatched = run_method(
            fixture,
            crate::AgentdMethod::RunMarkDispatched {
                run_id: snapshot.run_id.clone(),
                expected_revision: attached.revision,
            },
        )
        .await;
        let output = operation();
        run_method(
            fixture,
            crate::AgentdMethod::RunObserveTerminal {
                run_id: snapshot.run_id,
                expected_revision: dispatched.revision,
                phase: crate::AgentRunPhase::Succeeded,
                terminal_observed: true,
            },
        )
        .await;
        NativeTerminalObservationV1 {
            agent_id: fixture.identity.agent_id.clone(),
            spawn_generation: fixture.identity.spawn_generation,
            run_id: original.decision.episode_id.clone(),
            handoff_revision: attached.revision,
            context_digest: context,
            envelope_digest: envelope,
            operation_id: id("capture.operation"),
            native_payload_digest: digest("capture.native-payload"),
            thread_id: id("capture.thread"),
            turn_id: id("capture.turn"),
            model: "fixture-model".into(),
            model_provider: "fixture-provider".into(),
            codex_request_digest: digest("capture.codex-request"),
            source_admission_digest: digest("capture.source-admission"),
            correlation_digest: digest("capture.exact-correlation"),
            output_digest: Digest32::of_bytes(&output),
            output_tokens: None,
            physical_status: NativeTerminalPhysicalStatusV1::Completed,
            boundary: NativeTerminalBoundaryV1::Succeeded,
        }
    }

    pub async fn prepare(&self) -> Box<PreparedNativeTerminalCaptureV1> {
        let Reply::NativeTerminalPrepared(prepared) = self
            .fixture
            .handle
            .call(Request::PrepareNativeTerminal {
                policy_id: self.source.policy_id().clone(),
                observation: Box::new(self.observation.clone()),
                decision: Box::new(self.original.clone()),
            })
            .await
            .expect("capture Prepare")
        else {
            panic!("expected Prepare");
        };
        prepared
    }

    pub fn signed(
        &self,
        binding: &NativeTerminalCaptureBindingV1,
        censored: bool,
        expires_at: u64,
    ) -> SignedNativeTerminalOutcomeV1 {
        let now = crate::authbus_ingress::now_ms().expect("clock");
        let outcome = AuthenticatedOutcomeV1 {
            record_id: id("capture.outcome-record"),
            outcome_id: id("capture.outcome"),
            episode_id: binding.observation.run_id.clone(),
            observer: self.fixture.signing.principals[1].clone(),
            observed_at: if censored { None } else { Some(now - 10) },
            value: if censored { None } else { Some(FixedQ32::ONE) },
            unit_profile_digest: digest("capture.units"),
            support_digest: binding.outcome_support_digest().expect("typed support"),
            watermark: OutcomeWatermarkV1 {
                latest_observable_at: now,
                expected_delay_profile_digest: digest("capture.delay"),
                terminality: if censored {
                    OutcomeTerminalityV1::Censored
                } else {
                    OutcomeTerminalityV1::Terminal
                },
                censoring_reason: censored.then(|| id("independent-observation-not-available")),
                correction_predecessor: None,
                finalized_at: Some(now),
            },
        };
        let outcome_evidence = self.fixture.signing.sign_until(
            LearningEvidenceRoleV1::Observer,
            &outcome_signing_payload_v2(&outcome),
            expires_at,
        );
        let relation_evidence = self.fixture.signing.sign_until(
            LearningEvidenceRoleV1::Observer,
            &native_terminal_outcome_relation_payload_v1(binding, &outcome).expect("relation"),
            expires_at,
        );
        SignedNativeTerminalOutcomeV1 {
            outcome,
            outcome_evidence,
            relation_evidence,
        }
    }

    pub fn records(&self) -> Vec<codex_hepta_learning_ledger::LedgerRecord> {
        self.fixture
            .learning
            .with_writer(|writer| writer.snapshot())
            .expect("owner")
            .expect("snapshot")
            .records()
            .to_vec()
    }
}
