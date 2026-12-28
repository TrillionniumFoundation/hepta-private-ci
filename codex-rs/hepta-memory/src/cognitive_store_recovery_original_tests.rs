//! Original publication and cleanup scenarios under the current retained owner.

use super::super::RecoveryCandidatePublication;
use super::super::UnpublishedRecoveryCandidate;
use super::*;
use crate::ProductionAuthorityVerifier;
use crate::cognitive_store::resolve_active_database_path_excluding_unpublished;
use pretty_assertions::assert_eq;

#[cfg(unix)]
struct RevokedAtPublicationVerifier {
    checks: std::sync::atomic::AtomicUsize,
    root: PathBuf,
    predecessor: PathBuf,
}

#[cfg(unix)]
impl crate::ProductionAuthorityVerifier for RevokedAtPublicationVerifier {
    fn verify(
        &self,
        authority: &crate::ProductionAuthorityLease,
        expected_agent: &AgentId,
    ) -> Result<(), String> {
        RecoveryVerifier.verify(authority, expected_agent)?;
        if self
            .checks
            .fetch_add(1, std::sync::atomic::Ordering::SeqCst)
            == 0
        {
            Ok(())
        } else {
            // Generation names include a fresh time nonce. Observe the actual
            // candidate instead of calling the name generator a second time.
            let candidates: Vec<_> = std::fs::read_dir(&self.root)
                .expect("recovery root")
                .map(|entry| entry.expect("recovery entry"))
                .filter(|entry| {
                    entry
                        .file_name()
                        .to_str()
                        .is_some_and(crate::cognitive_store::valid_recovered_database_filename)
                })
                .collect();
            assert_eq!(
                candidates.len(),
                1,
                "final authority check must observe exactly one materialized candidate"
            );
            assert!(
                candidates[0]
                    .file_type()
                    .expect("candidate file type")
                    .is_file()
            );
            let candidate_identity =
                UnpublishedRecoveryCandidate::retain(&self.root, &candidates[0].path())
                    .expect("retain the observed unpublished recovery candidate");
            assert_eq!(
                resolve_active_database_path_excluding_unpublished(
                    &self.root,
                    &candidate_identity,
                )
                .expect("predecessor pointer"),
                self.predecessor,
                "authority must be revalidated before activating the candidate"
            );
            Err("recovery authority revoked before publication".to_string())
        }
    }
}

#[cfg(unix)]
#[test]
fn recovery_cleanup_retains_bundle_when_active_pointer_readback_fails() {
    let temp = tempfile::Builder::new()
        .permissions(std::fs::Permissions::from_mode(/*mode*/ 0o700))
        .tempdir()
        .expect("private cognitive root");
    let canonical_root = temp
        .path()
        .canonicalize()
        .expect("canonical temporary root");
    let root = canonical_root.as_path();
    let (candidate, _) = cleanup_candidate_bundle(root, "candidate");
    std::fs::write(root.join("cognitive_1.sqlite3"), b"untouched original")
        .expect("original bytes");
    publish_active_database(root, &candidate).expect("real pointer publication");
    assert_eq!(resolve_active_database_path(root).unwrap(), candidate);
    // A malformed UTF-8 pointer is a real, stable read error even as root.
    // Model failure to read back after a possibly successful rename/fsync.
    let pointer = root.join(crate::cognitive_store::COGNITIVE_ACTIVE_DB_POINTER);
    std::fs::write(&pointer, [0xff]).expect("pointer readback fault");
    assert!(resolve_active_database_path(root).is_err());
    let before = capture_recovery_tree(root);
    let error = reconcile_failed_recovery_candidate(
        root,
        &candidate,
        CognitiveRecoveryError::Unavailable("injected publication failure".to_string()),
        RecoveryCandidatePublication::Attempted,
    );
    assert!(
        matches!(error, CognitiveRecoveryError::Indeterminate(_)),
        "unreadable active pointer must not authorize candidate deletion: {error:?}"
    );
    assert_eq!(capture_recovery_tree(root), before);
}

#[cfg(unix)]
#[tokio::test]
async fn recovery_revalidates_authority_before_active_pointer_publication() {
    let temp = TempDir::new().expect("temp dir");
    let owner = agent_id(97);
    let agent_layout = layout(&temp, &owner);
    let (store, _, _) = seeded(&temp, &owner).await;
    let anchor = store.recovery_anchor().await.expect("current witness");
    let predecessor = store.path().to_path_buf();
    let authority = recovery_authority(&owner);
    store.close().await;
    let before = capture_recovery_tree(agent_layout.cognitive_root()).entries;
    let verifier = RevokedAtPublicationVerifier {
        checks: std::sync::atomic::AtomicUsize::new(0),
        root: agent_layout.cognitive_root().to_path_buf(),
        predecessor,
    };
    let result = CognitiveStore::open_with_recovery(
        &agent_layout,
        CognitiveRecoveryRequirement::ExactCurrentCut(&anchor),
        &authority,
        &verifier,
    )
    .await;
    let error = match result {
        Ok(store) => {
            store.close().await;
            None
        }
        Err(error) => Some(error),
    };
    assert!(
        matches!(error, Some(CognitiveRecoveryError::AccessDenied(ref detail))
            if detail == "recovery authority revoked before publication"),
        "authority revoked at publication must not activate a recovered generation: {error:?}"
    );
    assert_eq!(verifier.checks.load(std::sync::atomic::Ordering::SeqCst), 2);
    assert_eq!(
        capture_recovery_tree(agent_layout.cognitive_root()).entries,
        before,
        "refused publication must preserve the original files and remove only its inactive candidate"
    );
}

#[cfg(unix)]
#[test]
fn recovery_cleanup_removes_only_confirmed_inactive_candidate_bundle() {
    let temp = tempfile::Builder::new()
        .permissions(std::fs::Permissions::from_mode(/*mode*/ 0o700))
        .tempdir()
        .expect("private cognitive root");
    let canonical_root = temp
        .path()
        .canonicalize()
        .expect("canonical temporary root");
    let root = canonical_root.as_path();
    let (active, _) = cleanup_candidate_bundle(root, "active");
    let (candidate, files) = cleanup_candidate_bundle(root, "inactive");
    publish_active_database(root, &active).expect("other active generation");
    let mut expected = capture_recovery_tree(root).entries;
    for file in &files {
        expected.remove(file.file_name().expect("candidate name"));
    }
    let identity = UnpublishedRecoveryCandidate::retain(root, &candidate)
        .expect("retain the exact unpublished original candidate");
    let error = reconcile_failed_recovery_candidate(
        root,
        &candidate,
        CognitiveRecoveryError::Unavailable("known inactive failure".to_string()),
        RecoveryCandidatePublication::Unpublished(&identity),
    );
    drop(identity);
    assert!(
        matches!(error, CognitiveRecoveryError::Unavailable(ref detail)
        if detail == "known inactive failure")
    );
    assert!(files.iter().all(|path| !path.exists()));
    assert_eq!(resolve_active_database_path(root).unwrap(), active);
    assert_eq!(capture_recovery_tree(root).entries, expected);
}

#[cfg(unix)]
fn cleanup_candidate_bundle(root: &Path, marker: &str) -> (PathBuf, Vec<PathBuf>) {
    let digest = Sha256Digest::for_bytes(marker.as_bytes());
    let candidate = root.join(format!(
        "cognitive_recovered_v1_{}.sqlite3",
        digest.as_str()
    ));
    let files = ["", "-wal", "-shm", "-journal"]
        .into_iter()
        .map(|suffix| {
            let mut name = candidate.as_os_str().to_os_string();
            name.push(suffix);
            let path = PathBuf::from(name);
            std::fs::write(&path, format!("{marker}:{suffix}"))
                .expect("distinct candidate/sidecar bytes");
            protect_database_file(&path).expect("private candidate file");
            path
        })
        .collect();
    (candidate, files)
}
