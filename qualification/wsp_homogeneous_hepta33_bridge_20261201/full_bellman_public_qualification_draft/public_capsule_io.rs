//! DRAFT public control glue. This only encodes a retained Controller.
//! It does not derive a successor, compute a fee, alter tables or authenticate
//! original private inputs. Parent source pins remain root provenance anchors.
use crate::law_adapter::Controller;

pub const ROOT_CONTROLLER_OFFSET: usize = 52_860;
pub const ROOT_CAPSULE_BYTES: usize = 52_894;
pub type Result<T> = core::result::Result<T, &'static str>;

/// The caller must bind the root capsule whole bytes before using this helper.
/// The returned controller must then pass the unchanged decode_capsule gate.
pub fn with_retained_controller(root: &[u8], c: &Controller) -> Result<Vec<u8>> {
    if root.len() != ROOT_CAPSULE_BYTES || &root[..8] != b"H33CAP1\n" {
        return Err("PUBLIC_ROOT_CAPSULE");
    }
    if c.history.len() > 3 {
        return Err("PUBLIC_HISTORY_CAP");
    }
    let mut out = root[..ROOT_CONTROLLER_OFFSET].to_vec();
    out.extend_from_slice(&[
        c.tick,
        c.budget,
        u8::from(c.broken),
        u8::from(c.pending.is_some()),
        c.pending.map_or(255, |p| p.0),
        c.pending.map_or(255, |p| p.1),
        c.last_symbol as u8,
    ]);
    for word in [c.last_reliability_word, c.elapsed_word, c.charges_word] {
        out.extend_from_slice(&word.to_le_bytes());
    }
    out.extend_from_slice(&[
        u8::from(c.terminal),
        c.submitted.unwrap_or(255),
        c.history.len() as u8,
    ]);
    for h in &c.history {
        out.extend_from_slice(&[h.source_tick, h.observation_tick, h.value]);
        out.extend_from_slice(&h.reliability_word.to_le_bytes());
    }
    Ok(out)
}
