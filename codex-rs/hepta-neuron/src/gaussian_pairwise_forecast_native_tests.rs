use pretty_assertions::assert_eq;

use super::*;
use crate::GaussianPairwiseFrameV1;

const MODEL: &[u8] = include_bytes!("../fixtures/gaussian_pairwise_v1/model.bin");
const SEED: &[u8] = include_bytes!("../fixtures/gaussian_pairwise_v1/native_seed.bin");
const FIRST: &[u8] = include_bytes!("../fixtures/gaussian_pairwise_v1/native_t1.bin");
const LAST: &[u8] = include_bytes!("../fixtures/gaussian_pairwise_v1/native_t64.bin");

#[test]
fn formal_forecast_matches_original_three_complete_capture_outputs() {
    // Original 46-call research capture, NATIVE_CASES_R0.csv blob 5dbe75f20963ed37b3c9828b40eb69562afae33c.
    // This gate must execute the newly admitted static product, not reuse that call receipt.
    for (raw, expected_bits) in [
        (SEED, 0x3fe0_0000_0000_0000_u64),
        (FIRST, 0x3fda_aaaa_aaaa_aaac),
        (LAST, 0x3f9f_0ff4_d356_61c3),
    ] {
        let frame = GaussianPairwiseFrameV1::decode_numeric(raw).unwrap();
        let request = GaussianPairwiseForecastRequestV1::capture(MODEL, &frame).unwrap();
        let before = request.clone();
        let attempt =
            request.execute_local_forecast_native(GaussianPairwiseForecastPurposeV1::FreshRead);
        assert_eq!(attempt.identity, *request.identity());
        assert_eq!(
            attempt.admitted_archive_sha256,
            codex_utils_hia_native::GAUSSIAN_PAIRWISE_FORECAST_ARCHIVE_SHA256
        );
        let result = attempt.result.unwrap();
        assert_eq!(result.as_bytes(), expected_bits.to_le_bytes());
        assert_eq!(result.verify_request(&request), Ok(()));
        assert_eq!(request, before);
        assert_eq!(frame.as_bytes(), raw);
    }
}

#[test]
fn formal_forecast_rejects_shape_model_and_state_sum_without_writing_output() {
    let frame = GaussianPairwiseFrameV1::decode_numeric(SEED).unwrap();
    let request = GaussianPairwiseForecastRequestV1::capture(MODEL, &frame).unwrap();
    let mut cases = Vec::new();
    cases.push((
        request.as_bytes()[..request.as_bytes().len() - 1].to_vec(),
        NativeAbiError::InvalidRequest,
    ));
    let mut model_nan = request.as_bytes().to_vec();
    model_nan[32 + 128..32 + 136].copy_from_slice(&0x7ff8_0000_0000_0000_u64.to_le_bytes());
    cases.push((model_nan, NativeAbiError::InvalidRequest));
    let mut wrong_sum = request.as_bytes().to_vec();
    wrong_sum[1744 + 160..1744 + 168].copy_from_slice(&0x3ff0_0000_0000_0000_u64.to_le_bytes());
    cases.push((wrong_sum, NativeAbiError::InvalidResult(0xffff_fffd)));
    for (source, expected_error) in cases {
        let before = source.clone();
        let mut output = [0xa5; 8];
        assert_eq!(
            codex_utils_hia_native::gaussian_pairwise_forecast(&source, &mut output, &mut []),
            Err(expected_error)
        );
        assert_eq!(output, [0xa5; 8]);
        assert_eq!(source, before);
    }
}
