//! Exact framing for the legacy public-library admission predicate.
use super::*;

pub(super) fn validate(
    now_ms: u64,
    request: &InferenceRequest,
    lease: &AuthorityLease,
    reservation: &Reservation,
) -> Result<(), Error> {
    let words = [
        1,
        u64::from(request.model_digest.is_zero()),
        u64::from(request.prompt_digest.is_zero()),
        u64::from(request.maximum_tokens),
        now_ms,
        request.deadline_ms,
        u64::from(lease.revoked),
        lease.expires_at_ms,
        u64::from(reservation.cancelled),
        reservation.valid_until_ms,
        u64::from(lease.request_id == request.request_id),
        u64::from(reservation.request_id == request.request_id),
        u64::from(reservation.reservation_id == request.reservation_id),
        u64::from(lease.model_digest == request.model_digest),
        u64::from(reservation.model_digest == request.model_digest),
        u64::from(reservation.maximum_tokens),
        u64::from(lease.payload_digest.is_zero()),
    ];
    let mut source = [0; 136];
    for (bytes, value) in source.chunks_exact_mut(8).zip(words) {
        bytes.copy_from_slice(&value.to_le_bytes());
    }
    let mut output = [0xa5; 160];
    let written = codex_utils_hia_native::inference_admission(&source, &mut output, &mut [])
        .unwrap_or_else(|error| panic!("HIA inference admission ABI failed: {error}"));
    decode(&words, written, &output)
}

fn decode(words: &[u64; 17], written: u32, output: &[u8; 160]) -> Result<(), Error> {
    let mut reply = [0; 20];
    for (word, bytes) in reply.iter_mut().zip(output.chunks_exact(8)) {
        let mut raw = [0; 8];
        raw.copy_from_slice(bytes);
        *word = u64::from_le_bytes(raw);
    }
    assert!(
        written == 160 && reply[0] == 1 && reply[2..18] == words[1..] && reply[18..] == [0, 0],
        "HIA inference admission reply framing differs"
    );
    match reply[1] {
        0 => Ok(()),
        1 => Err(Error::EmptyDigest("model")),
        2 => Err(Error::EmptyDigest("prompt")),
        3 => Err(Error::InvalidMaximumTokens),
        4 => Err(Error::RequestExpired),
        5 => Err(Error::LeaseRevoked),
        6 => Err(Error::LeaseExpired),
        7 => Err(Error::ReservationCancelled),
        8 => Err(Error::ReservationExpired),
        9 => Err(Error::IdentityMismatch("lease request")),
        10 => Err(Error::IdentityMismatch("reservation request")),
        11 => Err(Error::IdentityMismatch("reservation")),
        12 => Err(Error::ModelMismatch("lease")),
        13 => Err(Error::ModelMismatch("reservation")),
        14 => Err(Error::ReservationTooSmall),
        15 => Err(Error::EmptyDigest("lease payload")),
        status => panic!("HIA inference admission returned an unknown status: {status}"),
    }
}

#[cfg(test)]
#[path = "admission_native_tests.rs"]
mod tests;
