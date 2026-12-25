//! Publication uncertainty is never evidence that a candidate is inactive.

use std::fs;
#[cfg(windows)]
use std::fs::File;
use std::io;
use std::io::Write;
use std::path::PathBuf;

use pretty_assertions::assert_eq;
use tempfile::TempDir;

use super::super::COGNITIVE_ACTIVE_DB_POINTER;
use super::super::COGNITIVE_DB_FILENAME;
use super::super::COGNITIVE_RECOVERED_DB_PREFIX;
use super::CognitiveRecoveryError;
use super::reconcile_failed_recovery_candidate;

struct PublicationFixture {
    // Release the Windows directory pin before TempDir removes its tree.
    #[cfg(windows)]
    directory: File,
    root: PathBuf,
    _temporary: TempDir,
}

impl PublicationFixture {
    fn new() -> io::Result<Self> {
        let temporary = tempfile::tempdir()?;
        let root = temporary.path().join("publication");
        #[cfg(windows)]
        let directory = codex_utils_path::create_private_state_directory(&root)?;
        #[cfg(not(windows))]
        {
            fs::create_dir(&root)?;
            #[cfg(unix)]
            {
                use std::os::unix::fs::PermissionsExt;
                fs::set_permissions(&root, fs::Permissions::from_mode(0o700))?;
            }
        }
        Ok(Self {
            #[cfg(windows)]
            directory,
            root: root.canonicalize()?,
            _temporary: temporary,
        })
    }

    fn write(&self, name: &str, bytes: &[u8]) -> io::Result<()> {
        #[cfg(windows)]
        let mut file = codex_utils_path::create_private_state_child(&self.directory, name)?;
        #[cfg(not(windows))]
        let mut file = {
            let mut options = fs::OpenOptions::new();
            options.write(true).create_new(true);
            #[cfg(unix)]
            {
                use std::os::unix::fs::OpenOptionsExt;
                options.mode(0o600);
            }
            options.open(self.root.join(name))?
        };
        file.write_all(bytes)?;
        file.sync_all()
    }
}

#[test]
fn unresolved_active_pointer_preserves_candidate_and_all_sidecars()
-> Result<(), Box<dyn std::error::Error>> {
    let fixture = PublicationFixture::new()?;
    let name = format!("{COGNITIVE_RECOVERED_DB_PREFIX}{}.sqlite3", "a".repeat(64));
    let candidate = fixture.root.join(&name);
    for suffix in ["", "-wal", "-shm", "-journal"] {
        fixture.write(&format!("{name}{suffix}"), b"retained candidate evidence")?;
    }
    let pointer = b"incomplete publication\n";
    fixture.write(COGNITIVE_ACTIVE_DB_POINTER, pointer)?;
    let original = CognitiveRecoveryError::Unavailable("publication sync failed".to_string());
    let original_message = original.to_string();

    let outcome = reconcile_failed_recovery_candidate(
        &fixture.root,
        &candidate,
        original,
        /*publication_attempted*/ true,
    );
    let CognitiveRecoveryError::Indeterminate(message) = outcome else {
        return Err(io::Error::other("unresolved publication must remain Indeterminate").into());
    };
    assert!(message.contains(&original_message));
    assert!(message.contains("cognitive active database pointer is invalid"));
    for suffix in ["", "-wal", "-shm", "-journal"] {
        assert_eq!(
            fs::read(fixture.root.join(format!("{name}{suffix}")))?,
            b"retained candidate evidence"
        );
    }
    assert_eq!(
        fs::read(fixture.root.join(COGNITIVE_ACTIVE_DB_POINTER))?,
        pointer
    );
    Ok(())
}

#[test]
fn confirmed_inactive_candidate_is_cleaned_without_changing_active_database()
-> Result<(), Box<dyn std::error::Error>> {
    let fixture = PublicationFixture::new()?;
    fixture.write(COGNITIVE_DB_FILENAME, b"current default database")?;
    let name = format!("{COGNITIVE_RECOVERED_DB_PREFIX}{}.sqlite3", "b".repeat(64));
    let candidate = fixture.root.join(&name);
    for suffix in ["", "-wal", "-shm", "-journal"] {
        fixture.write(&format!("{name}{suffix}"), b"unpublished candidate")?;
    }

    let outcome = reconcile_failed_recovery_candidate(
        &fixture.root,
        &candidate,
        CognitiveRecoveryError::Unavailable("publication did not occur".to_string()),
        /*publication_attempted*/ false,
    );
    let CognitiveRecoveryError::Unavailable(message) = outcome else {
        return Err(
            io::Error::other("confirmed inactive candidate keeps its original error").into(),
        );
    };
    assert_eq!(message, "publication did not occur");
    for suffix in ["", "-wal", "-shm", "-journal"] {
        assert!(!fixture.root.join(format!("{name}{suffix}")).try_exists()?);
    }
    assert_eq!(
        fs::read(fixture.root.join(COGNITIVE_DB_FILENAME))?,
        b"current default database"
    );
    assert!(
        !fixture
            .root
            .join(COGNITIVE_ACTIVE_DB_POINTER)
            .try_exists()?
    );
    Ok(())
}

#[test]
fn publication_attempt_with_missing_pointer_retains_candidate_and_all_sidecars()
-> Result<(), Box<dyn std::error::Error>> {
    let fixture = PublicationFixture::new()?;
    fixture.write(COGNITIVE_DB_FILENAME, b"original default database")?;
    let name = format!("{COGNITIVE_RECOVERED_DB_PREFIX}{}.sqlite3", "c".repeat(64));
    let candidate = fixture.root.join(&name);
    for suffix in ["", "-wal", "-shm", "-journal"] {
        fixture.write(&format!("{name}{suffix}"), b"possibly published candidate")?;
    }

    let outcome = reconcile_failed_recovery_candidate(
        &fixture.root,
        &candidate,
        CognitiveRecoveryError::Unavailable("publication outcome is unknown".to_string()),
        /*publication_attempted*/ true,
    );
    let CognitiveRecoveryError::Indeterminate(message) = outcome else {
        return Err(io::Error::other("attempted publication must remain Indeterminate").into());
    };
    assert!(message.contains("publication outcome is unknown"));
    assert!(message.contains("active database pointer is missing"));
    for suffix in ["", "-wal", "-shm", "-journal"] {
        assert_eq!(
            fs::read(fixture.root.join(format!("{name}{suffix}")))?,
            b"possibly published candidate"
        );
    }
    assert_eq!(
        fs::read(fixture.root.join(COGNITIVE_DB_FILENAME))?,
        b"original default database"
    );
    assert!(
        !fixture
            .root
            .join(COGNITIVE_ACTIVE_DB_POINTER)
            .try_exists()?
    );
    Ok(())
}
