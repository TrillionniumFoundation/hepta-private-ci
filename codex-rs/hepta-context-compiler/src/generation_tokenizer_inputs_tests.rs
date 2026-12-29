//! Actual Linux descriptors exercise replacement windows and nonregular paths.
use super::*;
use pretty_assertions::assert_eq;
use rustix::fs::Mode;
use rustix::fs::mkfifoat;
use std::os::unix::fs::DirBuilderExt;
use std::os::unix::fs::symlink;
use std::sync::atomic::AtomicU64;

static NEXT_DIRECTORY: AtomicU64 = AtomicU64::new(0);

struct Fixture(PathBuf);

impl Fixture {
    fn new() -> Self {
        for _ in 0..64 {
            let serial = NEXT_DIRECTORY.fetch_add(/*val*/ 1, Ordering::Relaxed);
            let path = std::env::temp_dir().join(format!(
                "hepta-generation-inputs-{}-{serial}",
                std::process::id()
            ));
            match std::fs::DirBuilder::new()
                .mode(/*mode*/ 0o700)
                .create(&path)
            {
                Ok(()) => {
                    return Self(
                        path.canonicalize()
                            .unwrap_or_else(|error| panic!("actual private directory: {error:?}")),
                    );
                }
                Err(error) if error.kind() == std::io::ErrorKind::AlreadyExists => {}
                Err(error) => panic!("private descriptor fixture directory: {error}"),
            }
        }
        panic!("no independent descriptor fixture directory available");
    }

    fn file(&self, name: &str, bytes: &[u8]) -> PathBuf {
        let path = self.0.join(name);
        std::fs::write(&path, bytes)
            .unwrap_or_else(|error| panic!("private regular input: {error:?}"));
        path
    }

    fn fifo(&self, name: &str) -> PathBuf {
        let directory = std::fs::File::open(&self.0)
            .unwrap_or_else(|error| panic!("actual directory descriptor: {error:?}"));
        mkfifoat(&directory, name, Mode::RUSR | Mode::WUSR)
            .unwrap_or_else(|error| panic!("actual Linux FIFO: {error:?}"));
        self.0.join(name)
    }
}

impl Drop for Fixture {
    fn drop(&mut self) {
        let _ = std::fs::remove_dir_all(&self.0);
    }
}

#[test]
fn generation_inputs_read_all_regular_bytes_and_preserve_the_original_cap() {
    let fixture = Fixture::new();
    let bytes = (0..65_553)
        .map(|value| (value % 251) as u8)
        .collect::<Vec<_>>();
    let path = fixture.file("regular", &bytes);
    let expected = Digest32::of_bytes(&bytes);
    let pinned = read_pinned(
        &path,
        bytes.len() as u64,
        expected,
        Instant::now() + Duration::from_secs(1),
        None,
    )
    .expect("all bounded descriptor bytes");
    assert_eq!(pinned.bytes, bytes);
    verify_host_inputs(&[pinned.pin], Instant::now() + Duration::from_secs(1), None)
        .expect("same complete physical input");
    assert!(
        read_pinned(
            &path,
            bytes.len() as u64 - 1,
            expected,
            Instant::now() + Duration::from_secs(1),
            None
        )
        .is_err()
    );
}

#[test]
fn generation_inputs_refuse_existing_fifo_directory_and_symlink() {
    let fixture = Fixture::new();
    let regular = fixture.file("regular", b"original regular bytes");
    let fifo = fixture.fifo("fifo");
    let link = fixture.0.join("symlink");
    symlink(&regular, &link).expect("actual symlink");
    let expected = Digest32::of_bytes(b"original regular bytes");
    for path in [&fifo, &fixture.0, &link] {
        let started = Instant::now();
        assert!(read_pinned(path, 1024, expected, started + Duration::from_secs(1), None).is_err());
        assert!(started.elapsed() < Duration::from_secs(1));
    }
}

#[test]
fn generation_inputs_fifo_replacement_after_lstat_never_waits_for_a_writer() {
    let fixture = Fixture::new();
    let path = fixture.file("input", b"original regular bytes");
    let observed = std::fs::symlink_metadata(&path).expect("actual pre-open observation");
    std::fs::rename(&path, fixture.0.join("retained-original")).expect("retain original inode");
    assert_eq!(fixture.fifo("input"), path);
    let started = Instant::now();
    assert!(
        read_pinned_observed(
            &path,
            1024,
            Digest32::of_bytes(b"original regular bytes"),
            observed,
            started + Duration::from_secs(1),
            None
        )
        .is_err()
    );
    assert!(started.elapsed() < Duration::from_secs(1));
}

#[test]
fn generation_inputs_symlink_replacement_after_lstat_is_not_followed() {
    let fixture = Fixture::new();
    let path = fixture.file("input", b"original regular bytes");
    let observed = std::fs::symlink_metadata(&path).expect("actual pre-open observation");
    let retained = fixture.0.join("retained-original");
    std::fs::rename(&path, &retained).expect("retain original inode");
    symlink(&retained, &path).expect("same-byte symlink replacement");
    assert!(
        read_pinned_observed(
            &path,
            1024,
            Digest32::of_bytes(b"original regular bytes"),
            observed,
            Instant::now() + Duration::from_secs(1),
            None
        )
        .is_err()
    );
}

#[test]
fn generation_inputs_reject_identical_bytes_in_a_replacement_inode() {
    let fixture = Fixture::new();
    let bytes = b"identical content is not an identical owner";
    let path = fixture.file("input", bytes);
    let pinned = read_pinned(
        &path,
        1024,
        Digest32::of_bytes(bytes),
        Instant::now() + Duration::from_secs(1),
        None,
    )
    .expect("original owner");
    std::fs::rename(&path, fixture.0.join("retained-original")).expect("keep old inode alive");
    fixture.file("input", bytes);
    assert!(
        verify_host_inputs(&[pinned.pin], Instant::now() + Duration::from_secs(1), None).is_err()
    );
}

#[test]
fn generation_inputs_apply_the_original_deadline_and_cancellation_before_open() {
    let fixture = Fixture::new();
    let path = fixture.file("input", b"bounded bytes");
    let expected = Digest32::of_bytes(b"bounded bytes");
    assert!(read_pinned(&path, 1024, expected, Instant::now(), None).is_err());
    assert!(
        read_pinned(
            &path,
            1024,
            expected,
            Instant::now() + Duration::from_secs(1),
            Some(&AtomicBool::new(true))
        )
        .is_err()
    );
}
