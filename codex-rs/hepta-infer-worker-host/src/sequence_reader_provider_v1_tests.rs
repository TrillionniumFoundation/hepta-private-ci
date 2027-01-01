use super::*;

#[cfg(target_os = "linux")]
#[path = "sequence_reader_provider_host_tests.rs"]
mod host_tests;

#[cfg(not(target_os = "linux"))]
#[test]
fn unsupported_host_does_not_fall_back_to_a_source_fingerprint() {
    assert_eq!(
        SequenceReaderRuntimeV1::bootstrap(Digest32::of_bytes(b"selected image")),
        Err(crate::SequenceRuntimeErrorV1::UnsupportedPlatform)
    );
}
