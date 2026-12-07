use super::super::extract_zipball_to_dir;
use pretty_assertions::assert_eq;
use std::io::Write;
use std::os::unix::fs::PermissionsExt;
use tempfile::tempdir;
use zip::CompressionMethod;
use zip::System;
use zip::ZipArchive;
use zip::ZipWriter;
use zip::write::SimpleFileOptions;

#[test]
fn extract_zipball_masks_special_permission_bits() {
    let cursor = std::io::Cursor::new(Vec::new());
    let mut writer = ZipWriter::new(cursor);
    let entry_mode = 0o107755;
    // unix_permissions() masks special bits before the archive is written.
    let options = SimpleFileOptions::default()
        .compression_method(CompressionMethod::Stored)
        .system(System::Unix)
        .external_attributes(entry_mode << 16);
    writer
        .start_file("root/plugin", options)
        .expect("start executable entry");
    writer.write_all(b"plugin").expect("write plugin");
    let bytes = writer.finish().expect("finish zip").into_inner();
    {
        let mut archive =
            ZipArchive::new(std::io::Cursor::new(&bytes)).expect("read permission fixture");
        let entry = archive
            .by_name("root/plugin")
            .expect("read executable entry");
        // unix_mode() clears special bits on read; inspect the stored central-directory field.
        assert_eq!(
            entry.external_attributes() >> 16,
            entry_mode,
            "fixture must preserve SUID/SGID/sticky bits before extraction"
        );
    }
    let destination = tempdir().expect("destination");

    extract_zipball_to_dir(&bytes, destination.path()).expect("extract archive");
    let extracted = destination.path().join("plugin");
    assert_eq!(
        std::fs::read(&extracted).expect("extracted plugin contents"),
        b"plugin"
    );
    let mode = std::fs::metadata(&extracted)
        .expect("plugin metadata")
        .permissions()
        .mode();
    assert_eq!(mode & 0o7000, 0, "SUID/SGID/sticky bits must be masked");
    assert_eq!(mode & 0o777, 0o755);
}
