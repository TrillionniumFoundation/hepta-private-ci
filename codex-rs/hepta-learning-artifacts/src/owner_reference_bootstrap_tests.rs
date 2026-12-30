use std::error::Error;
use std::fs;
#[cfg(unix)]
use std::os::unix::fs::PermissionsExt;
use std::path::Path;

use super::ArtifactOwnerBootstrapConfigV1;
use super::ArtifactOwnerBootstrapV1;
use super::ArtifactOwnerConfigError;
use super::CONFIG_SCHEMA;
use super::MAX_CONFIG_BYTES;
use super::input::read_key_value_file;

type TestResult = Result<(), Box<dyn Error>>;

fn write_input(path: &Path, bytes: &[u8]) -> std::io::Result<()> {
    fs::write(path, bytes)?;
    #[cfg(unix)]
    fs::set_permissions(path, fs::Permissions::from_mode(/*mode*/ 0o600))?;
    Ok(())
}

#[test]
fn invalid_configuration_does_not_provision_owner_root() -> TestResult {
    let directory = tempfile::tempdir()?;
    let directory_path = fs::canonicalize(directory.path())?;
    let config_path = directory_path.join("config");
    let root = directory_path.join("owner-not-created");
    let bytes = format!("schema={CONFIG_SCHEMA}\nroot={}\n", root.display()).into_bytes();
    write_input(&config_path, &bytes)?;
    let before = fs::read(&config_path)?;
    assert!(matches!(
        ArtifactOwnerBootstrapV1::load(ArtifactOwnerBootstrapConfigV1 {
            config_path: config_path.clone(),
            now: 20,
        }),
        Err(ArtifactOwnerConfigError::Missing("listen"))
    ));
    assert!(!root.exists());
    assert_eq!(fs::read(&config_path)?, before);
    Ok(())
}

#[test]
fn bootstrap_configuration_rejects_duplicate_fields() -> TestResult {
    let directory = tempfile::tempdir()?;
    let directory_path = fs::canonicalize(directory.path())?;
    let path = directory_path.join("config");
    let bytes = format!("schema={CONFIG_SCHEMA}\nroot=/first\nroot=/second\n");
    write_input(&path, bytes.as_bytes())?;
    assert!(matches!(
        read_key_value_file(&path, CONFIG_SCHEMA),
        Err(ArtifactOwnerConfigError::NonCanonical)
    ));
    Ok(())
}

#[test]
fn bootstrap_configuration_requires_terminal_newline() -> TestResult {
    let directory = tempfile::tempdir()?;
    let directory_path = fs::canonicalize(directory.path())?;
    let path = directory_path.join("config");
    write_input(&path, format!("schema={CONFIG_SCHEMA}").as_bytes())?;
    assert!(matches!(
        read_key_value_file(&path, CONFIG_SCHEMA),
        Err(ArtifactOwnerConfigError::NonCanonical)
    ));
    Ok(())
}

#[test]
fn bootstrap_configuration_rejects_wrong_schema() -> TestResult {
    let directory = tempfile::tempdir()?;
    let directory_path = fs::canonicalize(directory.path())?;
    let path = directory_path.join("config");
    write_input(&path, /*bytes*/ b"schema=unrelated\n")?;
    assert!(matches!(
        read_key_value_file(&path, CONFIG_SCHEMA),
        Err(ArtifactOwnerConfigError::WrongSchema)
    ));
    Ok(())
}

#[test]
fn bootstrap_configuration_enforces_original_byte_limit() -> TestResult {
    let directory = tempfile::tempdir()?;
    let directory_path = fs::canonicalize(directory.path())?;
    let path = directory_path.join("config");
    let bytes = vec![b'a'; MAX_CONFIG_BYTES as usize + 1];
    write_input(&path, &bytes)?;
    assert!(matches!(
        read_key_value_file(&path, CONFIG_SCHEMA),
        Err(ArtifactOwnerConfigError::Capacity)
    ));
    assert_eq!(fs::read(&path)?, bytes);
    Ok(())
}

#[cfg(unix)]
#[test]
fn bootstrap_configuration_rejects_symlink_inputs() -> TestResult {
    let directory = tempfile::tempdir()?;
    let directory_path = fs::canonicalize(directory.path())?;
    let path = directory_path.join("config");
    let alias = directory_path.join("alias");
    write_input(&path, format!("schema={CONFIG_SCHEMA}\n").as_bytes())?;
    std::os::unix::fs::symlink(&path, &alias)?;
    assert!(matches!(
        read_key_value_file(&alias, CONFIG_SCHEMA),
        Err(ArtifactOwnerConfigError::InvalidPath)
    ));
    Ok(())
}

#[cfg(unix)]
#[test]
fn bootstrap_configuration_rejects_shared_inode_inputs() -> TestResult {
    let directory = tempfile::tempdir()?;
    let directory_path = fs::canonicalize(directory.path())?;
    let path = directory_path.join("config");
    let alias = directory_path.join("alias");
    write_input(&path, format!("schema={CONFIG_SCHEMA}\n").as_bytes())?;
    fs::hard_link(&path, &alias)?;
    assert!(matches!(
        read_key_value_file(&path, CONFIG_SCHEMA),
        Err(ArtifactOwnerConfigError::InsecurePermissions)
    ));
    Ok(())
}

#[cfg(unix)]
#[test]
fn bootstrap_configuration_rejects_other_writable_inputs() -> TestResult {
    let directory = tempfile::tempdir()?;
    let directory_path = fs::canonicalize(directory.path())?;
    let path = directory_path.join("config");
    write_input(&path, format!("schema={CONFIG_SCHEMA}\n").as_bytes())?;
    fs::set_permissions(&path, fs::Permissions::from_mode(/*mode*/ 0o622))?;
    assert!(matches!(
        read_key_value_file(&path, CONFIG_SCHEMA),
        Err(ArtifactOwnerConfigError::InsecurePermissions)
    ));
    Ok(())
}

#[cfg(unix)]
#[test]
fn bootstrap_input_replacement_during_parse_is_rejected() -> TestResult {
    let directory = tempfile::tempdir()?;
    let directory_path = fs::canonicalize(directory.path())?;
    let path = directory_path.join("config");
    let replacement = directory_path.join("replacement");
    write_input(&path, /*bytes*/ b"schema=first\n")?;
    write_input(&replacement, /*bytes*/ b"schema=next\n")?;
    let result = super::input::with_secure_regular_file(&path, |_| {
        fs::rename(&replacement, &path)?;
        Ok(())
    });
    assert!(matches!(
        result,
        Err(ArtifactOwnerConfigError::InvalidPath)
            | Err(ArtifactOwnerConfigError::InsecurePermissions)
    ));
    assert_eq!(fs::read(&path)?, b"schema=next\n");
    Ok(())
}
