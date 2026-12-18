//! Configuration checks do not execute these fixture bytes.
use super::verify_pinned_binary;
use crate::AgentdError;
use codex_hepta_contracts::Sha256Digest;
use std::fs;
use std::os::unix::fs::PermissionsExt;
use std::os::unix::fs::symlink;

fn binary_fixture() -> std::io::Result<(tempfile::TempDir, std::path::PathBuf, Sha256Digest)> {
    let directory = tempfile::tempdir()?;
    let path = directory.path().canonicalize()?.join("node");
    let bytes = b"configuration-only executable identity fixture";
    fs::write(&path, bytes)?;
    fs::set_permissions(&path, fs::Permissions::from_mode(/*mode*/ 0o700))?;
    Ok((directory, path, Sha256Digest::for_bytes(bytes)))
}

#[test]
fn pon_configuration_hashes_the_same_opened_binary_bytes() -> std::io::Result<()> {
    let (_directory, path, expected) = binary_fixture()?;
    verify_pinned_binary(&path, &expected).expect("exact configured digest");
    let different = Sha256Digest::for_bytes(b"different bytes");
    assert!(matches!(
        verify_pinned_binary(&path, &different),
        Err(AgentdError::GenerationFenced(_))
    ));
    fs::write(&path, b"replacement bytes").expect("replace fixture content");
    assert!(matches!(
        verify_pinned_binary(&path, &expected),
        Err(AgentdError::GenerationFenced(_))
    ));
    Ok(())
}

#[test]
fn pon_configuration_rejects_symlinks_and_non_regular_binary_paths() -> std::io::Result<()> {
    let (directory, path, expected) = binary_fixture()?;
    let alias = path.with_extension("link");
    symlink(&path, &alias).expect("create fixture link");
    assert!(verify_pinned_binary(&alias, &expected).is_err());
    assert!(
        verify_pinned_binary(
            &directory.path().canonicalize().expect("canonical root"),
            &expected
        )
        .is_err()
    );
    assert!(verify_pinned_binary(std::path::Path::new("relative-node"), &expected).is_err());
    Ok(())
}

#[test]
fn pon_configuration_rejects_empty_oversized_and_unsafe_binary_modes() -> std::io::Result<()> {
    let (_directory, path, expected) = binary_fixture()?;
    fs::set_permissions(&path, fs::Permissions::from_mode(/*mode*/ 0o722))
        .expect("make unsafe fixture mode");
    assert!(verify_pinned_binary(&path, &expected).is_err());
    fs::set_permissions(&path, fs::Permissions::from_mode(/*mode*/ 0o600))
        .expect("remove executable bit");
    assert!(verify_pinned_binary(&path, &expected).is_err());
    fs::set_permissions(&path, fs::Permissions::from_mode(/*mode*/ 0o700))
        .expect("restore fixture mode");
    let file = fs::OpenOptions::new()
        .write(true)
        .open(&path)
        .expect("open fixture");
    file.set_len(/*size*/ 0).expect("empty fixture");
    assert!(verify_pinned_binary(&path, &expected).is_err());
    file.set_len(super::MAX_PON_BINARY_BYTES + 1)
        .expect("oversized sparse fixture");
    assert!(verify_pinned_binary(&path, &expected).is_err());
    Ok(())
}
