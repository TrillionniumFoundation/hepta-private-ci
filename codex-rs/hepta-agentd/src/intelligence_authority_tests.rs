use super::*;
use crate::intelligence_authority_test_support::authority_test_directory;
use crate::intelligence_authority_test_support::fixture_floor;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;
use pretty_assertions::assert_eq;
use std::path::Path;

fn manifest() -> (
    IntelligenceAuthorityFileV1,
    IntelligenceAuthorityVerifierV1,
    SigningKey,
) {
    let key = SigningKey::from_bytes(&[29; 32]);
    let issued = wall_clock_ms().expect("clock");
    let verifier = IntelligenceAuthorityVerifierV1 {
        signer_id: "host.authority".to_owned(),
        verifying_key: key.verifying_key().to_bytes(),
        signer_key_epoch: 7,
    };
    let file = IntelligenceAuthorityFileV1 {
        schema_version: 2,
        authority_epoch: 11,
        not_before_ms: issued,
        expires_at_ms: issued.checked_add(60_000).expect("expiry"),
        signer_key_epoch: verifier.signer_key_epoch,
        revocation_frontier_digest: Digest32::of_bytes(b"frontier").to_string(),
        owners: OWNER_IDS
            .iter()
            .enumerate()
            .map(|(index, owner)| IntelligenceAuthorityOwnerFileV1 {
                owner_id: (*owner).to_owned(),
                generation: (index as u64) + 1,
                implementation_digest: Digest32::of_bytes(owner.as_bytes()).to_string(),
                key_digest: Digest32::of_bytes(b"owner key").to_string(),
                key_epoch: (index as u64) + 1,
            })
            .collect(),
        signer_id: verifier.signer_id.clone(),
        signature: Vec::new(),
    };
    (file, verifier, key)
}

fn write_signed(path: &Path, file: &mut IntelligenceAuthorityFileV1, key: &SigningKey) {
    let payload = intelligence_authority_signing_payload_v2(file).expect("payload");
    file.signature = key.sign(&payload).to_bytes().to_vec();
    std::fs::write(path, serde_json::to_vec(file).expect("JSON")).expect("write authority");
    #[cfg(unix)]
    {
        use std::os::unix::fs::PermissionsExt;
        std::fs::set_permissions(path, std::fs::Permissions::from_mode(/*mode*/ 0o600))
            .expect("private file");
    }
}

#[test]
fn complete_manifest_is_reread_and_reopened_floor_rejects_an_older_epoch() {
    let directory = authority_test_directory().expect("private directory");
    let path = directory.path().join("authority.json");
    let floor = fixture_floor(directory.path()).expect("independent floor");
    let floor_path = floor.path().to_owned();
    let initial = floor.current().expect("initial checkpoint");
    let (mut file, verifier, key) = manifest();
    write_signed(&path, &mut file, &key);
    let original_bytes = std::fs::read(&path).expect("signed original");
    let mut oracle =
        FileBackedFreshnessOracleV1::new(path.clone(), verifier.clone(), Arc::clone(&floor));
    let owner = StableId::new(OWNER_IDS[0]).expect("owner");
    let first = oracle.current(&owner).expect("first complete manifest");
    assert_eq!(first.authority_epoch, 11);
    // Equivalent JSON formatting is the same signed identity.
    std::fs::write(
        &path,
        serde_json::to_vec_pretty(&file).expect("pretty JSON"),
    )
    .expect("rewrite whitespace");
    assert_eq!(oracle.current(&owner).expect("same identity"), first);
    file.authority_epoch = 12;
    file.owners[0].generation += 1;
    write_signed(&path, &mut file, &key);
    let newer = oracle.current(&owner).expect("fresh source was read again");
    assert_eq!((newer.authority_epoch, newer.generation.get()), (12, 2));
    let highest = floor.current().expect("durable maximum");
    std::fs::write(&path, &original_bytes).expect("restore old candidate only");
    assert!(oracle.current(&owner).is_err());
    drop(oracle);
    drop(floor);
    let reopened = Arc::new(
        IntelligenceAuthorityRollbackGuardV1::open(&floor_path, initial.0, initial.1)
            .expect("reopen durable maximum"),
    );
    assert_eq!(reopened.current().expect("current"), highest);
    let mut oracle = FileBackedFreshnessOracleV1::new(path, verifier, reopened);
    assert!(oracle.current(&owner).is_err());
}

#[test]
fn invalid_unrequested_owner_or_manifest_never_advances_the_floor() {
    let directory = authority_test_directory().expect("private directory");
    let path = directory.path().join("authority.json");
    let floor = fixture_floor(directory.path()).expect("independent floor");
    let before = floor.current().expect("checkpoint");
    let (original, verifier, key) = manifest();
    let mut oracle = FileBackedFreshnessOracleV1::new(path.clone(), verifier, Arc::clone(&floor));
    let requested = StableId::new(OWNER_IDS[0]).expect("requested owner");
    for case in 0..12 {
        let mut file = original.clone();
        match case {
            0 => file.owners[6].generation = 0,
            1 => file.owners[6].implementation_digest = Digest32::ZERO.to_string(),
            2 => file.owners[6].key_digest = "not a digest".to_owned(),
            3 => file.owners[6].key_epoch = 0,
            4 => file.owners[6] = file.owners[0].clone(),
            5 => {
                file.owners.pop();
            }
            6 => file.owners[6].owner_id = "foreign.owner".to_owned(),
            7 => file.revocation_frontier_digest = Digest32::ZERO.to_string(),
            8 => file.authority_epoch = 0,
            9 => file.signer_key_epoch += 1,
            10 => file.signer_id = "another.signer".to_owned(),
            11 => file.schema_version = 1,
            _ => unreachable!("bounded mutation cases"),
        }
        write_signed(&path, &mut file, &key);
        assert!(oracle.current(&requested).is_err(), "case {case}");
        assert_eq!(
            floor.current().expect("unchanged checkpoint"),
            before,
            "case {case}"
        );
    }
}

#[test]
fn expiry_future_issue_and_ttl_limit_reject_before_floor_admission() {
    let directory = authority_test_directory().expect("private directory");
    let path = directory.path().join("authority.json");
    let floor = fixture_floor(directory.path()).expect("independent floor");
    let before = floor.current().expect("checkpoint");
    let (original, verifier, key) = manifest();
    let now = wall_clock_ms().expect("clock");
    let mut oracle = FileBackedFreshnessOracleV1::new(path.clone(), verifier, Arc::clone(&floor));
    let requested = StableId::new(OWNER_IDS[0]).expect("owner");
    for (issued, expires) in [
        (now - 10_000, now - 1),
        (now + 60_000, now + 61_000),
        (now, now),
        (now, now + MAX_AUTHORITY_TTL_MS + 1),
    ] {
        let mut file = original.clone();
        file.not_before_ms = issued;
        file.expires_at_ms = expires;
        write_signed(&path, &mut file, &key);
        assert!(oracle.current(&requested).is_err());
        assert_eq!(floor.current().expect("unchanged checkpoint"), before);
    }
    assert_eq!(validate_time(&original, original.not_before_ms), Ok(()));
    assert_eq!(validate_time(&original, original.expires_at_ms - 1), Ok(()));
    assert_eq!(validate_time(&original, original.expires_at_ms), Err(()));
}

#[test]
fn same_epoch_change_and_unsigned_change_cannot_replace_the_accepted_manifest() {
    let directory = authority_test_directory().expect("private directory");
    let path = directory.path().join("authority.json");
    let floor = fixture_floor(directory.path()).expect("floor");
    let (mut file, verifier, key) = manifest();
    write_signed(&path, &mut file, &key);
    let mut oracle = FileBackedFreshnessOracleV1::new(path.clone(), verifier, Arc::clone(&floor));
    let requested = StableId::new(OWNER_IDS[0]).expect("owner");
    oracle.current(&requested).expect("accepted manifest");
    let before = floor.current().expect("accepted checkpoint");
    file.revocation_frontier_digest = Digest32::of_bytes(b"another frontier").to_string();
    write_signed(&path, &mut file, &key);
    assert!(oracle.current(&requested).is_err());
    file.authority_epoch += 1;
    std::fs::write(&path, serde_json::to_vec(&file).expect("unsigned mutation")).expect("write");
    assert!(oracle.current(&requested).is_err());
    assert_eq!(floor.current().expect("checkpoint"), before);
}

#[test]
fn oversized_unknown_field_and_linked_files_fail_without_advancing_the_floor() {
    let directory = authority_test_directory().expect("private directory");
    let path = directory.path().join("authority.json");
    let floor = fixture_floor(directory.path()).expect("floor");
    let before = floor.current().expect("checkpoint");
    let (mut file, verifier, key) = manifest();
    let mut oracle = FileBackedFreshnessOracleV1::new(path.clone(), verifier, Arc::clone(&floor));
    let requested = StableId::new(OWNER_IDS[0]).expect("owner");
    write_signed(&path, &mut file, &key);
    let mut json = serde_json::to_value(&file).expect("value");
    json["untrusted_extension"] = serde_json::json!(true);
    std::fs::write(&path, serde_json::to_vec(&json).expect("extended JSON")).expect("write");
    assert!(oracle.current(&requested).is_err());
    std::fs::write(&path, vec![b' '; MAX_AUTHORITY_FILE_BYTES + 1]).expect("oversized file");
    assert!(oracle.current(&requested).is_err());
    write_signed(&path, &mut file, &key);
    let alias = directory.path().join("second-link");
    std::fs::hard_link(&path, &alias).expect("fixture hard link");
    assert!(oracle.current(&requested).is_err());
    assert_eq!(floor.current().expect("checkpoint"), before);
    assert_eq!(
        std::fs::read(&path).expect("source"),
        std::fs::read(&alias).expect("alias")
    );
}

#[cfg(unix)]
#[test]
fn authority_symlink_and_parent_redirect_are_rejected() {
    use std::os::unix::fs::symlink;
    let directory = authority_test_directory().expect("private directory");
    let real = directory.path().join("real.json");
    let (mut file, verifier, key) = manifest();
    write_signed(&real, &mut file, &key);
    let before = std::fs::read(&real).expect("source");
    let floor = fixture_floor(directory.path()).expect("floor");
    let checkpoint = floor.current().expect("checkpoint");
    let link = directory.path().join("authority.json");
    symlink(&real, &link).expect("leaf link");
    let parent = directory.path().join("alias");
    symlink(directory.path(), &parent).expect("parent link");
    let owner = StableId::new(OWNER_IDS[0]).expect("owner");
    for path in [link, parent.join("real.json")] {
        let mut oracle =
            FileBackedFreshnessOracleV1::new(path, verifier.clone(), Arc::clone(&floor));
        assert!(oracle.current(&owner).is_err());
    }
    assert_eq!(floor.current().expect("checkpoint"), checkpoint);
    assert_eq!(std::fs::read(&real).expect("source unchanged"), before);
}

#[path = "intelligence_authority_observability_tests.rs"]
mod observability;
