//! Fixture construction and fault injection for the original publication test.

use super::*;

pub(super) fn id(s: &str) -> Result<StableId, CellHeadTrainingErrorV1> {
    StableId::new(s).map_err(|_| CellHeadTrainingErrorV1::InvalidInput)
}
pub(super) fn d(s: &str) -> Digest32 {
    Digest32::of_bytes(s.as_bytes())
}
pub(super) fn private_dir(path: &Path) -> std::io::Result<()> {
    std::fs::create_dir_all(path)?;
    std::fs::set_permissions(path, std::fs::Permissions::from_mode(0o700))
}
pub(super) fn new_file(path: &Path) -> std::io::Result<File> {
    OpenOptions::new()
        .read(true)
        .write(true)
        .create_new(true)
        .mode(0o600)
        .open(path)
}
pub(super) fn write_new(path: &Path, bytes: &[u8]) -> std::io::Result<()> {
    let mut file = new_file(path)?;
    file.write_all(bytes)?;
    file.sync_all()?;
    File::open(
        path.parent()
            .ok_or_else(|| std::io::Error::other("missing parent"))?,
    )?
    .sync_all()
}
pub(super) fn save(root: &Path, name: &str, value: &Value) -> std::io::Result<()> {
    let bytes = serde_json::to_vec(value).map_err(std::io::Error::other)?;
    write_new(&root.join(name), &bytes)
}
pub(super) fn root() -> TestResult<PathBuf> {
    if let Some(path) = std::env::var_os("HEPTA_DENSE_PUBLICATION_TEST_ROOT") {
        let path = PathBuf::from(path);
        if !path.is_absolute() {
            return Err("qualification root must be absolute".into());
        }
        std::fs::DirBuilder::new().mode(0o700).create(&path)?;
        return Ok(path.canonicalize()?);
    }
    // Retain artifacts even on assertion failure; runner normally supplies root.
    let path = tempfile::tempdir()?.keep();
    private_dir(&path)?;
    Ok(path.canonicalize()?)
}
pub(super) fn admission(
    root: &Path,
    name: &str,
    value: &CellHeadShadowAdmissionV1,
) -> Result<(), CellHeadPublicationErrorV1> {
    save(
        root,
        name,
        &json!({"actual_admission":format!("{value:?}"),
        "fsync_before_numeric":true,"authority":"DENY_ALL"}),
    )?;
    Ok(())
}
pub(super) struct ThirdReadUnavailable {
    actual: Arc<dyn AuthorityClock>,
    reads: AtomicUsize,
}
impl ThirdReadUnavailable {
    pub(super) fn new(actual: Arc<dyn AuthorityClock>) -> Self {
        Self {
            actual,
            reads: AtomicUsize::new(0),
        }
    }
}
impl AuthorityClock for ThirdReadUnavailable {
    fn now_unix_ms(&self) -> Result<u64, AuthorityTrustError> {
        if self.reads.fetch_add(1, Ordering::SeqCst) >= 2 {
            return Err(AuthorityTrustError::Unavailable);
        }
        self.actual.now_unix_ms()
    }
}
pub(super) async fn load_shadow(
    memory: &memory::Memory,
    training: &mut memory::Training,
    publisher: &publisher::Publisher,
    owner: &mut LearningArtifactOwnerService,
    request: &LearningArtifactPublishRequestV1,
    name: &str,
) -> TestResult<CellHeadPublishedShadowV1> {
    let (snapshot, payload) = publisher.files(owner, memory.clock.now_unix_ms()? / 1000)?;
    memory
        .replay(training, name, |source| {
            let candidate =
                CompletedCellHeadPublicationV1::read_completed(source, publisher.pins()?)?;
            let published =
                candidate.publish(source, owner, request.clone(), memory.clock.as_ref())?;
            published.load_shadow(source, owner, snapshot, payload, memory.clock.as_ref())
        })
        .await
}
