//! Real in-process Agentd serving, Fleet, SQLite and signed policy fixtures.
//!
//! Readiness is established with the existing owner startup methods; this is
//! not an App Server/control-socket/ObjectiveStart end-to-end fixture.

use std::fs::File;
use std::fs::OpenOptions;
use std::path::PathBuf;
use std::sync::Arc;

use anyhow::Context as _;
use anyhow::Result;
use codex_hepta_cognitive_store::DurableCognitiveStore;
use codex_hepta_contracts::AgentId;
use codex_hepta_fleet::AgentLifecycle;
use codex_hepta_fleet::AgentManifest;
use codex_hepta_fleet::FleetRegistry;
use codex_hepta_fleet::ResourceBudget;
use codex_hepta_fleet::WorkspaceBinding;
use codex_hepta_intuition::AssignmentCommitmentV2;
use codex_hepta_intuition::CalibratedDecisionRequestV1;
use codex_hepta_intuition::CanonicalPolicyProfileV1;
use codex_hepta_intuition::CanonicalRiskRuleV1;
use codex_hepta_intuition::LearnedScorerContractV1;
use codex_hepta_intuition::PolicyGeneration;
use codex_hepta_intuition::ProductionDispositionV1;
use codex_hepta_intuition::ScoringCommitmentV2;
use codex_hepta_intuition::canonical_assignment_distribution_digest_v2;
use codex_hepta_intuition::canonical_candidate_identity_digest_v2;
use codex_hepta_intuition::canonical_completeness_evidence_payload_v1;
use codex_hepta_intuition::canonical_policy_profile_digest_v1;
use codex_hepta_intuition::canonical_profile_qualification_payload_v1;
use codex_hepta_intuition::canonical_runtime_commitment_payload_v2;
use codex_hepta_intuition::canonical_scored_outputs_digest_v2;
use codex_hepta_learning_ledger::DurableLedger;
use codex_hepta_learning_ledger::LearningEvidenceRoleV1;
use codex_hepta_learning_ledger::LedgerAnchor;
use codex_hepta_learning_ledger::LedgerRecovery;
use codex_hepta_learning_ledger::LedgerWitnessStore;
use codex_hepta_learning_ledger::LedgerWriter;
use codex_hepta_paths::HeptaFleetRoot;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use pretty_assertions::assert_eq;

use crate::AgentdIdentity;
use crate::AgentdIntuitionDecisionReceiptV2;
use crate::AgentdIntuitionPolicyHostV1;
use crate::AgentdIntuitionPolicyPinsV2;
use crate::IntuitionPolicyLearningSink;
use crate::intelligence_ingress::AgentdIntuitionProductInvocationV1;
use crate::intelligence_product::AgentdIntelligenceProductOutcomeV1;
use crate::intuition_policy_serving::ServingProfile;
use crate::state::AgentdState;

#[path = "intuition_policy_parity_admission_signing.rs"]
mod signing;
use signing::digest;
use signing::id;

const EVENT_CAPACITY: usize = 32;
const LEDGER_CAPACITY: usize = 64;
const INITIAL_GENERATION: u64 = 0;
const SPAWN_GENERATION: u64 = 1;

pub(super) struct Fixture {
    pub(super) state: AgentdState,
    pub(super) canonical: AgentdIntelligenceProductOutcomeV1,
    pub(super) request: CalibratedDecisionRequestV1,
    pub(super) episode_id: StableId,
    pub(super) run_snapshot_digest: Digest32,
    pub(super) now: u64,
    product: AgentdIntuitionProductInvocationV1,
    learning: Arc<IntuitionPolicyLearningSink>,
    ledger_path: PathBuf,
    witness_path: PathBuf,
    binding: Digest32,
    directory: tempfile::TempDir,
}

impl Fixture {
    pub(super) async fn new() -> Result<Self> {
        let directory = tempfile::tempdir()?;
        let root = directory.path().canonicalize()?;
        let fleet_path = root.join("fleet");
        let fleet = HeptaFleetRoot::parse(fleet_path.clone())?;
        let registry = FleetRegistry::initialize(fleet.clone())?;
        let workspace = root.join("workspace");
        std::fs::create_dir(&workspace)?;
        let workspace = workspace.canonicalize()?;
        let agent_id = AgentId::parse("019153a4-3088-7e03-a56a-9b1964f75dde")?;
        let manifest = AgentManifest::new(
            agent_id.clone(),
            WorkspaceBinding::new(&workspace, &fleet)?,
            ResourceBudget::local_default(),
        )?;
        let record = registry.register(manifest)?;
        registry.compare_and_transition(&agent_id, INITIAL_GENERATION, AgentLifecycle::Starting)?;
        std::fs::create_dir_all(record.layout.home_root())?;
        std::fs::create_dir_all(record.layout.run_root())?;
        let identity = AgentdIdentity {
            agent_id: agent_id.clone(),
            layout: record.layout.clone(),
            spawn_generation: SPAWN_GENERATION,
            fleet_root: fleet_path,
            workspace,
            resources: record.manifest.resources,
            home_root: record.layout.home_root().to_path_buf(),
            run_root: record.layout.run_root().to_path_buf(),
            control_socket: record.layout.agentd_control_socket().to_path_buf(),
            app_server_socket: record.layout.app_server_socket().to_path_buf(),
        };
        let state = AgentdState::new_with_intuition_profile(
            identity.clone(),
            registry.clone(),
            EVENT_CAPACITY,
            ServingProfile::Production,
        )?;
        let cognitive = Arc::new(DurableCognitiveStore::open(&identity.layout).await?);
        state.attach_cognitive_store(cognitive)?;
        registry.compare_and_transition(&agent_id, SPAWN_GENERATION, AgentLifecycle::Running)?;
        state.refresh_generation()?;
        state.mark_runtime_prerequisites_ready()?;
        state.mark_app_server_ready()?;
        anyhow::ensure!(
            state.automation_admission_ready()?,
            "real owner startup admission"
        );
        let canonical = crate::intelligence_product::prepare_parity_admission_fixture(
            &identity,
            state.current_generation()?,
        )
        .await?;
        let request = canonical.intuition_request;
        let now = crate::authbus_ingress::now_ms()?;
        let (activated, signers) = signing::trust(now, request.objective_digest)?;
        let profile = CanonicalPolicyProfileV1 {
            profile_id: id("profile:intuition-product-v3")?,
            policy_digest: request.policy_digest,
            objective_class_digest: request.objective_class_digest,
            generation: request.policy_generation,
            valid_from_sequence: request.calibration.valid_from_sequence,
            expires_after_sequence: request.calibration.expires_after_sequence,
            minimum_confidence: request.minimum_confidence,
            maximum_ece_ppm: request.maximum_ece_ppm,
            maximum_ood_false_acceptance_ppm: request.maximum_ood_false_acceptance_ppm,
            maximum_in_domain_score: request.ood.maximum_in_domain_score,
            risk_rule: CanonicalRiskRuleV1::HighOnlySlowPath,
            scorer: LearnedScorerContractV1 {
                model_digest: digest("model:intuition-product-v3"),
                feature_schema_digest: digest("feature-schema:intuition-product-v3"),
                output_schema_digest: digest("output-schema:intuition-product-v3"),
                score_semantics_digest: digest("score-semantics:intuition-product-v3"),
                scorer_contract_digest: digest("scorer-contract:intuition-product-v3"),
            },
            calibration_dataset_digest: digest("calibration-data:intuition-product-v3"),
            ood_dataset_digest: digest("ood-data:intuition-product-v3"),
            calibration_artifact_digest: request.calibration.artifact_digest,
            ood_artifact_digest: request.ood.artifact_digest,
        };
        let scoring = ScoringCommitmentV2 {
            model_artifact_digest: profile.scorer.model_digest,
            feature_snapshot_digest: digest("feature-snapshot:intuition-product-v3"),
            feature_schema_digest: profile.scorer.feature_schema_digest,
            scorer_contract_digest: profile.scorer.scorer_contract_digest,
            candidate_identity_digest: canonical_candidate_identity_digest_v2(&request.candidates)?,
            scored_outputs_digest: canonical_scored_outputs_digest_v2(&request)?,
            policy_digest: request.policy_digest,
            policy_generation: PolicyGeneration::new(request.policy_generation)?,
        };
        let assignment = AssignmentCommitmentV2::Deterministic {
            distribution_digest: canonical_assignment_distribution_digest_v2(&request)?,
        };
        let ledger_path = root.join("ledger");
        let witness_path = root.join("witness");
        File::create(&ledger_path)?;
        File::create(&witness_path)?;
        let open = |path: &PathBuf| OpenOptions::new().read(true).write(true).open(path);
        let binding = digest("binding:intuition-parity-admission");
        let ledger = DurableLedger::create(open(&ledger_path)?, binding, LEDGER_CAPACITY)?;
        let witness = LedgerWitnessStore::create(open(&witness_path)?, binding)?;
        // hia-native's supported target is Linux; these are actual directory FDs.
        let parent = File::open(&root)?;
        let writer = LedgerWriter::from_durable(ledger, witness, activated, &parent, &parent)?;
        let learning = Arc::new(IntuitionPolicyLearningSink::new(writer));
        let pins = AgentdIntuitionPolicyPinsV2 {
            policy_profile_digest: canonical_policy_profile_digest_v1(&profile)?,
            policy_digest: profile.policy_digest,
            policy_generation: PolicyGeneration::new(profile.generation)?,
            objective_class_digest: profile.objective_class_digest,
            model_artifact_digest: profile.scorer.model_digest,
            scorer_contract_digest: profile.scorer.scorer_contract_digest,
            calibration_artifact_digest: profile.calibration_artifact_digest,
            ood_artifact_digest: profile.ood_artifact_digest,
            risk_rule_digest: crate::intuition_risk_rule_digest_v1(profile.risk_rule),
            rng_owner_digest: None,
        };
        let host = AgentdIntuitionPolicyHostV1::new_product(
            agent_id,
            SPAWN_GENERATION,
            signers.verifier.clone(),
            pins,
            learning.clone(),
        )?;
        state
            .intuition_policy
            .set(Arc::new(host))
            .map_err(|_| anyhow::anyhow!("fixture policy host already installed"))?;
        let completeness_evidence = signers.evidence(
            signing::GENERATOR_SIGNER,
            LearningEvidenceRoleV1::Generator,
            "evidence:completeness:v3",
            &canonical_completeness_evidence_payload_v1(&request)?,
        )?;
        let profile_qualification_evidence = signers.evidence(
            signing::EVALUATOR_SIGNER,
            LearningEvidenceRoleV1::Evaluator,
            "evidence:profile:v3",
            &canonical_profile_qualification_payload_v1(&profile)?,
        )?;
        let runtime_evidence = signers.evidence(
            signing::OBSERVER_SIGNER,
            LearningEvidenceRoleV1::Observer,
            "evidence:runtime:v3",
            &canonical_runtime_commitment_payload_v2(&request, &profile, &scoring, &assignment)?,
        )?;
        let mut product = AgentdIntuitionProductInvocationV1 {
            profile,
            scoring,
            assignment,
            completeness_evidence,
            profile_qualification_evidence,
            runtime_evidence,
            expected_ledger_head: Digest32::ZERO,
            decision_evidence: None,
        };
        // Obtain the signing payload from the real authenticated preparation;
        // this creates no receipt and performs no ledger append.
        let prepared = state.prepare_intuition_policy_v3(
            request.clone(),
            product.profile.clone(),
            product.scoring.clone(),
            product.assignment.clone(),
            product.qualification(),
            canonical.episode_id.clone(),
            canonical.run_snapshot_digest,
            now,
        )?;
        anyhow::ensure!(
            matches!(
                prepared.decision().decision.disposition,
                ProductionDispositionV1::Selected(_)
            ),
            "real signed fixture must select before its durable commit"
        );
        let decision_payload = prepared
            .decision_signing_payload()?
            .context("selected signing payload")?;
        product.decision_evidence = Some(signers.evidence(
            signing::GENERATOR_SIGNER,
            LearningEvidenceRoleV1::Generator,
            "evidence:durable-decision:v3",
            &decision_payload,
        )?);
        Ok(Self {
            state,
            canonical: canonical.outcome,
            request,
            episode_id: canonical.episode_id,
            run_snapshot_digest: canonical.run_snapshot_digest,
            now,
            product,
            learning,
            ledger_path,
            witness_path,
            binding,
            directory,
        })
    }

    pub(super) fn invocation(&self) -> AgentdIntuitionProductInvocationV1 {
        AgentdIntuitionProductInvocationV1 {
            profile: self.product.profile.clone(),
            scoring: self.product.scoring.clone(),
            assignment: self.product.assignment.clone(),
            completeness_evidence: self.product.completeness_evidence.clone(),
            profile_qualification_evidence: self.product.profile_qualification_evidence.clone(),
            runtime_evidence: self.product.runtime_evidence.clone(),
            expected_ledger_head: self.product.expected_ledger_head,
            decision_evidence: self.product.decision_evidence.clone(),
        }
    }

    pub(super) fn disk_bytes(&self) -> Result<(Vec<u8>, Vec<u8>)> {
        Ok((
            std::fs::read(&self.ledger_path)?,
            std::fs::read(&self.witness_path)?,
        ))
    }

    pub(super) fn ledger_len(&self) -> Result<usize> {
        Ok(self
            .learning
            .with_writer(|writer| writer.records().map(|rows| rows.len()))??)
    }

    pub(super) fn verify_reopen(self, receipt: &AgentdIntuitionDecisionReceiptV2) -> Result<()> {
        let append = receipt
            .learning
            .as_ref()
            .context("actual selected append")?;
        let anchor = LedgerAnchor {
            sequence: append.sequence.get(),
            chain_digest: append.chain_digest,
        };
        drop(self.state);
        drop(self.learning);
        let open = |path: &PathBuf| OpenOptions::new().read(true).write(true).open(path);
        let ledger = DurableLedger::recover(
            open(&self.ledger_path)?,
            self.binding,
            LEDGER_CAPACITY,
            LedgerRecovery::Acknowledged(anchor),
        )?;
        let witness = LedgerWitnessStore::recover(open(&self.witness_path)?, self.binding)?;
        let (activated, _) = signing::trust(self.now, self.request.objective_digest)?;
        let parent = File::open(self.directory.path())?;
        let reopened = LedgerWriter::from_durable(ledger, witness, activated, &parent, &parent)?;
        assert_eq!(
            reopened.records()?.len(),
            1,
            "the real rejected postcommit call still appended once"
        );
        assert_eq!(reopened.snapshot()?.records().len(), 1);
        Ok(())
    }
}
