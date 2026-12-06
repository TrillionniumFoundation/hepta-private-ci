use super::DOMAIN;
use super::Digest32;
use super::NduPublicationErrorV1;
#[cfg(unix)]
use super::FromStr;

/// Identifies bytes returned by the original CNS owner after its
/// independent signed mutation/readback. This hash is not an authorization
/// token: the caller must verify the original owner signature and live route.
pub(super) fn original_cns_receipt_binding(
    original_receipt_bytes: &[u8],
) -> Result<Digest32, NduPublicationErrorV1> {
    if !(64..=32 * 1024).contains(&original_receipt_bytes.len()) {
        return Err(NduPublicationErrorV1::Invalid);
    }
    let mut bound = b"hepta.control.ndu-publication.cns-original-receipt.v1\0".to_vec();
    bound.extend_from_slice(&(original_receipt_bytes.len() as u64).to_be_bytes());
    bound.extend_from_slice(original_receipt_bytes);
    Ok(Digest32::of_bytes(&bound))
}

#[derive(Clone, Copy)]
pub(super) struct Event {
    pub(super) sequence: u64,
    pub(super) previous: Digest32,
    pub(super) head: Digest32,
    pub(super) kind: char,
    pub(super) snapshot: Digest32,
    pub(super) before: Digest32,
    pub(super) after: Digest32,
    pub(super) read: Digest32,
    pub(super) tick: Digest32,
}
pub(super) fn event_hash(e: &Event) -> Digest32 {
    let mut b = DOMAIN.to_vec();
    b.extend_from_slice(&e.sequence.to_be_bytes());
    b.extend_from_slice(e.previous.as_array());
    b.extend_from_slice(&(e.kind as u32).to_be_bytes());
    for d in [e.snapshot, e.before, e.after, e.read, e.tick] {
        b.extend_from_slice(d.as_array());
    }
    Digest32::of_bytes(&b)
}
#[cfg(unix)]
pub(super) fn decode(line: &str) -> Result<Event, NduPublicationErrorV1> {
    let p = line.split('|').collect::<Vec<_>>();
    if p.len() != 10 || p[0] != "N1" {
        return Err(NduPublicationErrorV1::Corrupt);
    }
    let digest = |i| Digest32::from_str(p[i]).map_err(|_| NduPublicationErrorV1::Corrupt);
    let kind = match p[4] {
        "G" => 'G',
        "B" => 'B',
        "C" => 'C',
        "P" => 'P',
        _ => return Err(NduPublicationErrorV1::Corrupt),
    };
    Ok(Event {
        sequence: p[1].parse().map_err(|_| NduPublicationErrorV1::Corrupt)?,
        previous: digest(2)?,
        head: digest(3)?,
        kind,
        snapshot: digest(5)?,
        before: digest(6)?,
        after: digest(7)?,
        read: digest(8)?,
        tick: digest(9)?,
    })
}
/// Durable but unresolved CNS handoff. A process crash after Begin is an
/// ambiguous external effect, regardless of which route is currently visible.
#[cfg(unix)]
#[derive(Clone, Copy)]
pub(super) struct PendingCutover {
    pub(super) successor: Digest32,
    pub(super) previous_checkpoint: Digest32,
    pub(super) migrated_checkpoint: Digest32,
}

#[cfg(unix)]
pub(super) fn validate_replay(
    e: &Event,
    current: Option<Digest32>,
    checkpoint: Digest32,
    pending: Option<PendingCutover>,
) -> Result<(), NduPublicationErrorV1> {
    if e.snapshot.is_zero() {
        return Err(NduPublicationErrorV1::Corrupt);
    }
    let valid = match e.kind {
        'G' => {
            pending.is_none()
                && current.is_none()
                && e.before.is_zero()
                && e.read.is_zero()
                && e.tick.is_zero()
        }
        'B' => {
            pending.is_none()
                && current.is_some_and(|prev| prev != e.snapshot)
                && e.before == checkpoint
                && !e.after.is_zero()
                && e.read.is_zero()
                && e.tick.is_zero()
        }
        'C' => {
            current.is_some_and(|prev| prev != e.snapshot)
                && e.before == checkpoint
                && !e.after.is_zero()
                && e.tick.is_zero()
                // A replayed Control Commit requires BOTH the exact
                // fsynced Begin and an original CNS receipt binding. Neither
                // a self-consistent legacy C nor a C with only fake receipt
                // bytes can silently publish a physical successor.
                && pending.is_some_and(|prepared| {
                    !e.read.is_zero()
                        && prepared.successor == e.snapshot
                        && prepared.previous_checkpoint == e.before
                        && prepared.migrated_checkpoint == e.after
                })
        }
        'P' => {
            pending.is_none()
                && current == Some(e.snapshot)
                && e.before == checkpoint
                && !e.after.is_zero()
                && e.after != checkpoint
                && !e.read.is_zero()
                && !e.tick.is_zero()
        }
        _ => false,
    };
    if valid {
        Ok(())
    } else {
        Err(NduPublicationErrorV1::Corrupt)
    }
}
