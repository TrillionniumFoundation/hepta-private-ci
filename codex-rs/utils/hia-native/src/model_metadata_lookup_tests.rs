use super::*;

fn frame(query: &[u8], candidates: &[&[u8]]) -> Vec<u8> {
    let mut source = Vec::new();
    for value in [1_u64, candidates.len() as u64, query.len() as u64, 0] {
        source.extend_from_slice(&value.to_le_bytes());
    }
    source.extend_from_slice(query);
    for candidate in candidates {
        source.extend_from_slice(&(candidate.len() as u64).to_le_bytes());
        source.extend_from_slice(candidate);
    }
    source
}

fn word(bytes: &[u8], at: usize) -> u64 {
    u64::from_le_bytes(
        bytes[at..at + 8]
            .try_into()
            .unwrap_or_else(|_| panic!("test reply word")),
    )
}

#[test]
fn safe_bridge_preserves_source_workspace_and_output_tail() {
    let request = frame(b"ns/gpt", &[b"gpt"]);
    let mut source = vec![0x19_u8; 8];
    source.extend_from_slice(&request);
    source.extend_from_slice(&[0x19_u8; 8]);
    let original_source = source.clone();
    let mut output = [0x2a_u8; 96];
    let mut workspace = [0x3b_u8; 16];
    assert_eq!(
        model_metadata_lookup(
            &source[8..8 + request.len()],
            &mut output[8..88],
            &mut workspace[8..8],
        ),
        Ok(64)
    );
    assert_eq!(source, original_source);
    assert_eq!(workspace, [0x3b_u8; 16]);
    assert_eq!(&output[..8], &[0x2a_u8; 8]);
    assert_eq!(&output[72..], &[0x2a_u8; 24]);
    let reply = &output[8..72];
    let expected = [1, 2, 0, 3, 6, 1, request.len() as u64, 3];
    for (index, value) in expected.into_iter().enumerate() {
        assert_eq!(word(reply, index * 8), value);
    }
}

#[test]
fn utf8_validation_rejects_noncanonical_sequences_before_output_capacity() {
    let invalid: &[&[u8]] = &[
        &[0x80],
        &[0xc0, 0x80],
        &[0xc1, 0xbf],
        &[0xc2],
        &[0xe0, 0x80, 0x80],
        &[0xed, 0xa0, 0x80],
        &[0xf0, 0x80, 0x80, 0x80],
        &[0xf4, 0x90, 0x80, 0x80],
        &[0xf5, 0x80, 0x80, 0x80],
        &[0xf0, 0x90, 0x80],
    ];
    for value in invalid {
        for request in [frame(value, &[]), frame(b"valid", &[value])] {
            let original = request.clone();
            for output_length in [0, 63, 64] {
                let mut output = [0x4c_u8; 64];
                assert_eq!(
                    model_metadata_lookup(&request, &mut output[..output_length], &mut []),
                    Err(ModelMetadataLookupAbiError::InvalidRequest)
                );
                assert_eq!(output, [0x4c_u8; 64]);
                assert_eq!(request, original);
            }
        }
    }
    for value in ["", "\0", "é", "€", "😀", "\u{10ffff}", "a\u{301}"] {
        let request = frame(value.as_bytes(), &[value.as_bytes()]);
        let mut output = [0_u8; 64];
        assert_eq!(
            model_metadata_lookup(&request, &mut output, &mut []),
            Ok(64)
        );
        assert_eq!(word(&output, 8), 1);
        assert_eq!(word(&output, 16), 0);
        assert_eq!(word(&output, 24), value.len() as u64);
    }
}

#[test]
fn actual_extent_and_result_status_admission_remain_exact() {
    for buffer in [
        NativeBuffer::Source,
        NativeBuffer::Output,
        NativeBuffer::Workspace,
    ] {
        assert_eq!(checked_extent(buffer, 0), Ok(0));
        assert_eq!(
            checked_extent(buffer, isize::MAX.unsigned_abs()),
            Ok(isize::MAX as u64)
        );
        let too_large = isize::MAX.unsigned_abs() + 1;
        assert_eq!(
            checked_extent(buffer, too_large),
            Err(ModelMetadataLookupAbiError::InvalidBufferExtent {
                buffer,
                actual: too_large,
            })
        );
    }
    assert_eq!(admit_result(64, 64), Ok(64));
    assert_eq!(admit_result(64, 80), Ok(64));
    assert_eq!(
        admit_result(0xffff_ffff, 64),
        Err(ModelMetadataLookupAbiError::InvalidRequest)
    );
    assert_eq!(
        admit_result(0xffff_fffe, 64),
        Err(ModelMetadataLookupAbiError::InsufficientBuffer)
    );
    for (value, extent) in [(0, 64), (63, 64), (65, 80), (64, 63), (u64::MAX, 64)] {
        assert_eq!(
            admit_result(value, extent),
            Err(ModelMetadataLookupAbiError::InvalidResult(value))
        );
    }
}

#[test]
fn declared_out_of_range_extents_are_rejected_using_only_small_guarded_allocations() {
    let request = frame(b"", &[]);
    let mut source = [0x51_u8; 48];
    source[8..40].copy_from_slice(&request);
    let original_source = source;
    for buffer in 0..3 {
        for declared in [1_u64 << 63, u64::MAX] {
            let mut extents = [32_u64, 64, 0];
            extents[buffer] = declared;
            let mut output = [0x62_u8; 80];
            let mut workspace = [0x73_u8; 16];
            // SAFETY: All actual pointers address small live guarded regions.
            // This direct ABI test declares one invalid extent; the entry must
            // reject it before any data access. It does not allocate or claim
            // execution on an object of the declared enormous size.
            let result = unsafe {
                model_metadata_lookup_entry(
                    source[8..40].as_ptr(),
                    extents[0],
                    output[8..72].as_mut_ptr(),
                    extents[1],
                    workspace[8..8].as_mut_ptr(),
                    extents[2],
                )
            };
            assert_eq!(result, 0xffff_ffff);
            assert_eq!(source, original_source);
            assert_eq!(output, [0x62_u8; 80]);
            assert_eq!(workspace, [0x73_u8; 16]);
        }
    }
}
