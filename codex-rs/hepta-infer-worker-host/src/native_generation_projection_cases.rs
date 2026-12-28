//! Four fixed byte/shape/numerical cases; no pretrained quality claim.
use super::*;
use pretty_assertions::assert_eq;
use pretty_assertions::assert_ne;

#[test]
fn native_projection_exact_bytes_and_nonconstant_rows() -> issuer::Result<()> {
    let config = empty_config();
    let base = initial_query(&config, "nonconstant")?;
    let query = NativeGenerationStepQueryV1::new(
        &config,
        &native_profile()?,
        1,
        base.decision(),
        "nonconstant".into(),
        &"A".repeat(512),
        "",
        Some("fixed actual prompt"),
    )?;
    let mut encoder = encoder()?;
    let template = numeric_template(&query, &encoder);
    let now = unix_ms()?;
    let result = encoder.encode(&query, &template, d("source-frontier"), now + 60_000, now)?;
    let active = query.encoder_input_bytes().len().div_ceil(128);
    assert_eq!(result.sequence().shape(), (32, 2));
    assert_ne!(result.query_digest(), result.stem_source_digest());
    assert_eq!(
        result.sequence().identity().base.input_digest,
        result.stem_source_digest()
    );
    let mut expected = vec![0; 64];
    for (row, bytes) in query.encoder_input_bytes().chunks(128).enumerate() {
        expected[2 * row] = i64::from(bytes[0]) << 16;
        expected[2 * row + 1] = i64::from(*bytes.get(1).unwrap_or(&0)) << 16;
    }
    assert_eq!(result.sequence().values_q24(), expected.as_slice());
    assert!(
        expected
            .chunks(2)
            .take(active)
            .any(|row| row != &expected[0..2])
    );
    assert_eq!(
        result.sequence().mask(),
        (0..32)
            .map(|row| u8::from(row < active))
            .collect::<Vec<_>>()
            .as_slice()
    );
    assert_eq!(
        encoder.work().encoder_macs_reserved,
        (active * 128 * 2) as u64
    );
    assert_eq!(
        encoder.work().encoder_macs_completed,
        encoder.work().encoder_macs_reserved
    );
    assert_eq!(encoder.work().encoder_calls_completed, 1);
    Ok(())
}

#[test]
fn native_projection_fixed_shape_mask_preserves_complete_length() -> issuer::Result<()> {
    let config = empty_config();
    let profile = native_profile()?;
    let first = initial_query(&config, "shape")?;
    let second = NativeGenerationStepQueryV1::new(
        &config,
        &profile,
        1,
        first.decision(),
        "shape".into(),
        &"complete task bytes ".repeat(30),
        "",
        Some("fixed actual prompt"),
    )?;
    let mut encoder = encoder()?;
    let template = numeric_template(&first, &encoder);
    let now = unix_ms()?;
    let a = encoder.encode(&first, &template, d("source-frontier"), now + 60_000, now)?;
    let b = encoder.encode(&second, &template, d("source-frontier"), now + 60_000, now)?;
    assert_eq!(a.sequence().shape(), b.sequence().shape());
    assert_ne!(a.query_digest(), b.query_digest());
    assert_ne!(a.stem_source_digest(), b.stem_source_digest());
    assert_ne!(a.sequence().mask(), b.sequence().mask());
    assert_eq!(a.sequence().values_q24().len(), 64);
    assert_eq!(b.sequence().values_q24().len(), 64);
    assert_eq!(
        encoder.work().conversion_bytes,
        (first.encoder_input_bytes().len() + second.encoder_input_bytes().len()) as u64
    );
    Ok(())
}

#[test]
fn native_projection_rejects_wrong_identity_expiry_and_capacity_before_forward()
-> issuer::Result<()> {
    let config = empty_config();
    let query = initial_query(&config, "reject")?;
    let mut encoder = encoder()?;
    let template = numeric_template(&query, &encoder);
    let now = unix_ms()?;
    let mut wrong = template.clone();
    wrong.base.encoder_digest = d("different original model");
    assert!(
        encoder
            .encode(&query, &wrong, d("source-frontier"), now + 60_000, now)
            .is_err()
    );
    assert!(
        encoder
            .encode(&query, &template, d("source-frontier"), now, now)
            .is_err()
    );
    let large = NativeGenerationStepQueryV1::new(
        &config,
        &native_profile()?,
        1,
        query.decision(),
        "reject".into(),
        &"x".repeat(5000),
        "",
        Some("fixed actual prompt"),
    )?;
    assert!(
        encoder
            .encode(&large, &template, d("source-frontier"), now + 60_000, now)
            .is_err()
    );
    assert_eq!(encoder.work(), &NativeProjectionWorkV1::default());
    assert!(NativeProjectionEncoderV1::new(256, 128, 3, vec![0; 384], vec![0; 3]).is_err());
    Ok(())
}

#[tokio::test]
async fn native_projection_real_cell_and_nonconstant_action_values() -> issuer::Result<()> {
    let (policy, mut provider, query) = fixture(false, true)?;
    let use_at = NativeGenerationUseV1::Admission { now_ms: unix_ms()? };
    let current = provider.produce(&policy, &query, &use_at).await?;
    let positive: Vec<_> = query
        .encoder_input_bytes()
        .chunks(128)
        .map(|bytes| (i64::from(bytes[0]) << 16) / 2)
        .collect();
    let expected = rounded_mean(&positive) * 256;
    let rows = &current.evaluation().base.evaluated_candidates;
    let score = |id_value: &str| {
        rows.iter()
            .find(|row| row.candidate_id.as_str() == id_value)
            .expect("complete real candidate")
            .utility[0]
            .value
            .raw()
    };
    assert_eq!(score("native:state:0:refine:0"), expected);
    assert_eq!(score("native:state:0:refine:1"), -expected);
    assert_eq!(score("abstain"), 0);
    assert!(expected > 0);
    // Existing DP selection remains merely feasible; do not call it NDU optimal.
    assert_ne!(
        current.evaluation().base.advisory_recommendation.as_ref(),
        Some(query.selected_candidate())
    );
    assert!(
        rows.iter()
            .any(|row| &row.candidate_id == query.selected_candidate())
    );
    assert_ne!(
        current.cell().source_identity().base.input_digest,
        query.encoder_input_digest()
    );
    assert_eq!(
        current.cell().cell_receipt().authority,
        codex_hepta_types::AuthorityPosture::DENY_ALL
    );
    assert_eq!(provider.work().encoder_calls_completed, 1);
    assert_eq!(provider.work().reader_calls_completed, 1);
    Ok(())
}
