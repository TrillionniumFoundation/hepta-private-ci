use super::*;
use crate::HcsnQviBoundaryOutputParametersV2;
use pretty_assertions::assert_eq;

type TestResult = Result<(), Box<dyn std::error::Error>>;

fn fixture() -> Result<(HcsnQviBoundaryOutputModelV2, HcsnQviAllBoundaryControlParametersV2), HcsnQviBoundaryOutputErrorV2> {
    let output = HcsnQviBoundaryOutputModelV2::from_parameters(HcsnQviBoundaryOutputParametersV2 {
        checkpoint_digest: Digest32::of_bytes(b"untrained-all8-control-fixture"),
        source_checkpoint_digest: Digest32::of_bytes(b"untrained-previous-fixture"),
        observed_fit_mean: [0.0; 64], encoder_weights: [[0.0; 5]; 64],
        encoder_bias: [0.0; 5], body: [0.0; 76], initial_boundary: [[0.0; 6]; 8],
        head_weights: [[0.0; 42]; 8], head_bias: [0.0; 42],
    })?;
    let p = HcsnQviAllBoundaryControlParametersV2 {
        binding: HcsnQviAllBoundaryControlBindingV2 {
            checkpoint_digest: output.parameters().checkpoint_digest,
            previous_checkpoint_digest: output.parameters().source_checkpoint_digest,
            run_identity_digest: Digest32::of_bytes(b"untrained-run-identity"),
            output_model_digest: output.digest(),
        },
        driver_raw: std::array::from_fn(|i| std::array::from_fn(|j| (i * 5 + j) as f64 / 16.0)),
        actor_weights: std::array::from_fn(|i| std::array::from_fn(|j| (i * 3 + j) as f64 / 64.0)),
        actor_bias: [-0.0, f64::from_bits(/*v*/ 1), 0.25],
    };
    Ok((output, p))
}

#[test]
fn all8_control_codec_preserves_words_and_rejects_legacy_and_changed_profile() -> TestResult {
    let (output, p) = fixture()?;
    let model = HcsnQviAllBoundaryControlModelV2::from_parameters(output.clone(), p.clone(), p.binding)?;
    let bytes = model.encode();
    let decoded = HcsnQviAllBoundaryControlModelV2::decode(output.clone(), &bytes, p.binding)?;
    assert_eq!((decoded.encode(), decoded.digest(), decoded.parameters(), decoded.output_model().encode()),
               (bytes.clone(), model.digest(), &p, output.encode()));
    for offset in [7, 11, 15, 147, 151, 155, 159, 167, 175, 183] {
        let mut invalid = bytes.clone(); invalid[offset] ^= 1;
        assert_eq!(HcsnQviAllBoundaryControlModelV2::decode(output.clone(), &invalid, p.binding).err(),
                   Some(HcsnQviAllBoundaryControlErrorV2::Envelope));
    }
    let mut legacy = bytes.clone(); legacy[..8].copy_from_slice(b"HCSNC001");
    assert_eq!(HcsnQviAllBoundaryControlModelV2::decode(output.clone(), &legacy, p.binding).err(),
               Some(HcsnQviAllBoundaryControlErrorV2::Envelope));
    assert!(HcsnQviAllBoundaryControlModelV2::decode(output.clone(), &bytes[..bytes.len()-1], p.binding).is_err());
    let mut extra = bytes; extra.push(/*value*/ 0);
    assert!(HcsnQviAllBoundaryControlModelV2::decode(output, &extra, p.binding).is_err());
    Ok(())
}

#[test]
fn all8_control_requires_exact_external_and_inner_bindings_and_finite_parameters() -> TestResult {
    let (output, p) = fixture()?;
    let model = HcsnQviAllBoundaryControlModelV2::from_parameters(output.clone(), p.clone(), p.binding)?;
    for offset in [16, 48, 80, 112] {
        let mut changed = model.encode(); changed[offset] ^= 1;
        assert_eq!(HcsnQviAllBoundaryControlModelV2::decode(output.clone(), &changed, p.binding).err(),
                   Some(HcsnQviAllBoundaryControlErrorV2::Binding));
    }
    let mut changed_output = output.parameters().clone(); changed_output.head_bias[0] = 1.0;
    assert_eq!(HcsnQviAllBoundaryControlModelV2::decode(
        HcsnQviBoundaryOutputModelV2::from_parameters(changed_output)?, &model.encode(), p.binding).err(),
        Some(HcsnQviAllBoundaryControlErrorV2::Binding));
    let mut no_origin = p.clone(); no_origin.binding.run_identity_digest = Digest32::ZERO;
    assert_eq!(HcsnQviAllBoundaryControlModelV2::from_parameters(
        output.clone(), no_origin.clone(), no_origin.binding).err(),
        Some(HcsnQviAllBoundaryControlErrorV2::Binding));
    for bad in [f64::NAN, f64::INFINITY, 16.01] {
        let mut changed = p.clone(); changed.driver_raw[1][4] = bad;
        assert_eq!(HcsnQviAllBoundaryControlModelV2::from_parameters(output.clone(), changed, p.binding).err(),
                   Some(HcsnQviAllBoundaryControlErrorV2::Parameters));
    }
    Ok(())
}
