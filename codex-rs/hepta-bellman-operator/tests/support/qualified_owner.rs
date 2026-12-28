//! Original durable owner and isolated fixture signers for public API tests.
//! These keys never represent a production trust root or deployment grant.
use codex_hepta_learning_ledger::*;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::ProbabilityQ32;
use codex_hepta_types::StableId;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;
use std::fs::File;
use std::fs::OpenOptions;
use std::fs::{self};
use std::path::PathBuf;
use std::sync::atomic::AtomicU64;
use std::sync::atomic::Ordering;

static NEXT: AtomicU64 = AtomicU64::new(0);

pub(super) fn id(value: &str) -> StableId {
    StableId::new(value).unwrap()
}

pub(super) fn hash(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}

fn signer(name: &str, seed: u8, role: LearningEvidenceRoleV1) -> TrustedLearningSignerV1 {
    let key = SigningKey::from_bytes(&[seed; 32]);
    TrustedLearningSignerV1 {
        principal: AuthenticatedPrincipalV1 {
            principal_id: id(name),
            credential_chain_digest: hash(&format!("{name}-credential")),
            signing_key_digest: Digest32::of_bytes(&key.verifying_key().to_bytes()),
            scope_digest: hash("scope"),
            authority_epoch: 7,
            authenticated_at: 10,
            expires_at: 100,
        },
        controller_id: id(&format!("{name}-controller")),
        verifying_key: key.verifying_key().to_bytes(),
        roles: vec![role],
        revoked_at: None,
    }
}

fn activated_trust_at(expires_at: u64, now: u64) -> ActivatedLearningTrustV1 {
    let key = SigningKey::from_bytes(&[99; 32]);
    let root = LearningTrustRootV1 {
        root_id: id("root"),
        scope_digest: hash("scope"),
        verifying_key: key.verifying_key().to_bytes(),
        valid_from: now - 49,
        expires_at: expires_at.checked_mul(2).unwrap().max(200),
        revoked_at: None,
    };
    let mut signed = SignedLearningTrustDistributionV1 {
        distribution: LearningTrustDistributionV1 {
            distribution_id: id("distribution"),
            generation: 1,
            effective_at: now - 30,
            trust: LearningEvidenceTrustV1 {
                scope_digest: hash("scope"),
                objective_digest: hash("objective"),
                authority_epoch: 7,
                signers: vec![
                    signer(
                        "generator",
                        /*seed*/ 1,
                        LearningEvidenceRoleV1::Generator,
                    ),
                    signer(
                        "observer",
                        /*seed*/ 2,
                        LearningEvidenceRoleV1::Observer,
                    ),
                    signer(
                        "evaluator",
                        /*seed*/ 3,
                        LearningEvidenceRoleV1::Evaluator,
                    ),
                ]
                .into_iter()
                .map(|mut signer| {
                    signer.principal.authenticated_at = now - 40;
                    signer.principal.expires_at = expires_at
                        .checked_add((expires_at / 10).max(10))
                        .unwrap()
                        .max(100);
                    signer
                })
                .collect(),
            },
        },
        root_id: root.root_id.clone(),
        issued_at: now - 35,
        expires_at,
        signature: [0; 64],
    };
    signed.signature = key.sign(&signed.signing_bytes().unwrap()).to_bytes();
    activate_learning_trust(&root, signed, None, now).unwrap()
}

fn sign_at(
    owner: &LedgerWriter,
    name: &str,
    seed: u8,
    role: LearningEvidenceRoleV1,
    payload: &[u8],
    issued_at: u64,
    expires_at: u64,
) -> SignedLearningEvidenceV1 {
    let mut result = SignedLearningEvidenceV1 {
        evidence_id: id(&format!("evidence-{name}")),
        principal_id: id(name),
        role,
        trust_digest: owner.verifier().trust_digest(),
        scope_digest: hash("scope"),
        objective_digest: hash("objective"),
        authority_epoch: 7,
        issued_at,
        expires_at,
        payload_digest: Digest32::of_bytes(payload),
        signature: [0; 64],
    };
    result.signature = SigningKey::from_bytes(&[seed; 32])
        .sign(&result.signing_bytes())
        .to_bytes();
    result
}

fn append_fixture_episode_at(
    owner: &mut LedgerWriter,
    candidates: Vec<StableId>,
    selected_action: &str,
    suffix: &str,
    expires_at: u64,
    now: u64,
) {
    let decision = ProductionDecisionV2 {
        record_id: id(&format!("decision{suffix}")),
        episode_id: id(&format!("episode{suffix}")),
        run_snapshot_digest: hash("run"),
        objective_digest: hash("objective"),
        policy_digest: hash("policy"),
        candidate_ids: candidates.clone(),
        selected_candidate_id: id(selected_action),
        selected_propensity: ProbabilityQ32::ONE,
        completeness: CandidateSetCompletenessReceiptV1 {
            set_id: id(&format!("set{suffix}")),
            state_digest: hash("state"),
            generator_id: id("generator"),
            generator_code_digest: hash("code"),
            grammar_digest: hash("grammar"),
            hard_filter_digest: hash("filter"),
            truncation_digest: hash("truncation"),
            candidates_digest: candidate_ids_digest_v2(&candidates),
            candidate_count: u32::try_from(candidates.len()).unwrap(),
            omitted_count_bound: 0,
            canonical_order_digest: candidate_order_digest_v2(&candidates),
            complete_for_generator: true,
        },
        support_digest: hash("decision-support"),
    };
    let signed = sign_at(
        owner,
        "generator",
        /*seed*/ 1,
        LearningEvidenceRoleV1::Generator,
        &decision_signing_payload_v2(&decision).unwrap(),
        now - 30,
        now + 20,
    );
    let append = owner
        .append_decision(
            owner.snapshot().unwrap().head_digest,
            decision,
            &signed,
            now,
        )
        .unwrap();
    let mut observer = signer(
        "observer",
        /*seed*/ 2,
        LearningEvidenceRoleV1::Observer,
    )
    .principal;
    observer.authenticated_at = now - 40;
    observer.expires_at = expires_at
        .checked_add((expires_at / 10).max(10))
        .unwrap()
        .max(100);
    let outcome = AuthenticatedOutcomeV1 {
        record_id: id(&format!("outcome-record{suffix}")),
        outcome_id: id(&format!("outcome{suffix}")),
        episode_id: id(&format!("episode{suffix}")),
        observer,
        observed_at: Some(now - 10),
        value: Some(FixedQ32::from_raw(/*raw*/ 20)),
        unit_profile_digest: hash("unit"),
        support_digest: hash("outcome-support"),
        watermark: OutcomeWatermarkV1 {
            latest_observable_at: now - 5,
            expected_delay_profile_digest: hash("delay"),
            terminality: OutcomeTerminalityV1::Terminal,
            censoring_reason: None,
            correction_predecessor: None,
            finalized_at: Some(now - 4),
        },
    };
    let signed = sign_at(
        owner,
        "observer",
        /*seed*/ 2,
        LearningEvidenceRoleV1::Observer,
        &outcome_signing_payload_v2(&outcome),
        now - 30,
        now + 20,
    );
    owner
        .append_outcome(append.chain_digest, outcome, &signed, now)
        .unwrap();
}

pub(super) struct Fixture {
    pub owner: LedgerWriter,
    pub now_ms: u64,
    root: PathBuf,
}

impl Fixture {
    pub fn new() -> Self {
        let now_ms = wall_micros() / 1_000;
        let serial = NEXT.fetch_add(1, Ordering::Relaxed);
        let root = std::env::temp_dir().join(format!(
            "hepta-qualified-public-owner-{}-{serial}",
            std::process::id(),
        ));
        fs::create_dir(&root).unwrap();
        let file = |name: &str| {
            OpenOptions::new()
                .read(true)
                .write(true)
                .create_new(true)
                .open(root.join(name))
                .unwrap()
        };
        let ledger = DurableLedger::create(file("ledger"), hash("binding"), 64).unwrap();
        let witness = LedgerWitnessStore::create(file("witness"), hash("binding")).unwrap();
        let directory = File::open(&root).unwrap();
        let expires_at = now_ms + 90_000;
        let mut owner = LedgerWriter::from_durable(
            ledger,
            witness,
            activated_trust_at(expires_at, now_ms),
            &directory,
            &directory,
        )
        .unwrap();
        append_fixture_episode_at(
            &mut owner,
            vec![id("action"), id("abstain")],
            "action",
            "",
            expires_at,
            now_ms,
        );
        append_fixture_episode_at(
            &mut owner,
            vec![id("action"), id("abstain")],
            "abstain",
            "-abstain",
            expires_at,
            now_ms,
        );
        Self {
            owner,
            now_ms,
            root,
        }
    }

    pub fn dataset(&self) -> (DatasetSnapshotReceiptV3, SignedLearningEvidenceV1) {
        let plan = DatasetFreezePlanV2 {
            snapshot_id: id("dataset"),
            objective_digest: hash("objective"),
            inclusion_policy_digest: hash("inclusion"),
        };
        let signed = sign_at(
            &self.owner,
            "evaluator",
            3,
            LearningEvidenceRoleV1::Evaluator,
            &dataset_freeze_signing_payload_v2(&self.owner.snapshot().unwrap(), &plan).unwrap(),
            self.now_ms - 30,
            self.now_ms + 60_000,
        );
        (
            self.owner
                .freeze_dataset(plan, &signed, self.now_ms)
                .unwrap(),
            signed,
        )
    }

    pub fn observe(&self, payload: &[u8]) -> SignedLearningEvidenceV1 {
        sign_at(
            &self.owner,
            "observer",
            2,
            LearningEvidenceRoleV1::Observer,
            payload,
            self.now_ms,
            self.now_ms + 60_000,
        )
    }
}

impl Drop for Fixture {
    fn drop(&mut self) {
        let _ = fs::remove_dir_all(&self.root);
    }
}

pub(super) fn wall_micros() -> u64 {
    std::time::SystemTime::now()
        .duration_since(std::time::UNIX_EPOCH)
        .unwrap()
        .as_micros()
        .try_into()
        .unwrap()
}
