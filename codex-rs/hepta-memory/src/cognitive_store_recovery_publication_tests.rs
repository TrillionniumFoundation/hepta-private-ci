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
use super::super::resolve_active_database_path;
use super::super::resolve_active_database_path_excluding_unpublished;
use super::CognitiveRecoveryError;
use super::CognitiveStoreError;
use super::RecoveryCandidatePublication;
use super::UnpublishedRecoveryCandidate;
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
        RecoveryCandidatePublication::Attempted,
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
    let identity = UnpublishedRecoveryCandidate::retain(&fixture.root, &candidate)?;

    let outcome = reconcile_failed_recovery_candidate(
        &fixture.root,
        &candidate,
        CognitiveRecoveryError::Unavailable("publication did not occur".to_string()),
        RecoveryCandidatePublication::Unpublished(&identity),
    );
    drop(identity);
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
fn ordinary_resolution_rejects_even_a_retained_unpublished_generation()
-> Result<(), Box<dyn std::error::Error>> {
    let fixture = PublicationFixture::new()?;
    fixture.write(COGNITIVE_DB_FILENAME, b"current default database")?;
    let name = format!("{COGNITIVE_RECOVERED_DB_PREFIX}{}.sqlite3", "c".repeat(64));
    fixture.write(&name, b"unpublished candidate")?;
    let identity = UnpublishedRecoveryCandidate::retain(&fixture.root, &fixture.root.join(name))?;
    assert!(matches!(
        resolve_active_database_path(&fixture.root),
        Err(CognitiveStoreError::Corrupt(_))
    ));
    assert_eq!(
        resolve_active_database_path_excluding_unpublished(&fixture.root, &identity)?,
        fixture.root.join(COGNITIVE_DB_FILENAME)
    );
    assert!(matches!(
        resolve_active_database_path(&fixture.root),
        Err(CognitiveStoreError::Corrupt(_))
    ));
    Ok(())
}

#[test]
fn unpublished_candidate_cannot_hide_another_recovered_generation()
-> Result<(), Box<dyn std::error::Error>> {
    let fixture = PublicationFixture::new()?;
    fixture.write(COGNITIVE_DB_FILENAME, b"predecessor database")?;
    let name = format!("{COGNITIVE_RECOVERED_DB_PREFIX}{}.sqlite3", "d".repeat(64));
    let other = format!("{COGNITIVE_RECOVERED_DB_PREFIX}{}.sqlite3", "e".repeat(64));
    fixture.write(&name, b"unpublished candidate")?;
    fixture.write(&other, b"unresolved generation")?;
    let candidate = fixture.root.join(&name);
    let identity = UnpublishedRecoveryCandidate::retain(&fixture.root, &candidate)?;
    let outcome = reconcile_failed_recovery_candidate(
        &fixture.root,
        &candidate,
        CognitiveRecoveryError::AccessDenied("candidate was rejected".into()),
        RecoveryCandidatePublication::Unpublished(&identity),
    );
    assert!(matches!(outcome, CognitiveRecoveryError::Indeterminate(_)));
    assert_eq!(fs::read(candidate)?, b"unpublished candidate");
    assert_eq!(
        fs::read(fixture.root.join(other))?,
        b"unresolved generation"
    );
    assert_eq!(
        fs::read(fixture.root.join(COGNITIVE_DB_FILENAME))?,
        b"predecessor database"
    );
    Ok(())
}

#[test]
fn attempted_publication_without_pointer_keeps_candidate_and_every_sidecar()
-> Result<(), Box<dyn std::error::Error>> {
    let fixture = PublicationFixture::new()?;
    fixture.write(COGNITIVE_DB_FILENAME, b"predecessor database")?;
    let name = format!("{COGNITIVE_RECOVERED_DB_PREFIX}{}.sqlite3", "f".repeat(64));
    let candidate = fixture.root.join(&name);
    for suffix in ["", "-wal", "-shm", "-journal"] {
        fixture.write(&format!("{name}{suffix}"), b"possibly published evidence")?;
    }
    let outcome = reconcile_failed_recovery_candidate(
        &fixture.root,
        &candidate,
        CognitiveRecoveryError::Unavailable("publication outcome is unknown".into()),
        RecoveryCandidatePublication::Attempted,
    );
    assert!(matches!(outcome, CognitiveRecoveryError::Indeterminate(_)));
    for suffix in ["", "-wal", "-shm", "-journal"] {
        assert_eq!(
            fs::read(fixture.root.join(format!("{name}{suffix}")))?,
            b"possibly published evidence"
        );
    }
    assert!(
        !fixture
            .root
            .join(COGNITIVE_ACTIVE_DB_POINTER)
            .try_exists()?
    );
    Ok(())
}

#[test]
fn replacing_the_retained_candidate_does_not_authorize_exclusion_or_cleanup()
-> Result<(), Box<dyn std::error::Error>> {
    let fixture = PublicationFixture::new()?;
    fixture.write(COGNITIVE_DB_FILENAME, b"predecessor database")?;
    let name = format!("{COGNITIVE_RECOVERED_DB_PREFIX}{}.sqlite3", "1".repeat(64));
    let candidate = fixture.root.join(&name);
    fixture.write(&name, b"owned candidate")?;
    let identity = UnpublishedRecoveryCandidate::retain(&fixture.root, &candidate)?;
    let displaced = fixture.root.join("displaced-candidate");
    fs::rename(&candidate, &displaced)?;
    fixture.write(&name, b"replacement generation")?;
    let outcome = reconcile_failed_recovery_candidate(
        &fixture.root,
        &candidate,
        CognitiveRecoveryError::AccessDenied("candidate was rejected".into()),
        RecoveryCandidatePublication::Unpublished(&identity),
    );
    assert!(matches!(outcome, CognitiveRecoveryError::Indeterminate(_)));
    assert_eq!(fs::read(displaced)?, b"owned candidate");
    assert_eq!(fs::read(candidate)?, b"replacement generation");
    Ok(())
}

#[test]
fn an_existing_active_pointer_does_not_waive_unpublished_candidate_identity()
-> Result<(), Box<dyn std::error::Error>> {
    let fixture = PublicationFixture::new()?;
    let active_name = format!("{COGNITIVE_RECOVERED_DB_PREFIX}{}.sqlite3", "3".repeat(64));
    fixture.write(&active_name, b"active database")?;
    fixture.write(
        COGNITIVE_ACTIVE_DB_POINTER,
        format!("{active_name}\n").as_bytes(),
    )?;
    let name = format!("{COGNITIVE_RECOVERED_DB_PREFIX}{}.sqlite3", "4".repeat(64));
    let candidate = fixture.root.join(&name);
    fixture.write(&name, b"owned candidate")?;
    let identity = UnpublishedRecoveryCandidate::retain(&fixture.root, &candidate)?;
    let displaced = fixture.root.join("displaced-candidate");
    fs::rename(&candidate, &displaced)?;
    fixture.write(&name, b"replacement generation")?;
    let outcome = reconcile_failed_recovery_candidate(
        &fixture.root,
        &candidate,
        CognitiveRecoveryError::AccessDenied("candidate was rejected".into()),
        RecoveryCandidatePublication::Unpublished(&identity),
    );
    assert!(matches!(outcome, CognitiveRecoveryError::Indeterminate(_)));
    assert_eq!(fs::read(displaced)?, b"owned candidate");
    assert_eq!(fs::read(candidate)?, b"replacement generation");
    assert_eq!(
        resolve_active_database_path(&fixture.root)?,
        fixture.root.join(active_name)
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
        RecoveryCandidatePublication::Attempted,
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
