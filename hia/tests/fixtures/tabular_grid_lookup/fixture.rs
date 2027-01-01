type ProjectionResult<T> = Result<T, Box<dyn std::error::Error + Send + Sync>>;

fn key_name(prefix: char, bytes: usize, ordinal: usize) -> String {
    assert!((8..=128).contains(&bytes));
    format!("{}{:07}", prefix.to_string().repeat(bytes - 7), ordinal)
}

fn fixture_with_cells(
    cells: Vec<TabularOperatorCellV1>,
) -> ProjectionResult<(LoadedTabularOperatorV1, usize)> {
    let digest = Digest32::from_array([7; 32]);
    let artifact = TabularOperatorArtifactV1 {
        artifact_id: StableId::new("artifact:lookup-projection")?,
        producer_id: StableId::new("producer:lookup-projection")?,
        generation: Generation::new(1)?,
        objective_digest: digest,
        dataset_digest: digest,
        sensor_core_digest: digest,
        training_profile_digest: digest,
        cells,
        artifact_digest: digest,
        authority: AuthorityPosture::DENY_ALL,
    };
    // Execute the complete original validator and encoder once outside timing.
    // Independent payload-pin/hash and registry admission are not projected.
    let encoded = encode_tabular_payload_v1(&artifact)?;
    let payload_bytes = encoded.len();
    drop(encoded);
    Ok((LoadedTabularOperatorV1 { artifact }, payload_bytes))
}

fn fixture(
    sensors: usize,
    actions: usize,
    sensor_bytes: usize,
    action_bytes: usize,
) -> ProjectionResult<(LoadedTabularOperatorV1, usize)> {
    let mut cells = Vec::with_capacity(sensors * actions);
    let values = [i64::MIN, i64::MIN + 1, -1, 0, 1, i64::MAX - 1, i64::MAX];
    for sensor in 0..sensors {
        for action in 0..actions {
            let ordinal = cells.len();
            let value = FixedQ32::from_raw(values[ordinal % values.len()]);
            let mut evidence = [0_u8; 32];
            evidence[..8].copy_from_slice(&(ordinal as u64 + 1).to_be_bytes());
            evidence[8..16].copy_from_slice(&(value.raw() as u64).to_be_bytes());
            cells.push(TabularOperatorCellV1 {
                sensor_id: StableId::new(key_name('s', sensor_bytes, sensor))?,
                action_id: StableId::new(key_name('a', action_bytes, action))?,
                sample_count: 1,
                mean_target: value,
                minimum_target: value,
                maximum_target: value,
                evidence_digest: Digest32::from_array(evidence),
            });
        }
    }
    fixture_with_cells(cells)
}
