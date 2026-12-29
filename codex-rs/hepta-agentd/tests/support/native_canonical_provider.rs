//! Explicit test-only provider: actual RunStart, seven owner algorithms and original signatures.
use super::policy;
use crate::TestResult;
use crate::owners;
use codex_hepta_agentd::*;
use codex_hepta_context_compiler::compile;
use codex_hepta_infer_worker_host::native_app_server::NativeIntelligenceRunBinding;
use codex_hepta_intelligence::IntuitionQualificationEvidenceV2;
use codex_hepta_intelligence::OwnerBindingV1;
use codex_hepta_intelligence::build_legal_candidates;
use codex_hepta_intuition::canonical_completeness_evidence_payload_v1;
use codex_hepta_intuition::canonical_profile_qualification_payload_v1;
use codex_hepta_intuition::canonical_runtime_commitment_payload_v2;
use codex_hepta_learning_ledger::LearningEvidenceRoleV1;
use codex_hepta_learning_ledger::RunStartRecordV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;
use owners::Signing;
use owners::digest;
use owners::id;
use std::sync::Arc;
use std::sync::Mutex;
use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;

#[path = "native_canonical_evaluation.rs"]
mod evaluation;
#[path = "native_canonical_inputs.rs"]
mod inputs;
#[path = "native_canonical_learning.rs"]
pub(super) mod learning;
#[path = "native_canonical_objective.rs"]
pub(super) mod objective;

pub(super) struct Provider {
    objective: objective::ObjectiveFixture,
    signing: Arc<Signing>,
    host: Arc<AgentdIntuitionPolicyHostV1>,
    owners: Vec<OwnerBindingV1>,
    predecessor: Digest32,
    expected: Mutex<Option<NativeTerminalDecisionV1>>,
    pending_wait: Mutex<Option<Arc<super::provider_wait::ProviderWait>>>,
    pub calls: AtomicUsize,
    pub learning: Option<learning::LearningProvider>,
}

impl Provider {
    pub async fn configure(
        config: AgentdConfig,
        root: &std::path::Path,
        objective: objective::ObjectiveFixture,
        signing: Arc<Signing>,
        host: Arc<AgentdIntuitionPolicyHostV1>,
        predecessor: Digest32,
        learning: Option<learning::LearningProvider>,
    ) -> TestResult<(AgentdConfig, Arc<Self>)> {
        if objective.objective_digest != signing.verifier.objective_digest() {
            return Err("canonical fixture objective does not match learning trust".into());
        }
        let config = objective.configure(config, root).await?;
        let owners = [
            "objective.compiler",
            "utility.ndu",
            "neuron.runtime",
            "prompt.optimizer",
            "intuition.policy",
            "context.compiler",
            "learning.eval",
        ]
        .into_iter()
        .enumerate()
        .map(|(index, owner)| {
            Ok(OwnerBindingV1 {
                owner_id: id(owner)?,
                generation: Generation::new(u64::try_from(index + 1)?)?,
                implementation_digest: digest(&format!("{owner}:impl")),
                key_digest: if owner == "learning.eval" {
                    evaluation::fixture_evaluator_key_digest()
                } else {
                    digest(&format!("{owner}:key"))
                },
                key_epoch: 1,
            })
        })
        .collect::<TestResult<Vec<_>>>()?;
        let key = SigningKey::from_bytes(&[7; 32]);
        let mut authority = IntelligenceAuthorityFileV1 {
            schema_version: 1,
            authority_epoch: 11,
            revocation_frontier_digest: digest("revocation-frontier").to_string(),
            owners: owners
                .iter()
                .map(|owner| IntelligenceAuthorityOwnerFileV1 {
                    owner_id: owner.owner_id.to_string(),
                    generation: owner.generation.get(),
                    implementation_digest: owner.implementation_digest.to_string(),
                    key_digest: owner.key_digest.to_string(),
                    key_epoch: owner.key_epoch,
                })
                .collect(),
            signer_id: "qualification.intelligence-authority".into(),
            signature: Vec::new(),
        };
        let bytes = serde_json::to_vec(&(
            "hepta.agentd.intelligence-authority.v1",
            authority.schema_version,
            authority.authority_epoch,
            &authority.revocation_frontier_digest,
            &authority.owners,
            &authority.signer_id,
        ))?;
        authority.signature = key.sign(&bytes).to_bytes().to_vec();
        let path = root.join("canonical-authority/intelligence.json");
        objective::private_file(&path, &serde_json::to_vec(&authority)?)?;
        let runner = AgentdIntelligenceProductRunnerV1::new(
            path,
            IntelligenceAuthorityVerifierV1 {
                signer_id: authority.signer_id,
                verifying_key: key.verifying_key().to_bytes(),
            },
        )?
        .with_evaluation_trust(evaluation::trust_fixture(
            objective.objective_digest,
            signing.now,
        ))?;
        let provider = Arc::new(Self {
            objective,
            signing,
            host,
            owners,
            predecessor,
            expected: Mutex::new(/*t*/ None),
            pending_wait: Mutex::new(/*t*/ None),
            calls: AtomicUsize::new(/*v*/ 0),
            learning,
        });
        let config = config
            .with_intelligence_product_runner(Arc::new(runner))?
            .with_intelligence_invocation_provider(provider.clone())?;
        Ok((config, provider))
    }

    pub fn hold_request(
        &self,
        identity: &AgentdIdentity,
        run_id: &str,
        sequence: u64,
        expires_at_ms: u64,
        mode: super::provider_wait::WaitMode,
    ) -> TestResult<(
        Arc<super::provider_wait::ProviderWait>,
        AuthBusObjectiveIngress,
    )> {
        let request =
            self.objective
                .request_with_validity(identity, run_id, sequence, expires_at_ms)?;
        let wait = Arc::new(super::provider_wait::ProviderWait::new(mode));
        let mut pending = self.pending_wait.lock().map_err(|_| "provider wait lock")?;
        if pending.is_some() {
            return Err("provider already has a pending wait".into());
        }
        *pending = Some(Arc::clone(&wait));
        Ok((wait, request))
    }

    fn invocation(
        &self,
        identity: &AgentdIdentity,
        record: &RunStartRecordV1,
        selection: Option<&learning::InvocationSelection>,
    ) -> TestResult<AgentdIntelligenceInvocationV1> {
        if record.snapshot.objective_digest != self.objective.objective_digest {
            return Err("actual durable objective changed from the fixture source".into());
        }
        let (intuition, profile) = if let Some(selection) = selection {
            policy::request_for_version(
                record.snapshot.objective_digest,
                selection.selected.revision().generation().get(),
                selection.selected.revision().model_artifact_digest(),
                selection.value,
            )?
        } else {
            policy::request_and_profile(record.snapshot.objective_digest)?
        };
        let host = selection.map_or(&self.host, |selection| selection.selected.host());
        let predecessor = selection.map_or(self.predecessor, |selection| selection.predecessor);
        let (request, mut inputs) =
            inputs::build(&self.objective, record, intuition, self.owners.clone())?;
        let binding = AgentdEvaluationBindingV1 {
            run_id: request.run_id.clone(),
            objective_digest: record.snapshot.objective_digest,
            snapshot_digest: request.snapshot.digest(),
            context_receipt_digest: compile(inputs.context_request.clone())?.context_digest,
            candidate_set_digest: build_legal_candidates(request.legal_candidates.clone())?
                .candidate_set_digest,
            selected_candidate_id: inputs.evaluation_request.candidate_id.clone(),
        };
        inputs.signed_evaluation = Some(evaluation::evidence_fixture(&binding, self.signing.now).1);
        let (mut scoring, assignment) = policy::commitments(&inputs.intuition_request, &profile)?;
        scoring.feature_snapshot_digest = inputs.intuition_request.state_digest;
        let completeness_evidence = self.signing.sign(
            LearningEvidenceRoleV1::Generator,
            &canonical_completeness_evidence_payload_v1(&inputs.intuition_request)?,
        )?;
        let profile_qualification_evidence = self.signing.sign(
            LearningEvidenceRoleV1::Evaluator,
            &canonical_profile_qualification_payload_v1(&profile)?,
        )?;
        let runtime_evidence = self.signing.sign(
            LearningEvidenceRoleV1::Observer,
            &canonical_runtime_commitment_payload_v2(
                &inputs.intuition_request,
                &profile,
                &scoring,
                &assignment,
            )?,
        )?;
        let prepared = host.prepare_v3(
            &identity.agent_id,
            identity.spawn_generation,
            inputs.intuition_request.clone(),
            profile.clone(),
            scoring.clone(),
            assignment.clone(),
            IntuitionQualificationEvidenceV2 {
                completeness: &completeness_evidence,
                profile_qualification: &profile_qualification_evidence,
                runtime: &runtime_evidence,
            },
            request.run_id.clone(),
            request.snapshot.digest(),
            owners::now_ms()?,
        )?;
        let evidence = self.signing.sign(
            LearningEvidenceRoleV1::Generator,
            &prepared
                .decision_signing_payload()?
                .ok_or("canonical fixture did not select")?,
        )?;
        let original = NativeTerminalDecisionV1 {
            predecessor,
            decision: prepared
                .production_decision()
                .ok_or("canonical fixture has no Decision")?
                .clone(),
            evidence: evidence.clone(),
        };
        *self.expected.lock().map_err(|_| "fixture original lock")? = Some(original);
        Ok(AgentdIntelligenceInvocationV1 {
            request,
            inputs,
            intuition_product: Some(AgentdIntuitionProductInvocationV1 {
                profile,
                scoring,
                assignment,
                completeness_evidence,
                profile_qualification_evidence,
                runtime_evidence,
                expected_ledger_head: predecessor,
                decision_evidence: Some(evidence),
            }),
        })
    }

    pub async fn admit(
        &self,
        identity: &AgentdIdentity,
        handle: &SharedTerminalRuntimeHandleV1,
    ) -> TestResult<(
        NativeTerminalDecisionV1,
        NativeIntelligenceRunBinding,
        codex_hepta_agent_protocol::ObjectiveRunAdmission,
    )> {
        self.admit_run(
            identity,
            handle,
            "canonical.native.run",
            /*sequence*/ 1,
        )
        .await
    }

    pub async fn admit_run(
        &self,
        identity: &AgentdIdentity,
        handle: &SharedTerminalRuntimeHandleV1,
        run_id: &str,
        sequence: u64,
    ) -> TestResult<(
        NativeTerminalDecisionV1,
        NativeIntelligenceRunBinding,
        codex_hepta_agent_protocol::ObjectiveRunAdmission,
    )> {
        let client = AgentdClient::new(
            identity.control_socket.clone(),
            identity.agent_id.clone(),
            identity.spawn_generation,
        )?;
        let expected_calls = self.calls.load(Ordering::SeqCst) + 1;
        let ObjectiveStartOutcome::Admitted { receipt } = client
            .objective_start(self.objective.request_for_run(identity, run_id, sequence)?)
            .await?
        else {
            return Err("actual signed canonical objective conflicted".into());
        };
        let run = client
            .run_status(receipt.run_id.clone())
            .await?
            .ok_or("canonical run was not attached")?;
        let SharedTerminalRuntimeReplyV1::RetainedPolicyDecision(Some(original)) = handle
            .call(SharedTerminalRuntimeRequestV1::RetainedPolicyDecision {
                episode_id: id(&receipt.run_id)?,
            })
            .await?
        else {
            return Err("canonical product did not retain its original".into());
        };
        assert_eq!(
            Some(&*original),
            self.expected
                .lock()
                .map_err(|_| "fixture original lock")?
                .as_ref()
        );
        assert_eq!(self.calls.load(Ordering::SeqCst), expected_calls);
        assert_eq!(run.phase, AgentRunPhase::ContextAttached);
        Ok((
            *original,
            NativeIntelligenceRunBinding {
                run_id: receipt.run_id.clone(),
                expected_revision: run.revision,
                context_digest: run.context_digest.ok_or("canonical context missing")?,
                envelope_digest: run
                    .compilation_receipt_digest
                    .ok_or("canonical envelope missing")?,
            },
            receipt,
        ))
    }
}

impl AgentdIntelligenceInvocationProviderV1 for Provider {
    fn build_async<'a>(
        &'a self,
        identity: &'a AgentdIdentity,
        record: &'a RunStartRecordV1,
    ) -> std::pin::Pin<
        Box<
            dyn std::future::Future<Output = Result<AgentdIntelligenceInvocationV1, AgentdError>>
                + Send
                + 'a,
        >,
    > {
        Box::pin(async move {
            let wait = self
                .pending_wait
                .lock()
                .map_err(|_| AgentdError::Protocol("fixture provider wait lock".into()))?
                .take();
            if let Some(wait) = &wait
                && wait.cooperative()
            {
                wait.suspend(record).await?;
            }
            let invocation = if let Some(learning) = &self.learning {
                self.calls.fetch_add(/*val*/ 1, Ordering::SeqCst);
                let selection = learning.prepare().await.map_err(|error| {
                    AgentdError::Invalid(format!("canonical selected model: {error}"))
                })?;
                self.invocation(identity, record, Some(&selection))
                    .map_err(|error| {
                        AgentdError::Invalid(format!("canonical selected invocation: {error}"))
                    })?
            } else {
                self.build(identity, record)?
            };
            if let Some(wait) = wait {
                wait.return_after_expiry(record)?;
            }
            Ok(invocation)
        })
    }

    fn build(
        &self,
        identity: &AgentdIdentity,
        record: &RunStartRecordV1,
    ) -> Result<AgentdIntelligenceInvocationV1, AgentdError> {
        self.calls.fetch_add(/*val*/ 1, Ordering::SeqCst);
        self.invocation(identity, record, /*selection*/ None)
            .map_err(|error| AgentdError::Invalid(format!("canonical fixture provider: {error}")))
    }
}
