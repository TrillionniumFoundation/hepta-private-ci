//! Instance identities are internal, not caller-selected or policy randomness.
use crate::hcsn_qvi_floor400_contract::HcsnQviFloor400ErrorV1;
use codex_hepta_types::Digest32;

#[cfg(target_os = "linux")]
pub(crate) fn fresh_session_identity() -> Result<Digest32, HcsnQviFloor400ErrorV1> {
    use std::io::Read;
    use std::sync::OnceLock;
    use std::sync::atomic::AtomicU64;
    use std::sync::atomic::Ordering;
    static NAMESPACE: OnceLock<Option<[u8; 32]>> = OnceLock::new();
    static NEXT: AtomicU64 = AtomicU64::new(/*v*/ 0);
    let namespace = NAMESPACE
        .get_or_init(|| {
            let mut bytes = [0; 32];
            std::fs::File::open("/dev/urandom")
                .ok()?
                .read_exact(&mut bytes)
                .ok()?;
            (bytes != [0; 32]).then_some(bytes)
        })
        .as_ref()
        .ok_or(HcsnQviFloor400ErrorV1::SessionIdentity)?;
    let counter = NEXT
        .fetch_update(Ordering::Relaxed, Ordering::Relaxed, |value| {
            value.checked_add(/*rhs*/ 1)
        })
        .map_err(|_| HcsnQviFloor400ErrorV1::SessionIdentity)?;
    Ok(Digest32::of_parts(&[
        b"hepta.floor400.session.v1",
        namespace,
        &counter.to_le_bytes(),
    ]))
}

#[cfg(not(target_os = "linux"))]
pub(crate) fn fresh_session_identity() -> Result<Digest32, HcsnQviFloor400ErrorV1> {
    Err(HcsnQviFloor400ErrorV1::SessionIdentity)
}
