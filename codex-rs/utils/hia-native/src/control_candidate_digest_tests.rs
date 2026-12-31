use super::CandidateDigestAbiError;
use super::admit_result;
use super::checked_extent;
use super::control_candidate_digest;
use crate::NativeBuffer;

type TestResult = Result<(), Box<dyn std::error::Error>>;

fn put_word(bytes: &mut [u8], offset: usize, value: u64) -> TestResult {
    let end = offset.checked_add(8).ok_or("fixture offset overflow")?;
    bytes
        .get_mut(offset..end)
        .ok_or("fixture word outside frame")?
        .copy_from_slice(&value.to_le_bytes());
    Ok(())
}

fn word(bytes: &[u8], offset: usize) -> Result<u64, Box<dyn std::error::Error>> {
    let end = offset.checked_add(8).ok_or("reply offset overflow")?;
    let raw: [u8; 8] = bytes
        .get(offset..end)
        .ok_or("reply word outside frame")?
        .try_into()?;
    Ok(u64::from_le_bytes(raw))
}

fn empty_request() -> [u8; 32] {
    let mut source = [0; 32];
    source[..8].copy_from_slice(&1_u64.to_le_bytes());
    source
}

#[test]
fn length_checks_retain_the_actual_safe_slice_domain() -> TestResult {
    let maximum = isize::MAX.unsigned_abs();
    let too_large = maximum.checked_add(1).ok_or("extent fixture overflow")?;
    for buffer in [
        NativeBuffer::Source,
        NativeBuffer::Output,
        NativeBuffer::Workspace,
    ] {
        assert_eq!(checked_extent(buffer, 0), Ok(0));
        assert_eq!(checked_extent(buffer, 1_048_577), Ok(1_048_577));
        assert_eq!(checked_extent(buffer, maximum), Ok(u64::try_from(maximum)?));
        assert_eq!(
            checked_extent(buffer, too_large),
            Err(CandidateDigestAbiError::InvalidBufferExtent {
                buffer,
                actual: too_large,
            })
        );
    }
    Ok(())
}

#[test]
fn only_the_fixed_complete_reply_length_is_success() {
    assert_eq!(admit_result(64, 64), Ok(64));
    assert_eq!(admit_result(64, 1_048_577), Ok(64));
    assert_eq!(
        admit_result(64, 63),
        Err(CandidateDigestAbiError::InvalidResult(64))
    );
    for value in [0, 1, 63, 65, 1_u64 << 32, u64::MAX] {
        assert_eq!(
            admit_result(value, 1_048_577),
            Err(CandidateDigestAbiError::InvalidResult(value))
        );
    }
    assert_eq!(
        admit_result(0xffff_ffff, 0),
        Err(CandidateDigestAbiError::InvalidRequest)
    );
    assert_eq!(
        admit_result(0xffff_fffe, 0),
        Err(CandidateDigestAbiError::InsufficientBuffer)
    );
}

#[test]
fn actual_source_larger_than_one_mib_reaches_the_fixed_native_symbol() -> TestResult {
    let count = 8_192_usize;
    let source_bytes = 32 + 328 + count * 136;
    let required_workspace = 640 + 16 * (1 + count);
    let mut source = vec![0; source_bytes];
    put_word(&mut source, 0, 1)?;
    put_word(&mut source, 8, 1)?;
    put_word(&mut source, 16, u64::try_from(count)?)?;
    put_word(&mut source, 24, u64::try_from(source_bytes - 32)?)?;
    put_word(&mut source, 32, 1)?;
    source[40] = b'C';
    put_word(&mut source, 168, 1)?;
    source[176] = b'O';
    put_word(&mut source, 336, u64::try_from(count)?)?;
    for index in 0..count {
        let offset = 360 + index * 136;
        put_word(&mut source, offset, 1)?;
        source[offset + 8] = b'z';
    }
    assert!(source.len() > 1_048_576);
    let original_source = source.clone();
    let mut output = vec![0xa5; 64 + 17];
    let mut workspace = vec![0x5a; required_workspace + 13];
    assert_eq!(
        control_candidate_digest(&source, &mut output, &mut workspace),
        Ok(64)
    );
    assert!(source == original_source, "native changed the source");
    assert_eq!(word(&output, 0)?, 1);
    assert_eq!(word(&output, 8)?, 1);
    assert_eq!(
        word(&output, 16)?,
        39 + 52 + 1 + 1 + u64::try_from(count)? * 5
    );
    assert_eq!(word(&output, 24)?, u64::try_from(required_workspace)?);
    assert!(output[64..].iter().all(|byte| *byte == 0xa5));
    assert!(
        workspace[required_workspace..]
            .iter()
            .all(|byte| *byte == 0x5a)
    );
    assert!(workspace[128..320].iter().all(|byte| *byte == 0x5a));
    Ok(())
}

#[test]
fn actual_output_and_workspace_over_one_mib_preserve_unused_tails() -> TestResult {
    let source = empty_request();
    let mut output = vec![0xa5; 1_048_577];
    let mut workspace = vec![0x5a; 1_048_577];
    assert_eq!(
        control_candidate_digest(&source, &mut output, &mut workspace),
        Ok(64)
    );
    assert_eq!(source, empty_request());
    assert_eq!(word(&output, 8)?, 0);
    assert_eq!(word(&output, 16)?, 39);
    assert_eq!(word(&output, 24)?, 640);
    assert!(output[64..].iter().all(|byte| *byte == 0xa5));
    assert!(workspace[640..].iter().all(|byte| *byte == 0x5a));
    assert!(workspace[128..320].iter().all(|byte| *byte == 0x5a));
    Ok(())
}

#[test]
fn invalid_source_precedes_short_capacity_and_mutates_neither_buffer() -> TestResult {
    let mut source = empty_request();
    put_word(&mut source, 0, 2)?;
    let original_source = source;
    let mut output = vec![0xa5; 63];
    let mut workspace = vec![0x5a; 639];
    assert_eq!(
        control_candidate_digest(&source, &mut output, &mut workspace),
        Err(CandidateDigestAbiError::InvalidRequest)
    );
    assert_eq!(source, original_source);
    assert!(output.iter().all(|byte| *byte == 0xa5));
    assert!(workspace.iter().all(|byte| *byte == 0x5a));
    Ok(())
}

#[test]
fn valid_frame_with_short_output_or_workspace_is_nonmutating() {
    let source = empty_request();
    for (output_bytes, workspace_bytes) in [(63, 640), (64, 639)] {
        let mut output = vec![0xa5; output_bytes];
        let mut workspace = vec![0x5a; workspace_bytes];
        assert_eq!(
            control_candidate_digest(&source, &mut output, &mut workspace),
            Err(CandidateDigestAbiError::InsufficientBuffer)
        );
        assert_eq!(source, empty_request());
        assert!(output.iter().all(|byte| *byte == 0xa5));
        assert!(workspace.iter().all(|byte| *byte == 0x5a));
    }
}
