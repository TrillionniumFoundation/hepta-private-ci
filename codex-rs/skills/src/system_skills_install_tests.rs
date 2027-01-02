use super::SKILLS_DIR_NAME;
use super::SYSTEM_SKILLS_DIR;
use super::SYSTEM_SKILLS_LOCK_FILENAME;
use super::SYSTEM_SKILLS_MARKER_FILENAME;
use super::SystemSkillsError;
use super::embedded_system_skills_fingerprint;
use super::install_system_skills;
use super::system_cache_root_dir;
use super::write_embedded_dir;
use codex_utils_absolute_path::AbsolutePathBuf;
use pretty_assertions::assert_eq;
use std::collections::BTreeMap;
use std::fs;
use std::path::Path;
use std::path::PathBuf;
use std::sync::Mutex;
use std::sync::OnceLock;
use std::sync::mpsc;
use std::time::Duration;
use std::time::SystemTime;
use std::time::UNIX_EPOCH;

type Contention = Mutex<Option<(AbsolutePathBuf, mpsc::Sender<()>)>>;

static CONTENTION: OnceLock<Contention> = OnceLock::new();

pub(super) fn notify_lock_contention(codex_home: &AbsolutePathBuf) {
    let Some(observer) = CONTENTION.get() else {
        return;
    };
    let mut observer = observer.lock().unwrap_or_else(std::sync::PoisonError::into_inner);
    if observer
        .as_ref()
        .is_some_and(|(home, _)| home == codex_home)
        && let Some((_, sender)) = observer.take()
    {
        let _ = sender.send(());
    }
}

struct ContentionObserver;

impl ContentionObserver {
    fn register(home: &AbsolutePathBuf) -> (Self, mpsc::Receiver<()>) {
        let (sender, receiver) = mpsc::channel();
        let mut observer = CONTENTION
            .get_or_init(|| Mutex::new(None))
            .lock()
            .unwrap_or_else(std::sync::PoisonError::into_inner);
        assert!(observer.is_none());
        *observer = Some((home.clone(), sender));
        (Self, receiver)
    }
}

impl Drop for ContentionObserver {
    fn drop(&mut self) {
        *CONTENTION
            .get()
            .expect("registered observer")
            .lock()
            .unwrap_or_else(std::sync::PoisonError::into_inner) = None;
    }
}

struct Fixture {
    home: AbsolutePathBuf,
}

impl Fixture {
    fn new() -> Self {
        let pid = std::process::id();
        let thread = std::thread::current().id();
        let timestamp = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .expect("system clock")
            .as_nanos();
        let path = std::env::temp_dir()
            .join(format!("codex-skills-install-{pid}-{thread:?}-{timestamp}"));
        fs::create_dir(&path).expect("create exclusive fixture");
        let home = AbsolutePathBuf::from_absolute_path(path).expect("absolute fixture");
        Self { home }
    }

    fn lock_path(&self) -> AbsolutePathBuf {
        self.home
            .join(SKILLS_DIR_NAME)
            .join(SYSTEM_SKILLS_LOCK_FILENAME)
    }
}

impl Drop for Fixture {
    fn drop(&mut self) {
        let _ = fs::remove_dir_all(self.home.as_path());
    }
}

fn read_tree(root: &Path) -> std::io::Result<BTreeMap<PathBuf, Vec<u8>>> {
    let mut files = BTreeMap::new();
    let mut pending = vec![root.to_path_buf()];
    while let Some(directory) = pending.pop() {
        for entry in fs::read_dir(directory)? {
            let entry = entry?;
            if entry.file_type()?.is_dir() {
                pending.push(entry.path());
            } else {
                files.insert(
                    entry.path().strip_prefix(root).expect("fixture child").to_path_buf(),
                    fs::read(entry.path())?,
                );
            }
        }
    }
    Ok(files)
}

#[test]
fn contending_install_rechecks_marker_before_replacing_system_skills() {
    let fixture = Fixture::new();
    fs::create_dir(fixture.home.join(SKILLS_DIR_NAME).as_path()).expect("skills root");
    let held_lock = fs::File::options()
        .read(true)
        .write(true)
        .create_new(true)
        .open(fixture.lock_path().as_path())
        .expect("create install lock");
    held_lock.lock().expect("hold install lock");
    let (_observer, waiting) = ContentionObserver::register(&fixture.home);
    let worker_home = fixture.home.clone();
    let worker = std::thread::spawn(move || install_system_skills(&worker_home));
    let dest = system_cache_root_dir(&fixture.home);

    let published = (|| -> Result<_, Box<dyn std::error::Error>> {
        waiting.recv_timeout(Duration::from_secs(/*secs*/ 10))?;
        // The other handle has already observed WouldBlock after its first marker miss.
        write_embedded_dir(&SYSTEM_SKILLS_DIR, &dest)?;
        fs::write(
            dest.join(SYSTEM_SKILLS_MARKER_FILENAME).as_path(),
            format!("{}\n", embedded_system_skills_fingerprint()),
        )?;
        fs::write(dest.join("preserve-after-marker").as_path(), b"second writer must skip")?;
        Ok(read_tree(dest.as_path())?)
    })();
    // Release before asserting, so a failed setup cannot strand the worker at lock().
    drop(held_lock);
    let result = worker.join().expect("installer thread");
    let expected = published.expect("publish while worker waits");
    result.expect("waiting installation");
    assert_eq!(read_tree(dest.as_path()).expect("complete tree"), expected);
}

#[test]
fn lock_open_failure_preserves_existing_system_tree() {
    let fixture = Fixture::new();
    let dest = system_cache_root_dir(&fixture.home);
    fs::create_dir_all(dest.as_path()).expect("old system tree");
    fs::write(dest.join("old-only").as_path(), b"previous cache").expect("old file");
    fs::create_dir(fixture.lock_path().as_path()).expect("lock path is a directory");
    let expected = read_tree(dest.as_path()).expect("before tree");

    let error = install_system_skills(&fixture.home).expect_err("lock path must fail");
    let SystemSkillsError::Io { action, source: _ } = error;
    assert_eq!(action, "open system skills install lock");
    assert_eq!(read_tree(dest.as_path()).expect("after tree"), expected);
}

#[test]
fn failed_replacement_releases_the_install_lock() {
    let fixture = Fixture::new();
    fs::create_dir(fixture.home.join(SKILLS_DIR_NAME).as_path()).expect("skills root");
    let dest = system_cache_root_dir(&fixture.home);
    fs::write(dest.as_path(), b"not a directory").expect("invalid old tree");

    let error = install_system_skills(&fixture.home).expect_err("replacement must fail");
    let SystemSkillsError::Io { action, source: _ } = error;
    assert_eq!(action, "remove existing system skills dir");
    let observer = fs::File::options()
        .read(true)
        .write(true)
        .open(fixture.lock_path().as_path())
        .expect("persisted install lock");
    observer.try_lock().expect("failed installer released its handle");
    assert_eq!(fs::read(dest.as_path()).expect("old file"), b"not a directory");
}
