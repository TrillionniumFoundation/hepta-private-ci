//! Revoke the real lease between a real protected-clock read and its final
//! token consumption. No test clock values or production deadlines are changed.
use super::*;
use codex_hepta_contracts::AuthorityClock;
use codex_hepta_contracts::AuthorityTrustError;
use std::sync::atomic::AtomicBool;
use std::sync::atomic::Ordering;

struct RevokeAfterClockRead {
    clock: Arc<HostAnchoredAuthorityClockV1>,
    admin: Arc<AuthorityLeaseRegistry>,
    armed: AtomicBool,
    fired: AtomicBool,
}

impl AuthorityClock for RevokeAfterClockRead {
    fn now_unix_ms(&self) -> std::result::Result<u64, AuthorityTrustError> {
        let now = self.clock.now_unix_ms()?;
        if self.armed.swap(/*val*/ false, Ordering::SeqCst) {
            self.admin
                .revoke(LEASE, /*expected_revision*/ 1, [23; 32])
                .map_err(|_| AuthorityTrustError::Unavailable)?;
            self.fired.store(/*val*/ true, Ordering::SeqCst);
        }
        Ok(now)
    }
}

#[test]
fn protected_timestamp_refuses_revocation_after_actual_clock_read() -> TestResult {
    let c = Context::new()?;
    let _original = c.issue(/*revision*/ 1)?;
    let admin = Arc::new(c.admin);
    let clock = Arc::new(RevokeAfterClockRead {
        clock: c.clock.clone(),
        admin: admin.clone(),
        armed: AtomicBool::default(),
        fired: AtomicBool::default(),
    });
    let authority = RegistryMemoryAuthorityV1::from_registry(
        &c.layout,
        c.scope,
        admin.verifier(),
        clock.clone(),
        LEASE,
        /*revision*/ 1,
    )?;
    let before = c.clock.now_unix_ms()?;
    let observed = authority.current_unix_milliseconds()?;
    let after = c.clock.now_unix_ms()?;
    assert!(before <= observed && observed <= after);
    clock.armed.store(/*val*/ true, Ordering::SeqCst);
    let refusal = authority
        .current_unix_milliseconds()
        .expect_err("revocation after the actual clock read must block its return");
    assert!(clock.fired.load(Ordering::SeqCst));
    assert!(
        matches!(refusal, E::Authority(reason) if reason.to_ascii_lowercase().contains("revoked"))
    );
    assert!(admin.read_revocation(LEASE)?.is_some());
    assert!(authority.current_unix_milliseconds().is_err());
    Ok(())
}
