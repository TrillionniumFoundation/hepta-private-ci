#![cfg(test)]

use super::*;
use codex_hepta_types::Generation;
use ed25519_dalek::SigningKey;
use pretty_assertions::assert_eq;
use std::os::unix::fs::DirBuilderExt;
use std::os::unix::fs::MetadataExt;
use std::os::unix::fs::OpenOptionsExt;
use std::os::unix::fs::PermissionsExt;
use std::process::Command;
use tempfile::TempDir;

fn private_root() -> TempDir {
    tempfile::Builder::new()
        .permissions(std::fs::Permissions::from_mode(/*mode*/ 0o700))
        .tempdir()
        .expect("private bootstrap root")
}

fn private_file_identity(path: &Path) -> (u32, u32, u64) {
    let file = std::fs::symlink_metadata(path).expect("private file metadata");
    assert!(file.is_file());
    (file.mode() & 0o7777, file.uid(), file.nlink())
}

#[tokio::test]
async fn bootstrap_reopens_with_private_files_under_permissive_and_standard_umasks() {
    const CHILD_ROOT: &str = "HEPTA_AUTHBUS_BOOTSTRAP_CHILD_ROOT";
    const CHILD_MASK: &str = "HEPTA_AUTHBUS_BOOTSTRAP_CHILD_MASK";
    const COMPLETED: &str = "hepta-authbus-bootstrap-mask-child-verified";
    const CASE: &str = "owner::bootstrap_tests::bootstrap_reopens_with_private_files_under_permissive_and_standard_umasks";
    if let Some(root) = std::env::var_os(CHILD_ROOT) {
        let root = PathBuf::from(root);
        let mask_text = std::env::var(CHILD_MASK).expect("child mask");
        let mask = u32::from_str_radix(&mask_text, /*radix*/ 8).expect("octal child mask");
        assert!(matches!(mask, 0o000 | 0o022 | 0o077));
        // Verify the child's actual creation mask without changing the parent's
        // process environment or process-global umask.
        let probe = root.join("creation-mask-probe");
        let probe_file = OpenOptions::new()
            .write(true)
            .create_new(true)
            .mode(/*mode*/ 0o777)
            .open(&probe)
            .expect("mask probe");
        assert_eq!(
            probe_file.metadata().expect("probe mode").mode() & 0o777,
            0o777 & !mask,
        );
        drop(probe_file);
        for directory in ["authority", "witness"] {
            std::fs::DirBuilder::new()
                .mode(/*mode*/ 0o700)
                .create(root.join(directory))
                .expect("caller provisions separate private authority directories");
        }
        let database = root.join("authority/authority.sqlite");
        let checkpoint = root.join("witness/checkpoint.json");
        let host = AuthBusAuthorityOwner::bootstrap_new(
            &database,
            checkpoint.clone(),
            "umask-bootstrap-test",
        )
        .await
        .expect("fresh authority under explicit child umask");
        let issuer_id = StableId::new("issuer:bootstrap-mode").expect("issuer id");
        let epoch = Generation::new(/*value*/ 1).expect("epoch");
        let key = SigningKey::from_bytes(&[41; 32]);
        let issuer = host
            .admin()
            .enroll_issuer(
                IssuerPurpose::Message,
                IssuerSpec {
                    issuer_id: issuer_id.clone(),
                    key_epoch: epoch,
                    verifying_key: key.verifying_key().into(),
                },
            )
            .await
            .expect("durable issuer");
        let owner = std::fs::metadata(&root).expect("owner metadata").uid();
        assert_eq!(private_file_identity(&database), (0o600, owner, 1));
        assert_eq!(private_file_identity(&checkpoint), (0o600, owner, 1));
        for suffix in ["-wal", "-shm"] {
            let sidecar = database.with_file_name(format!("authority.sqlite{suffix}"));
            if sidecar.exists() {
                assert_eq!(private_file_identity(&sidecar), (0o600, owner, 1));
            }
        }
        host.host.close().await;
        drop(host);
        let reopened =
            AuthBusAuthorityOwner::open(&database, checkpoint.clone(), "umask-bootstrap-test")
                .await
                .expect("independent owner reopen of the same database and witness");
        let retained = reopened
            .read()
            .issuer_record(IssuerPurpose::Message, &issuer_id, epoch)
            .await
            .expect("retained issuer");
        assert_eq!(
            (
                &retained.issuer_id,
                retained.purpose,
                retained.key_epoch,
                retained.verifying_key.to_bytes(),
                retained.state,
                retained.revision,
            ),
            (
                &issuer.issuer_id,
                issuer.purpose,
                issuer.key_epoch,
                issuer.verifying_key.to_bytes(),
                issuer.state,
                issuer.revision,
            ),
        );
        reopened.host.close().await;
        drop(reopened);
        let database_before = std::fs::read(&database).expect("database before missing witness");
        std::fs::remove_file(&checkpoint).expect("remove only this owned fixture witness");
        assert!(matches!(
            AuthBusAuthorityOwner::open(&database, checkpoint.clone(), "umask-bootstrap-test")
                .await,
            Err(AuthBusAuthorityError::Storage(_)),
        ));
        assert!(!checkpoint.exists());
        assert_eq!(
            std::fs::read(&database).expect("database after refusal"),
            database_before,
        );
        println!("{COMPLETED}");
        return;
    }

    let root = private_root();
    let root_path = root.path().canonicalize().expect("canonical root");
    let executable = std::env::current_exe().expect("test executable");
    for mask in ["000", "022", "077"] {
        let child_root = root_path.join(format!("mask-{mask}"));
        std::fs::create_dir(&child_root).expect("owned child root");
        std::fs::set_permissions(&child_root, std::fs::Permissions::from_mode(/*mode*/ 0o700))
            .expect("private child root");
        // The script is fixed; executable and arguments are distinct quoted
        // argv values. Only this child process receives the requested umask.
        let output = Command::new("/bin/sh")
            .args([
                "-c",
                "umask \"$1\" || exit; shift; exec \"$@\"",
                "authbus-bootstrap-mask",
                mask,
            ])
            .arg(&executable)
            .args(["--exact", CASE, "--nocapture"])
            .env(CHILD_ROOT, &child_root)
            .env(CHILD_MASK, mask)
            .output()
            .expect("isolated umask child");
        assert!(
            output.status.success(),
            "umask {mask} child failed: stdout={} stderr={}",
            String::from_utf8_lossy(&output.stdout),
            String::from_utf8_lossy(&output.stderr),
        );
        assert!(
            String::from_utf8_lossy(&output.stdout).contains(COMPLETED),
            "exact child test was not executed for mask {mask}",
        );
    }
}

#[tokio::test]
async fn existing_unsafe_database_and_parent_are_rejected_without_chmod_or_bootstrap() {
    let temporary = private_root();
    let root = temporary.path().canonicalize().expect("canonical root");
    let directory = root.join("authority");
    std::fs::create_dir(&directory).expect("fixture database directory");
    std::fs::set_permissions(&directory, std::fs::Permissions::from_mode(/*mode*/ 0o700))
        .expect("private database directory");
    let database = directory.join("authority.sqlite");
    std::fs::write(&database, b"unsafe existing database bytes").expect("fixture bytes");
    std::fs::set_permissions(&database, std::fs::Permissions::from_mode(/*mode*/ 0o644))
        .expect("deliberately unsafe database");
    let checkpoint = root.join("witness/checkpoint.json");
    std::fs::DirBuilder::new()
        .mode(/*mode*/ 0o700)
        .create(root.join("witness"))
        .expect("separate private witness directory");
    let before = private_file_identity(&database);
    let bytes = std::fs::read(&database).expect("before bytes");
    assert!(matches!(
        AuthBusAuthorityOwner::bootstrap_new(&database, checkpoint.clone(), "refusal-test").await,
        Err(AuthBusAuthorityError::AlreadyExists),
    ));
    assert!(matches!(
        AuthBusAuthorityOwner::open(&database, checkpoint.clone(), "refusal-test").await,
        Err(AuthBusAuthorityError::UnsafeCheckpoint),
    ));
    assert_eq!(private_file_identity(&database), before);
    assert_eq!(std::fs::read(&database).expect("unchanged bytes"), bytes);
    assert!(!checkpoint.exists());

    let unsafe_root = root.join("unsafe-parent");
    std::fs::create_dir(&unsafe_root).expect("unsafe fixture parent");
    std::fs::set_permissions(
        &unsafe_root,
        std::fs::Permissions::from_mode(/*mode*/ 0o755),
    )
    .expect("deliberately public parent");
    let unsafe_database = unsafe_root.join("authority.sqlite");
    let unsafe_witness = root.join("witness/unsafe-checkpoint.json");
    assert!(matches!(
        AuthBusAuthorityOwner::bootstrap_new(
            &unsafe_database,
            unsafe_witness.clone(),
            "refusal-test",
        )
        .await,
        Err(AuthBusAuthorityError::UnsafeCheckpoint),
    ));
    assert_eq!(
        std::fs::metadata(&unsafe_root)
            .expect("retained parent")
            .mode()
            & 0o7777,
        0o755,
    );
    assert!(!unsafe_database.exists());
    assert!(!unsafe_witness.exists());
}
