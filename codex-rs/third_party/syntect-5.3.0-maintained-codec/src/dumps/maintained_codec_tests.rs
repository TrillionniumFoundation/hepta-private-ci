use super::deserialize_from;
use super::serialize_into;
use std::io;
use std::io::Write;

// Captured from the original bincode 1.3.3 representation of this vector.
const LEGACY_VECTOR: [u8; 40] = [
    4, 0, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 0, 0, 2, 0, 0, 0, 0, 0, 0, 0, 3, 0, 0, 0, 0, 0, 0, 0,
    255, 255, 255, 255, 255, 255, 255, 255,
];

#[test]
fn legacy_fixed_width_vector_bytes_are_preserved() {
    let value = vec![1_u64, 2, 3, u64::MAX];
    let mut bytes = Vec::new();
    serialize_into(&mut bytes, &value).unwrap();
    assert_eq!(bytes, LEGACY_VECTOR);
    let decoded: Vec<u64> = deserialize_from(LEGACY_VECTOR.as_slice()).unwrap();
    assert_eq!(decoded, value);
}

#[test]
fn every_truncated_vector_boundary_is_rejected() {
    for end in 0..LEGACY_VECTOR.len() {
        let result = deserialize_from::<_, Vec<u64>>(&LEGACY_VECTOR[..end]);
        assert!(result.is_err(), "accepted truncated vector at byte {end}");
    }
}

#[test]
fn original_reader_trailing_byte_behavior_is_preserved() {
    let mut bytes = LEGACY_VECTOR.to_vec();
    bytes.extend_from_slice(b"following record");
    let mut cursor = io::Cursor::new(bytes);
    let decoded: Vec<u64> = deserialize_from(&mut cursor).unwrap();
    assert_eq!(decoded, vec![1_u64, 2, 3, u64::MAX]);
    assert_eq!(cursor.position(), LEGACY_VECTOR.len() as u64);
}

struct FailingWriter {
    remaining: usize,
    written: Vec<u8>,
}

impl Write for FailingWriter {
    fn write(&mut self, bytes: &[u8]) -> io::Result<usize> {
        if self.remaining == 0 {
            return Err(io::Error::other("retained write failure"));
        }
        let count = self.remaining.min(bytes.len());
        self.written.extend_from_slice(&bytes[..count]);
        self.remaining -= count;
        Ok(count)
    }

    fn flush(&mut self) -> io::Result<()> {
        Ok(())
    }
}

#[test]
fn buffered_write_failures_are_returned_before_drop() {
    for limit in [0, 1, 7, 8, 39] {
        let mut writer = FailingWriter {
            remaining: limit,
            written: Vec::new(),
        };
        let result = serialize_into(&mut writer, &vec![1_u64, 2, 3, u64::MAX]);
        assert!(result.is_err(), "lost write failure after {limit} bytes");
        assert_eq!(writer.written.as_slice(), &LEGACY_VECTOR[..limit]);
    }
}

#[test]
fn invalid_boolean_discriminants_are_rejected() {
    for value in [2_u8, 255] {
        let result = deserialize_from::<_, bool>(&[value][..]);
        assert!(result.is_err());
    }
}

struct RecoveringWriter {
    remaining: usize,
    failure_kind: Option<io::ErrorKind>,
    failed: bool,
    writes_after_failure: usize,
    written: Vec<u8>,
}

impl Write for RecoveringWriter {
    fn write(&mut self, bytes: &[u8]) -> io::Result<usize> {
        if self.failed {
            self.writes_after_failure += 1;
            self.written.extend_from_slice(bytes);
            return Ok(bytes.len());
        }
        if self.remaining == 0 {
            self.failed = true;
            return match self.failure_kind {
                Some(kind) => Err(io::Error::new(kind, "one injected write failure")),
                None => Ok(0),
            };
        }
        let count = self.remaining.min(bytes.len());
        self.written.extend_from_slice(&bytes[..count]);
        self.remaining -= count;
        Ok(count)
    }

    fn flush(&mut self) -> io::Result<()> {
        Ok(())
    }
}

#[test]
fn transient_write_error_stops_without_drop_replay() {
    for limit in [0, 1, 7, 8, 39] {
        let mut writer = RecoveringWriter {
            remaining: limit,
            failure_kind: Some(io::ErrorKind::Other),
            failed: false,
            writes_after_failure: 0,
            written: Vec::new(),
        };
        let error = serialize_into(&mut writer, &vec![1_u64, 2, 3, u64::MAX]).unwrap_err();
        assert!(matches!(
            error.downcast_ref::<bincode::error::EncodeError>(),
            Some(bincode::error::EncodeError::Io { inner, index })
                if inner.kind() == io::ErrorKind::Other && *index == limit
        ));
        assert!(writer.failed);
        assert_eq!(writer.written.as_slice(), &LEGACY_VECTOR[..limit]);
        assert_eq!(writer.writes_after_failure, 0);
    }
}

#[test]
fn zero_progress_stops_without_drop_retry() {
    for limit in [0, 1, 7, 8, 39] {
        let mut writer = RecoveringWriter {
            remaining: limit,
            failure_kind: None,
            failed: false,
            writes_after_failure: 0,
            written: Vec::new(),
        };
        let error = serialize_into(&mut writer, &vec![1_u64, 2, 3, u64::MAX]).unwrap_err();
        assert!(matches!(
            error.downcast_ref::<bincode::error::EncodeError>(),
            Some(bincode::error::EncodeError::Io { inner, index })
                if inner.kind() == io::ErrorKind::WriteZero && *index == limit
        ));
        assert!(writer.failed);
        assert_eq!(writer.written.as_slice(), &LEGACY_VECTOR[..limit]);
        assert_eq!(writer.writes_after_failure, 0);
    }
}

#[test]
fn interrupted_write_preserves_standard_retry_behavior() {
    let mut writer = RecoveringWriter {
        remaining: 1,
        failure_kind: Some(io::ErrorKind::Interrupted),
        failed: false,
        writes_after_failure: 0,
        written: Vec::new(),
    };
    serialize_into(&mut writer, &vec![1_u64, 2, 3, u64::MAX]).unwrap();
    assert!(writer.failed);
    assert!(writer.writes_after_failure > 0);
    assert_eq!(writer.written, LEGACY_VECTOR);
}
