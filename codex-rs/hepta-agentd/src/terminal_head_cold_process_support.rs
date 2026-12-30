//! Reopen the ORIGINAL signed source owner; no new freeze or Cell state is created.
use super::*;
use codex_hepta_learning_ledger::*;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;
use std::fs::OpenOptions;
use std::path::Path;
pub(super) fn reopen_source(
    path: &Path,
    base: u64,
    anchor: LedgerAnchor,
    now: u64,
) -> LedgerWriter {
    let keys = [
        SigningKey::from_bytes(&[11; 32]),
        SigningKey::from_bytes(&[22; 32]),
        SigningKey::from_bytes(&[33; 32]),
    ];
    let names = ["generator", "observer", "evaluator"];
    let roles = [
        LearningEvidenceRoleV1::Generator,
        LearningEvidenceRoleV1::Observer,
        LearningEvidenceRoleV1::Evaluator,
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
            authenticated_at: base - 1000,
            expires_at: base + 60_000,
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
        valid_from: base - 10_000,
        expires_at: base + 120_000,
        revoked_at: None,
    };
    let mut distribution = SignedLearningTrustDistributionV1 {
        distribution: LearningTrustDistributionV1 {
            distribution_id: id("native-learning-distribution"),
            generation: 1,
            effective_at: base - 500,
            trust,
        },
        root_id: root.root_id.clone(),
        issued_at: base - 600,
        expires_at: base + 60_000,
        signature: [0; 64],
    };
    distribution.signature = root_key
        .sign(&distribution.signing_bytes().expect("original trust bytes"))
        .to_bytes();
    let activated = activate_learning_trust(&root, distribution, /*previous*/ None, now)
        .expect("actual root signature verification");
    let binding = digest("native-ledger-binding");
    let open = |name: &str| {
        OpenOptions::new()
            .read(true)
            .write(true)
            .open(path.join(name))
            .expect("actual durable source file")
    };
    let ledger = DurableLedger::recover(
        open("ledger"),
        binding,
        /*max_records*/ 64,
        LedgerRecovery::Acknowledged(anchor),
    )
    .expect("anchored original ledger replay");
    let witness =
        LedgerWitnessStore::recover(open("witness"), binding).expect("original witness replay");
    let directory = owners::open_directory(path).expect("directory");
    LedgerWriter::from_durable(ledger, witness, activated, &directory, &directory)
        .expect("original source owner")
}
