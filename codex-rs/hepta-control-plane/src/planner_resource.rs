//! Canonical exact resource budget binding used by planning and fleet admission.

use codex_hepta_types::Digest32;

use super::MAX_RESOURCE_RESERVATIONS;
use super::PlannerError;
use super::ResourceReservationV1;
use super::push_id;
use super::push_len;
use super::validate_reservations;

/// Canonical digest of the exact resource endowments and essential floors used
/// for one planning attempt. This is distinct from the caller-selected profile
/// identity and prevents two materially different budgets from sharing one
/// prepared-plan identity merely because they produce the same feasible set.
pub fn canonical_resource_reservation_digest(
    reservations: &[ResourceReservationV1],
) -> Result<Digest32, PlannerError> {
    if reservations.is_empty() || reservations.len() > MAX_RESOURCE_RESERVATIONS {
        return Err(PlannerError::LimitExceeded("resource reservations"));
    }
    let mut normalized = reservations.to_vec();
    normalized.sort_by(|left, right| left.axis.cmp(&right.axis));
    validate_reservations(&normalized)?;
    Ok(digest_resource_reservations(&normalized))
}

fn digest_resource_reservations(reservations: &[ResourceReservationV1]) -> Digest32 {
    let mut bytes = Vec::new();
    bytes.extend_from_slice(b"hepta.control.resource-reservations.v1");
    push_len(&mut bytes, reservations.len());
    for reservation in reservations {
        push_id(&mut bytes, &reservation.axis);
        bytes.extend_from_slice(&reservation.endowment.raw().to_be_bytes());
        bytes.extend_from_slice(&reservation.essential_floor.raw().to_be_bytes());
    }
    Digest32::of_bytes(&bytes)
}
