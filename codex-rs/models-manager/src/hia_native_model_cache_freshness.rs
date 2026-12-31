//! Complete model-cache freshness decision, with the clock read after HIA admission.

use codex_utils_time::Timestamp;
use std::time::Duration;

const REQUEST_BYTES: usize = 80;
const REPLY_BYTES: usize = 128;

#[derive(Debug, PartialEq, Eq)]
enum Action {
    Stale,
    ReadClock,
    Fresh,
}

pub(crate) fn is_fresh(fetched_at: Timestamp, ttl: Duration) -> bool {
    is_fresh_with_clock(fetched_at, ttl, Timestamp::now)
}

pub(crate) fn is_fresh_with_clock(
    fetched_at: Timestamp,
    ttl: Duration,
    clock: impl FnOnce() -> Timestamp,
) -> bool {
    let mut request = [0_u8; REQUEST_BYTES];
    request[0..8].copy_from_slice(&1_u64.to_le_bytes());
    request[16..24].copy_from_slice(&fetched_at.timestamp().to_le_bytes());
    request[24..32].copy_from_slice(&u64::from(fetched_at.timestamp_subsec_nanos()).to_le_bytes());
    request[32..40].copy_from_slice(&ttl.as_secs().to_le_bytes());
    request[40..48].copy_from_slice(&u64::from(ttl.subsec_nanos()).to_le_bytes());
    match invoke(&request) {
        Action::Stale => false,
        Action::ReadClock => {
            let now = clock();
            request[8..16].copy_from_slice(&1_u64.to_le_bytes());
            request[48..56].copy_from_slice(&now.timestamp().to_le_bytes());
            request[56..64].copy_from_slice(&u64::from(now.timestamp_subsec_nanos()).to_le_bytes());
            match invoke(&request) {
                Action::Stale => false,
                Action::Fresh => true,
                Action::ReadClock => unreachable!("HIA freshness requested a second clock read"),
            }
        }
        Action::Fresh => unreachable!("HIA freshness returned a hit before the clock read"),
    }
}

fn invoke(request: &[u8; REQUEST_BYTES]) -> Action {
    let mut reply = [0_u8; REPLY_BYTES];
    let written = codex_utils_hia_native::model_cache_freshness(request, &mut reply, &mut [])
        .unwrap_or_else(|error| panic!("HIA model-cache freshness ABI failed: {error}"));
    decode(request, &reply, written)
}

fn word(bytes: &[u8], at: usize) -> u64 {
    u64::from_le_bytes(
        bytes[at..at + 8]
            .try_into()
            .unwrap_or_else(|_| unreachable!("fixed model-cache freshness word")),
    )
}

fn decode(request: &[u8; REQUEST_BYTES], reply: &[u8; REPLY_BYTES], written: u32) -> Action {
    assert_eq!(
        written as usize, REPLY_BYTES,
        "HIA model-cache reply length"
    );
    assert_eq!(word(reply, 0), 1, "HIA model-cache reply schema");
    assert_eq!(&reply[32..112], request, "HIA model-cache request echo");
    assert_eq!(
        &reply[112..128],
        &[0_u8; 16],
        "HIA model-cache reply reserved"
    );
    let action = match word(reply, 8) {
        0 => Action::Stale,
        1 => Action::ReadClock,
        2 => Action::Fresh,
        _ => panic!("invalid HIA model-cache freshness action"),
    };
    match word(request, 8) {
        0 => {
            assert_eq!(&reply[16..32], &[0_u8; 16], "HIA model-cache premature age");
            assert_ne!(action, Action::Fresh, "HIA model-cache premature hit");
        }
        1 => {
            assert_ne!(action, Action::ReadClock, "HIA model-cache repeated clock");
            assert!(
                word(reply, 24) < 1_000_000_000,
                "HIA model-cache age fraction"
            );
        }
        _ => panic!("invalid HIA model-cache freshness phase"),
    }
    action
}
