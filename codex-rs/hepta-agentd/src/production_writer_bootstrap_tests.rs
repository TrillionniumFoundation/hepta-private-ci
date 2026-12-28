use std::fs;
use std::io::Write;
use std::os::unix::fs::PermissionsExt;
use std::os::unix::fs::symlink;

use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;
use pretty_assertions::assert_eq;

use super::*;

type ClaimMutation = fn(&mut ProductionWriterBootstrapV1);

struct Fixture {
    _directory: tempfile::TempDir,
    root: PathBuf,
    path: PathBuf,
    key: SigningKey,
    claims: ProductionWriterBootstrapV1,
    owner: OwnerBinding,
    now: u64,
}

impl Fixture {
    fn new() -> Self {
        let directory = tempfile::tempdir()
            .unwrap_or_else(|error| panic!("temporary authority directory: {error:?}"));
        let root = directory
            .path()
            .canonicalize()
            .unwrap_or_else(|error| panic!("canonical directory: {error:?}"));
        fs::set_permissions(&root, fs::Permissions::from_mode(0o700))
            .unwrap_or_else(|error| panic!("private authority directory: {error:?}"));
        let agent_id = agent_id();
        let now = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap_or_else(|error| panic!("wall clock: {error:?}"))
            .as_secs();
        let owner = OwnerBinding {
            agent_id: agent_id.clone(),
            spawn_generation: 7,
            cognitive_root: root.join("cognitive"),
            workspace: root.join("workspace"),
        };
        let claims = ProductionWriterBootstrapV1 {
            schema_version: 1,
            signer_id: "external-controller".to_string(),
            owner_agent_id: agent_id.clone(),
            spawn_generation: owner.spawn_generation,
            cognitive_root: owner.cognitive_root.clone(),
            workspace: owner.workspace.clone(),
            lease_id: "cognitive-writer:test".to_string(),
            lease_generation: 2,
            authority_epoch: 11,
            owner_epoch: 13,
            lease_expires_at_unix_seconds: now
                .checked_add(3_600)
                .unwrap_or_else(|| panic!("expiry")),
            opaque_token: b"external-test-opaque-token".to_vec(),
            expected_cut: CognitiveRecoveryAnchor {
                profile: "hepta:cognitive:exact-current-cut:v1".to_string(),
                owner_agent_id: agent_id,
                schema_digest: Sha256Digest::for_bytes(b"retained-schema"),
                state_digest: Sha256Digest::for_bytes(b"independently-retained-state"),
            },
            revoked: false,
        };
        Self {
            path: root.join("bootstrap.json"),
            _directory: directory,
            root,
            key: SigningKey::from_bytes(&[31; 32]),
            claims,
            owner,
            now,
        }
    }

    fn trust(&self) -> ProductionWriterBootstrapVerifierV1 {
        ProductionWriterBootstrapVerifierV1 {
            signer_id: self.claims.signer_id.clone(),
            verifying_key: self.key.verifying_key().to_bytes(),
        }
    }

    fn sign(&self, claims: &ProductionWriterBootstrapV1) -> SignedProductionWriterBootstrapV1 {
        sign(&self.key, claims)
    }

    fn source(&self) -> FileProductionAuthority {
        FileProductionAuthority::new(self.path.clone(), self.trust(), self.owner.clone())
            .unwrap_or_else(|error| panic!("pinned external authority reader: {error:?}"))
    }

    fn publish(&self, claims: &ProductionWriterBootstrapV1) {
        self.publish_bytes(
            &serde_json::to_vec(&self.sign(claims))
                .unwrap_or_else(|error| panic!("signed publication JSON: {error:?}")),
        );
    }

    fn publish_bytes(&self, bytes: &[u8]) {
        let mut pending = tempfile::NamedTempFile::new_in(&self.root)
            .unwrap_or_else(|error| panic!("private temporary publication: {error:?}"));
        pending
            .as_file()
            .set_permissions(fs::Permissions::from_mode(0o600))
            .unwrap_or_else(|error| panic!("private publication permissions: {error:?}"));
        pending
            .write_all(bytes)
            .unwrap_or_else(|error| panic!("complete publication: {error:?}"));
        pending
            .as_file()
            .sync_all()
            .unwrap_or_else(|error| panic!("publication fsync: {error:?}"));
        pending
            .persist(&self.path)
            .unwrap_or_else(|error| panic!("atomic publication replacement: {error:?}"));
        fs::File::open(&self.root)
            .unwrap_or_else(|error| panic!("publication directory: {error:?}"))
            .sync_all()
            .unwrap_or_else(|error| panic!("publication directory fsync: {error:?}"));
    }
}

fn agent_id() -> AgentId {
    AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12")
        .unwrap_or_else(|error| panic!("fixture AgentId: {error:?}"))
}

fn foreign_agent_id() -> AgentId {
    AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c13")
        .unwrap_or_else(|error| panic!("foreign AgentId: {error:?}"))
}

fn sign(
    key: &SigningKey,
    claims: &ProductionWriterBootstrapV1,
) -> SignedProductionWriterBootstrapV1 {
    let payload = production_writer_bootstrap_payload_v1(claims)
        .unwrap_or_else(|error| panic!("canonical signing input: {error:?}"));
    SignedProductionWriterBootstrapV1 {
        claims: claims.clone(),
        signature: key.sign(&payload).to_bytes().to_vec(),
    }
}

fn assert_fenced(source: &FileProductionAuthority) {
    assert!(
        source
            .observation
            .lock()
            .unwrap_or_else(|error| panic!("reader observation: {error:?}"))
            .failed,
        "a refused live publication must permanently fence this reader"
    );
    assert!(source.read_current().is_err());
}

#[test]
fn signed_bootstrap_accepts_exact_fields_and_binds_every_cut_and_lease_field() {
    let fixture = Fixture::new();
    let signed = fixture.sign(&fixture.claims);
    let accepted = verify_signed_bootstrap(
        signed.clone(),
        &fixture.trust(),
        &fixture.owner,
        fixture.now,
    )
    .expect("valid externally signed bootstrap");
    assert_eq!(accepted.claims, fixture.claims);
    assert_eq!(accepted.authority.agent_id, fixture.owner.agent_id);
    assert_eq!(accepted.authority.authority_epoch, 11);
    assert_eq!(accepted.authority.owner_epoch, 13);
    assert_eq!(
        accepted.authority.lease_expires_at_unix_seconds,
        fixture.claims.lease_expires_at_unix_seconds
    );
    assert_eq!(
        accepted.authority.grant_digest,
        Sha256Digest::for_bytes(
            &production_writer_bootstrap_payload_v1(&fixture.claims).expect("signing input")
        )
    );
    assert!(accepted.authority.fencing_token_digest().is_ok());

    let mutations: &[(&str, ClaimMutation)] = &[
        ("schema", |claims| claims.schema_version += 1),
        ("signer", |claims| claims.signer_id.push_str("-other")),
        ("owner", |claims| claims.owner_agent_id = foreign_agent_id()),
        ("spawn", |claims| claims.spawn_generation += 1),
        ("cognitive root", |claims| {
            claims.cognitive_root.push("other");
        }),
        ("workspace", |claims| {
            claims.workspace.push("other");
        }),
        ("lease id", |claims| claims.lease_id.push_str("-other")),
        ("lease generation", |claims| claims.lease_generation += 1),
        ("authority epoch", |claims| claims.authority_epoch += 1),
        ("owner epoch", |claims| claims.owner_epoch += 1),
        ("expiry", |claims| claims.lease_expires_at_unix_seconds += 1),
        ("opaque token", |claims| claims.opaque_token.push(b'x')),
        ("cut profile", |claims| {
            claims.expected_cut.profile.push_str("-other")
        }),
        ("cut owner", |claims| {
            claims.expected_cut.owner_agent_id = foreign_agent_id();
        }),
        ("cut schema", |claims| {
            claims.expected_cut.schema_digest = Sha256Digest::for_bytes(b"other-schema");
        }),
        ("cut state", |claims| {
            claims.expected_cut.state_digest = Sha256Digest::for_bytes(b"other-state");
        }),
        ("revocation", |claims| claims.revoked = true),
    ];
    for (label, mutate) in mutations {
        let mut changed = signed.clone();
        mutate(&mut changed.claims);
        assert!(
            verify_signed_bootstrap(changed, &fixture.trust(), &fixture.owner, fixture.now)
                .is_err(),
            "{label} was accepted under the unchanged signature"
        );
    }
}

#[test]
fn signed_bootstrap_rejects_foreign_signer_key_and_malformed_signatures() {
    let fixture = Fixture::new();
    let signed = fixture.sign(&fixture.claims);
    let foreign_key = SigningKey::from_bytes(&[71; 32]);

    let mut foreign_identity = fixture.trust();
    foreign_identity.signer_id = "another-controller".to_string();
    assert!(
        verify_signed_bootstrap(
            signed.clone(),
            &foreign_identity,
            &fixture.owner,
            fixture.now
        )
        .is_err()
    );

    let mut foreign_trust = fixture.trust();
    foreign_trust.verifying_key = foreign_key.verifying_key().to_bytes();
    assert!(
        verify_signed_bootstrap(signed.clone(), &foreign_trust, &fixture.owner, fixture.now)
            .is_err()
    );
    assert!(
        verify_signed_bootstrap(
            sign(&foreign_key, &fixture.claims),
            &fixture.trust(),
            &fixture.owner,
            fixture.now
        )
        .is_err()
    );

    for length in [0, 63, 65] {
        let mut malformed = signed.clone();
        malformed.signature.resize(length, 0);
        assert!(
            verify_signed_bootstrap(malformed, &fixture.trust(), &fixture.owner, fixture.now)
                .is_err()
        );
    }
    let mut corrupt = signed;
    corrupt.signature[0] ^= 1;
    assert!(
        verify_signed_bootstrap(corrupt, &fixture.trust(), &fixture.owner, fixture.now).is_err()
    );
}

#[test]
fn authenticated_but_stale_foreign_revoked_expired_or_invalid_claims_are_refused() {
    let fixture = Fixture::new();
    let mutations: &[(&str, ClaimMutation)] = &[
        ("schema", |claims| claims.schema_version = 2),
        ("owner", |claims| claims.owner_agent_id = foreign_agent_id()),
        ("cut owner", |claims| {
            claims.expected_cut.owner_agent_id = foreign_agent_id();
        }),
        ("stale spawn", |claims| claims.spawn_generation -= 1),
        ("zero spawn", |claims| claims.spawn_generation = 0),
        ("zero lease generation", |claims| {
            claims.lease_generation = 0
        }),
        ("foreign cognitive root", |claims| {
            claims.cognitive_root.push("other");
        }),
        ("foreign workspace", |claims| {
            claims.workspace.push("other");
        }),
        ("empty lease id", |claims| {
            claims.lease_id = "  ".to_string()
        }),
        ("oversized lease id", |claims| {
            claims.lease_id = "x".repeat(513)
        }),
        ("zero authority epoch", |claims| claims.authority_epoch = 0),
        ("zero owner epoch", |claims| claims.owner_epoch = 0),
        ("revoked", |claims| claims.revoked = true),
        ("empty token", |claims| claims.opaque_token.clear()),
        ("NUL token", |claims| claims.opaque_token.push(0)),
        ("oversized token", |claims| {
            claims.opaque_token = vec![b'x'; 4_097]
        }),
    ];
    for (label, mutate) in mutations {
        let mut claims = fixture.claims.clone();
        mutate(&mut claims);
        assert!(
            verify_signed_bootstrap(
                fixture.sign(&claims),
                &fixture.trust(),
                &fixture.owner,
                fixture.now
            )
            .is_err(),
            "a valid signature admitted {label}"
        );
    }

    for expiry in [fixture.now - 1, fixture.now] {
        let mut claims = fixture.claims.clone();
        claims.lease_expires_at_unix_seconds = expiry;
        assert!(
            verify_signed_bootstrap(
                fixture.sign(&claims),
                &fixture.trust(),
                &fixture.owner,
                fixture.now
            )
            .is_err(),
            "expiry must reject at and after its exact deadline"
        );
    }
}

#[test]
fn live_atomic_republication_accepts_same_grant_then_revocation_irreversibly_fences() {
    let fixture = Fixture::new();
    fixture.publish(&fixture.claims);
    let source = fixture.source();
    let authority = source.read_current().expect("initial grant").authority;
    let first_stamp = source.observation.lock().expect("observation").stamp;
    source
        .verify(&authority, &fixture.owner.agent_id)
        .expect("live initial grant");

    fixture.publish(&fixture.claims);
    source
        .verify(&authority, &fixture.owner.agent_id)
        .expect("atomic republication of the exact same signed grant");
    let next_stamp = source.observation.lock().expect("observation").stamp;
    assert_ne!(first_stamp, next_stamp);

    let mut revoked = fixture.claims.clone();
    revoked.revoked = true;
    fixture.publish(&revoked);
    assert!(source.verify(&authority, &fixture.owner.agent_id).is_err());
    assert_fenced(&source);

    fixture.publish(&fixture.claims);
    assert!(
        source.verify(&authority, &fixture.owner.agent_id).is_err(),
        "restoring the old correctly signed grant must not undo observed revocation"
    );
}

#[test]
fn live_verifier_rejects_replaced_lease_binding_and_foreign_expected_agent() {
    let mutations: &[(&str, ClaimMutation)] = &[
        ("lease generation", |claims| claims.lease_generation += 1),
        ("owner epoch", |claims| claims.owner_epoch += 1),
        ("authority epoch", |claims| claims.authority_epoch += 1),
        ("opaque token", |claims| claims.opaque_token.push(b'x')),
        ("lease id", |claims| {
            claims.lease_id.push_str("-replacement")
        }),
        ("retained cut", |claims| {
            claims.expected_cut.state_digest = Sha256Digest::for_bytes(b"later-cut");
        }),
    ];
    for (label, mutate) in mutations {
        let fixture = Fixture::new();
        fixture.publish(&fixture.claims);
        let source = fixture.source();
        let authority = source.read_current().expect("initial grant").authority;
        let mut replacement = fixture.claims.clone();
        mutate(&mut replacement);
        fixture.publish(&replacement);
        assert!(
            source.verify(&authority, &fixture.owner.agent_id).is_err(),
            "{label} replacement continued to authorize the old lease"
        );
        assert_fenced(&source);
    }

    let fixture = Fixture::new();
    fixture.publish(&fixture.claims);
    let source = fixture.source();
    let authority = source.read_current().expect("initial grant").authority;
    assert!(source.verify(&authority, &foreign_agent_id()).is_err());
    assert_fenced(&source);
}

#[test]
fn live_reader_rejects_in_place_updates_and_missing_publications() {
    let fixture = Fixture::new();
    fixture.publish(&fixture.claims);
    let source = fixture.source();
    let authority = source.read_current().expect("initial grant").authority;
    let mut file = fs::OpenOptions::new()
        .append(true)
        .open(&fixture.path)
        .expect("existing publication");
    file.write_all(b"\n")
        .expect("same JSON with changed in-place length");
    file.sync_all().expect("in-place change fsync");
    let error = source
        .read_current()
        .err()
        .expect("in-place publication must be refused");
    assert!(error.to_string().contains("atomic file replacement"));
    assert_fenced(&source);
    fixture.publish(&fixture.claims);
    assert!(source.verify(&authority, &fixture.owner.agent_id).is_err());

    let missing = Fixture::new();
    missing.publish(&missing.claims);
    let source = missing.source();
    let authority = source.read_current().expect("initial grant").authority;
    fs::remove_file(&missing.path).expect("remove current publication");
    assert!(source.verify(&authority, &missing.owner.agent_id).is_err());
    assert_fenced(&source);
    missing.publish(&missing.claims);
    assert!(source.verify(&authority, &missing.owner.agent_id).is_err());
}

#[test]
fn private_reader_rejects_redirected_linked_public_or_oversized_files() {
    let linked = Fixture::new();
    linked.publish(&linked.claims);
    let target = linked.root.join("actual.json");
    fs::rename(&linked.path, &target).expect("move link target");
    symlink(&target, &linked.path).expect("authority symlink");
    let source = linked.source();
    assert!(source.read_current().is_err());
    assert_fenced(&source);

    let hardlinked = Fixture::new();
    hardlinked.publish(&hardlinked.claims);
    fs::hard_link(&hardlinked.path, hardlinked.root.join("alias.json"))
        .expect("authority hardlink");
    let source = hardlinked.source();
    assert!(source.read_current().is_err());
    assert_fenced(&source);

    let public = Fixture::new();
    public.publish(&public.claims);
    fs::set_permissions(&public.path, fs::Permissions::from_mode(0o640))
        .expect("group-readable publication");
    let source = public.source();
    assert!(source.read_current().is_err());
    assert_fenced(&source);

    for length in [0, usize::try_from(MAX_BOOTSTRAP_BYTES).expect("bound") + 1] {
        let oversized = Fixture::new();
        oversized.publish_bytes(&vec![b' '; length]);
        let source = oversized.source();
        assert!(source.read_current().is_err());
        assert_fenced(&source);
    }

    let relative = Fixture::new();
    let source = FileProductionAuthority::new(
        PathBuf::from("bootstrap.json"),
        relative.trust(),
        relative.owner,
    )
    .expect("reader configuration");
    assert!(source.read_current().is_err());
    assert_fenced(&source);
}

#[test]
fn live_reader_fences_clock_rollback_without_changing_the_host_clock() {
    let fixture = Fixture::new();
    fixture.publish(&fixture.claims);
    let source = fixture.source();
    let authority = source.read_current().expect("initial grant").authority;
    source
        .observation
        .lock()
        .expect("observation")
        .last_observed_unix_seconds = u64::MAX;
    let error = source
        .read_current()
        .err()
        .expect("clock behind prior observation must be refused");
    assert!(error.to_string().contains("clock moved backwards"));
    assert_fenced(&source);

    source
        .observation
        .lock()
        .expect("observation")
        .last_observed_unix_seconds = 0;
    fixture.publish(&fixture.claims);
    assert!(
        source.verify(&authority, &fixture.owner.agent_id).is_err(),
        "later clock progress cannot revive a fenced reader"
    );
}
