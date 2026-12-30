//! Test-only credentials and calibration data adapted from the existing
//! `tests/intuition_policy_product_v3.rs` fixture. The real Unix clock, signed
//! owner checks, sole LedgerWriter and witnessed append are used throughout.
//! This fixture is not deployment provisioning or evidence of model quality.

use std::fs::File;
use std::fs::OpenOptions;
use std::path::Path;
use std::sync::Arc;

use crate::AgentdIntuitionPolicyHostV1;
use crate::AgentdIntuitionPolicyPinsV2;
use crate::IntuitionPolicyLearningSink;
use crate::intuition_risk_rule_digest_v1;
use anyhow::Result;
use codex_hepta_intelligence::IntuitionQualificationEvidenceV2;
use codex_hepta_intuition::AssignmentCommitmentV2;
use codex_hepta_intuition::AssignmentModeV1;
use codex_hepta_intuition::CalibratedActionCandidateV1;
use codex_hepta_intuition::CalibratedDecisionRequestV1;
use codex_hepta_intuition::CalibrationArtifactV1;
use codex_hepta_intuition::CandidateSetCompletenessBindingV1;
use codex_hepta_intuition::CanonicalPolicyProfileV1;
use codex_hepta_intuition::CanonicalRiskRuleV1;
use codex_hepta_intuition::LearnedScorerContractV1;
use codex_hepta_intuition::OodArtifactV1;
use codex_hepta_intuition::PolicyGeneration;
use codex_hepta_intuition::RiskClass;
use codex_hepta_intuition::ScoringCommitmentV2;
use codex_hepta_intuition::canonical_assignment_distribution_digest_v2;
use codex_hepta_intuition::canonical_candidate_identity_digest_v2;
use codex_hepta_intuition::canonical_candidate_order_digest_v1;
use codex_hepta_intuition::canonical_candidate_set_digest_v1;
use codex_hepta_intuition::canonical_completeness_evidence_payload_v1;
use codex_hepta_intuition::canonical_policy_profile_digest_v1;
use codex_hepta_intuition::canonical_profile_qualification_payload_v1;
use codex_hepta_intuition::canonical_runtime_commitment_payload_v2;
use codex_hepta_intuition::canonical_scored_outputs_digest_v2;
use codex_hepta_learning_ledger::ActivatedLearningTrustV1;
use codex_hepta_learning_ledger::AuthenticatedPrincipalV1;
use codex_hepta_learning_ledger::DurableLedger;
use codex_hepta_learning_ledger::LearningEvidenceRoleV1;
use codex_hepta_learning_ledger::LearningEvidenceTrustV1;
use codex_hepta_learning_ledger::LearningEvidenceVerifierV1;
use codex_hepta_learning_ledger::LearningTrustDistributionV1;
use codex_hepta_learning_ledger::LearningTrustRootV1;
use codex_hepta_learning_ledger::LedgerWitnessStore;
use codex_hepta_learning_ledger::LedgerWriter;
use codex_hepta_learning_ledger::SignedLearningEvidenceV1;
use codex_hepta_learning_ledger::SignedLearningTrustDistributionV1;
use codex_hepta_learning_ledger::TrustedLearningSignerV1;
use codex_hepta_learning_ledger::activate_learning_trust;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::ProbabilityQ32;
use codex_hepta_types::StableId;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;
use tempfile::tempdir;

const GENERATION: u64 = 4;

fn id(value: &str) -> Result<StableId> {
    Ok(StableId::new(value)?)
}

fn digest(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}

fn principal(
    name: &str,
    key: &SigningKey,
    scope_digest: Digest32,
    now: u64,
) -> Result<AuthenticatedPrincipalV1> {
    Ok(AuthenticatedPrincipalV1 {
        principal_id: id(name)?,
        credential_chain_digest: digest(&format!("credential:{name}")),
        signing_key_digest: Digest32::of_bytes(&key.verifying_key().to_bytes()),
        scope_digest,
        authority_epoch: 9,
        authenticated_at: now - 10_000,
        expires_at: now + 60_000,
    })
}

fn trusted(
    principal: AuthenticatedPrincipalV1,
    controller: &str,
    key: &SigningKey,
    role: LearningEvidenceRoleV1,
) -> Result<TrustedLearningSignerV1> {
    Ok(TrustedLearningSignerV1 {
        principal,
        controller_id: id(controller)?,
        verifying_key: key.verifying_key().to_bytes(),
        roles: vec![role],
        revoked_at: None,
    })
}

type TrustFixture = (
    ActivatedLearningTrustV1,
    Arc<LearningEvidenceVerifierV1>,
    [SigningKey; 3],
    [AuthenticatedPrincipalV1; 3],
);

fn trust_material() -> Result<TrustFixture> {
    trust_material_with_observer_controller("controller:observer")
}

fn trust_material_with_observer_controller(observer_controller: &str) -> Result<TrustFixture> {
    let now = crate::authbus_ingress::now_ms()?;
    let keys = [
        SigningKey::from_bytes(&[11; 32]),
        SigningKey::from_bytes(&[23; 32]),
        SigningKey::from_bytes(&[37; 32]),
    ];
    let scope_digest = digest("scope:intuition-product-v3");
    let principals = [
        principal("generator", &keys[0], scope_digest, now)?,
        principal("evaluator", &keys[1], scope_digest, now)?,
        principal("observer", &keys[2], scope_digest, now)?,
    ];
    let trust = LearningEvidenceTrustV1 {
        scope_digest,
        objective_digest: digest("objective:intuition-product-v3"),
        authority_epoch: 9,
        signers: vec![
            trusted(
                principals[0].clone(),
                "controller:generator",
                &keys[0],
                LearningEvidenceRoleV1::Generator,
            )?,
            trusted(
                principals[1].clone(),
                "controller:evaluator",
                &keys[1],
                LearningEvidenceRoleV1::Evaluator,
            )?,
            trusted(
                principals[2].clone(),
                observer_controller,
                &keys[2],
                LearningEvidenceRoleV1::Observer,
            )?,
        ],
    };
    let root_key = SigningKey::from_bytes(&[97; 32]);
    let root = LearningTrustRootV1 {
        root_id: id("root:intuition-product-v3")?,
        scope_digest,
        verifying_key: root_key.verifying_key().to_bytes(),
        valid_from: now - 10_000,
        expires_at: now + 60_000,
        revoked_at: None,
    };
    let mut signed = SignedLearningTrustDistributionV1 {
        distribution: LearningTrustDistributionV1 {
            distribution_id: id("distribution:intuition-product-v3")?,
            generation: 1,
            effective_at: now - 2_000,
            trust,
        },
        root_id: root.root_id.clone(),
        issued_at: now - 3_000,
        expires_at: now + 50_000,
        signature: [0; 64],
    };
    signed.signature = root_key.sign(&signed.signing_bytes()?).to_bytes();
    let activated = activate_learning_trust(&root, signed, None, now - 1_000)?;
    let verifier = Arc::new(activated.verifier().clone());
    Ok((activated, verifier, keys, principals))
}

fn sign_evidence(
    verifier: &LearningEvidenceVerifierV1,
    principal: &AuthenticatedPrincipalV1,
    key: &SigningKey,
    role: LearningEvidenceRoleV1,
    evidence_id: &str,
    payload: &[u8],
) -> Result<SignedLearningEvidenceV1> {
    let now = crate::authbus_ingress::now_ms()?;
    let mut evidence = SignedLearningEvidenceV1 {
        evidence_id: id(evidence_id)?,
        principal_id: principal.principal_id.clone(),
        role,
        trust_digest: verifier.trust_digest(),
        scope_digest: principal.scope_digest,
        objective_digest: verifier.objective_digest(),
        authority_epoch: principal.authority_epoch,
        issued_at: now - 1_000,
        expires_at: now + 30_000,
        payload_digest: Digest32::of_bytes(payload),
        signature: [0; 64],
    };
    evidence.signature = key.sign(&evidence.signing_bytes()).to_bytes();
    Ok(evidence)
}

fn request_and_profile() -> Result<(CalibratedDecisionRequestV1, CanonicalPolicyProfileV1)> {
    let policy_digest = digest("policy:intuition-product-v3");
    let objective_digest = digest("objective:intuition-product-v3");
    let objective_class_digest = digest("objective-class:intuition-product-v3");
    let candidates = vec![CalibratedActionCandidateV1 {
        candidate_id: id("candidate:ship")?,
        legal: true,
        hard_veto: false,
        utility: FixedQ32::from_raw(17),
        calibrated_confidence: ProbabilityQ32::ONE,
        ood_score: ProbabilityQ32::ZERO,
        assignment_probability: ProbabilityQ32::ZERO,
        support_digest: digest("support:candidate:ship"),
    }];
    let candidate_set_digest = canonical_candidate_set_digest_v1(&candidates)?;
    let request = CalibratedDecisionRequestV1 {
        decision_id: id("decision:intuition-product-v3")?,
        objective_digest,
        objective_class_digest,
        state_digest: digest("state:intuition-product-v3"),
        policy_digest,
        policy_generation: GENERATION,
        sequence: 12,
        minimum_confidence: ProbabilityQ32::ZERO,
        maximum_ece_ppm: 50_000,
        maximum_ood_false_acceptance_ppm: 5_000,
        risk_class: RiskClass::Low,
        completeness: CandidateSetCompletenessBindingV1 {
            receipt_digest: digest("completeness:intuition-product-v3"),
            generator_digest: digest("generator-code:intuition-product-v3"),
            grammar_digest: digest("grammar:intuition-product-v3"),
            hard_filter_digest: digest("hard-filter:intuition-product-v3"),
            truncation_digest: digest("truncation:intuition-product-v3"),
            candidate_set_digest,
            canonical_order_digest: canonical_candidate_order_digest_v1(&candidates)?,
            candidate_count: 1,
            omitted_count_bound: 0,
        },
        calibration: CalibrationArtifactV1 {
            artifact_digest: digest("calibration:intuition-product-v3"),
            policy_digest,
            objective_class_digest,
            generation: GENERATION,
            valid_from_sequence: 1,
            expires_after_sequence: 20,
            measured_ece_ppm: 1,
            subgroup_audit_digest: digest("subgroup:intuition-product-v3"),
        },
        ood: OodArtifactV1 {
            artifact_digest: digest("ood:intuition-product-v3"),
            policy_digest,
            detector_digest: digest("detector:intuition-product-v3"),
            support_digest: digest("ood-support:intuition-product-v3"),
            generation: GENERATION,
            valid_from_sequence: 1,
            expires_after_sequence: 20,
            maximum_in_domain_score: ProbabilityQ32::ONE,
            measured_false_acceptance_ppm: 1,
        },
        assignment: AssignmentModeV1::Deterministic,
        candidates,
    };
    let profile = CanonicalPolicyProfileV1 {
        profile_id: id("profile:intuition-product-v3")?,
        policy_digest,
        objective_class_digest,
        generation: GENERATION,
        valid_from_sequence: 1,
        expires_after_sequence: 20,
        minimum_confidence: ProbabilityQ32::ZERO,
        maximum_ece_ppm: 50_000,
        maximum_ood_false_acceptance_ppm: 5_000,
        maximum_in_domain_score: ProbabilityQ32::ONE,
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
    Ok((request, profile))
}

fn commitments(
    request: &CalibratedDecisionRequestV1,
    profile: &CanonicalPolicyProfileV1,
) -> Result<(ScoringCommitmentV2, AssignmentCommitmentV2)> {
    let scoring = ScoringCommitmentV2 {
        model_artifact_digest: profile.scorer.model_digest,
        feature_snapshot_digest: digest("feature-snapshot:intuition-product-v3"),
        feature_schema_digest: profile.scorer.feature_schema_digest,
        scorer_contract_digest: profile.scorer.scorer_contract_digest,
        candidate_identity_digest: canonical_candidate_identity_digest_v2(&request.candidates)?,
        scored_outputs_digest: canonical_scored_outputs_digest_v2(request)?,
        policy_digest: request.policy_digest,
        policy_generation: PolicyGeneration::new(request.policy_generation)?,
    };
    let assignment = AssignmentCommitmentV2::Deterministic {
        distribution_digest: canonical_assignment_distribution_digest_v2(request)?,
    };
    Ok((scoring, assignment))
}

fn open_rw(path: &Path) -> std::io::Result<File> {
    OpenOptions::new().read(true).write(true).open(path)
}

fn open_directory_for_sync(path: &Path) -> std::io::Result<File> {
    #[cfg(windows)]
    {
        use std::os::windows::fs::OpenOptionsExt;

        const FILE_FLAG_BACKUP_SEMANTICS: u32 = 0x0200_0000;
        const FILE_FLAG_OPEN_REPARSE_POINT: u32 = 0x0020_0000;
        // The ledger verifies and synchronizes the real parent handle on every platform.
        OpenOptions::new()
            .read(true)
            .write(true)
            .custom_flags(FILE_FLAG_BACKUP_SEMANTICS | FILE_FLAG_OPEN_REPARSE_POINT)
            .open(path)
    }
    #[cfg(not(windows))]
    {
        File::open(path)
    }
}

pub(super) struct PolicyFixture {
    pub(super) _root: tempfile::TempDir,
    pub(super) host: Arc<AgentdIntuitionPolicyHostV1>,
    pub(super) learning: Arc<IntuitionPolicyLearningSink>,
    pub(super) prepared: crate::PreparedAgentdIntuitionDecisionV3,
    pub(super) evidence: SignedLearningEvidenceV1,
}

pub(super) fn prepare(identity: &crate::AgentdIdentity) -> Result<PolicyFixture> {
    let (request, profile) = request_and_profile()?;
    let (scoring, assignment) = commitments(&request, &profile)?;
    let (activated, verifier, keys, principals) = trust_material()?;
    let directory = tempdir()?;
    let ledger_path = directory.path().join("ledger");
    let witness_path = directory.path().join("witness");
    File::create(&ledger_path)?;
    File::create(&witness_path)?;
    let binding = digest("binding:post-ready-budget");
    let ledger = DurableLedger::create(open_rw(&ledger_path)?, binding, 64)?;
    let witness = LedgerWitnessStore::create(open_rw(&witness_path)?, binding)?;
    let parent = open_directory_for_sync(directory.path())?;
    let writer = LedgerWriter::from_durable(ledger, witness, activated, &parent, &parent)?;
    let learning = Arc::new(IntuitionPolicyLearningSink::new(writer));
    let pins = AgentdIntuitionPolicyPinsV2 {
        policy_profile_digest: canonical_policy_profile_digest_v1(&profile)?,
        policy_digest: profile.policy_digest,
        policy_generation: PolicyGeneration::new(GENERATION)?,
        objective_class_digest: profile.objective_class_digest,
        model_artifact_digest: profile.scorer.model_digest,
        scorer_contract_digest: profile.scorer.scorer_contract_digest,
        calibration_artifact_digest: profile.calibration_artifact_digest,
        ood_artifact_digest: profile.ood_artifact_digest,
        risk_rule_digest: intuition_risk_rule_digest_v1(profile.risk_rule),
        rng_owner_digest: None,
    };
    let host = Arc::new(AgentdIntuitionPolicyHostV1::new_product(
        identity.agent_id.clone(),
        identity.spawn_generation,
        Arc::clone(&verifier),
        pins,
        Arc::clone(&learning),
    )?);
    let completeness = sign_evidence(
        &verifier,
        &principals[0],
        &keys[0],
        LearningEvidenceRoleV1::Generator,
        "evidence:post-ready:completeness",
        &canonical_completeness_evidence_payload_v1(&request)?,
    )?;
    let profile_evidence = sign_evidence(
        &verifier,
        &principals[1],
        &keys[1],
        LearningEvidenceRoleV1::Evaluator,
        "evidence:post-ready:profile",
        &canonical_profile_qualification_payload_v1(&profile)?,
    )?;
    let runtime = sign_evidence(
        &verifier,
        &principals[2],
        &keys[2],
        LearningEvidenceRoleV1::Observer,
        "evidence:post-ready:runtime",
        &canonical_runtime_commitment_payload_v2(&request, &profile, &scoring, &assignment)?,
    )?;
    let prepared = host.prepare_v3(
        &identity.agent_id,
        identity.spawn_generation,
        request,
        profile,
        scoring,
        assignment,
        IntuitionQualificationEvidenceV2 {
            completeness: &completeness,
            profile_qualification: &profile_evidence,
            runtime: &runtime,
        },
        id("episode:post-ready-budget")?,
        digest("snapshot:post-ready-policy-fixture"),
        crate::authbus_ingress::now_ms()?,
    )?;
    let payload = prepared
        .decision_signing_payload()?
        .expect("selected real policy result");
    let evidence = sign_evidence(
        &verifier,
        &principals[0],
        &keys[0],
        LearningEvidenceRoleV1::Generator,
        "evidence:post-ready:decision",
        &payload,
    )?;
    Ok(PolicyFixture {
        _root: directory,
        host,
        learning,
        prepared,
        evidence,
    })
}
