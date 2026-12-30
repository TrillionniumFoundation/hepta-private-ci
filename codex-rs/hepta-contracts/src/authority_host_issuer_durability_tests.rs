//! Key reopening must acknowledge the original retained file and directory.

use super::*;
use pretty_assertions::assert_eq;
use std::sync::Mutex;
use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;
use std::sync::mpsc;

fn open_issuer(
    root: Arc<RootAuthorityDirectory>,
    clock: Arc<dyn AuthorityClock>,
) -> Result<HostFinalUseIssuer, AuthorityTrustError> {
    HostFinalUseIssuer::open(
        root,
        OWNER.into(),
        "retained-key".into(),
        /*authority_epoch*/ 1,
        clock,
    )
}

#[test]
fn visible_key_rename_cannot_be_opened_before_publication_finishes() {
    enum PublicationEvent {
        VisibleRename,
        Completed,
    }

    let directory = tempfile::tempdir().unwrap();
    let root = test_directory(directory.path());
    let reader_root = test_directory(directory.path());
    let clock: Arc<dyn AuthorityClock> = Arc::new(SystemAuthorityClock);
    let (events, observed) = mpsc::channel();
    let entered = events.clone();
    let (resume, released) = mpsc::channel();
    let released = Mutex::new(released);
    *root.before_directory_sync.lock().unwrap() = Some(Arc::new(move || {
        entered
            .send(PublicationEvent::VisibleRename)
            .map_err(std::io::Error::other)?;
        released
            .lock()
            .unwrap()
            .recv_timeout(Duration::from_secs(10))
            .map_err(std::io::Error::other)
    }));
    let writing = root.clone();
    let publisher_clock = clock.clone();
    let publisher = std::thread::spawn(move || {
        let result = HostFinalUseIssuer::initialize(
            writing,
            OWNER.into(),
            "retained-key".into(),
            /*authority_epoch*/ 1,
            publisher_clock,
        )
        .map(|issuer| issuer.trust_key());
        let _ = events.send(PublicationEvent::Completed);
        result
    });
    let reached = matches!(
        observed.recv_timeout(Duration::from_secs(10)),
        Ok(PublicationEvent::VisibleRename)
    );
    let while_pending = reached.then(|| open_issuer(reader_root.clone(), clock.clone()));

    // Always release the controlled publication before asserting its result.
    *root.before_directory_sync.lock().unwrap() = None;
    let _ = resume.send(());
    let published = publisher.join().unwrap();
    assert!(reached, "the real post-rename boundary must be observed");
    assert!(matches!(
        while_pending,
        Some(Err(AuthorityTrustError::Conflict))
    ));
    let published = published.unwrap();
    let reopened = open_issuer(reader_root, clock).unwrap();
    assert_eq!(reopened.trust_key(), published);
}

#[test]
fn failed_key_directory_sync_requires_an_independent_durable_open() {
    let directory = tempfile::tempdir().unwrap();
    let root = test_directory(directory.path());
    let clock: Arc<dyn AuthorityClock> = Arc::new(SystemAuthorityClock);
    *root.before_directory_sync.lock().unwrap() = Some(Arc::new(|| {
        Err(std::io::Error::other(
            "controlled key directory sync failure",
        ))
    }));
    assert!(matches!(
        HostFinalUseIssuer::initialize(
            root.clone(),
            OWNER.into(),
            "retained-key".into(),
            /*authority_epoch*/ 1,
            clock.clone()
        ),
        Err(AuthorityTrustError::Unavailable)
    ));
    let key_path = std::fs::read_dir(directory.path())
        .unwrap()
        .map(|entry| entry.unwrap().path())
        .find(|path| {
            path.file_name()
                .unwrap()
                .to_str()
                .unwrap()
                .starts_with("issuer-v1-")
                && path
                    .extension()
                    .is_some_and(|extension| extension == "json")
        })
        .unwrap();
    let retained = std::fs::read(&key_path).unwrap();
    assert!(matches!(
        open_issuer(root.clone(), clock.clone()),
        Err(AuthorityTrustError::Unavailable)
    ));
    assert_eq!(std::fs::read(&key_path).unwrap(), retained);

    let actual_syncs = Arc::new(AtomicUsize::new(0));
    let observed = actual_syncs.clone();
    *root.before_directory_sync.lock().unwrap() = Some(Arc::new(move || {
        observed.fetch_add(1, Ordering::SeqCst);
        Ok(())
    }));
    let reopened = open_issuer(root.clone(), clock.clone()).unwrap();
    assert_eq!(actual_syncs.load(Ordering::SeqCst), 1);
    assert_eq!(std::fs::read(&key_path).unwrap(), retained);
    let again = open_issuer(root.clone(), clock.clone()).unwrap();
    assert_eq!(actual_syncs.load(Ordering::SeqCst), 2);
    assert_eq!(again.trust_key(), reopened.trust_key());
    assert!(matches!(
        HostFinalUseIssuer::initialize(
            root,
            OWNER.into(),
            "retained-key".into(),
            /*authority_epoch*/ 1,
            clock
        ),
        Err(AuthorityTrustError::Conflict)
    ));
}
