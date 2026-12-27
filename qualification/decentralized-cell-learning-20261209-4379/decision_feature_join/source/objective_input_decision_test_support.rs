//! Synthetic principals with the actual witnessed LedgerWriter and zero Outcomes.

use super::*;
use codex_hepta_types::ProbabilityQ32;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;
use std::fs::File;
use std::fs::OpenOptions;

const NAMES: [&str; 4] = ["generator", "observer", "evaluator", "other-generator"];
const ROLES: [LearningEvidenceRoleV1; 4] = [
    LearningEvidenceRoleV1::Generator,
    LearningEvidenceRoleV1::Observer,
    LearningEvidenceRoleV1::Evaluator,
    LearningEvidenceRoleV1::Generator,
];

pub(super) struct DecisionFixture {
    _root: tempfile::TempDir,
    pub writer: LedgerWriter,
    keys: [SigningKey; 4],
}

impl DecisionFixture {
    pub fn new(objective: Digest32) -> Self {
        let root = tempfile::tempdir().unwrap();
        let now = crate::authbus_ingress::now_ms().unwrap();
        let keys = [11, 22, 33, 44].map(|seed| SigningKey::from_bytes(&[seed; 32]));
        let trust = LearningEvidenceTrustV1 {
            scope_digest: digest("feature-episode-scope"),
            objective_digest: objective,
            authority_epoch: 7,
            signers: keys
                .iter()
                .enumerate()
                .map(|(index, key)| TrustedLearningSignerV1 {
                    principal: AuthenticatedPrincipalV1 {
                        principal_id: id(NAMES[index]),
                        credential_chain_digest: digest(&format!("credential-{index}")),
                        signing_key_digest: Digest32::of_bytes(&key.verifying_key().to_bytes()),
                        scope_digest: digest("feature-episode-scope"),
                        authority_epoch: 7,
                        authenticated_at: now - 1000,
                        expires_at: now + 120_000,
                    },
                    controller_id: id(&format!("controller-{index}")),
                    verifying_key: key.verifying_key().to_bytes(),
                    roles: vec![ROLES[index]],
                    revoked_at: None,
                })
                .collect(),
        };
        let root_key = SigningKey::from_bytes(&[99; 32]);
        let trust_root = LearningTrustRootV1 {
            root_id: id("feature-episode-root"),
            scope_digest: trust.scope_digest,
            verifying_key: root_key.verifying_key().to_bytes(),
            valid_from: now - 10_000,
            expires_at: now + 180_000,
            revoked_at: None,
        };
        let mut distribution = SignedLearningTrustDistributionV1 {
            distribution: LearningTrustDistributionV1 {
                distribution_id: id("feature-episode-trust"),
                generation: 1,
                effective_at: now - 500,
                trust,
            },
            root_id: trust_root.root_id.clone(),
            issued_at: now - 600,
            expires_at: now + 120_000,
            signature: [0; 64],
        };
        distribution.signature = root_key
            .sign(&distribution.signing_bytes().unwrap())
            .to_bytes();
        let activated = activate_learning_trust(&trust_root, distribution, None, now).unwrap();
        let file = |name: &str| {
            OpenOptions::new()
                .read(true)
                .write(true)
                .create_new(true)
                .open(root.path().join(name))
                .unwrap()
        };
        let ledger =
            DurableLedger::create(file("ledger"), digest("feature-episode-ledger"), 64).unwrap();
        let witness =
            LedgerWitnessStore::create(file("witness"), digest("feature-episode-ledger")).unwrap();
        let directory = File::open(root.path()).unwrap();
        let writer =
            LedgerWriter::from_durable(ledger, witness, activated, &directory, &directory).unwrap();
        Self {
            _root: root,
            writer,
            keys,
        }
    }

    pub fn sign(&self, index: usize, payload: &[u8]) -> SignedLearningEvidenceV1 {
        let now = crate::authbus_ingress::now_ms().unwrap();
        let mut evidence = SignedLearningEvidenceV1 {
            evidence_id: id(&format!("feature-episode-evidence-{index}")),
            principal_id: id(NAMES[index]),
            role: ROLES[index],
            trust_digest: self.writer.verifier().trust_digest(),
            scope_digest: digest("feature-episode-scope"),
            objective_digest: self.writer.verifier().objective_digest(),
            authority_epoch: 7,
            issued_at: now - 50,
            expires_at: now + 30_000,
            payload_digest: Digest32::of_bytes(payload),
            signature: [0; 64],
        };
        evidence.signature = self.keys[index].sign(&evidence.signing_bytes()).to_bytes();
        evidence
    }

    pub fn append(&mut self, run_id: StableId, record_id: StableId) -> Digest32 {
        let candidates = vec![id("read"), id("abstain")];
        let decision = ProductionDecisionV2 {
            record_id,
            episode_id: run_id,
            run_snapshot_digest: digest("separate-fixture-run-snapshot"),
            objective_digest: self.writer.verifier().objective_digest(),
            policy_digest: digest("fixture-policy"),
            candidate_ids: candidates.clone(),
            selected_candidate_id: id("read"),
            selected_propensity: ProbabilityQ32::from_raw(17).unwrap(),
            completeness: CandidateSetCompletenessReceiptV1 {
                set_id: id("fixture-candidate-set"),
                state_digest: digest("fixture-state"),
                generator_id: id("generator"),
                generator_code_digest: digest("fixture-generator"),
                grammar_digest: digest("fixture-grammar"),
                hard_filter_digest: digest("fixture-hard-filter"),
                truncation_digest: digest("fixture-truncation"),
                candidates_digest: candidate_ids_digest_v2(&candidates),
                candidate_count: 2,
                omitted_count_bound: 0,
                canonical_order_digest: candidate_order_digest_v2(&candidates),
                complete_for_generator: true,
            },
            support_digest: digest("original-decision-support-preserved"),
        };
        let evidence = self.sign(0, &decision_signing_payload_v2(&decision).unwrap());
        self.writer
            .append_decision(
                self.writer.snapshot().unwrap().head_digest,
                decision,
                &evidence,
                crate::authbus_ingress::now_ms().unwrap(),
            )
            .unwrap()
            .event_digest
    }
}
