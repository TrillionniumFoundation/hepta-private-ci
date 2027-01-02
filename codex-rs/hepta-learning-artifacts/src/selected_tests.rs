//! Real signature and file-boundary tests; fixture clocks/keys are not production evidence.
use std::cell::Cell;
use std::fs;
use std::fs::File;
use std::path::PathBuf;

use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;
use pretty_assertions::assert_eq;

use crate::test_support::FixtureValue;
use crate::test_support::artifact_test_dir;
use crate::*;

fn id(s: &str) -> StableId {
    StableId::new(s).fixture("id")
}
fn d(s: &str) -> Digest32 {
    Digest32::of_bytes(s.as_bytes())
}
struct Fixture {
    root: PathBuf,
    _directory: tempfile::TempDir,
    writer: SigningKey,
    next_current: Cell<u64>,
    registry: ArtifactRegistry,
    owner: ArtifactOwnerTrustV1,
    trust: ArtifactSelectionTrustV1,
    verifier: ArtifactSelectionVerifierV1,
    signed: SignedArtifactSelectionV1,
}
impl Fixture {
    fn new() -> Self {
        let directory = artifact_test_dir();
        let root = directory.path().to_path_buf();
        let writer = SigningKey::from_bytes(&[12; 32]);
        let selector = SigningKey::from_bytes(&[41; 32]);
        let signer = TrustedArtifactSignerV1 {
            signer_id: id("owner"),
            verifying_key: writer.verifying_key().to_bytes(),
            minimum_authority_epoch: 1,
            maximum_authority_epoch: 9,
            valid_from: 1,
            expires_at: 100,
            revoked_at: None,
        };
        let owner = ArtifactOwnerTrustV1 {
            registry_id: id("registry"),
            withdrawal_scope_digest: d("scope"),
            minimum_registry_generation: Generation::new(/*value*/ 1).fixture("generation"),
            genesis_predecessor_head_digest: Digest32::ZERO,
            minimum_authority_epoch: 1,
            writer_signers: vec![signer.clone()],
            head_signers: vec![signer],
        };
        let trust = ArtifactSelectionTrustV1 {
            registry_id: id("registry"),
            withdrawal_scope_digest: d("scope"),
            minimum_authority_epoch: 4,
            selectors: vec![TrustedArtifactSelectorV1 {
                selector_id: id("selector"),
                verifying_key: selector.verifying_key().to_bytes(),
                minimum_authority_epoch: 4,
                maximum_authority_epoch: 9,
                valid_from: 10,
                expires_at: 100,
                revoked_at: None,
            }],
        };
        let verifier =
            ArtifactSelectionVerifierV1::new(trust.clone(), &owner).fixture("selector trust");
        let manifest = ArtifactManifest {
            artifact_id: id("parameters"),
            kind: ArtifactKind::Parameters,
            generation: Generation::new(/*value*/ 1).fixture("generation"),
            predecessor_id: None,
            content_digest: d("payload"),
            objective_digest: d("objective"),
            support_digest: d("support"),
            producer_id: id("trainer"),
            compatibility_digest: d("base"),
            encoded_size_bytes: 7,
        };
        let mut registry = ArtifactRegistry::new();
        registry
            .append(ArtifactEvent::Register {
                event_id: id("register"),
                manifest: manifest.clone(),
            })
            .fixture("register");
        let receipt = write_registry_snapshot(
            CreateOnlyArtifactFile::create(root.join("snapshot")).fixture("snapshot file"),
            &registry,
            d("binding"),
        )
        .fixture("snapshot");
        write_candidate_payload(
            CreateOnlyArtifactFile::create(root.join("payload")).fixture("payload file"),
            &registry,
            &manifest.artifact_id,
            b"payload",
        )
        .fixture("payload");
        let current = authenticated_current(
            &root, &registry, &owner, &writer, /*index*/ 0, /*head_expires_at*/ 100,
            /*verified_at*/ 30,
        );
        assert_eq!(current.receipt(), receipt);
        let mut signed = SignedArtifactSelectionV1 {
            selection_id: id("selection"),
            artifact_id: manifest.artifact_id.clone(),
            registry_id: id("registry"),
            withdrawal_scope_digest: d("scope"),
            registry_head_digest: receipt.head_digest,
            current_witness_digest: current.witness_digest(),
            current_trust_digest: ArtifactOwnerVerifierV1::new(owner.clone())
                .fixture("owner trust")
                .trust_digest(),
            artifact_kind: manifest.kind,
            artifact_generation: manifest.generation,
            predecessor_id: None,
            content_digest: manifest.content_digest,
            objective_digest: manifest.objective_digest,
            support_digest: manifest.support_digest,
            compatibility_digest: manifest.compatibility_digest,
            encoded_size_bytes: 7,
            selector_id: id("selector"),
            selector_credential_digest: d("selector-credential"),
            signing_key_digest: Digest32::of_bytes(&selector.verifying_key().to_bytes()),
            authority_epoch: 4,
            issued_at: 20,
            expires_at: 80,
            signature: [0; 64],
        };
        signed.signature = selector.sign(&signed.signing_bytes()).to_bytes();
        Self {
            root,
            _directory: directory,
            writer,
            next_current: Cell::new(/*value*/ 1),
            registry,
            owner,
            trust,
            verifier,
            signed,
        }
    }
    fn current(&self) -> VerifiedCurrentRegistryViewV1 {
        self.current_with_owner(&self.owner, &self.writer, /*head_expires_at*/ 100)
    }

    fn current_with_owner(
        &self,
        owner: &ArtifactOwnerTrustV1,
        writer: &SigningKey,
        head_expires_at: u64,
    ) -> VerifiedCurrentRegistryViewV1 {
        let index = self.next_current.get();
        self.next_current.set(index + 1);
        authenticated_current(
            &self.root,
            &self.registry,
            owner,
            writer,
            index,
            head_expires_at,
            /*verified_at*/ 30,
        )
    }

    fn load(&self) -> GuardedSelectedCandidateV1 {
        let selected = self
            .verifier
            .verify(&self.signed, &self.current(), /*now*/ 30)
            .fixture("signed selection");
        load_guarded_selected_candidate_v1(
            File::open(self.root.join("snapshot")).fixture("snapshot"),
            File::open(self.root.join("payload")).fixture("payload"),
            selected,
            &self.verifier,
            /*now*/ 30,
        )
        .fixture("guarded load")
    }
}

fn authenticated_current(
    root: &std::path::Path,
    registry: &ArtifactRegistry,
    owner: &ArtifactOwnerTrustV1,
    writer: &SigningKey,
    index: u64,
    head_expires_at: u64,
    verified_at: u64,
) -> VerifiedCurrentRegistryViewV1 {
    let path = root.join(format!("current-{index}.snapshot"));
    let receipt = write_registry_snapshot(
        CreateOnlyArtifactFile::create(&path).fixture("physical CURRENT snapshot"),
        registry,
        d("binding"),
    )
    .fixture("write CURRENT snapshot");
    let mut head = SignedCurrentArtifactHeadV1 {
        withdrawal_scope_digest: owner.withdrawal_scope_digest,
        binding: receipt.binding,
        witness: RegistryHeadWitnessV1 {
            registry_id: owner.registry_id.clone(),
            generation: owner.minimum_registry_generation,
            head_digest: receipt.head_digest,
            predecessor_head_digest: owner.genesis_predecessor_head_digest,
            authority_epoch: owner.minimum_authority_epoch,
            signer_id: id("owner"),
            signing_key_digest: Digest32::of_bytes(&writer.verifying_key().to_bytes()),
            issued_at: 10,
            expires_at: head_expires_at,
        },
        signature: [0; 64],
    };
    head.signature = writer.sign(&head.signing_bytes()).to_bytes();
    ArtifactOwnerVerifierV1::new(owner.clone())
        .fixture("actual owner trust")
        .verify_current_registry_view(
            File::open(path).fixture("read CURRENT snapshot"),
            receipt,
            &head,
            &RegistryHeadRequirementV1 {
                registry_id: owner.registry_id.clone(),
                minimum_generation: owner.minimum_registry_generation,
                expected_predecessor_head_digest: owner.genesis_predecessor_head_digest,
                minimum_authority_epoch: owner.minimum_authority_epoch,
                now: verified_at,
            },
        )
        .fixture("verify signed CURRENT and retain its real use window")
}

#[test]
fn selection_expiry_closes_a_previously_loaded_payload() {
    let f = Fixture::new();
    let mut cache = f.load();
    assert_eq!(
        cache
            .with_current(&f.verifier, f.current(), /*now*/ 31, <[u8]>::to_vec)
            .fixture("read"),
        b"payload"
    );
    assert!(matches!(
        cache.with_current(
            &f.verifier,
            f.current(),
            /*now*/ 80,
            |_| panic!("expired read")
        ),
        Err(ArtifactSelectionError::SelectionContext)
    ));
    assert!(matches!(
        cache.with_current(
            &f.verifier,
            f.current(),
            /*now*/ 31,
            |_| panic!("revived read")
        ),
        Err(ArtifactSelectionError::Load(
            PinnedCandidateLoadError::Unavailable
        ))
    ));
}

#[test]
fn trust_rotation_cannot_reuse_the_old_selected_cache() {
    let f = Fixture::new();
    let mut cache = f.load();
    let mut trust = f.trust.clone();
    trust.selectors[0].revoked_at = Some(32);
    let current = ArtifactSelectionVerifierV1::new(trust, &f.owner).fixture("rotated trust");
    assert!(
        cache
            .with_current(
                &current,
                f.current(),
                /*now*/ 33,
                |_| panic!("rotated read")
            )
            .is_err()
    );
    assert!(
        cache
            .with_current(
                &f.verifier,
                f.current(),
                /*now*/ 31,
                |_| panic!("old trust retry")
            )
            .is_err()
    );
}

#[test]
fn source_revocation_rejects_the_cached_candidate_and_old_restore() {
    let mut f = Fixture::new();
    let mut cache = f.load();
    let old = f.current();
    f.registry
        .append(ArtifactEvent::Revoke(StateChange {
            event_id: id("revoke"),
            artifact_id: id("parameters"),
            evaluator_id: id("source-owner"),
            reason_digest: d("source withdrawn"),
        }))
        .fixture("revocation");
    assert!(matches!(
        cache.with_current(
            &f.verifier,
            f.current(),
            /*now*/ 32,
            |_| panic!("revoked read")
        ),
        Err(ArtifactSelectionError::Load(
            PinnedCandidateLoadError::Ineligible
        ))
    ));
    assert!(
        cache
            .with_current(
                &f.verifier,
                old,
                /*now*/ 33,
                |_| panic!("restored old view")
            )
            .is_err()
    );
}

#[test]
fn a_panicking_consumer_requires_fresh_selection_and_load() {
    let f = Fixture::new();
    let mut cache = f.load();
    let outcome = std::panic::catch_unwind(std::panic::AssertUnwindSafe(|| {
        cache.with_current(
            &f.verifier,
            f.current(),
            /*now*/ 31,
            |_| panic!("consumer failed"),
        )
    }));
    assert!(outcome.is_err());
    assert!(
        cache
            .with_current(&f.verifier, f.current(), /*now*/ 32, |_| ())
            .is_err()
    );
}

#[test]
fn tampered_signature_and_payload_never_enter_the_consumer() {
    let mut f = Fixture::new();
    f.signed.signature[0] ^= 1;
    assert!(matches!(
        f.verifier.verify(&f.signed, &f.current(), /*now*/ 30),
        Err(ArtifactSelectionError::InvalidSignature)
    ));
    f.signed.signature[0] ^= 1;
    let selected = f
        .verifier
        .verify(&f.signed, &f.current(), /*now*/ 30)
        .fixture("selected");
    fs::write(f.root.join("payload"), b"changed").fixture("tamper");
    assert!(
        load_guarded_selected_candidate_v1(
            File::open(f.root.join("snapshot")).fixture("snapshot"),
            File::open(f.root.join("payload")).fixture("payload"),
            selected,
            &f.verifier,
            /*now*/ 30
        )
        .is_err()
    );
}

#[test]
fn a_clock_rollback_cannot_reopen_a_selected_candidate() {
    let f = Fixture::new();
    let mut cache = f.load();
    cache
        .with_current(&f.verifier, f.current(), /*now*/ 60, |_| ())
        .fixture("live read");
    assert!(
        cache
            .with_current(&f.verifier, f.current(), /*now*/ 59, |_| panic!(
                "rolled back clock"
            ))
            .is_err()
    );
    assert!(
        cache
            .with_current(
                &f.verifier,
                f.current(),
                /*now*/ 61,
                |_| panic!("reopened clock")
            )
            .is_err()
    );
}

#[test]
fn an_expired_authenticated_current_view_permanently_closes_the_cache() {
    let f = Fixture::new();
    let mut cache = f.load();
    let current = f.current_with_owner(&f.owner, &f.writer, /*head_expires_at*/ 40);
    assert!(matches!(
        cache.with_current(
            &f.verifier,
            current,
            /*now*/ 41,
            |_| panic!("expired CURRENT read")
        ),
        Err(ArtifactSelectionError::CurrentHeadMismatch)
    ));
    assert!(matches!(
        cache.with_current(&f.verifier, f.current(), /*now*/ 42, |_| panic!(
            "reopened CURRENT read"
        )),
        Err(ArtifactSelectionError::Load(
            PinnedCandidateLoadError::Unavailable
        ))
    ));
}

#[test]
fn the_first_guarded_read_keeps_the_selected_owner_trust() {
    let f = Fixture::new();
    let mut cache = f.load();
    let writer = SigningKey::from_bytes(&[13; 32]);
    let mut owner = f.owner.clone();
    owner.writer_signers[0].verifying_key = writer.verifying_key().to_bytes();
    owner.head_signers[0].verifying_key = writer.verifying_key().to_bytes();
    let current = f.current_with_owner(&owner, &writer, /*head_expires_at*/ 100);
    assert!(matches!(
        cache.with_current(
            &f.verifier,
            current,
            /*now*/ 31,
            |_| panic!("foreign owner read")
        ),
        Err(ArtifactSelectionError::Load(
            PinnedCandidateLoadError::FrontierMismatch
        ))
    ));
    assert!(matches!(
        cache.with_current(
            &f.verifier,
            f.current(),
            /*now*/ 32,
            |_| panic!("old owner retry")
        ),
        Err(ArtifactSelectionError::Load(
            PinnedCandidateLoadError::Unavailable
        ))
    ));
}

#[test]
fn changing_owner_trust_with_the_same_selector_requires_fresh_admission() {
    let f = Fixture::new();
    let mut cache = f.load();
    let writer = SigningKey::from_bytes(&[13; 32]);
    let mut owner = f.owner.clone();
    owner.writer_signers[0].verifying_key = writer.verifying_key().to_bytes();
    owner.head_signers[0].verifying_key = writer.verifying_key().to_bytes();
    let selector = ArtifactSelectionVerifierV1::new(f.trust.clone(), &owner)
        .fixture("same selector under changed owner trust");
    let current = f.current_with_owner(&owner, &writer, /*head_expires_at*/ 100);
    assert!(matches!(
        cache.with_current(
            &selector,
            current,
            /*now*/ 31,
            |_| panic!("rebound owner read")
        ),
        Err(ArtifactSelectionError::OwnerTrustMismatch)
    ));
    assert!(matches!(
        cache.with_current(
            &f.verifier,
            f.current(),
            /*now*/ 32,
            |_| panic!("old trust retry")
        ),
        Err(ArtifactSelectionError::Load(
            PinnedCandidateLoadError::Unavailable
        ))
    ));
}
