use super::CANARY;
use super::MAXIMUM_SECONDS;
use super::MINIMUM_SECONDS;
use super::OUTPUT_BYTES;
use super::RESPONSE_BYTES;
use super::ReplyError;
use super::Timestamp;
use super::admit;

fn request() -> [u64; 10] {
    [1, 1, 1970, 1, 1, 0, 0, 0, 0, 0]
}

fn put(reply: &mut [u8], index: usize, value: u64) {
    reply[index * 8..index * 8 + 8].copy_from_slice(&value.to_le_bytes());
}

fn response(request: &[u64; 10], present: u64, seconds: i64, nanos: u64) -> [u8; OUTPUT_BYTES] {
    let mut reply = [CANARY; OUTPUT_BYTES];
    for (index, value) in request.iter().copied().enumerate().take(8) {
        put(&mut reply, index, value);
    }
    for (index, value) in [present, seconds as u64, nanos, 0].into_iter().enumerate() {
        put(&mut reply, index + 8, value);
    }
    reply
}

#[test]
fn accepts_canonical_wire_values() {
    let request = request();
    for seconds in [MINIMUM_SECONDS, -1, 0, 1, MAXIMUM_SECONDS] {
        let reply = response(&request, 1, seconds, 0);
        assert_eq!(admit(&request, &reply, 96), Ok(Some(seconds)));
    }
    let reply = response(&request, 0, 0, 0);
    assert_eq!(admit(&request, &reply, 96), Ok(None));
}

#[test]
fn refuses_incomplete_extents_and_modified_tail() {
    let request = request();
    let reply = response(&request, 1, 0, 0);
    for extent in 0..=OUTPUT_BYTES + 1 {
        if extent == OUTPUT_BYTES {
            continue;
        }
        let mut bytes = reply.to_vec();
        bytes.resize(extent, CANARY);
        assert_eq!(admit(&request, &bytes, 96), Err(ReplyError::Extent));
    }
    for written in [0, 1, 95, 97, u32::MAX - 1, u32::MAX] {
        assert_eq!(admit(&request, &reply, written), Err(ReplyError::Extent));
    }
    for index in RESPONSE_BYTES..OUTPUT_BYTES {
        let mut bytes = reply;
        bytes[index] ^= 1;
        assert_eq!(admit(&request, &bytes, 96), Err(ReplyError::Tail));
    }
}

#[test]
fn refuses_changed_schema_and_input_echo() {
    let request = request();
    let reply = response(&request, 1, 0, 0);
    for index in [0, 1, 11] {
        let mut bytes = reply;
        put(&mut bytes, index, 2);
        assert_eq!(admit(&request, &bytes, 96), Err(ReplyError::Schema));
    }
    for (index, value) in request.iter().copied().enumerate().take(8).skip(2) {
        let mut bytes = reply;
        put(&mut bytes, index, value.wrapping_add(1));
        assert_eq!(admit(&request, &bytes, 96), Err(ReplyError::RequestEcho));
    }
}

#[test]
fn refuses_noncanonical_absence_and_unknown_decisions() {
    let request = request();
    for (present, seconds, nanos) in [
        (0, 1, 0),
        (0, -1, 0),
        (0, 0, 1),
        (2, 0, 0),
        (u64::MAX, 0, 0),
    ] {
        let reply = response(&request, present, seconds, nanos);
        assert_eq!(admit(&request, &reply, 96), Err(ReplyError::Decision));
    }
}

#[test]
fn refuses_invalid_timestamp_replies() {
    let request = request();
    for seconds in [i64::MIN, MINIMUM_SECONDS - 1, MAXIMUM_SECONDS + 1, i64::MAX] {
        let reply = response(&request, 1, seconds, 0);
        assert_eq!(admit(&request, &reply, 96), Err(ReplyError::Timestamp));
    }
    for nanos in [1, u64::from(u32::MAX), u64::MAX] {
        let reply = response(&request, 1, 0, nanos);
        assert_eq!(admit(&request, &reply, 96), Err(ReplyError::Timestamp));
    }
}

#[test]
fn public_constructor_preserves_calendar_boundaries() {
    for ((year, month, day, hour, minute, second), seconds) in [
        ((-262_143, 1, 1, 0, 0, 0), MINIMUM_SECONDS),
        ((1970, 1, 1, 0, 0, 0), 0),
        ((2000, 2, 29, 0, 0, 0), 951_782_400),
        ((262_142, 12, 31, 23, 59, 59), MAXIMUM_SECONDS),
    ] {
        let value = Timestamp::from_ymd_hms(year, month, day, hour, minute, second);
        assert_eq!(
            value.map(|value| (value.timestamp(), value.timestamp_subsec_nanos())),
            Some((seconds, 0))
        );
    }
    for (year, month, day, hour, minute, second) in [
        (i32::MIN, 1, 1, 0, 0, 0),
        (i32::MAX, 1, 1, 0, 0, 0),
        (-262_144, 1, 1, 0, 0, 0),
        (262_143, 1, 1, 0, 0, 0),
        (1900, 2, 29, 0, 0, 0),
        (2000, 0, 1, 0, 0, 0),
        (2000, 1, 0, 0, 0, 0),
        (2000, 13, 1, 0, 0, 0),
        (2000, 1, 32, 0, 0, 0),
        (2000, 256, 1, 0, 0, 0),
        (2000, 1, u32::MAX, 0, 0, 0),
        (2000, 1, 1, 24, 0, 0),
        (2000, 1, 1, 0, 60, 0),
        (2000, 1, 1, 0, 0, 60),
        (2000, 1, 1, 0, 0, u32::MAX),
    ] {
        assert!(Timestamp::from_ymd_hms(year, month, day, hour, minute, second).is_none());
    }
}
