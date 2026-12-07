use super::*;
use pretty_assertions::assert_eq;
use serde::Deserializer;
use serde::Serializer;
use std::cell::Cell;
use std::fs::FileTimes;
use std::fs::OpenOptions;
use std::os::unix::fs::PermissionsExt;
use std::sync::Arc;
use std::sync::atomic::AtomicU64;
use std::sync::atomic::Ordering;

type TestResult = Result<(), Box<dyn std::error::Error + Send + Sync>>;
type ClockStore = FileAuthorityFrontierStoreV1<u64>;
const OWNER: &str = "byte-validated-clock";

fn directory() -> std::io::Result<tempfile::TempDir> {
    let value = tempfile::tempdir()?;
    let mode = 0o700;
    std::fs::set_permissions(value.path(), std::fs::Permissions::from_mode(mode))?;
    Ok(value)
}

#[test]
fn clock_bytes_and_generic_history_interoperate_without_reinitialization() -> TestResult {
    let root = directory()?;
    let store =
        ClockStore::create_clock(File::open(root.path())?, OWNER.into(), /*initial*/ 0)?;
    for value in 1..=8 {
        store.compare_and_set(OWNER, &(value - 1), &value)?;
        assert_eq!(store.load(OWNER)?, value);
    }
    let before = std::fs::read(root.path().join(NAME))?;
    store.compare_and_set(OWNER, /*expected*/ &8, /*next*/ &8)?;
    assert_eq!(std::fs::read(root.path().join(NAME))?, before);
    assert_eq!(
        store.inner.lock().unwrap().clock_bytes.as_ref(),
        Some(&before)
    );
    drop(store);
    let generic = ClockStore::open(File::open(root.path())?, OWNER.into())?;
    assert!(generic.inner.lock().unwrap().clock_bytes.is_none());
    generic.compare_and_set(OWNER, /*expected*/ &8, /*next*/ &9)?;
    drop(generic);
    let reopened = ClockStore::open_clock(File::open(root.path())?, OWNER.into())?;
    assert_eq!(reopened.load(OWNER)?, 9);
    assert_eq!(
        reopened.inner.lock().unwrap().clock_bytes.as_ref(),
        Some(&std::fs::read(root.path().join(NAME))?)
    );
    Ok(())
}

#[test]
fn damaged_old_prefix_with_same_inode_length_and_mtime_poisons_clock_noop() -> TestResult {
    let root = directory()?;
    let path = root.path().join(NAME);
    let store =
        ClockStore::create_clock(File::open(root.path())?, OWNER.into(), /*initial*/ 0)?;
    for value in 1..=8 {
        store.compare_and_set(OWNER, &(value - 1), &value)?;
    }
    let original = std::fs::read(&path)?;
    let metadata = std::fs::metadata(&path)?;
    let mut changed = original.clone();
    changed[MAGIC.len() + 4 + 8] ^= 1;
    let mut file = OpenOptions::new().write(true).open(&path)?;
    file.write_all(&changed)?;
    file.sync_all()?;
    file.set_times(FileTimes::new().set_modified(metadata.modified()?))?;
    let after = std::fs::metadata(&path)?;
    assert_eq!(
        (after.dev(), after.ino(), after.len(), after.modified()?),
        (
            metadata.dev(),
            metadata.ino(),
            metadata.len(),
            metadata.modified()?
        )
    );
    assert_eq!(
        store.compare_and_set(OWNER, /*expected*/ &8, /*next*/ &8),
        Err(E::Invalid)
    );
    std::fs::write(&path, &original)?;
    assert_eq!(store.load(OWNER), Err(E::Unavailable));
    drop(store);
    let reopened = ClockStore::open_clock(File::open(root.path())?, OWNER.into())?;
    assert_eq!(reopened.load(OWNER)?, 8);
    drop(reopened);
    std::fs::write(&path, &changed)?;
    assert!(matches!(
        ClockStore::open_clock(File::open(root.path())?, OWNER.into()),
        Err(E::Invalid)
    ));
    assert_eq!(std::fs::read(&path)?, changed);
    Ok(())
}

#[test]
fn valid_reencoded_same_value_history_is_not_the_acknowledged_byte_image() -> TestResult {
    let root = directory()?;
    let path = root.path().join(NAME);
    let store =
        ClockStore::create_clock(File::open(root.path())?, OWNER.into(), /*initial*/ 5)?;
    let original = std::fs::read(&path)?;
    let record: Record<u64> =
        serde_json::from_slice(&original[MAGIC.len() + 4..original.len() - 32])?;
    let mut fields = serde_json::Map::new();
    fields.insert("value".into(), serde_json::to_value(record.value)?);
    fields.insert("previous".into(), serde_json::to_value(record.previous)?);
    fields.insert("sequence".into(), serde_json::to_value(record.sequence)?);
    fields.insert("owner_id".into(), serde_json::to_value(record.owner_id)?);
    fields.insert(
        "schema_version".into(),
        serde_json::to_value(record.schema_version)?,
    );
    let payload = serde_json::to_vec(&fields)?;
    let mut hash = Sha256::new();
    hash.update(DOMAIN);
    hash.update(&payload);
    let mut changed = MAGIC.to_vec();
    changed.extend_from_slice(&u32::try_from(payload.len())?.to_be_bytes());
    changed.extend_from_slice(&payload);
    changed.extend_from_slice(&hash.finalize());
    assert_eq!(changed.len(), original.len());
    assert!(changed != original);
    assert_eq!(read_snapshot::<u64>(&changed, OWNER)?.value, 5);
    std::fs::write(&path, &changed)?;
    assert_eq!(store.load(OWNER), Err(E::Unavailable));
    std::fs::write(&path, original)?;
    assert_eq!(store.load(OWNER), Err(E::Unavailable));
    Ok(())
}

#[test]
fn clock_noop_still_checks_path_identity_links_permissions_and_length() -> TestResult {
    enum Fault {
        Replace,
        Hardlink,
        Mode,
        Truncate,
        Unlink,
    }
    for fault in [
        Fault::Replace,
        Fault::Hardlink,
        Fault::Mode,
        Fault::Truncate,
        Fault::Unlink,
    ] {
        let root = directory()?;
        let path = root.path().join(NAME);
        let store =
            ClockStore::create_clock(File::open(root.path())?, OWNER.into(), /*initial*/ 0)?;
        match fault {
            Fault::Replace => {
                let bytes = std::fs::read(&path)?;
                std::fs::rename(&path, root.path().join("old"))?;
                let mut file = OpenOptions::new()
                    .create_new(true)
                    .write(true)
                    .open(&path)?;
                let mode = 0o600;
                file.set_permissions(std::fs::Permissions::from_mode(mode))?;
                file.write_all(&bytes)?;
            }
            Fault::Hardlink => std::fs::hard_link(&path, root.path().join("alias"))?,
            Fault::Mode => {
                let mode = 0o644;
                std::fs::set_permissions(&path, std::fs::Permissions::from_mode(mode))?;
            }
            Fault::Truncate => {
                let length = std::fs::metadata(&path)?.len() - 1;
                OpenOptions::new()
                    .write(true)
                    .open(&path)?
                    .set_len(length)?;
            }
            Fault::Unlink => std::fs::remove_file(&path)?,
        }
        assert_eq!(
            store.compare_and_set(OWNER, /*expected*/ &0, /*next*/ &0),
            Err(E::Unavailable)
        );
        assert_eq!(store.load(OWNER), Err(E::Unavailable));
    }
    Ok(())
}

#[test]
fn failed_actual_write_does_not_advance_verified_clock_bytes() -> TestResult {
    let root = directory()?;
    let path = root.path().join(NAME);
    let store =
        ClockStore::create_clock(File::open(root.path())?, OWNER.into(), /*initial*/ 0)?;
    let original = std::fs::read(&path)?;
    {
        // Force a real write error on the same regular file after read checks.
        let mut inner = store.inner.lock().unwrap();
        inner.file = File::open(&path)?;
        inner.file.try_lock()?;
    }
    assert_eq!(
        store.compare_and_set(OWNER, /*expected*/ &0, /*next*/ &1),
        Err(E::Unavailable)
    );
    {
        let inner = store.inner.lock().unwrap();
        assert!(inner.poisoned);
        assert_eq!(
            (&inner.clock_bytes, inner.snapshot.value),
            (&Some(original.clone()), 0)
        );
    }
    assert_eq!(std::fs::read(&path)?, original);
    assert_eq!(store.load(OWNER), Err(E::Unavailable));
    drop(store);
    assert_eq!(
        ClockStore::open_clock(File::open(root.path())?, OWNER.into())?.load(OWNER)?,
        0
    );
    Ok(())
}

#[derive(Clone, Debug)]
struct SharedValue(Arc<AtomicU64>);
impl PartialEq for SharedValue {
    fn eq(&self, other: &Self) -> bool {
        self.0.load(Ordering::SeqCst) == other.0.load(Ordering::SeqCst)
    }
}
impl Eq for SharedValue {}
impl Serialize for SharedValue {
    fn serialize<S: Serializer>(&self, serializer: S) -> Result<S::Ok, S::Error> {
        serializer.serialize_u64(self.0.load(Ordering::SeqCst))
    }
}
impl<'de> Deserialize<'de> for SharedValue {
    fn deserialize<D: Deserializer<'de>>(deserializer: D) -> Result<Self, D::Error> {
        Ok(Self(Arc::new(AtomicU64::new(u64::deserialize(
            deserializer,
        )?))))
    }
}

#[test]
fn generic_frontier_still_rejects_mutation_through_a_shared_clone() -> TestResult {
    let root = directory()?;
    let initial = 7;
    let store = FileAuthorityFrontierStoreV1::create(
        File::open(root.path())?,
        OWNER.into(),
        SharedValue(Arc::new(AtomicU64::new(initial))),
    )?;
    let loaded = store.load(OWNER)?;
    let unacknowledged = 9;
    loaded.0.store(unacknowledged, Ordering::SeqCst);
    assert_eq!(store.load(OWNER), Err(E::Unavailable));
    assert!(store.inner.lock().unwrap().clock_bytes.is_none());
    Ok(())
}

thread_local! { static REJECT_OLD_VALUE: Cell<bool> = const { Cell::new(/*value*/ false) }; }
#[derive(Clone, Debug, Eq, PartialEq, Serialize)]
struct StatefulValue(u64);
impl<'de> Deserialize<'de> for StatefulValue {
    fn deserialize<D: Deserializer<'de>>(deserializer: D) -> Result<Self, D::Error> {
        let value = u64::deserialize(deserializer)?;
        if value == 1 && REJECT_OLD_VALUE.get() {
            return Err(serde::de::Error::custom("old historical value refused"));
        }
        Ok(Self(value))
    }
}

#[test]
fn generic_frontier_still_deserializes_old_frames_not_only_the_tail() -> TestResult {
    let root = directory()?;
    let first = 1;
    let second = 2;
    let initial = StatefulValue(first);
    let next = StatefulValue(second);
    let store = FileAuthorityFrontierStoreV1::create(
        File::open(root.path())?,
        OWNER.into(),
        initial.clone(),
    )?;
    store.compare_and_set(OWNER, &initial, &next)?;
    REJECT_OLD_VALUE.set(/*value*/ true);
    let result = store.load(OWNER);
    REJECT_OLD_VALUE.set(/*value*/ false);
    assert_eq!(result, Err(E::Invalid));
    assert_eq!(store.load(OWNER), Err(E::Unavailable));
    Ok(())
}
