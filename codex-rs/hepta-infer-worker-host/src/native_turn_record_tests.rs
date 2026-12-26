use super::*;
use pretty_assertions::assert_eq;
use std::os::unix::fs::PermissionsExt;

use replay_tests::FixtureInput;
use replay_tests::fixture_observation;

#[test]
fn native_record_concurrent_publish_is_private_and_create_only() -> Result<()> {
    let root = tempfile::tempdir()?;
    std::fs::set_permissions(root.path(), std::fs::Permissions::from_mode(0o700))?;
    let path = root.path().canonicalize()?.join("record.json");
    let observed = fixture_observation(FixtureInput::Plain)?;
    let left = NativeTurnRecordDestinationV1::prepare(path.clone())?;
    let right = NativeTurnRecordDestinationV1::prepare(path.clone())?;
    let first = observed.clone();
    let second = observed.clone();
    let a = std::thread::spawn(move || left.publish(&first));
    let b = std::thread::spawn(move || right.publish(&second));
    let results = [
        a.join().map_err(|_| "capture publisher panicked")?,
        b.join().map_err(|_| "capture publisher panicked")?,
    ];
    assert_eq!(results.iter().filter(|result| result.is_ok()).count(), 1);
    let receipt = results
        .into_iter()
        .find_map(Result::ok)
        .ok_or("no publication")?;
    let content = std::fs::read(&path)?;
    assert_eq!(
        receipt.record_sha256,
        Digest32::of_bytes(&content).to_string()
    );
    assert_eq!(receipt.observation_digest, observed.digest().to_string());
    assert_eq!(receipt.bytes, content.len());
    assert_eq!(
        std::fs::metadata(&path)?.permissions().mode() & 0o7777,
        0o600
    );
    assert_eq!(
        observed.authority(),
        codex_hepta_types::AuthorityPosture::DENY_ALL
    );
    assert!(NativeTurnRecordDestinationV1::prepare(path).is_err());
    assert_eq!(std::fs::read_dir(root.path())?.count(), 1);
    Ok(())
}

#[test]
fn native_record_rejects_context_and_full_serialized_bounds_without_publication() -> Result<()> {
    let root = tempfile::tempdir()?;
    std::fs::set_permissions(root.path(), std::fs::Permissions::from_mode(0o700))?;
    for mode in [
        FixtureInput::CognitiveBranchPlainPayload,
        FixtureInput::AdditionalContext,
        FixtureInput::WireExpansionLimit,
        FixtureInput::RawByteLimit,
    ] {
        let path = root.path().canonicalize()?.join("record.json");
        let destination = NativeTurnRecordDestinationV1::prepare(path.clone())?;
        assert!(destination.publish(&fixture_observation(mode)?).is_err());
        assert!(!path.exists());
        assert_eq!(std::fs::read_dir(root.path())?.count(), 0);
    }
    Ok(())
}

#[test]
fn native_record_refuses_symlinks_public_parents_and_replaced_parent() -> Result<()> {
    let root = tempfile::tempdir()?;
    let parent = root.path().canonicalize()?.join("owner");
    std::fs::create_dir(&parent)?;
    std::fs::set_permissions(&parent, std::fs::Permissions::from_mode(0o700))?;
    let target = parent.join("record.json");
    let outside = root.path().join("untouched");
    std::fs::write(&outside, b"sentinel")?;
    std::os::unix::fs::symlink(&outside, &target)?;
    assert!(NativeTurnRecordDestinationV1::prepare(target.clone()).is_err());
    std::fs::remove_file(&target)?;
    let alias = root.path().join("alias");
    std::os::unix::fs::symlink(&parent, &alias)?;
    assert!(NativeTurnRecordDestinationV1::prepare(alias.join("record.json")).is_err());
    std::fs::set_permissions(&parent, std::fs::Permissions::from_mode(0o755))?;
    assert!(NativeTurnRecordDestinationV1::prepare(target.clone()).is_err());
    std::fs::set_permissions(&parent, std::fs::Permissions::from_mode(0o700))?;
    let destination = NativeTurnRecordDestinationV1::prepare(target.clone())?;
    // Replacement before the identity recheck is rejected. This is not a claim
    // of directory-descriptor isolation against a malicious same-UID race.
    let moved = root.path().join("moved-owner");
    std::fs::rename(&parent, &moved)?;
    std::fs::create_dir(&parent)?;
    std::fs::set_permissions(&parent, std::fs::Permissions::from_mode(0o700))?;
    assert!(
        destination
            .publish(&fixture_observation(FixtureInput::Plain)?)
            .is_err()
    );
    assert!(!target.exists());
    assert!(!moved.join("record.json").exists());
    assert_eq!(std::fs::read(&outside)?, b"sentinel");
    Ok(())
}
