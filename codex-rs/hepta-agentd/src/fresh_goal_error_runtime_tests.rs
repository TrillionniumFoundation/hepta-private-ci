//! Small real-FD mechanisms. These do not claim a native executable, Dataset,
//! runtime authorization or training attempt for the temporary file fixtures.
use super::*;
use pretty_assertions::assert_eq;

#[test]
fn capture_hashes_retained_fd_after_declared_path_replacement() -> Result<()> {
    let directory=tempfile::tempdir()?;let path=directory.path().join("declared-image");
    let held=directory.path().join("retained-image");
    let original=b"the actually opened original file bytes";
    std::fs::write(&path,original)?;let file=File::open(&path)?;
    std::fs::rename(&path,&held)?;
    std::fs::write(&path,b"replacement path bytes are not the captured image")?;
    let image=OpenedImage::capture(file)?;
    assert_eq!(image.digest,Digest32::of_bytes(original));
    image.require_unchanged()?;
    assert_ne!(image.digest,Digest32::of_bytes(&std::fs::read(&path)?));
    Ok(())
}

#[test]
fn retained_fd_recheck_rejects_in_place_change_without_rehashing() -> Result<()> {
    let directory=tempfile::tempdir()?;let path=directory.path().join("image");
    std::fs::write(&path,b"original bounded bytes")?;
    let image=OpenedImage::capture(File::open(&path)?)?;
    image.require_unchanged()?;
    std::fs::write(&path,b"the same inode now has different complete bytes and size")?;
    assert_eq!(image.require_unchanged().unwrap_err().to_string(),"original opened native executable changed after capture");
    Ok(())
}
