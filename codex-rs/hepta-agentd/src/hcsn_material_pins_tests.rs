//! Real local file boundaries with synthetic public pins; no Cell or authority.

use std::error::Error;
use std::fs::OpenOptions;
use std::os::unix::fs::OpenOptionsExt;
use std::os::unix::fs::PermissionsExt;

use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use std::assert_eq;

use super::*;
use crate::HcsnPenPhaseProfileV1;

type TestResult = Result<(), Box<dyn Error>>;

struct Fixture {
    _directory: tempfile::TempDir,
    pins: PathBuf,
    cell: PathBuf,
    restored: PathBuf,
    artifacts: PathBuf,
}

impl Fixture {
    fn new() -> Result<Self, Box<dyn Error>> {
        let directory = tempfile::Builder::new().prefix("hcsn-pins-").tempdir()?;
        let root = directory.path().canonicalize()?;
        let pins = root.join("independent-pins");
        let cell = root.join("cell-owner");
        let restored = root.join("restored-payloads");
        let artifacts = root.join("artifact-owner");
        for path in [&pins, &cell, &restored, &artifacts] {
            fs::create_dir(path)?;
            fs::set_permissions(path, fs::Permissions::from_mode(/*mode*/ 0o700))?;
        }
        Ok(Self {
            _directory: directory,
            pins,
            cell,
            restored,
            artifacts,
        })
    }

    fn namespaces(&self) -> HcsnMaterialPinNamespacesV1<'_> {
        HcsnMaterialPinNamespacesV1 {
            pins_root: &self.pins,
            cell_owner_root: &self.cell,
            restored_payload_root: &self.restored,
            artifact_owner_root: &self.artifacts,
        }
    }

    fn write_original(&self, bytes: &[u8]) -> io::Result<()> {
        let mut file = OpenOptions::new()
            .write(true)
            .create_new(true)
            .mode(/*mode*/ 0o600)
            .open(self.pins.join(NAME))?;
        file.write_all(bytes)?;
        file.sync_all()
    }
}

fn binding() -> Result<HcsnCellMaterialBindingV1, Box<dyn Error>> {
    let pin = |label: &str| Digest32::of_bytes(label.as_bytes());
    Ok(HcsnCellMaterialBindingV1 {
        version: [7; 64],
        store_id: pin("synthetic material store"),
        operation: pin("original operation"),
        contract: pin("original duty contract"),
        catalog_generation: 2,
        catalog_commitment: pin("independent original floor"),
        artifact_id: StableId::new("synthetic-material")?,
        generation: Generation::new(3)?,
        manifest_digest: pin("original manifest"),
        payload_digest: pin("original payload"),
        normalization_digest: pin("original normalization"),
        profile: HcsnPenPhaseProfileV1::native_scalar(),
    })
}

#[test]
fn durable_material_pins_reopen_after_original_source_namespaces_are_lost() -> TestResult {
    let fixture = Fixture::new()?;
    let expected = binding()?;
    let record = HcsnCellMaterialPinRecordV1::prepare(expected.clone())?;
    let independently_retained = record.digest();
    record.persist_new(fixture.namespaces())?;
    drop(record);
    fs::remove_dir(&fixture.cell)?;
    fs::remove_dir(&fixture.restored)?;
    fs::remove_dir(&fixture.artifacts)?;
    let reopened =
        HcsnCellMaterialPinRecordV1::read_existing(&fixture.pins, independently_retained)?;
    assert_eq!(reopened.binding(), &expected);
    assert_eq!(reopened.digest(), independently_retained);
    Ok(())
}

#[test]
fn durable_material_pins_refuse_absence_wrong_digest_and_partial_record_without_repair()
-> TestResult {
    let fixture = Fixture::new()?;
    let record = HcsnCellMaterialPinRecordV1::prepare(binding()?)?;
    assert!(HcsnCellMaterialPinRecordV1::read_existing(&fixture.pins, record.digest()).is_err());
    assert!(!fixture.pins.join(NAME).exists());
    let partial = &record.bytes[..record.bytes.len() / 2];
    fixture.write_original(partial)?;
    assert!(HcsnCellMaterialPinRecordV1::read_existing(&fixture.pins, record.digest()).is_err());
    assert!(record.persist_new(fixture.namespaces()).is_err());
    assert_eq!(fs::read(fixture.pins.join(NAME))?, partial);
    let fixture = Fixture::new()?;
    record.persist_new(fixture.namespaces())?;
    assert!(
        HcsnCellMaterialPinRecordV1::read_existing(
            &fixture.pins,
            Digest32::of_bytes(b"different independent pin"),
        )
        .is_err()
    );
    assert_eq!(fs::read(fixture.pins.join(NAME))?, record.bytes);
    Ok(())
}

#[test]
fn durable_material_pins_refuse_overlapping_namespaces_before_create() -> TestResult {
    let fixture = Fixture::new()?;
    let record = HcsnCellMaterialPinRecordV1::prepare(binding()?)?;
    for source in [&fixture.cell, &fixture.restored, &fixture.artifacts] {
        let mut namespaces = fixture.namespaces();
        namespaces.pins_root = source;
        assert!(record.persist_new(namespaces).is_err());
        assert!(!source.join(NAME).exists());
    }
    let mut namespaces = fixture.namespaces();
    namespaces.pins_root = fixture._directory.path();
    assert!(record.persist_new(namespaces).is_err());
    assert!(!fixture._directory.path().join(NAME).exists());
    Ok(())
}

#[test]
fn durable_material_pins_refuse_oversize_before_read_and_noncanonical_wire() -> TestResult {
    let fixture = Fixture::new()?;
    fixture.write_original(b"x")?;
    OpenOptions::new()
        .write(true)
        .open(fixture.pins.join(NAME))?
        .set_len((MAX_RECORD_BYTES + 1) as u64)?;
    assert!(matches!(
        HcsnCellMaterialPinRecordV1::read_existing(
            &fixture.pins,
            Digest32::of_bytes(b"bounded pin"),
        ),
        Err(HcsnMaterialPinsErrorV1::Invalid("material pin record size"))
    ));
    let original = HcsnCellMaterialPinRecordV1::prepare(binding()?)?;
    let value: serde_json::Value = serde_json::from_slice(&original.bytes)?;
    let mut schema = value.clone();
    schema["schema"] = serde_json::json!("unsupported.schema.v2");
    let mut unknown = value.clone();
    unknown["grant"] = serde_json::json!(true);
    let mut nonascii = value.clone();
    nonascii["version"] = serde_json::json!(format!("{}é{}", "a".repeat(63), "a".repeat(63)));
    for changed in [schema, unknown, nonascii, value] {
        let fixture = Fixture::new()?;
        let bytes = serde_json::to_vec_pretty(&changed)?;
        fixture.write_original(&bytes)?;
        assert!(
            HcsnCellMaterialPinRecordV1::read_existing(&fixture.pins, Digest32::of_bytes(&bytes))
                .is_err()
        );
    }
    Ok(())
}

#[test]
fn durable_material_pins_refuse_shared_or_linked_files_and_busy_writer() -> TestResult {
    let fixture = Fixture::new()?;
    let record = HcsnCellMaterialPinRecordV1::prepare(binding()?)?;
    record.persist_new(fixture.namespaces())?;
    let path = fixture.pins.join(NAME);
    fs::set_permissions(&path, fs::Permissions::from_mode(/*mode*/ 0o644))?;
    assert!(HcsnCellMaterialPinRecordV1::read_existing(&fixture.pins, record.digest()).is_err());
    fs::set_permissions(&path, fs::Permissions::from_mode(/*mode*/ 0o600))?;
    let alias = fixture.pins.join("second-link");
    fs::hard_link(&path, &alias)?;
    assert!(HcsnCellMaterialPinRecordV1::read_existing(&fixture.pins, record.digest()).is_err());
    fs::remove_file(&alias)?;
    let writer = OpenOptions::new().read(true).write(true).open(&path)?;
    lock(&writer, RecordLock::Exclusive)?;
    assert!(matches!(
        HcsnCellMaterialPinRecordV1::read_existing(&fixture.pins, record.digest()),
        Err(HcsnMaterialPinsErrorV1::Io(error)) if error.kind() == io::ErrorKind::WouldBlock
    ));
    drop(writer);
    fs::rename(&path, &alias)?;
    std::os::unix::fs::symlink(&alias, &path)?;
    assert!(HcsnCellMaterialPinRecordV1::read_existing(&fixture.pins, record.digest()).is_err());
    Ok(())
}

#[test]
fn durable_material_pins_refuse_replaced_or_shared_root() -> TestResult {
    let fixture = Fixture::new()?;
    let root = PrivateRoot::open(&fixture.pins)?;
    let moved = fixture.pins.with_extension("original");
    fs::rename(&fixture.pins, &moved)?;
    fs::create_dir(&fixture.pins)?;
    fs::set_permissions(&fixture.pins, fs::Permissions::from_mode(/*mode*/ 0o700))?;
    assert!(root.check().is_err());
    fs::set_permissions(&fixture.pins, fs::Permissions::from_mode(/*mode*/ 0o755))?;
    assert!(PrivateRoot::open(&fixture.pins).is_err());
    Ok(())
}
