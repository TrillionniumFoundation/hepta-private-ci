use super::MAX_CURATED_ZIP_ENTRIES;
use super::MAX_CURATED_ZIP_ENTRY_BYTES;
use super::extract_zipball_to_dir;
#[cfg(unix)]
use super::safe_zip_file_mode;
use super::supported_zip_entry_type;
use pretty_assertions::assert_eq;
use std::io::Cursor;
use std::io::Write;
use tempfile::tempdir;
use zip::CompressionMethod;
use zip::ZipWriter;
use zip::write::SimpleFileOptions;

#[test]
fn curated_zip_modes_strip_privilege_bits_and_refuse_non_regular_files() {
    for mode in [0o104755, 0o100644, 0o100777, 0o100666] {
        assert!(supported_zip_entry_type(
            Some(mode),
            /*is_directory*/ false,
        ));
    }
    assert!(supported_zip_entry_type(
        /*unix_mode*/ None, /*is_directory*/ false,
    ));
    for mode in [0o120777, 0o060666] {
        assert!(!supported_zip_entry_type(
            Some(mode),
            /*is_directory*/ false,
        ));
    }
    #[cfg(unix)]
    for (mode, expected) in [
        (0o104755, 0o755),
        (0o100644, 0o644),
        (0o100777, 0o755),
        (0o100666, 0o644),
    ] {
        assert_eq!(safe_zip_file_mode(mode), expected);
    }
}

#[test]
fn curated_zip_rejects_duplicate_entry_without_overwriting_first_file() {
    let cursor = Cursor::new(Vec::new());
    let mut writer = ZipWriter::new(cursor);
    let options = SimpleFileOptions::default().compression_method(CompressionMethod::Stored);
    writer.start_file("root/manifest.json", options).unwrap();
    writer.write_all(b"original").unwrap();
    let duplicate_rejected = match writer.start_file("root/manifest.json", options) {
        Ok(()) => {
            writer.write_all(b"replacement").unwrap();
            false
        }
        Err(zip::result::ZipError::InvalidArchive(message))
            if message.starts_with("Duplicate filename") =>
        {
            true
        }
        Err(error) => panic!("unexpected duplicate ZIP admission result: {error}"),
    };
    // A duplicate-rejecting writer may be poisoned. Rebuild the original
    // archive independently before checking normal single-entry extraction.
    let zip = if duplicate_rejected {
        let mut clean_writer = ZipWriter::new(Cursor::new(Vec::new()));
        clean_writer
            .start_file("root/manifest.json", options)
            .unwrap();
        clean_writer.write_all(b"original").unwrap();
        clean_writer.finish().unwrap().into_inner()
    } else {
        writer.finish().unwrap().into_inner()
    };
    let dir = tempdir().unwrap();
    let extracted = extract_zipball_to_dir(&zip, dir.path());
    if duplicate_rejected {
        extracted.expect("single-entry archive must extract");
        assert_eq!(
            std::fs::read(dir.path().join("manifest.json")).unwrap(),
            b"original",
        );
    } else {
        assert!(
            extracted.is_err(),
            "extraction must reject duplicate ZIP names"
        );
        // The current duplicate-name preflight rejects the whole archive
        // before any payload is written.
        assert!(!dir.path().join("manifest.json").exists());
    }
}

#[test]
fn curated_zip_rejects_excess_entries_before_writing_payloads() {
    let mut writer = ZipWriter::new(Cursor::new(Vec::new()));
    let options = SimpleFileOptions::default().compression_method(CompressionMethod::Stored);
    for index in 0..=MAX_CURATED_ZIP_ENTRIES {
        writer
            .start_file(format!("root/entry-{index}"), options)
            .expect("start distinct ZIP entry");
    }
    let bytes = writer.finish().expect("finish many-entry ZIP").into_inner();
    let dir = tempdir().expect("extraction directory");

    let error = extract_zipball_to_dir(&bytes, dir.path()).expect_err("reject entry count");
    assert!(error.contains("entry limit"), "{error}");
    assert_eq!(
        std::fs::read_dir(dir.path())
            .expect("read destination")
            .count(),
        0,
    );
}

#[test]
fn curated_zip_rejects_excess_declared_size_before_creating_file() {
    let mut writer = ZipWriter::new(Cursor::new(Vec::new()));
    let options = SimpleFileOptions::default().compression_method(CompressionMethod::Stored);
    writer
        .start_file("root/manifest.json", options)
        .expect("start file");
    writer.write_all(b"x").expect("write fixture");
    let mut bytes = writer.finish().expect("finish fixture").into_inner();
    let central = bytes
        .windows(/*size*/ 4)
        .position(|signature| signature == b"PK\x01\x02")
        .expect("central directory");
    let declared = u32::try_from(MAX_CURATED_ZIP_ENTRY_BYTES + 1)
        .expect("limit fits ordinary ZIP metadata")
        .to_le_bytes();
    bytes[22..26].copy_from_slice(&declared);
    bytes[central + 24..central + 28].copy_from_slice(&declared);
    let dir = tempdir().expect("extraction directory");

    let error = extract_zipball_to_dir(&bytes, dir.path()).expect_err("reject declared size");
    assert!(error.contains("expanded size limit"), "{error}");
    assert!(!dir.path().join("manifest.json").exists());
}
