use super::parent;
use super::write_file;
use pretty_assertions::assert_eq;
use rustix::fs::Mode;
use rustix::fs::OFlags;
use rustix::fs::openat;
use std::collections::BTreeMap;
use std::fs;
use std::io;
use std::io::Write;
use std::os::unix::fs::PermissionsExt;
use std::os::unix::fs::symlink;
use std::os::unix::net::UnixListener;
use std::path::Path;
use std::path::PathBuf;
use tempfile::TempDir;

#[derive(Debug, PartialEq, Eq)]
struct ErrorObservation {
    kind: io::ErrorKind,
    raw: Option<i32>,
    display: String,
}

impl From<io::Error> for ErrorObservation {
    fn from(error: io::Error) -> Self {
        Self {
            kind: error.kind(),
            raw: error.raw_os_error(),
            display: error.to_string(),
        }
    }
}

// Frozen write body from eadf17397af1df60f180aaf39861f0b8e6d78c98,
// unix.rs Git blob 23a7fcc83a1e2e3daf1586b7d11f690c1d7faab6.
// The unchanged path walker is shared; the old final Rust write_all is independent.
async fn original_write_file(path: PathBuf, contents: Vec<u8>) -> io::Result<()> {
    tokio::task::spawn_blocking(move || {
        let (parent, leaf) = parent(&path)?;
        let file = openat(
            &parent,
            leaf,
            OFlags::WRONLY | OFlags::CREATE | OFlags::NOFOLLOW | OFlags::NONBLOCK | OFlags::CLOEXEC,
            Mode::from_raw_mode(0o666),
        )
        .map_err(io::Error::from)?;
        let mut file = fs::File::from(file);
        if !file.metadata()?.is_file() {
            return Err(io::Error::new(
                io::ErrorKind::InvalidInput,
                "path is not a regular file",
            ));
        }
        file.set_len(0)?;
        file.write_all(&contents)
    })
    .await
    .map_err(|error| io::Error::other(format!("filesystem task failed: {error}")))?
}

#[derive(Clone, Copy, Debug)]
enum Layout {
    New,
    Existing,
    MissingParent,
    RegularParent,
    Directory,
    LeafLink,
    ParentLink,
    Socket,
    Relative,
    ParentComponent,
}

fn prepare(root: &Path, layout: Layout) -> io::Result<PathBuf> {
    let leaf = root.join("leaf");
    match layout {
        Layout::New => Ok(leaf),
        Layout::Existing => {
            fs::write(&leaf, b"old contents that must be truncated")?;
            fs::set_permissions(&leaf, fs::Permissions::from_mode(0o640))?;
            Ok(leaf)
        }
        Layout::MissingParent => Ok(root.join("absent/leaf")),
        Layout::RegularParent => {
            fs::write(root.join("parent"), b"parent must remain intact")?;
            Ok(root.join("parent/leaf"))
        }
        Layout::Directory => {
            fs::create_dir(&leaf)?;
            Ok(leaf)
        }
        Layout::LeafLink => {
            fs::write(root.join("target"), b"symlink target must remain intact")?;
            symlink("target", &leaf)?;
            Ok(leaf)
        }
        Layout::ParentLink => {
            fs::create_dir(root.join("target"))?;
            fs::write(
                root.join("target/leaf"),
                b"ancestor target must remain intact",
            )?;
            symlink("target", root.join("parent"))?;
            Ok(root.join("parent/leaf"))
        }
        Layout::Socket => {
            drop(UnixListener::bind(&leaf)?);
            Ok(leaf)
        }
        Layout::Relative => Ok(PathBuf::from("fd-consumer-relative-must-be-refused")),
        Layout::ParentComponent => Ok(root.join("missing/../leaf")),
    }
}

fn files(root: &Path, at: &Path) -> io::Result<BTreeMap<PathBuf, (Vec<u8>, u32)>> {
    let mut result = BTreeMap::new();
    for entry in fs::read_dir(at)? {
        let entry = entry?;
        let path = entry.path();
        let metadata = fs::symlink_metadata(&path)?;
        if metadata.is_dir() {
            result.extend(files(root, &path)?);
        } else if metadata.is_file() {
            result.insert(
                path.strip_prefix(root)
                    .map_err(io::Error::other)?
                    .to_path_buf(),
                (fs::read(&path)?, metadata.permissions().mode()),
            );
        }
    }
    Ok(result)
}

fn live_descriptors(root: &Path) -> io::Result<Vec<PathBuf>> {
    let mut descriptors = Vec::new();
    for entry in fs::read_dir("/proc/self/fd")? {
        if let Ok(target) = fs::read_link(entry?.path())
            && target.starts_with(root)
        {
            descriptors.push(
                target
                    .strip_prefix(root)
                    .map_err(io::Error::other)?
                    .to_path_buf(),
            );
        }
    }
    descriptors.sort();
    Ok(descriptors)
}

#[tokio::test]
async fn no_follow_write_preserves_original_bytes_errors_permissions_and_close()
-> anyhow::Result<()> {
    for layout in [
        Layout::New,
        Layout::Existing,
        Layout::MissingParent,
        Layout::RegularParent,
        Layout::Directory,
        Layout::LeafLink,
        Layout::ParentLink,
        Layout::Socket,
        Layout::Relative,
        Layout::ParentComponent,
    ] {
        for length in [0, 1, 65_535, 65_536, 65_537, 131_083] {
            let reference = TempDir::new()?;
            let current = TempDir::new()?;
            let old_path = prepare(reference.path(), layout)?;
            let new_path = prepare(current.path(), layout)?;
            let payload: Vec<u8> = (0..length).map(|index| (index % 256) as u8).collect();
            let expected = original_write_file(old_path, payload.clone())
                .await
                .map_err(ErrorObservation::from);
            let actual = write_file(new_path, payload)
                .await
                .map_err(ErrorObservation::from);
            assert_eq!(
                (
                    actual,
                    files(current.path(), current.path())?,
                    live_descriptors(current.path())?
                ),
                (
                    expected,
                    files(reference.path(), reference.path())?,
                    Vec::<PathBuf>::new()
                ),
                "{layout:?}, {length} bytes"
            );
        }
    }
    Ok(())
}

#[tokio::test]
async fn no_follow_write_refuses_device_before_truncation() -> anyhow::Result<()> {
    let expected = original_write_file(PathBuf::from("/dev/null"), b"input".to_vec())
        .await
        .map_err(ErrorObservation::from);
    let actual = write_file(PathBuf::from("/dev/null"), b"input".to_vec())
        .await
        .map_err(ErrorObservation::from);
    assert_eq!(actual, expected);
    assert_eq!(
        actual,
        Err(ErrorObservation {
            kind: io::ErrorKind::InvalidInput,
            raw: None,
            display: "path is not a regular file".to_owned(),
        })
    );
    Ok(())
}
