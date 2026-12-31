use super::*;

fn now_ms() -> u64 {
    u64::try_from(
        SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap()
            .as_millis(),
    )
    .unwrap()
}

#[test]
fn expired_original_entry_cannot_receive_new_timeout() {
    let now = now_ms();
    let entered = Instant::now() - Duration::from_secs(1);
    assert!(
        EffectWindow::new(entered, now, now + 30_000)
            .bound(10)
            .is_none()
    );
}

#[test]
fn fresh_wall_closes_expired_authenticated_timestamp() {
    let now = now_ms();
    assert!(
        EffectWindow::new(Instant::now(), now - 10_000, now - 1)
            .bound(30_000)
            .is_none()
    );
}

#[test]
fn caller_future_time_and_elapsed_are_not_rolled_back() {
    let now = now_ms() + 60_000;
    let entered = Instant::now() - Duration::from_secs(1);
    assert!(
        EffectWindow::new(entered, now, now + 500)
            .bound(30_000)
            .is_none()
    );
    let window = EffectWindow::new(Instant::now(), now, now + 10_000);
    let deadline = window.bound(100).unwrap();
    assert!(deadline.instant <= window.entered_at + Duration::from_millis(100));
    assert!(deadline.is_current());
}
