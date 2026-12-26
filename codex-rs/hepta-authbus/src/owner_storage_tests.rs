#![cfg(test)]

use std::os::unix::fs::DirBuilderExt;
use std::os::unix::fs::PermissionsExt;
use std::path::Path;
use std::path::PathBuf;

use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use pretty_assertions::assert_eq;
use tempfile::TempDir;

use super::AuthBusAuthorityOwner;
use crate::AuthBusAuthorityError;
use crate::PolicyEffect;
use crate::PolicySpec;
use crate::TrustedTimeSample;

fn private_root() -> TempDir {
    let root = TempDir::new().expect("private test root");
    std::fs::set_permissions(root.path(), std::fs::Permissions::from_mode(/*mode*/ 0o700))
        .expect("private root mode");
    root
}

fn paths(root: &Path) -> (PathBuf, PathBuf) {
    for directory in ["database", "witness"] {
        std::fs::DirBuilder::new()
            .mode(/*mode*/ 0o700)
            .create(root.join(directory))
            .expect("caller provisions separate private authority directories");
    }
    (
        root.join("database/authority.sqlite"),
        root.join("witness/authority.json"),
    )
}

fn directory_names(path: &Path) -> Vec<std::ffi::OsString> {
    let mut names: Vec<_> = std::fs::read_dir(path)
        .expect("fixture directory")
        .map(|entry| entry.expect("fixture entry").file_name())
        .collect();
    names.sort();
    names
}

#[tokio::test]
async fn missing_database_with_initial_or_advanced_witness_is_never_recreated() {
    for state in ["initial", "advanced"] {
        let temporary = private_root();
        let root = temporary.path().canonicalize().expect("canonical root");
        let (database, checkpoint) = paths(&root);
        let host =
            AuthBusAuthorityOwner::bootstrap_new(&database, checkpoint.clone(), "owner-test")
                .await
                .expect("fresh authority");
        if state == "advanced" {
            host.admin()
                .create_policy(
                    PolicySpec {
                        policy_id: StableId::new("policy:owner").expect("policy identity"),
                        principal: StableId::new("principal:owner").expect("principal identity"),
                        action: StableId::new("action:owner").expect("action identity"),
                        scope_digest: Digest32::of_bytes(b"owner-scope"),
                        effect: PolicyEffect::Allow,
                        not_before_ms: 1,
                        expires_at_ms: 20_000,
                    },
                    TrustedTimeSample::new(
                        /*wall_time_ms*/ 1_000,
                        /*source_revision*/ 1_000,
                        Digest32::of_bytes(b"owner-time:1000"),
                    )
                    .expect("fixture trusted time"),
                )
                .await
                .expect("real mutation");
        }
        host.host.close().await;
        drop(host);
        let witness = std::fs::read(&checkpoint).expect("retained witness");
        std::fs::remove_file(&database).expect("remove only fixture database");
        let names = directory_names(database.parent().expect("database parent"));
        for entry in ["open", "bootstrap_new"] {
            let result = match entry {
                "open" => {
                    AuthBusAuthorityOwner::open(&database, checkpoint.clone(), "owner-test").await
                }
                "bootstrap_new" => {
                    AuthBusAuthorityOwner::bootstrap_new(
                        &database,
                        checkpoint.clone(),
                        "owner-test",
                    )
                    .await
                }
                _ => unreachable!(),
            };
            match entry {
                "open" => assert!(
                    matches!(result, Err(AuthBusAuthorityError::Storage(_))),
                    "{state}/{entry}"
                ),
                "bootstrap_new" => assert!(
                    matches!(result, Err(AuthBusAuthorityError::AlreadyExists)),
                    "{state}/{entry}"
                ),
                _ => unreachable!(),
            }
            assert!(
                !database.exists(),
                "{state}/{entry} must not create a database"
            );
            assert_eq!(
                std::fs::read(&checkpoint).expect("unchanged witness"),
                witness
            );
            assert_eq!(
                directory_names(database.parent().expect("database parent")),
                names
            );
        }
    }
}

#[tokio::test]
async fn public_open_rejects_missing_witness_before_opening_database() {
    let temporary = private_root();
    let root = temporary.path().canonicalize().expect("canonical root");
    let (database, checkpoint) = paths(&root);
    let host = AuthBusAuthorityOwner::bootstrap_new(&database, checkpoint.clone(), "owner-test")
        .await
        .expect("fresh authority");
    host.host.close().await;
    drop(host);
    std::fs::remove_file(&checkpoint).expect("remove only fixture witness");
    let bytes = std::fs::read(&database).expect("closed database bytes");
    let names = directory_names(database.parent().expect("database parent"));
    assert!(matches!(
        AuthBusAuthorityOwner::open(&database, checkpoint.clone(), "owner-test").await,
        Err(AuthBusAuthorityError::Storage(_))
    ));
    assert_eq!(std::fs::read(&database).expect("unchanged database"), bytes);
    assert_eq!(
        directory_names(database.parent().expect("database parent")),
        names
    );
    assert!(!checkpoint.exists());
}

#[tokio::test]
async fn dangling_storage_entries_are_not_fresh_bootstrap_material() {
    for domain in ["database", "witness"] {
        let temporary = private_root();
        let root = temporary.path().canonicalize().expect("canonical root");
        let (database, checkpoint) = paths(&root);
        let entry = if domain == "database" {
            &database
        } else {
            &checkpoint
        };
        let target = root.join("absent-target");
        std::os::unix::fs::symlink(&target, entry).expect("dangling test symlink");
        let result =
            AuthBusAuthorityOwner::bootstrap_new(&database, checkpoint.clone(), "owner-test").await;
        match domain {
            "database" => assert!(
                matches!(result, Err(AuthBusAuthorityError::AlreadyExists)),
                "an existing database entry cannot be bootstrap material"
            ),
            "witness" => assert!(
                matches!(result, Err(AuthBusAuthorityError::AlreadyExists)),
                "an existing witness entry cannot be bootstrap material"
            ),
            _ => unreachable!(),
        }
        assert!(!target.exists());
        assert_eq!(
            std::fs::read_link(entry).expect("original symlink retained"),
            target
        );
        let other = if domain == "database" {
            &checkpoint
        } else {
            &database
        };
        assert!(!other.exists());
    }
}
