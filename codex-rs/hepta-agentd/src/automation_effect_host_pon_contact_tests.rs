use super::*;
use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;

#[tokio::test]
async fn refused_live_boundary_does_not_spawn_a_real_child() -> anyhow::Result<()> {
    let root = tempfile::tempdir()?;
    let marker = root.path().join("child-started");
    let mut command = Command::new("/bin/sh");
    command
        .args(["-c", "printf started > \"$1\"", "pon-contact-test"])
        .arg(&marker);
    let checks = AtomicUsize::new(0);
    let result = run_at_contact(
        command,
        b"",
        Instant::now() + Duration::from_secs(5),
        1024,
        || {
            checks.fetch_add(1, Ordering::SeqCst);
            Err("current owner refused contact")
        },
    )
    .await;
    assert!(matches!(result, Err("current owner refused contact")));
    assert_eq!(checks.load(Ordering::SeqCst), 1);
    assert!(!marker.exists());
    Ok(())
}

#[tokio::test]
async fn live_boundary_cannot_extend_the_original_spawn_deadline() -> anyhow::Result<()> {
    let root = tempfile::tempdir()?;
    let marker = root.path().join("child-started");
    let mut command = Command::new("/bin/sh");
    command
        .args(["-c", "printf started > \"$1\"", "pon-contact-test"])
        .arg(&marker);
    let deadline = Instant::now() + Duration::from_secs(1);
    let checks = AtomicUsize::new(0);
    let result = run_at_contact(command, b"", deadline, 1024, || {
        checks.fetch_add(1, Ordering::SeqCst);
        std::thread::sleep(
            deadline.saturating_duration_since(Instant::now()) + Duration::from_millis(1),
        );
        Ok::<(), Infallible>(())
    })
    .await;
    assert!(matches!(result, Ok(Outcome::BeforeStart)));
    assert_eq!(checks.load(Ordering::SeqCst), 1);
    assert!(!marker.exists());
    Ok(())
}
