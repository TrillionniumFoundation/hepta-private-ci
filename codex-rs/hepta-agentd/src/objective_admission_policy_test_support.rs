//! Synthetic independent credentials; real qualification verification and writer.
//! Adapted from tests/intuition_policy_product_v3.rs to this published Objective.

use std::fs::File;
use std::fs::OpenOptions;
use std::path::Path;
use std::sync::Arc;

use codex_hepta_intuition::AssignmentCommitmentV2;
use codex_hepta_intuition::CalibratedDecisionRequestV1;
use codex_hepta_intuition::CanonicalPolicyProfileV1;
use codex_hepta_intuition::CanonicalRiskRuleV1;
use codex_hepta_intuition::LearnedScorerContractV1;
use codex_hepta_intuition::PolicyGeneration;
use codex_hepta_intuition::ScoringCommitmentV2;
use codex_hepta_intuition::canonical_assignment_distribution_digest_v2;
use codex_hepta_intuition::canonical_candidate_identity_digest_v2;
use codex_hepta_intuition::canonical_completeness_evidence_payload_v1;
use codex_hepta_intuition::canonical_policy_profile_digest_v1;
use codex_hepta_intuition::canonical_profile_qualification_payload_v1;
use codex_hepta_intuition::canonical_runtime_commitment_payload_v2;
use codex_hepta_intuition::canonical_scored_outputs_digest_v2;
use codex_hepta_learning_ledger::AuthenticatedPrincipalV1;
use codex_hepta_learning_ledger::DurableLedger;
use codex_hepta_learning_ledger::LearningEvidenceRoleV1;
use codex_hepta_learning_ledger::LearningEvidenceTrustV1;
use codex_hepta_learning_ledger::LearningTrustDistributionV1;
use codex_hepta_learning_ledger::LearningTrustRootV1;
use codex_hepta_learning_ledger::LedgerWitnessStore;
use codex_hepta_learning_ledger::LedgerWriter;
use codex_hepta_learning_ledger::RunStartRecordV1;
use codex_hepta_learning_ledger::SignedLearningEvidenceV1;
use codex_hepta_learning_ledger::SignedLearningTrustDistributionV1;
use codex_hepta_learning_ledger::TrustedLearningSignerV1;
use codex_hepta_learning_ledger::activate_learning_trust;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;

use crate::AgentdIntuitionPolicyHostV1;
use crate::AgentdIntuitionPolicyPinsV2;
use crate::AgentdIntuitionProductInvocationV1;
use crate::AgentdState;
use crate::IntuitionPolicyLearningSink;
use crate::intuition_risk_rule_digest_v1;

fn id(value: &str) -> StableId {
    StableId::new(value).expect("test identity")
}

fn digest(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}

pub(super) fn product_for_prepared(
    state: &AgentdState,
    record: &RunStartRecordV1,
    request: &CalibratedDecisionRequestV1,
    snapshot: Digest32,
    directory: &Path,
) -> (AgentdIntuitionProductInvocationV1, Arc<IntuitionPolicyLearningSink>) {
    sign_checkpoint_policy(
        state, record, request, snapshot, directory, digest("fixture:feature-snapshot"),
    )
}

pub(super) fn sign_checkpoint_policy(
    state: &AgentdState,
    record: &RunStartRecordV1,
    request: &CalibratedDecisionRequestV1,
    snapshot: Digest32,
    directory: &Path,
    feature_snapshot_digest: Digest32,
) -> (AgentdIntuitionProductInvocationV1, Arc<IntuitionPolicyLearningSink>) {
    let (policy, sink, _) = sign_for_terminal(
        state, record, request, snapshot, directory, feature_snapshot_digest,
    );
    (policy, sink)
}

pub(super) struct TerminalRecord {
    pub(super) prepared: crate::PreparedAgentdIntuitionDecisionV3,
    pub(super) evidence: SignedLearningEvidenceV1,
    pub(super) predecessor: Digest32,
    pub(super) observer: AuthenticatedPrincipalV1,
    generator_key: SigningKey,
    evaluator_key: SigningKey,
    evaluator: SignedLearningEvidenceV1,
    observer_key: SigningKey,
    template: SignedLearningEvidenceV1,
}

impl TerminalRecord {
    pub(super) fn observe(&self, name: &str, payload: &[u8]) -> SignedLearningEvidenceV1 {
        self.sign_as(LearningEvidenceRoleV1::Observer, name, payload)
    }

    pub(super) fn sign_as(&self, role: LearningEvidenceRoleV1, name: &str, payload: &[u8]) -> SignedLearningEvidenceV1 {
        let (key, mut signed) = match role {
            LearningEvidenceRoleV1::Generator => (&self.generator_key, self.evidence.clone()),
            LearningEvidenceRoleV1::Evaluator => (&self.evaluator_key, self.evaluator.clone()),
            LearningEvidenceRoleV1::Observer => (&self.observer_key, self.template.clone()),
            _ => panic!("unused test role"),
        };
        assert_eq!(signed.role, role);
        signed.evidence_id = id(name);
        signed.payload_digest = Digest32::of_bytes(payload);
        signed.issued_at = crate::authbus_ingress::now_ms().unwrap();
        assert!(signed.issued_at < signed.expires_at);
        signed.signature = key.sign(&signed.signing_bytes()).to_bytes();
        signed
    }
}

pub(super) fn sign_for_terminal(
    state: &AgentdState,
    record: &RunStartRecordV1,
    request: &CalibratedDecisionRequestV1,
    snapshot: Digest32,
    directory: &Path,
    feature_snapshot_digest: Digest32,
) -> (AgentdIntuitionProductInvocationV1, Arc<IntuitionPolicyLearningSink>, TerminalRecord) {
    let now = crate::authbus_ingress::now_ms().expect("real owner clock");
    let expires_at = now.checked_add(60_000).unwrap().min(record.authentication.expires_at_ms);
    assert!(now < expires_at);
    let scope = digest("qualification:state-admission-lock");
    let keys = [
        SigningKey::from_bytes(&[11; 32]),
        SigningKey::from_bytes(&[23; 32]),
        SigningKey::from_bytes(&[37; 32]),
    ];
    let principals = ["generator", "evaluator", "observer"].map(|name| {
        let index = match name {
            "generator" => 0,
            "evaluator" => 1,
            "observer" => 2,
            _ => unreachable!(),
        };
        AuthenticatedPrincipalV1 {
            principal_id: id(name),
            credential_chain_digest: digest(&format!("credential:{name}")),
            signing_key_digest: Digest32::of_bytes(&keys[index].verifying_key().to_bytes()),
            scope_digest: scope,
            authority_epoch: record.snapshot.authority_epoch,
            authenticated_at: now,
            expires_at,
        }
    });
    let roles = [LearningEvidenceRoleV1::Generator, LearningEvidenceRoleV1::Evaluator, LearningEvidenceRoleV1::Observer];
    let signers = principals.iter().zip(keys.iter()).zip(roles).map(|((principal, key), role)| {
        TrustedLearningSignerV1 {
            principal: principal.clone(),
            controller_id: id(&format!("controller:{}", principal.principal_id)),
            verifying_key: key.verifying_key().to_bytes(),
            roles: vec![role],
            revoked_at: None,
        }
    }).collect();
    let root_key = SigningKey::from_bytes(&[97; 32]);
    let root = LearningTrustRootV1 {
        root_id: id("root:state-admission-lock"),
        scope_digest: scope,
        verifying_key: root_key.verifying_key().to_bytes(),
        valid_from: now,
        expires_at,
        revoked_at: None,
    };
    let mut distribution = SignedLearningTrustDistributionV1 {
        distribution: LearningTrustDistributionV1 {
            distribution_id: id("distribution:state-admission-lock"),
            generation: 1,
            effective_at: now,
            trust: LearningEvidenceTrustV1 {
                scope_digest: scope,
                objective_digest: record.snapshot.objective_digest,
                authority_epoch: record.snapshot.authority_epoch,
                signers,
            },
        },
        root_id: root.root_id.clone(),
        issued_at: now,
        expires_at,
        signature: [0; 64],
    };
    distribution.signature = root_key.sign(&distribution.signing_bytes().unwrap()).to_bytes();
    let activated = activate_learning_trust(&root, distribution, /*previous*/ None, now).unwrap();
    let verifier = Arc::new(activated.verifier().clone());
    std::fs::create_dir(directory).expect("create-only private test ledger");
    let create = |name: &str| OpenOptions::new().read(true).write(true).create_new(true)
        .open(directory.join(name)).expect("new durable file");
    let binding = digest("binding:state-admission-lock");
    let ledger = DurableLedger::create(create("ledger"), binding, /*max_records*/ 64).unwrap();
    let witness = LedgerWitnessStore::create(create("witness"), binding).unwrap();
    let ledger_directory = File::open(directory).unwrap();
    let witness_directory = File::open(directory).unwrap();
    let writer = LedgerWriter::from_durable(ledger, witness, activated, &ledger_directory, &witness_directory).unwrap();
    let learning = Arc::new(IntuitionPolicyLearningSink::new(writer));
    assert!(learning.with_writer(|writer| writer.snapshot()).unwrap().unwrap().records().is_empty());

    let profile = CanonicalPolicyProfileV1 {
        profile_id: id("profile:state-admission-lock"),
        policy_digest: request.policy_digest,
        objective_class_digest: request.objective_class_digest,
        generation: request.policy_generation,
        valid_from_sequence: request.calibration.valid_from_sequence.max(request.ood.valid_from_sequence),
        expires_after_sequence: request.calibration.expires_after_sequence.min(request.ood.expires_after_sequence),
        minimum_confidence: request.minimum_confidence,
        maximum_ece_ppm: request.maximum_ece_ppm,
        maximum_ood_false_acceptance_ppm: request.maximum_ood_false_acceptance_ppm,
        maximum_in_domain_score: request.ood.maximum_in_domain_score,
        risk_rule: CanonicalRiskRuleV1::HighOnlySlowPath,
        scorer: LearnedScorerContractV1 {
            model_digest: digest("fixture:model"),
            feature_schema_digest: digest("fixture:feature-schema"),
            output_schema_digest: digest("fixture:output-schema"),
            score_semantics_digest: digest("fixture:score-semantics"),
            scorer_contract_digest: digest("fixture:scorer-contract"),
        },
        calibration_dataset_digest: digest("fixture:calibration-data"),
        ood_dataset_digest: digest("fixture:ood-data"),
        calibration_artifact_digest: request.calibration.artifact_digest,
        ood_artifact_digest: request.ood.artifact_digest,
    };
    let scoring = ScoringCommitmentV2 {
        model_artifact_digest: profile.scorer.model_digest,
        feature_snapshot_digest,
        feature_schema_digest: profile.scorer.feature_schema_digest,
        scorer_contract_digest: profile.scorer.scorer_contract_digest,
        candidate_identity_digest: canonical_candidate_identity_digest_v2(&request.candidates).unwrap(),
        scored_outputs_digest: canonical_scored_outputs_digest_v2(request).unwrap(),
        policy_digest: request.policy_digest,
        policy_generation: PolicyGeneration::new(request.policy_generation).unwrap(),
    };
    let assignment = AssignmentCommitmentV2::Deterministic {
        distribution_digest: canonical_assignment_distribution_digest_v2(request).unwrap(),
    };
    let pins = AgentdIntuitionPolicyPinsV2 {
        policy_profile_digest: canonical_policy_profile_digest_v1(&profile).unwrap(),
        policy_digest: profile.policy_digest,
        policy_generation: PolicyGeneration::new(profile.generation).unwrap(),
        objective_class_digest: profile.objective_class_digest,
        model_artifact_digest: profile.scorer.model_digest,
        scorer_contract_digest: profile.scorer.scorer_contract_digest,
        calibration_artifact_digest: profile.calibration_artifact_digest,
        ood_artifact_digest: profile.ood_artifact_digest,
        risk_rule_digest: intuition_risk_rule_digest_v1(profile.risk_rule),
        rng_owner_digest: None,
    };
    let host = Arc::new(AgentdIntuitionPolicyHostV1::new_product(
        state.identity().agent_id.clone(), state.identity().spawn_generation,
        Arc::clone(&verifier), pins, Arc::clone(&learning),
    ).unwrap());
    assert!(state.intuition_policy.set(Arc::clone(&host)).is_ok());
    let sign = |index: usize, role, name: &str, payload: &[u8]| {
        let mut signed = SignedLearningEvidenceV1 {
            evidence_id: id(name),
            principal_id: principals[index].principal_id.clone(),
            role,
            trust_digest: verifier.trust_digest(),
            scope_digest: scope,
            objective_digest: record.snapshot.objective_digest,
            authority_epoch: record.snapshot.authority_epoch,
            issued_at: now,
            expires_at,
            payload_digest: Digest32::of_bytes(payload),
            signature: [0; 64],
        };
        signed.signature = keys[index].sign(&signed.signing_bytes()).to_bytes();
        signed
    };
    let completeness = sign(0, LearningEvidenceRoleV1::Generator, "evidence:completeness:lock",
        &canonical_completeness_evidence_payload_v1(request).unwrap());
    let qualified = sign(1, LearningEvidenceRoleV1::Evaluator, "evidence:profile:lock",
        &canonical_profile_qualification_payload_v1(&profile).unwrap());
    let runtime = sign(2, LearningEvidenceRoleV1::Observer, "evidence:runtime:lock",
        &canonical_runtime_commitment_payload_v2(request, &profile, &scoring, &assignment).unwrap());
    let mut product = AgentdIntuitionProductInvocationV1 {
        profile, scoring, assignment,
        completeness_evidence: completeness,
        profile_qualification_evidence: qualified,
        runtime_evidence: runtime,
        expected_ledger_head: Digest32::ZERO,
        decision_evidence: None,
    };
    let prepared = host.prepare_v3(
        &state.identity().agent_id, state.identity().spawn_generation,
        request.clone(), product.profile.clone(), product.scoring.clone(), product.assignment.clone(),
        product.qualification(), record.snapshot.run_id.clone(), snapshot, now,
    ).expect("real signed qualification before generating the Decision signature");
    let payload = prepared.decision_signing_payload().unwrap().expect("selected Decision payload");
    product.decision_evidence = Some(sign(0, LearningEvidenceRoleV1::Generator, "evidence:decision:lock", &payload));
    // No commit occurs in this setup. The state production path performs it.
    assert!(learning.with_writer(|writer| writer.snapshot()).unwrap().unwrap().records().is_empty());
    let retained = TerminalRecord {
        prepared,
        evidence: product.decision_evidence.clone().unwrap(),
        predecessor: product.expected_ledger_head,
        observer: principals[2].clone(),
        generator_key: keys[0].clone(),
        evaluator_key: keys[1].clone(),
        evaluator: product.profile_qualification_evidence.clone(),
        observer_key: keys[2].clone(),
        template: product.runtime_evidence.clone(),
    };
    (product, learning, retained)
}
