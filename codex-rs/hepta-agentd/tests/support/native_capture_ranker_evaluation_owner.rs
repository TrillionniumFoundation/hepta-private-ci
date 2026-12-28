//! Qualification-only credentials. Reuses native owner fixtures from commit
//! 0a8153d938270adf6b1c07f272894ce1cae32fd2, with explicit ms/us owner domains.
use codex_hepta_learning_ledger::*;
use codex_hepta_types::Digest32;
use codex_hepta_types::ProbabilityQ32;
use codex_hepta_types::StableId;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;
use std::fs::File;
use std::fs::OpenOptions;
use std::path::Path;
use std::sync::Arc;

pub(super) fn id(value: &str) -> StableId {
    StableId::new(value).unwrap_or_else(|error| panic!("qualification ID: {error:?}"))
}
pub(super) fn digest(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}

pub(super) struct Signing {
    pub now: u64,
    pub verifier: Arc<LearningEvidenceVerifierV1>,
    pub principals: Vec<AuthenticatedPrincipalV1>,
    keys: [SigningKey; 4],
    unit: u64,
    pub root: LearningTrustRootV1,
    pub distribution: SignedLearningTrustDistributionV1,
}

impl Signing {
    pub fn sign(&self, role: LearningEvidenceRoleV1, payload: &[u8]) -> SignedLearningEvidenceV1 {
        self.sign_until(role, payload, self.now + 300_000 * self.unit)
    }

    pub fn sign_until(
        &self,
        role: LearningEvidenceRoleV1,
        payload: &[u8],
        expires_at: u64,
    ) -> SignedLearningEvidenceV1 {
        let index = match role {
            LearningEvidenceRoleV1::Generator => 0,
            LearningEvidenceRoleV1::Observer => 1,
            LearningEvidenceRoleV1::Evaluator => 2,
            LearningEvidenceRoleV1::Selector => 3,
            _ => panic!("unsupported test role"),
        };
        let principal = &self.principals[index];
        let mut evidence = SignedLearningEvidenceV1 {
            evidence_id: id(&format!("native-evidence-{role:?}")),
            principal_id: principal.principal_id.clone(),
            role,
            trust_digest: self.verifier.trust_digest(),
            scope_digest: principal.scope_digest,
            objective_digest: self.verifier.objective_digest(),
            authority_epoch: principal.authority_epoch,
            issued_at: self.now - 50 * self.unit,
            expires_at,
            payload_digest: Digest32::of_bytes(payload),
            signature: [0; 64],
        };
        evidence.signature = self.keys[index].sign(&evidence.signing_bytes()).to_bytes();
        evidence
    }
}

pub(super) fn open_directory(path: &Path) -> File {
    #[cfg(windows)]
    {
        use std::os::windows::fs::OpenOptionsExt;
        OpenOptions::new()
            .read(true)
            .write(true)
            .custom_flags(0x0200_0000 | 0x0020_0000)
            .open(path)
            .expect("directory")
    }
    #[cfg(not(windows))]
    {
        File::open(path).unwrap_or_else(|error| panic!("directory: {error:?}"))
    }
}

/// Only independent signing/trust setup. This opens no Ledger or witness.
pub(super) fn signing(now: u64, unit: u64) -> (ActivatedLearningTrustV1, Signing) {
    let keys = [
        SigningKey::from_bytes(&[11; 32]),
        SigningKey::from_bytes(&[22; 32]),
        SigningKey::from_bytes(&[33; 32]),
        SigningKey::from_bytes(&[44; 32]),
    ];
    let names = ["generator", "observer", "evaluator", "selector"];
    let roles = [
        LearningEvidenceRoleV1::Generator,
        LearningEvidenceRoleV1::Observer,
        LearningEvidenceRoleV1::Evaluator,
        LearningEvidenceRoleV1::Selector,
    ];
    let principals: Vec<_> = names
        .iter()
        .zip(&keys)
        .map(|(name, key)| AuthenticatedPrincipalV1 {
            principal_id: id(name),
            credential_chain_digest: digest(&format!("{name}-credential")),
            signing_key_digest: Digest32::of_bytes(&key.verifying_key().to_bytes()),
            scope_digest: digest("native-scope"),
            authority_epoch: 7,
            authenticated_at: now - 1_000 * unit,
            expires_at: now + 600_000 * unit,
        })
        .collect();
    let trust = LearningEvidenceTrustV1 {
        scope_digest: digest("native-scope"),
        objective_digest: digest("native-objective"),
        authority_epoch: 7,
        signers: principals
            .iter()
            .zip(&keys)
            .zip(roles)
            .map(|((principal, key), role)| TrustedLearningSignerV1 {
                principal: principal.clone(),
                controller_id: id(&format!("{}-controller", principal.principal_id.as_str())),
                verifying_key: key.verifying_key().to_bytes(),
                roles: vec![role],
                revoked_at: None,
            })
            .collect(),
    };
    let root_key = SigningKey::from_bytes(&[99; 32]);
    let root = LearningTrustRootV1 {
        root_id: id("native-learning-root"),
        scope_digest: digest("native-scope"),
        verifying_key: root_key.verifying_key().to_bytes(),
        valid_from: now - 10_000 * unit,
        expires_at: now + 1_200_000 * unit,
        revoked_at: None,
    };
    let mut distribution = SignedLearningTrustDistributionV1 {
        distribution: LearningTrustDistributionV1 {
            distribution_id: id("native-learning-distribution"),
            generation: 1,
            effective_at: now - 500 * unit,
            trust,
        },
        root_id: root.root_id.clone(),
        issued_at: now - 600 * unit,
        expires_at: now + 600_000 * unit,
        signature: [0; 64],
    };
    distribution.signature = root_key
        .sign(
            &distribution
                .signing_bytes()
                .unwrap_or_else(|error| panic!("distribution: {error:?}")),
        )
        .to_bytes();
    let activated = activate_learning_trust(&root, distribution.clone(), None, now)
        .unwrap_or_else(|error| panic!("activated trust: {error:?}"));
    let verifier = Arc::new(activated.verifier().clone());
    (
        activated,
        Signing {
            now,
            verifier,
            principals,
            keys,
            unit,
            root,
            distribution,
        },
    )
}

pub(super) fn learning(path: &Path, now: u64, unit: u64) -> (LedgerWriter, Signing) {
    std::fs::create_dir(path).unwrap_or_else(|error| panic!("ledger directory: {error:?}"));
    let (activated, signing) = signing(now, unit);
    let create = |name: &str| {
        OpenOptions::new()
            .create_new(true)
            .read(true)
            .write(true)
            .open(path.join(name))
            .unwrap_or_else(|error| panic!("owned file: {error:?}"))
    };
    let binding = digest("native-ledger-binding");
    let ledger = DurableLedger::create(create("ledger"), binding, 64)
        .unwrap_or_else(|error| panic!("ledger: {error:?}"));
    let writable = LedgerWitnessStore::create(create("witness"), binding)
        .unwrap_or_else(|error| panic!("witness: {error:?}"));
    let witness = writable;
    let parent = open_directory(path);
    let writer = LedgerWriter::from_durable(ledger, witness, activated, &parent, &parent)
        .unwrap_or_else(|error| panic!("sole writer: {error:?}"));
    (writer, signing)
}

impl Signing {
    pub fn sign_at(
        &self,
        role: LearningEvidenceRoleV1,
        payload: &[u8],
        issued_at: u64,
    ) -> SignedLearningEvidenceV1 {
        let mut evidence = self.sign(role, payload);
        evidence.issued_at = issued_at;
        let index = match role {
            LearningEvidenceRoleV1::Generator => 0,
            LearningEvidenceRoleV1::Observer => 1,
            LearningEvidenceRoleV1::Evaluator => 2,
            LearningEvidenceRoleV1::Selector => 3,
            _ => panic!("unsupported qualification role"),
        };
        evidence.signature = self.keys[index].sign(&evidence.signing_bytes()).to_bytes();
        evidence
    }
}

pub(super) fn decision(name: &str) -> ProductionDecisionV2 {
    let candidates = vec![id("read"), id("abstain")];
    ProductionDecisionV2 {
        record_id: id(&format!("{name}.decision")),
        episode_id: id(&format!("{name}.episode")),
        run_snapshot_digest: digest("native-run-snapshot"),
        objective_digest: digest("native-objective"),
        policy_digest: digest("native-policy"),
        candidate_ids: candidates.clone(),
        selected_candidate_id: id("read"),
        selected_propensity: ProbabilityQ32::ONE,
        completeness: CandidateSetCompletenessReceiptV1 {
            set_id: id(&format!("{name}.candidate-set")),
            state_digest: digest("native-state"),
            generator_id: id("generator"),
            generator_code_digest: digest("native-generator-code"),
            grammar_digest: digest("native-grammar"),
            hard_filter_digest: digest("native-hard-filter"),
            truncation_digest: digest("native-truncation"),
            candidates_digest: candidate_ids_digest_v2(&candidates),
            candidate_count: 2,
            omitted_count_bound: 0,
            canonical_order_digest: candidate_order_digest_v2(&candidates),
            complete_for_generator: true,
        },
        support_digest: digest("original-production-support"),
    }
}
