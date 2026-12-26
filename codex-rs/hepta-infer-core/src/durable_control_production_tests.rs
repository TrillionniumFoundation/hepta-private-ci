use super::DurableInferenceControl;
use super::Error;
use super::InferenceRequest;
#[cfg(unix)]
use pretty_assertions::assert_eq;
use std::fs;
use std::path::PathBuf;
use std::sync::atomic::AtomicU64;
use std::sync::atomic::Ordering;
use std::time::SystemTime;
use std::time::UNIX_EPOCH;

pub(super) type TestResult<T = ()> = Result<T, Box<dyn std::error::Error>>;

pub(super) struct Fixture(PathBuf);

impl Fixture {
    pub(super) fn new(label: &str) -> TestResult<Self> {
        static NEXT: AtomicU64 = AtomicU64::new(/*v*/ 0);
        let nonce = SystemTime::now().duration_since(UNIX_EPOCH)?.as_nanos();
        let sequence = NEXT.fetch_add(/*val*/ 1, Ordering::Relaxed);
        let process = std::process::id();
        let root =
            std::env::temp_dir().join(format!("hepta-infer-{label}-{process}-{nonce}-{sequence}"));
        #[cfg(unix)]
        {
            use std::os::unix::fs::DirBuilderExt;
            fs::DirBuilder::new().mode(/*mode*/ 0o700).create(&root)?;
        }
        #[cfg(not(unix))]
        fs::create_dir(&root)?;
        Ok(Self(fs::canonicalize(root)?))
    }

    pub(super) fn path(&self, name: &str) -> PathBuf {
        self.0.join(name)
    }
}

impl Drop for Fixture {
    fn drop(&mut self) {
        let _ = fs::remove_dir_all(&self.0);
    }
}

pub(super) fn request(request_id: &str) -> InferenceRequest {
    InferenceRequest {
        request_id: request_id.to_string(),
        principal_id: "principal.1".to_string(),
        model_digest: "1".repeat(/*n*/ 64),
        payload_digest: "2".repeat(/*n*/ 64),
        maximum_tokens: 128,
        deadline_ms: 10_000,
        semantic_digest: "3".repeat(/*n*/ 64),
    }
}

#[cfg(unix)]
fn create_private(path: &std::path::Path) -> std::io::Result<()> {
    use std::os::unix::fs::OpenOptionsExt;
    fs::OpenOptions::new()
        .create_new(/*create_new*/ true)
        .write(/*write*/ true)
        .mode(/*mode*/ 0o600)
        .open(path)?;
    Ok(())
}

#[cfg(unix)]
#[test]
fn production_rejects_aliases_and_unsafe_directories() -> TestResult {
    use std::os::unix::fs::PermissionsExt;
    use std::os::unix::fs::symlink;
    let fixture = Fixture::new("production-guards")?;
    let path = fixture.path("control.wal");
    create_private(&path)?;
    let alias = fixture.path("alias.wal");
    symlink(&path, &alias)?;
    assert!(DurableInferenceControl::open_production(&alias, /*capacity*/ 32).is_err());
    fs::remove_file(&alias)?;
    fs::hard_link(&path, &alias)?;
    assert!(DurableInferenceControl::open_production(&path, /*capacity*/ 32).is_err());
    fs::remove_file(&alias)?;
    let linked_parent = fixture.path("linked");
    symlink(&fixture.0, &linked_parent)?;
    assert!(
        DurableInferenceControl::open_production(
            linked_parent.join("control.wal"),
            /*capacity*/ 32
        )
        .is_err()
    );
    let unsafe_parent = fixture.path("writable");
    fs::create_dir(&unsafe_parent)?;
    fs::set_permissions(&unsafe_parent, fs::Permissions::from_mode(/*mode*/ 0o777))?;
    let missing = unsafe_parent.join("new.wal");
    assert!(DurableInferenceControl::open_production(&missing, /*capacity*/ 32).is_err());
    assert!(!missing.exists());
    assert_eq!(fs::metadata(&path)?.len(), 0);
    Ok(())
}

#[cfg(unix)]
#[test]
fn production_owner_fences_replaced_file_without_redirecting_writes() -> TestResult {
    let fixture = Fixture::new("production-file")?;
    let path = fixture.path("control.wal");
    let mut owner = DurableInferenceControl::open_production(&path, /*capacity*/ 32)?;
    assert!(matches!(
        DurableInferenceControl::open_production(&path, /*capacity*/ 32),
        Err(Error::WriterUnavailable)
    ));
    owner.submit(/*now_ms*/ 100, request("request.1"))?;
    let before = owner.file.metadata()?.len();
    let retained = fixture.path("retained.wal");
    fs::rename(&path, &retained)?;
    create_private(&path)?;
    assert!(matches!(
        owner.submit(/*now_ms*/ 100, request("request.2")),
        Err(Error::InvalidIdentity(_))
    ));
    assert_eq!(owner.file.metadata()?.len(), before);
    assert_eq!(fs::metadata(&path)?.len(), 0);
    assert_eq!(
        owner.submit(/*now_ms*/ 100, request("request.2")),
        Err(Error::WriterUnavailable)
    );
    drop(owner);
    let reopened = DurableInferenceControl::open_production(&retained, /*capacity*/ 32)?;
    assert_eq!(
        reopened.get("request.1").map(|record| record.revision),
        Some(1)
    );
    assert!(reopened.get("request.2").is_none());
    Ok(())
}

#[cfg(unix)]
#[test]
fn production_owner_fences_replaced_parent_directory() -> TestResult {
    use std::os::unix::fs::DirBuilderExt;
    let fixture = Fixture::new("production-parent")?;
    let directory = fixture.path("private");
    fs::DirBuilder::new()
        .mode(/*mode*/ 0o700)
        .create(&directory)?;
    let path = directory.join("control.wal");
    let mut owner = DurableInferenceControl::open_production(&path, /*capacity*/ 32)?;
    owner.submit(/*now_ms*/ 100, request("request.1"))?;
    let before = owner.file.metadata()?.len();
    fs::rename(&directory, fixture.path("retained"))?;
    fs::DirBuilder::new()
        .mode(/*mode*/ 0o700)
        .create(&directory)?;
    create_private(&path)?;
    assert!(matches!(
        owner.submit(/*now_ms*/ 100, request("request.2")),
        Err(Error::InvalidIdentity(_))
    ));
    assert_eq!(owner.file.metadata()?.len(), before);
    assert_eq!(fs::metadata(&path)?.len(), 0);
    Ok(())
}

#[cfg(not(unix))]
#[test]
fn production_control_refuses_unsupported_platform() -> TestResult {
    let fixture = Fixture::new("unsupported")?;
    let path = fixture.path("control.wal");
    assert!(matches!(
        DurableInferenceControl::open_production(&path, /*capacity*/ 32),
        Err(Error::InvalidIdentity(_))
    ));
    assert!(!path.exists());
    Ok(())
}
