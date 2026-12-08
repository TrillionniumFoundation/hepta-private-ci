use std::io::Write;

use pretty_assertions::assert_eq;
use tempfile::tempdir;
use zip::CompressionMethod;
use zip::ZipWriter;
use zip::write::SimpleFileOptions;

use super::extract_zipball_to_dir;

fn zip_file(relative: &str, contents: &[u8]) -> anyhow::Result<Vec<u8>> {
    let mut writer = ZipWriter::new(std::io::Cursor::new(Vec::new()));
    writer.start_file(
        format!("repo-root/{relative}"),
        SimpleFileOptions::default().compression_method(CompressionMethod::Stored),
    )?;
    writer.write_all(contents)?;
    Ok(writer.finish()?.into_inner())
}

#[test]
fn zip_archive_rejects_symlinked_extraction_root() {
    let directory = tempdir().expect("create tempdir");
    let destination = directory.path().join("staging");
    let outside = directory.path().join("outside");
    std::fs::create_dir_all(&outside).expect("create outside");
    std::os::unix::fs::symlink(&outside, &destination).expect("create symlink root");

    let archive = zip_file(".agents/plugins/marketplace.json", b"{}").expect("build ZIP fixture");
    let error = extract_zipball_to_dir(&archive, &destination)
        .expect_err("symlinked extraction root must be rejected");
    assert!(error.contains("symbolic link"), "{error}");
    assert!(!outside.join(".agents").exists());
    assert_eq!(
        std::fs::read_link(&destination).expect("original root symlink"),
        outside
    );
}

#[test]
fn zip_archive_rejects_preexisting_symlink_path() {
    let directory = tempdir().expect("create tempdir");
    let destination = directory.path().join("staging");
    let outside = directory.path().join("outside");
    std::fs::create_dir_all(&destination).expect("create staging");
    std::fs::create_dir_all(&outside).expect("create outside");
    let link = destination.join("plugins");
    std::os::unix::fs::symlink(&outside, &link).expect("create staging symlink");

    let archive =
        zip_file("plugins/untrusted.txt", b"should not escape").expect("build ZIP fixture");
    let error = extract_zipball_to_dir(&archive, &destination)
        .expect_err("symlink ancestor must be rejected");
    assert!(error.contains("not a usable extraction path"), "{error}");
    assert!(!outside.join("untrusted.txt").exists());
    assert_eq!(
        std::fs::read_link(&link).expect("original ancestor symlink"),
        outside
    );
}
