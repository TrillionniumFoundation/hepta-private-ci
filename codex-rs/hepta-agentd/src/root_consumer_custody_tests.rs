//! Actual FinalUse stores and original File locks with controlled scheduling.
//! These same-UID fixtures prove custody and cancellation, not Root admission.

use super::*;
use codex_hepta_contracts::AuthorityClock;
use codex_hepta_contracts::AuthorityTrustError;
use codex_hepta_contracts::FileAuthorityFrontierStoreV1;
use codex_hepta_contracts::FinalUseFrontier;
use codex_hepta_contracts::FinalUseIssuerTrustKey;
use codex_hepta_contracts::FinalUseRevocations;
use codex_hepta_contracts::SystemAuthorityClock;
use ed25519_dalek::SigningKey;
use pretty_assertions::assert_eq;
use std::collections::BTreeSet;
use std::error::Error;
use std::fs::OpenOptions;
use std::os::unix::fs::MetadataExt;
use std::os::unix::fs::OpenOptionsExt;
use std::os::unix::fs::PermissionsExt;
use std::path::Path;
use std::sync::atomic::AtomicBool;
use std::sync::atomic::Ordering;
use std::sync::mpsc;
use std::time::Duration;

struct DropOrderClock {
    contender: File,
    retired: Arc<AtomicBool>,
}
impl AuthorityClock for DropOrderClock {
    fn now_unix_ms(&self) -> Result<u64, AuthorityTrustError> {
        SystemAuthorityClock.now_unix_ms()
    }
}
impl Drop for DropOrderClock {
    fn drop(&mut self) {
        assert!(
            matches!(
                self.contender.try_lock(),
                Err(std::fs::TryLockError::WouldBlock)
            ),
            "the actual FinalUse owner must retire before its original writer File"
        );
        self.retired.store(true, Ordering::Release);
    }
}

fn files() -> Result<(tempfile::TempDir, Arc<File>, File), Box<dyn Error>> {
    let directory = tempfile::Builder::new()
        .permissions(std::fs::Permissions::from_mode(0o700))
        .tempdir()?;
    let path = directory.path().join("original-writer.lock");
    let file = OpenOptions::new()
        .read(true)
        .write(true)
        .create_new(true)
        .mode(0o600)
        .open(&path)?;
    file.try_lock()?;
    let contender = OpenOptions::new().read(true).write(true).open(path)?;
    Ok((directory, Arc::new(file), contender))
}

fn actual_owner(
    root: &Path,
    contender: File,
    retired: Arc<AtomicBool>,
) -> Result<FinalUseAuthority, AgentdError> {
    let local = root.join("consumer");
    let external = root.join("external-frontier");
    for path in [&local, &external] {
        std::fs::create_dir(path)?;
        std::fs::set_permissions(path, std::fs::Permissions::from_mode(0o700))?;
    }
    let head = FinalUseRevocations {
        authority_epoch: 1,
        revision: 1,
        revoked_grant_ids: BTreeSet::new(),
    };
    let frontier = FileAuthorityFrontierStoreV1::create(
        File::open(external)?,
        "consumer-custody".into(),
        FinalUseFrontier::for_initial_head(&head).map_err(protocol)?,
    )
    .map_err(protocol)?;
    let key = SigningKey::from_bytes(&[37; 32]);
    FinalUseAuthority::open_state_dir_with_issuer_keys(
        &local,
        "consumer-custody".into(),
        vec![FinalUseIssuerTrustKey {
            key_id: "same-uid-custody-fixture".into(),
            verifying_key: key.verifying_key().to_bytes(),
            not_before_authority_epoch: 1,
            not_after_authority_epoch: 1,
        }],
        head,
        Arc::new(DropOrderClock { contender, retired }),
        Arc::new(frontier),
    )
    .map_err(protocol)
}

fn lock_available(file: &File) -> Result<bool, Box<dyn Error>> {
    match file.try_lock() {
        Ok(()) => {
            file.unlock()?;
            Ok(true)
        }
        Err(std::fs::TryLockError::WouldBlock) => Ok(false),
        Err(std::fs::TryLockError::Error(error)) => Err(error.into()),
    }
}

async fn retired_before_unlock(
    retired: &AtomicBool,
    contender: &File,
    identity: (u64, u64),
) -> Result<(), Box<dyn Error>> {
    tokio::time::timeout(Duration::from_secs(2), async {
        while !retired.load(Ordering::Acquire) || !lock_available(contender)? {
            tokio::task::yield_now().await;
        }
        Ok::<_, Box<dyn Error>>(())
    })
    .await??;
    let metadata = contender.metadata()?;
    assert_eq!((metadata.dev(), metadata.ino()), identity);
    Ok(())
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn cancelled_running_consumer_open_keeps_file_until_actual_owner_retirement()
-> Result<(), Box<dyn Error>> {
    let (directory, file, contender) = files()?;
    let metadata = contender.metadata()?;
    let identity = (metadata.dev(), metadata.ino());
    let retired = Arc::new(AtomicBool::new(false));
    let observe = Arc::clone(&retired);
    let actual_contender = OpenOptions::new()
        .read(true)
        .write(true)
        .open(directory.path().join("original-writer.lock"))?;
    let path = directory.path().to_owned();
    let (entered_tx, entered_rx) = tokio::sync::oneshot::channel();
    let (release_tx, release_rx) = mpsc::channel();
    let task = tokio::spawn(open_before(
        Arc::clone(&file),
        Instant::now() + Duration::from_secs(5),
        move |_| {
            let owner = actual_owner(&path, actual_contender, observe)?;
            entered_tx
                .send(())
                .map_err(|_| protocol("test waiter lost"))?;
            release_rx
                .recv_timeout(Duration::from_secs(5))
                .map_err(protocol)?;
            Ok(owner)
        },
    ));
    tokio::time::timeout(Duration::from_secs(2), entered_rx).await??;
    drop(file);
    task.abort();
    assert!(matches!(task.await, Err(error) if error.is_cancelled()));
    assert!(!retired.load(Ordering::Acquire));
    assert!(!lock_available(&contender)?);
    release_tx.send(())?;
    retired_before_unlock(&retired, &contender, identity).await?;
    Ok(())
}

#[test]
fn cancelled_queued_consumer_open_drops_captured_owner_before_file() -> Result<(), Box<dyn Error>> {
    let runtime = tokio::runtime::Builder::new_current_thread()
        .max_blocking_threads(1)
        .enable_all()
        .build()?;
    runtime.block_on(async {
        let (directory, file, contender) = files()?;
        let metadata = contender.metadata()?;
        let identity = (metadata.dev(), metadata.ino());
        let retired = Arc::new(AtomicBool::new(false));
        let entered = Arc::new(AtomicBool::new(false));
        let observed = Arc::clone(&entered);
        let actual_contender = OpenOptions::new()
            .read(true)
            .write(true)
            .open(directory.path().join("original-writer.lock"))?;
        let owner = actual_owner(directory.path(), actual_contender, Arc::clone(&retired))?;
        let (busy_tx, busy_rx) = tokio::sync::oneshot::channel();
        let (release_tx, release_rx) = mpsc::channel();
        let blocker = tokio::task::spawn_blocking(move || {
            busy_tx.send(()).expect("wait for original blocking worker");
            release_rx
                .recv_timeout(Duration::from_secs(5))
                .expect("release blocking worker");
        });
        tokio::time::timeout(Duration::from_secs(2), busy_rx).await??;
        let mut request = Box::pin(open_before(
            Arc::clone(&file),
            Instant::now() + Duration::from_secs(5),
            move |_| {
                observed.store(true, Ordering::Release);
                Ok(owner)
            },
        ));
        std::future::poll_fn(|context| {
            assert!(std::future::Future::poll(request.as_mut(), context).is_pending());
            std::task::Poll::Ready(())
        })
        .await;
        drop(file);
        assert!(!lock_available(&contender)?);
        drop(request);
        release_tx.send(())?;
        blocker.await?;
        retired_before_unlock(&retired, &contender, identity).await?;
        assert!(!entered.load(Ordering::Acquire));
        Ok(())
    })
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn unconsumed_completed_consumer_result_keeps_file_until_owner_drop()
-> Result<(), Box<dyn Error>> {
    let (directory, file, contender) = files()?;
    let metadata = contender.metadata()?;
    let identity = (metadata.dev(), metadata.ino());
    let retired = Arc::new(AtomicBool::new(false));
    let observe = Arc::clone(&retired);
    let actual_contender = OpenOptions::new()
        .read(true)
        .write(true)
        .open(directory.path().join("original-writer.lock"))?;
    let path = directory.path().to_owned();
    let job = ConsumerOpenJob {
        open: move |_| actual_owner(&path, actual_contender, observe),
        end: Instant::now() + Duration::from_secs(5),
        writer_file: Arc::clone(&file),
    };
    let worker = tokio::task::spawn_blocking(move || job.run());
    drop(file);
    tokio::time::timeout(Duration::from_secs(2), async {
        while !worker.is_finished() {
            tokio::task::yield_now().await;
        }
    })
    .await?;
    assert!(!retired.load(Ordering::Acquire));
    assert!(!lock_available(&contender)?);
    drop(worker);
    retired_before_unlock(&retired, &contender, identity).await?;
    Ok(())
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn expired_original_end_never_enters_consumer_open() -> Result<(), Box<dyn Error>> {
    let (_directory, file, contender) = files()?;
    let entered = Arc::new(AtomicBool::new(false));
    let observed = Arc::clone(&entered);
    let job = ConsumerOpenJob {
        open: move |_| {
            observed.store(true, Ordering::Release);
            Err(protocol("expired job must not call the original owner"))
        },
        end: Instant::now(),
        writer_file: file,
    };
    let result = tokio::task::spawn_blocking(move || job.run()).await?;
    assert!(matches!(
        &result.value,
        Err(AgentdError::Protocol(message))
            if message == "original Root production inputs: original Root bootstrap lifetime elapsed"
    ));
    assert!(!entered.load(Ordering::Acquire));
    assert!(!lock_available(&contender)?);
    drop(result);
    assert!(lock_available(&contender)?);
    Ok(())
}

#[test]
fn queued_consumer_open_cannot_send_a_first_frame_after_its_original_end()
-> Result<(), Box<dyn Error>> {
    use std::io::Read;
    use std::io::Write;
    use std::os::unix::net::UnixStream;

    let runtime = tokio::runtime::Builder::new_current_thread()
        .max_blocking_threads(1)
        .enable_all()
        .build()?;
    runtime.block_on(async {
        let (_directory, file, contender) = files()?;
        let (mut client, mut server) = UnixStream::pair()?;
        server.set_read_timeout(Some(Duration::from_secs(2)))?;
        let (busy_tx, busy_rx) = tokio::sync::oneshot::channel();
        let (release_tx, release_rx) = mpsc::channel();
        let blocker = tokio::task::spawn_blocking(move || {
            busy_tx.send(()).expect("wait for original blocking worker");
            release_rx.recv_timeout(Duration::from_secs(5)).expect("release blocking worker");
        });
        tokio::time::timeout(Duration::from_secs(2), busy_rx).await??;
        let end = Instant::now() + Duration::from_millis(100);
        let job = ConsumerOpenJob {
            open: move |_| {
                client.write_all(b"unexpected first frontier request")?;
                Err(protocol("an expired queued constructor must not run"))
            },
            end,
            writer_file: file,
        };
        let worker = tokio::task::spawn_blocking(move || job.run());
        tokio::time::sleep_until(tokio::time::Instant::from_std(end)).await;
        release_tx.send(())?;
        blocker.await?;
        let result = tokio::time::timeout(Duration::from_secs(2), worker).await??;
        assert!(matches!(
            &result.value,
            Err(AgentdError::Protocol(message))
                if message == "original Root production inputs: original Root bootstrap lifetime elapsed"
        ));
        let mut first = [0_u8; 1];
        assert_eq!(server.read(&mut first)?, 0);
        assert!(!lock_available(&contender)?);
        drop(result);
        assert!(lock_available(&contender)?);
        Ok(())
    })
}
