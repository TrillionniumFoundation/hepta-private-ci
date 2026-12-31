//! Qualification identities; real verification, ledger and witness owners.
//! These unit fixtures do not establish a running App Server or deployment.

use std::fs::File;
use std::fs::OpenOptions;
use std::sync::Arc;

use codex_hepta_intelligence::IntuitionQualificationEvidenceV2;
use codex_hepta_intuition::*;
use codex_hepta_learning_ledger::*;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;

use crate::AgentdIntuitionPolicyHostV1;
use crate::AgentdIntuitionPolicyPinsV2;
use crate::AgentdIntuitionProductInvocationV1;
use crate::IntuitionPolicyLearningSink;

pub(super) struct SignedPolicy {
    pub host: Arc<AgentdIntuitionPolicyHostV1>,
    pub learning: Arc<IntuitionPolicyLearningSink>,
    pub product: AgentdIntuitionProductInvocationV1,
    pub expected: crate::NativeTerminalDecisionV1,
    pub alternate: Arc<crate::AgentdOriginalDecisionHandoffV1>,
}

pub(super) fn signed_policy(
    identity: &crate::AgentdIdentity,
    request: &CalibratedDecisionRequestV1,
    snapshot: Digest32,
    directory: &std::path::Path,
    now: u64,
    writable_witness: bool,
) -> SignedPolicy {
    let id = |value: &str| StableId::new(value).expect("fixture ID");
    let digest = |value: &str| Digest32::of_bytes(value.as_bytes());
    let keys = [
        SigningKey::from_bytes(&[11; 32]),
        SigningKey::from_bytes(&[23; 32]),
        SigningKey::from_bytes(&[37; 32]),
    ];
    let scope = digest("qualification.handoff.scope");
    let principals = ["generator", "evaluator", "observer"]
        .into_iter()
        .enumerate()
        .map(|(index, name)| AuthenticatedPrincipalV1 {
            principal_id: id(name),
            credential_chain_digest: digest(name),
            signing_key_digest: Digest32::of_bytes(&keys[index].verifying_key().to_bytes()),
            scope_digest: scope,
            authority_epoch: 1,
            authenticated_at: now - 1_000,
            expires_at: now + 300_000,
        })
        .collect::<Vec<_>>();
    let roles = [
        LearningEvidenceRoleV1::Generator,
        LearningEvidenceRoleV1::Evaluator,
        LearningEvidenceRoleV1::Observer,
    ];
    let trust = LearningEvidenceTrustV1 {
        scope_digest: scope,
        objective_digest: request.objective_digest,
        authority_epoch: 1,
        signers: (0..3)
            .map(|index| TrustedLearningSignerV1 {
                principal: principals[index].clone(),
                controller_id: id(&format!("controller.{index}")),
                verifying_key: keys[index].verifying_key().to_bytes(),
                roles: vec![roles[index]],
                revoked_at: None,
            })
            .collect(),
    };
    let root_key = SigningKey::from_bytes(&[97; 32]);
    let root = LearningTrustRootV1 {
        root_id: id("qualification.handoff.root"),
        scope_digest: scope,
        verifying_key: root_key.verifying_key().to_bytes(),
        valid_from: now - 1_000,
        expires_at: now + 300_000,
        revoked_at: None,
    };
    let mut distribution = SignedLearningTrustDistributionV1 {
        distribution: LearningTrustDistributionV1 {
            distribution_id: id("qualification.handoff.distribution"),
            generation: 1,
            effective_at: now - 500,
            trust,
        },
        root_id: root.root_id.clone(),
        issued_at: now - 500,
        expires_at: now + 200_000,
        signature: [0; 64],
    };
    distribution.signature = root_key
        .sign(&distribution.signing_bytes().expect("distribution bytes"))
        .to_bytes();
    let activated = activate_learning_trust(&root, distribution, None, now)
        .expect("actual signed trust activation");
    let verifier = Arc::new(activated.verifier().clone());
    let sign = |index: usize, name: &str, payload: &[u8]| {
        let mut evidence = SignedLearningEvidenceV1 {
            evidence_id: id(name),
            principal_id: principals[index].principal_id.clone(),
            role: roles[index],
            trust_digest: verifier.trust_digest(),
            scope_digest: scope,
            objective_digest: request.objective_digest,
            authority_epoch: 1,
            issued_at: now,
            expires_at: now + 60_000,
            payload_digest: Digest32::of_bytes(payload),
            signature: [0; 64],
        };
        evidence.signature = keys[index].sign(&evidence.signing_bytes()).to_bytes();
        evidence
    };
    let profile = CanonicalPolicyProfileV1 {
        profile_id: id("qualification.handoff.profile"),
        policy_digest: request.policy_digest,
        objective_class_digest: request.objective_class_digest,
        generation: request.policy_generation,
        valid_from_sequence: 1,
        expires_after_sequence: 10,
        minimum_confidence: request.minimum_confidence,
        maximum_ece_ppm: request.maximum_ece_ppm,
        maximum_ood_false_acceptance_ppm: request.maximum_ood_false_acceptance_ppm,
        maximum_in_domain_score: request.ood.maximum_in_domain_score,
        risk_rule: CanonicalRiskRuleV1::HighOnlySlowPath,
        scorer: LearnedScorerContractV1 {
            model_digest: digest("qualification.handoff.model"),
            feature_schema_digest: digest("qualification.handoff.features"),
            output_schema_digest: digest("qualification.handoff.outputs"),
            score_semantics_digest: digest("qualification.handoff.scores"),
            scorer_contract_digest: digest("qualification.handoff.scorer"),
        },
        calibration_dataset_digest: digest("qualification.handoff.calibration.data"),
        ood_dataset_digest: digest("qualification.handoff.ood.data"),
        calibration_artifact_digest: request.calibration.artifact_digest,
        ood_artifact_digest: request.ood.artifact_digest,
    };
    let scoring = ScoringCommitmentV2 {
        model_artifact_digest: profile.scorer.model_digest,
        feature_snapshot_digest: digest("qualification.handoff.feature.snapshot"),
        feature_schema_digest: profile.scorer.feature_schema_digest,
        scorer_contract_digest: profile.scorer.scorer_contract_digest,
        candidate_identity_digest: canonical_candidate_identity_digest_v2(&request.candidates)
            .expect("candidate identity"),
        scored_outputs_digest: canonical_scored_outputs_digest_v2(request).expect("scores"),
        policy_digest: request.policy_digest,
        policy_generation: PolicyGeneration::new(request.policy_generation).expect("generation"),
    };
    let assignment = AssignmentCommitmentV2::Deterministic {
        distribution_digest: canonical_assignment_distribution_digest_v2(request)
            .expect("assignment"),
    };
    let completeness = sign(
        /*index*/ 0,
        "qualification.handoff.completeness",
        &canonical_completeness_evidence_payload_v1(request).expect("completeness"),
    );
    let profile_evidence = sign(
        /*index*/ 1,
        "qualification.handoff.profile",
        &canonical_profile_qualification_payload_v1(&profile).expect("profile"),
    );
    let runtime = sign(
        /*index*/ 2,
        "qualification.handoff.runtime",
        &canonical_runtime_commitment_payload_v2(request, &profile, &scoring, &assignment)
            .expect("runtime"),
    );
    std::fs::create_dir(directory).expect("learning directory");
    let ledger_file = OpenOptions::new()
        .read(true)
        .write(true)
        .create_new(true)
        .open(directory.join("ledger"))
        .expect("ledger file");
    let witness_path = directory.join("witness");
    let witness_file = OpenOptions::new()
        .read(true)
        .write(true)
        .create_new(true)
        .open(&witness_path)
        .expect("witness file");
    let binding = digest("qualification.handoff.ledger");
    let ledger = DurableLedger::create(ledger_file, binding, /*max_records*/ 32).expect("ledger");
    let witness = LedgerWitnessStore::create(witness_file, binding).expect("witness");
    let witness = if writable_witness {
        witness
    } else {
        drop(witness);
        LedgerWitnessStore::recover(
            File::open(witness_path).expect("read-only witness"),
            binding,
        )
        .expect("open read-only witness")
    };
    let parent = File::open(directory).expect("parent");
    let writer = LedgerWriter::from_durable(ledger, witness, activated, &parent, &parent)
        .expect("original writer");
    let learning = Arc::new(IntuitionPolicyLearningSink::new(writer));
    let host = Arc::new(
        AgentdIntuitionPolicyHostV1::new_product(
            identity.agent_id.clone(),
            identity.spawn_generation,
            Arc::clone(&verifier),
            AgentdIntuitionPolicyPinsV2 {
                policy_profile_digest: canonical_policy_profile_digest_v1(&profile)
                    .expect("profile digest"),
                policy_digest: profile.policy_digest,
                policy_generation: PolicyGeneration::new(profile.generation).expect("generation"),
                objective_class_digest: profile.objective_class_digest,
                model_artifact_digest: profile.scorer.model_digest,
                scorer_contract_digest: profile.scorer.scorer_contract_digest,
                calibration_artifact_digest: profile.calibration_artifact_digest,
                ood_artifact_digest: profile.ood_artifact_digest,
                risk_rule_digest: crate::intuition_risk_rule_digest_v1(profile.risk_rule),
                rng_owner_digest: None,
            },
            Arc::clone(&learning),
        )
        .expect("product host"),
    );
    let prepared = host
        .prepare_v3(
            &identity.agent_id,
            identity.spawn_generation,
            request.clone(),
            profile.clone(),
            scoring.clone(),
            assignment.clone(),
            IntuitionQualificationEvidenceV2 {
                completeness: &completeness,
                profile_qualification: &profile_evidence,
                runtime: &runtime,
            },
            request.decision_id.clone(),
            snapshot,
            now,
        )
        .expect("actual qualified preparation");
    let evidence = sign(
        /*index*/ 0,
        "qualification.handoff.decision",
        &prepared
            .decision_signing_payload()
            .expect("original payload")
            .expect("selected"),
    );
    let alternate_prepared = host
        .prepare_v3(
            &identity.agent_id,
            identity.spawn_generation,
            request.clone(),
            profile.clone(),
            scoring.clone(),
            assignment.clone(),
            IntuitionQualificationEvidenceV2 {
                completeness: &completeness,
                profile_qualification: &profile_evidence,
                runtime: &runtime,
            },
            id("qualification.handoff.other-run"),
            snapshot,
            now,
        )
        .expect("qualified second retention identity");
    let alternate_evidence = sign(
        /*index*/ 0,
        "qualification.handoff.other-decision",
        &alternate_prepared
            .decision_signing_payload()
            .unwrap()
            .unwrap(),
    );
    let alternate = crate::AgentdOriginalDecisionHandoffV1::from_prepared(
        identity,
        &alternate_prepared,
        Digest32::ZERO,
        Some(&alternate_evidence),
    )
    .unwrap()
    .unwrap();
    SignedPolicy {
        host,
        learning,
        alternate,
        expected: crate::NativeTerminalDecisionV1 {
            predecessor: Digest32::ZERO,
            decision: prepared
                .production_decision()
                .expect("production decision")
                .clone(),
            evidence: evidence.clone(),
        },
        product: AgentdIntuitionProductInvocationV1 {
            profile,
            scoring,
            assignment,
            completeness_evidence: completeness,
            profile_qualification_evidence: profile_evidence,
            runtime_evidence: runtime,
            expected_ledger_head: Digest32::ZERO,
            decision_evidence: Some(evidence),
        },
    }
}
