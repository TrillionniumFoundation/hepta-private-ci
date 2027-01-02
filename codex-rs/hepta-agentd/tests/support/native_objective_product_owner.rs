//! Host-owned inputs at the public ObjectiveStart boundary. This fixture only
//! signs the owner's pure preparation; the original canonical runtime commits
//! the Decision through the same sole learning writer used by SharedTerminal.
use std::path::Path;
use std::sync::Arc;
use std::sync::Mutex;

use codex_hepta_agentd::*;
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
use codex_hepta_types::StableId;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;

use super::TestResult;
use super::objective_evaluation as evaluation;
use super::objective_inputs as inputs;
use super::objective_memory::MemoryEvidence;
use super::objective_policy as policy;
use super::objective_source::ObjectiveSource;
use super::owners;

#[derive(Clone)]
pub(super) struct PublishedInputs {
    pub record: RunStartRecordV1,
    pub expected: inputs::ExpectedOwnerOutputs,
    pub original: NativeTerminalDecisionV1,
}

pub(super) struct ObjectiveOwner {
    pub source: Arc<ObjectiveSource>,
    pub memory: MemoryEvidence,
    policy: Arc<AgentdIntuitionPolicyHostV1>,
    signing: Arc<owners::Signing>,
    owners: Vec<OwnerBindingV1>,
    evaluator_now_ms: u64,
    predecessor: Mutex<Option<Digest32>>,
    published: Mutex<Option<PublishedInputs>>,
}

impl ObjectiveOwner {
    pub fn new(
        source: Arc<ObjectiveSource>,
        memory: MemoryEvidence,
        policy: Arc<AgentdIntuitionPolicyHostV1>,
        signing: Arc<owners::Signing>,
        evaluator_now_ms: u64,
    ) -> TestResult<Self> {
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
                owner_id: StableId::new(owner)?,
                generation: Generation::new(u64::try_from(index)? + 1)?,
                implementation_digest: owners::digest(&format!("{owner}:impl")),
                key_digest: if owner == "learning.eval" {
                    evaluation::fixture_evaluator_key_digest()
                } else {
                    owners::digest(&format!("{owner}:key"))
                },
                key_epoch: u64::try_from(index)? + 1,
            })
        })
        .collect::<TestResult<Vec<_>>>()?;
        Ok(Self {
            source,
            memory,
            policy,
            signing,
            owners,
            evaluator_now_ms,
            predecessor: Mutex::new(None),
            published: Mutex::new(None),
        })
    }

    pub fn configure(
        self: &Arc<Self>,
        config: AgentdConfig,
        root: &Path,
    ) -> TestResult<AgentdConfig> {
        let key = SigningKey::from_bytes(&[7; 32]);
        let not_before_ms = owners::now_ms()?;
        let expires_at_ms = not_before_ms
            .checked_add(60_000)
            .ok_or("authority fixture expiry overflow")?;
        let mut authority = IntelligenceAuthorityFileV1 {
            schema_version: 2,
            authority_epoch: 11,
            not_before_ms,
            expires_at_ms,
            signer_key_epoch: 1,
            revocation_frontier_digest: owners::digest("revocation-frontier").to_string(),
            owners: self
                .owners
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
        // Use the exact production schema-2 signing grammar with host-owned trust.
        let payload = intelligence_authority_signing_payload_v2(&authority)?;
        authority.signature = key.sign(&payload).to_bytes().to_vec();
        let path = root.join("objective-intelligence-authority.json");
        use std::io::Write;
        use std::os::unix::fs::OpenOptionsExt;
        let mut file = std::fs::OpenOptions::new()
            .create_new(true)
            .write(true)
            .mode(0o600)
            .open(&path)?;
        file.write_all(&serde_json::to_vec(&authority)?)?;
        file.sync_all()?;
        use std::os::unix::fs::DirBuilderExt;
        let floor_directory = root.join("objective-intelligence-authority-floor");
        std::fs::DirBuilder::new()
            .mode(0o700)
            .create(&floor_directory)?;
        // Independent host checkpoint; never seed trust from the candidate JSON.
        let floor = Arc::new(IntelligenceAuthorityRollbackGuardV1::provision(
            &floor_directory.join("floor.json"),
            1,
            owners::digest("objective.host-provisioned-authority-floor.v1"),
        )?);
        let runner = AgentdIntelligenceProductRunnerV1::new(
            path,
            IntelligenceAuthorityVerifierV1 {
                signer_id: authority.signer_id,
                verifying_key: key.verifying_key().to_bytes(),
                signer_key_epoch: 1,
            },
            floor,
        )?
        .with_evaluation_trust(evaluation::trust_fixture(
            self.source.objective_digest,
            self.evaluator_now_ms,
        ))?;
        Ok(config
            .with_intelligence_product_runner(Arc::new(runner))?
            .with_intelligence_invocation_provider(
                Arc::clone(self) as Arc<dyn AgentdIntelligenceInvocationProviderV1>
            )?)
    }

    pub fn arm_original_predecessor(&self, predecessor: Digest32) -> TestResult<()> {
        let mut slot = self
            .predecessor
            .lock()
            .map_err(|_| "objective predecessor poisoned")?;
        if slot.is_some()
            || self
                .published
                .lock()
                .map_err(|_| "objective observation poisoned")?
                .is_some()
        {
            return Err("original Objective fixture cannot be armed twice".into());
        }
        *slot = Some(predecessor);
        Ok(())
    }

    pub fn published(&self) -> TestResult<PublishedInputs> {
        self.published
            .lock()
            .map_err(|_| "objective observation poisoned")?
            .clone()
            .ok_or_else(|| "actual Objective provider was not called".into())
    }

    fn build_actual(
        &self,
        identity: &AgentdIdentity,
        record: &RunStartRecordV1,
    ) -> TestResult<AgentdIntelligenceInvocationV1> {
        let predecessor = self
            .predecessor
            .lock()
            .map_err(|_| "objective predecessor poisoned")?
            .take()
            .ok_or("actual SharedTerminal predecessor was not supplied")?;
        let now = owners::now_ms()?;
        let mut value = inputs::build(&self.source, &self.memory, record, &self.owners, now)?;
        let legal = build_legal_candidates(value.request.legal_candidates.clone())?;
        let binding = AgentdEvaluationBindingV1 {
            run_id: record.snapshot.run_id.clone(),
            objective_digest: record.snapshot.objective_digest,
            snapshot_digest: value.expected.snapshot_digest,
            context_receipt_digest: value.expected.context_digest,
            candidate_set_digest: legal.candidate_set_digest,
            selected_candidate_id: StableId::new("action.read")?,
        };
        let (_, signed) = evaluation::evidence_fixture(&binding, self.evaluator_now_ms);
        value.inputs.signed_evaluation = Some(signed);
        let profile = policy::profile()?;
        let request = &value.inputs.intuition_request;
        let (scoring, assignment) =
            policy::commitments(request, &profile, self.memory.approved_snapshot)?;
        let completeness_evidence = self.signing.sign(
            LearningEvidenceRoleV1::Generator,
            &canonical_completeness_evidence_payload_v1(request)?,
        )?;
        let profile_qualification_evidence = self.signing.sign(
            LearningEvidenceRoleV1::Evaluator,
            &canonical_profile_qualification_payload_v1(&profile)?,
        )?;
        let runtime_evidence = self.signing.sign(
            LearningEvidenceRoleV1::Observer,
            &canonical_runtime_commitment_payload_v2(request, &profile, &scoring, &assignment)?,
        )?;
        let prepared = self.policy.prepare_v3(
            &identity.agent_id,
            identity.spawn_generation,
            request.clone(),
            profile.clone(),
            scoring.clone(),
            assignment.clone(),
            IntuitionQualificationEvidenceV2 {
                completeness: &completeness_evidence,
                profile_qualification: &profile_qualification_evidence,
                runtime: &runtime_evidence,
            },
            record.snapshot.run_id.clone(),
            agentd_intelligence_decision_snapshot_digest_v1(
                record,
                value.expected.snapshot_digest,
            )?,
            now,
        )?;
        let decision = prepared
            .production_decision()
            .cloned()
            .ok_or("real supported Objective path did not select its read action")?;
        let payload = prepared
            .decision_signing_payload()?
            .ok_or("selected original policy lacks Decision signing payload")?;
        let evidence = self
            .signing
            .sign(LearningEvidenceRoleV1::Generator, &payload)?;
        let observation = PublishedInputs {
            record: record.clone(),
            expected: value.expected,
            original: NativeTerminalDecisionV1 {
                predecessor,
                decision,
                evidence: evidence.clone(),
            },
        };
        let mut published = self
            .published
            .lock()
            .map_err(|_| "objective observation poisoned")?;
        if published.is_some() {
            return Err("Objective owner unexpectedly executed twice".into());
        }
        *published = Some(observation);
        Ok(AgentdIntelligenceInvocationV1 {
            request: value.request,
            inputs: value.inputs,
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
}

impl AgentdIntelligenceInvocationProviderV1 for ObjectiveOwner {
    fn build(
        &self,
        published: &codex_hepta_agentd::AgentdPublishedRunStartV1<'_>,
    ) -> Result<AgentdIntelligenceInvocationV1, AgentdError> {
        let identity = published.identity();
        let record = published.record();
        self.build_actual(identity, record)
            .map_err(|error| AgentdError::Invalid(format!("Objective product fixture: {error}")))
    }
}
