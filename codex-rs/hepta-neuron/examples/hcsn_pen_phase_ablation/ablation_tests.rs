use super::*;

#[test]
fn frozen_scalar_rows_match_production_without_using_scalar_classes_as_labels()
-> Result<(), Box<dyn Error>> {
    let fixture = Path::new(env!("CARGO_MANIFEST_DIR")).join("fixtures");
    let model_pin: Digest32 =
        "2efca33c1270f0f38ca8489db93dbc4ca3326111a48700a3014efe792dcc4f74".parse()?;
    let bytes = read_pinned(&fixture.join("hcsn-pen-phase-v1.bin"), model_pin)?;
    let original = HcsnPenPhaseV1::load(&bytes, model_pin)?;
    let ablation = model::AblationModel::load(&bytes, model_pin)?;
    let rows = read_pinned(
        &fixture.join("hcsn-pen-phase-v1-rows.bin"),
        "284a5cc89d5de03322252d533c2d444b7a44ebc210d200e7afe23561a3507e10".parse()?,
    )?;
    assert_eq!(&rows[..8], b"HCPRAW01");
    for row in rows[12..].chunks_exact(61) {
        let points: [u8; 16] = row[2..18].try_into()?;
        let reference = original.predict(&points)?;
        let observed = ablation.predict(&points)?;
        assert_eq!(
            (reference.logits.map(f32::to_bits), reference.spike_count),
            (observed.logits.map(f32::to_bits), observed.spike_count)
        );
        assert_eq!(observed.trace.len(), 8 * 24);
        assert!(
            observed
                .trace
                .iter()
                .all(|entry| (0.0..=0.2).contains(&entry[5]))
        );
    }
    Ok(())
}

#[test]
fn csv_uses_original_seventeenth_label_and_rejects_invalid_rows() -> Result<(), Box<dyn Error>> {
    let good = b"0, 1,2,3,4,5,6,7,8,9,10,11,12,13,14,100,9\n";
    let rows = rows_from_csv(good, /*expected*/ 1)?;
    assert_eq!(
        (rows[0].points, rows[0].label),
        ([0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 100], 9)
    );
    assert!(rows_from_csv(good, /*expected*/ 2).is_err());
    for bad in [
        "0,1,2,3,4,5,6,7,8,9,10,11,12,13,14,101,9\n",
        "0,1,2,3,4,5,6,7,8,9,10,11,12,13,14,100,10\n",
        "0,1,2,3,4,5,6,7,8,9,10,11,12,13,14,9\n",
        "0,1,2,3,4,5,6,7,8,9,10,11,12,13,14,100,-1\n",
        "\n",
    ] {
        assert!(rows_from_csv(bad.as_bytes(), /*expected*/ 1).is_err());
    }
    Ok(())
}
