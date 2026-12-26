//! Regression cases transplanted from the executed R18 value-only projection.
//! Calls use the actual scoring helper and the actual pinned tabular model.
//! External FFI counters remain in the retained R18 measurement evidence.
use super::*;
use codex_hepta_bellman_operator::TabularOperatorArtifactV1;
use codex_hepta_bellman_operator::TabularOperatorCellV1;
use codex_hepta_bellman_operator::TabularPayloadPinV1;
use codex_hepta_bellman_operator::encode_tabular_payload_v1;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::Generation;
use pretty_assertions::assert_eq;

type ValueTestResult<T> = Result<T, Box<dyn std::error::Error + Send + Sync>>;

fn values_key_name(prefix: char, bytes: usize, ordinal: usize) -> String {
    assert!((8..=128).contains(&bytes));
    format!("{}{:07}", prefix.to_string().repeat(bytes - 7), ordinal)
}

fn values_fixture(
    sensors: usize,
    actions: usize,
    sensor_bytes: usize,
    action_bytes: usize,
) -> ValueTestResult<(LoadedTabularOperatorV1, TabularOperatorArtifactV1)> {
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
                sensor_id: StableId::new(values_key_name('s', sensor_bytes, sensor))?,
                action_id: StableId::new(values_key_name('a', action_bytes, action))?,
                sample_count: 1,
                mean_target: value,
                minimum_target: value,
                maximum_target: value,
                evidence_digest: Digest32::from_array(evidence),
            });
        }
    }
    let digest = Digest32::from_array([7; 32]);
    let artifact = TabularOperatorArtifactV1 {
        artifact_id: StableId::new("artifact:lookup-projection")?,
        producer_id: StableId::new("producer:lookup-projection")?,
        generation: Generation::new(/*value*/ 1)?,
        objective_digest: digest,
        dataset_digest: digest,
        sensor_core_digest: digest,
        training_profile_digest: digest,
        cells,
        artifact_digest: digest,
        authority: AuthorityPosture::DENY_ALL,
    };
    // Use the repository's complete public admission, including payload pin.
    // The executed projection used these same cells and full original encoder.
    let bytes = encode_tabular_payload_v1(&artifact)?;
    let pin = TabularPayloadPinV1 {
        payload_digest: Digest32::of_bytes(&bytes),
        artifact_digest: artifact.artifact_digest,
        objective_digest: artifact.objective_digest,
        dataset_digest: artifact.dataset_digest,
        sensor_core_digest: artifact.sensor_core_digest,
        training_profile_digest: artifact.training_profile_digest,
        generation: artifact.generation,
    };
    let model = LoadedTabularOperatorV1::from_pinned_payload(&bytes, &pin)?;
    Ok((model, artifact))
}

fn values_original(
    artifact: &TabularOperatorArtifactV1,
    sensor: &StableId,
    action: &StableId,
) -> Result<FixedQ32, TabularPayloadError> {
    // Independent original Rust lookup, used only as this test's oracle.
    artifact
        .cells
        .binary_search_by(|cell| (&cell.sensor_id, &cell.action_id).cmp(&(sensor, action)))
        .map(|index| artifact.cells[index].mean_target)
        .map_err(|_| TabularPayloadError::UnsupportedCell)
}

#[test]
fn values_scoring_keeps_all1024_ordinals_and_two_native_calls() -> ValueTestResult<()> {
    use std::cell::Cell;
    let (model, artifact) = values_fixture(
        /*sensors*/ 2, /*actions*/ 128, /*sensor_bytes*/ 128,
        /*action_bytes*/ 128,
    )?;
    let sensor = StableId::new(values_key_name('s', /*bytes*/ 128, /*ordinal*/ 1))?;
    let actions = (0..1024)
        .map(|i| StableId::new(values_key_name('a', /*bytes*/ 128, (i * 37) % 128)))
        .collect::<Result<Vec<_>, _>>()?;
    let expected = actions
        .iter()
        .enumerate()
        .map(|(i, action)| {
            values_original(&artifact, &sensor, action).map(|value| (i, value.raw()))
        })
        .collect::<Result<Vec<_>, _>>()?;
    let encoded = Cell::new(/*value*/ 0);
    let actual = score(&model, &sensor, &actions, |action| {
        encoded.set(encoded.get() + 1);
        Ok(action.clone())
    })
    .map_err(|e| format!("{e:?}"))?;
    assert_eq!(actual, expected);
    assert_eq!(encoded.get(), 1024);
    Ok(())
}

#[test]
fn second_window_missing_precedes_deferred_action_encoding_error() -> ValueTestResult<()> {
    use std::cell::Cell;
    let (model, _) = values_fixture(
        /*sensors*/ 1, /*actions*/ 128, /*sensor_bytes*/ 8, /*action_bytes*/ 8,
    )?;
    let sensor = StableId::new(values_key_name('s', /*bytes*/ 8, /*ordinal*/ 0))?;
    let items = (0..1024).collect::<Vec<_>>();
    let encoded = Cell::new(/*value*/ 0);
    let actual = score(&model, &sensor, &items, |index| {
        encoded.set(encoded.get() + 1);
        if *index == 800 {
            Err("deferred-second-window-encoding".to_owned())
        } else if *index == 700 {
            StableId::new("missing-action").map_err(|e| e.to_string())
        } else {
            StableId::new(values_key_name('a', /*bytes*/ 8, *index % 128))
                .map_err(|e| e.to_string())
        }
    });
    assert_eq!(actual, Err(BatchScoreError::UnsupportedCell));
    assert_eq!(encoded.get(), 801);
    Ok(())
}

#[test]
fn first_action_encoding_error_keeps_empty_native_prefix() -> ValueTestResult<()> {
    let (model, _) = values_fixture(
        /*sensors*/ 1, /*actions*/ 1, /*sensor_bytes*/ 8, /*action_bytes*/ 8,
    )?;
    let sensor = StableId::new("missing-sensor")?;
    assert_eq!(
        score(&model, &sensor, &[0], |_| Err("first-encoding".to_owned())),
        Err(BatchScoreError::Prediction("first-encoding".to_owned()))
    );
    Ok(())
}
