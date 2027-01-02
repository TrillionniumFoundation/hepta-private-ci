use super::*;
use crate::TabularOperatorPlanV1;
use crate::TabularOperatorSampleV1;
use crate::fit_tabular_operator_strict_v2;
use std::collections::BTreeSet;
use std::fs::OpenOptions;
use std::fs::{self};
use std::io::Write;
use std::process::Command;
use std::time::SystemTime;
use std::time::UNIX_EPOCH;

fn id(text: &str) -> StableId {
    StableId::new(text).expect("fixture identity")
}
fn hash(text: &str) -> Digest32 {
    Digest32::of_bytes(text.as_bytes())
}
fn fitted(generation: u64, target: i64) -> TabularOperatorArtifactV1 {
    fit_tabular_operator_strict_v2(TabularOperatorPlanV1 {
        artifact_id: id(&format!("operator-{generation}")),
        producer_id: id("trainer"),
        generation: Generation::new(generation).expect("generation"),
        objective_digest: hash("fixed-objective"),
        dataset_digest: hash(&format!("dataset-{generation}")),
        sensor_core_digest: hash("sensor-core"),
        training_profile_digest: hash("tabular"),
        minimum_samples_per_cell: 2,
        sensor_ids: vec![id("state")],
        action_ids: vec![id("read")],
        samples: vec![
            TabularOperatorSampleV1 {
                sample_id: id("observation-a"),
                sensor_id: id("state"),
                action_id: id("read"),
                target: FixedQ32::from_raw(target - 2),
                evidence_digest: hash("independent-a"),
            },
            TabularOperatorSampleV1 {
                sample_id: id("observation-b"),
                sensor_id: id("state"),
                action_id: id("read"),
                target: FixedQ32::from_raw(target + 2),
                evidence_digest: hash("independent-b"),
            },
        ],
    })
    .expect("actual strict tabular fit")
}
fn pin(artifact: &TabularOperatorArtifactV1, bytes: &[u8]) -> TabularPayloadPinV1 {
    TabularPayloadPinV1 {
        payload_digest: Digest32::of_bytes(bytes),
        artifact_digest: artifact.artifact_digest,
        objective_digest: artifact.objective_digest,
        dataset_digest: artifact.dataset_digest,
        sensor_core_digest: artifact.sensor_core_digest,
        training_profile_digest: artifact.training_profile_digest,
        generation: artifact.generation,
    }
}

#[test]
fn actual_fit_serializes_and_predicts_with_no_mutable_loaded_surface() {
    let artifact = fitted(/*generation*/ 2, /*target*/ 7);
    let bytes = encode_tabular_payload_v1(&artifact).expect("encode");
    let loaded = LoadedTabularOperatorV1::from_pinned_payload(&bytes, &pin(&artifact, &bytes))
        .expect("admit");
    let prediction = loaded.predict(&id("state"), &id("read")).expect("predict");
    assert_eq!(prediction.value.raw(), 7);
    assert!(prediction.synthetic);
    assert!(prediction.learned);
    assert!(!prediction.authority.grants_any());
    assert_eq!(
        loaded.predict(&id("unknown"), &id("read")),
        Err(TabularPayloadError::UnsupportedCell)
    );
}

#[test]
fn independent_pin_and_all_truncations_are_checked() {
    let artifact = fitted(/*generation*/ 2, /*target*/ 7);
    let bytes = encode_tabular_payload_v1(&artifact).expect("encode");
    let original = pin(&artifact, &bytes);
    for index in 0..bytes.len() {
        let mut altered = bytes.clone();
        altered[index] ^= 1;
        assert!(LoadedTabularOperatorV1::from_pinned_payload(&altered, &original).is_err());
        let truncated = &bytes[..index];
        let mut matching = original.clone();
        matching.payload_digest = Digest32::of_bytes(truncated);
        assert!(LoadedTabularOperatorV1::from_pinned_payload(truncated, &matching).is_err());
    }
    for operation in 0..7 {
        let mut stale = original.clone();
        match operation {
            0 => stale.artifact_digest = hash("other-artifact"),
            1 => stale.objective_digest = hash("other-objective"),
            2 => stale.dataset_digest = hash("other-dataset"),
            3 => stale.sensor_core_digest = hash("other-core"),
            4 => stale.training_profile_digest = hash("other-profile"),
            5 => stale.generation = Generation::new(/*value*/ 3).expect("other generation"),
            6 => stale.artifact_digest = Digest32::ZERO,
            _ => unreachable!(),
        }
        assert_eq!(
            LoadedTabularOperatorV1::from_pinned_payload(&bytes, &stale),
            Err(TabularPayloadError::Binding)
        );
    }
    let mut trailing = bytes;
    trailing.push(0);
    assert!(
        LoadedTabularOperatorV1::from_pinned_payload(&trailing, &pin(&artifact, &trailing))
            .is_err()
    );
}

#[test]
fn invalid_statistics_grid_and_authority_cannot_be_encoded() {
    let artifact = fitted(/*generation*/ 2, /*target*/ 7);
    for operation in 0..4 {
        let mut invalid = artifact.clone();
        match operation {
            0 => invalid.cells[0].sample_count = 0,
            1 => invalid.cells[0].minimum_target = FixedQ32::from_raw(/*raw*/ 20),
            2 => invalid.cells.push(invalid.cells[0].clone()),
            3 => invalid.cells[0].evidence_digest = Digest32::ZERO,
            _ => unreachable!(),
        }
        assert!(encode_tabular_payload_v1(&invalid).is_err());
    }
    let mut empty = artifact;
    empty.cells.clear();
    assert_eq!(
        encode_tabular_payload_v1(&empty),
        Err(TabularPayloadError::Bounds)
    );
}

#[test]
fn host_pinning_cannot_admit_impossible_sample_statistics() {
    let artifact = fitted(/*generation*/ 2, /*target*/ 7);
    let bytes = encode_tabular_payload_v1(&artifact).expect("encode");
    // This one-cell fixture ends with count, mean, min, max, evidence digest.
    let statistics = bytes.len() - (4 + 3 * 8 + 32);
    for (count, mean) in [(1_u32, 7_i64), (2, 5)] {
        let mut malformed = bytes.clone();
        malformed[statistics..statistics + 4].copy_from_slice(&count.to_be_bytes());
        malformed[statistics + 4..statistics + 12].copy_from_slice(&mean.to_be_bytes());
        assert_eq!(
            LoadedTabularOperatorV1::from_pinned_payload(&malformed, &pin(&artifact, &malformed)),
            Err(TabularPayloadError::Grid)
        );
    }
}

#[test]
fn loaded_process_predicts_only_the_host_pinned_candidate() {
    if let Some(path) = std::env::var_os("HEPTA_TEST_TABULAR_PAYLOAD") {
        let bytes = fs::read(path).expect("candidate payload");
        let generation: u64 = std::env::var("HEPTA_TEST_TABULAR_GENERATION")
            .expect("generation")
            .parse()
            .expect("u64");
        let expected: i64 = std::env::var("HEPTA_TEST_TABULAR_VALUE")
            .expect("value")
            .parse()
            .expect("i64");
        // Fixture-only independent host metadata. No training occurs in this child.
        let digest = std::env::var("HEPTA_TEST_TABULAR_PIN")
            .expect("pin")
            .parse::<Digest32>()
            .expect("digest");
        let mut decoded = decode(&bytes).expect("bounded payload");
        let mut admission = pin(&decoded, &bytes);
        admission.payload_digest = digest;
        admission.generation = Generation::new(generation).expect("generation");
        // Public source values cannot mutate the already-loaded private value.
        let loaded =
            LoadedTabularOperatorV1::from_pinned_payload(&bytes, &admission).expect("pinned load");
        decoded.cells[0].mean_target = FixedQ32::from_raw(/*raw*/ 999);
        let actual = loaded
            .predict(&id("state"), &id("read"))
            .expect("predict")
            .value
            .raw();
        assert_eq!(actual, expected);
        // libtest may print the test name without a trailing newline before this record.
        println!("\ntabular-observation:{}:{actual}", std::process::id());
    } else {
        actual_fit_serializes_and_predicts_with_no_mutable_loaded_surface();
    }
}

#[test]
fn distinct_process_load_changes_prediction_and_rolls_back_without_retraining() {
    let root = std::env::temp_dir().join(format!(
        "hepta-tabular-{}-{}",
        std::process::id(),
        SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .expect("clock")
            .as_nanos()
    ));
    fs::create_dir(&root).expect("private fixture directory");
    let mut pids = BTreeSet::new();
    let baseline = fitted(/*generation*/ 1, /*target*/ 1);
    let candidate = fitted(/*generation*/ 2, /*target*/ 7);
    let mut persisted = Vec::new();
    for artifact in [&baseline, &candidate] {
        let bytes = encode_tabular_payload_v1(artifact).expect("encode");
        let path = root.join(artifact.artifact_id.as_str());
        let mut file = OpenOptions::new()
            .write(true)
            .create_new(true)
            .open(&path)
            .expect("create-only");
        file.write_all(&bytes).expect("write");
        file.sync_all().expect("sync");
        drop(file);
        persisted.push((path, Digest32::of_bytes(&bytes)));
    }
    // Select the same immutable predecessor file for rollback; no fitting or
    // rewriting occurs between these three independent process launches.
    for (index, generation, target) in [(0, 1, 1), (1, 2, 7), (0, 1, 1)] {
        let (path, payload_digest) = &persisted[index];
        let output = Command::new(std::env::current_exe().expect("executable"))
            .args([
                "--exact",
                "loaded::tests::loaded_process_predicts_only_the_host_pinned_candidate",
                "--nocapture",
            ])
            .env("HEPTA_TEST_TABULAR_PAYLOAD", path)
            .env("HEPTA_TEST_TABULAR_GENERATION", generation.to_string())
            .env("HEPTA_TEST_TABULAR_VALUE", target.to_string())
            .env("HEPTA_TEST_TABULAR_PIN", payload_digest.to_string())
            .output()
            .expect("new process");
        assert!(
            output.status.success(),
            "{}",
            String::from_utf8_lossy(&output.stderr)
        );
        let stdout = String::from_utf8(output.stdout).expect("output");
        let observed = stdout
            .lines()
            .find(|line| line.starts_with("tabular-observation:"))
            .unwrap_or_else(|| panic!("observed prediction missing from child stdout: {stdout:?}"));
        let pid: u32 = observed
            .split(':')
            .nth(1)
            .expect("pid")
            .parse()
            .expect("pid integer");
        assert_ne!(pid, std::process::id());
        assert!(pids.insert(pid));
    }
    fs::remove_dir_all(root).expect("cleanup");
}

// R18 cases use the real pinned public loader and an independent Rust oracle.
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
fn values_equal_full_predictions_and_original_q32_in_input_order() -> ValueTestResult<()> {
    for (sensors, actions, sensor_len, action_len) in
        [(1, 1, 8, 8), (2, 128, 128, 128), (17, 31, 15, 11)]
    {
        let (model, artifact) = values_fixture(sensors, actions, sensor_len, action_len)?;
        for ordinal in 0..sensors {
            let sensor = StableId::new(values_key_name('s', sensor_len, ordinal))?;
            let actions = (0..512)
                .map(|i| StableId::new(values_key_name('a', action_len, (i * 37) % actions)))
                .collect::<Result<Vec<_>, _>>()?;
            let original = actions
                .iter()
                .map(|action| values_original(&artifact, &sensor, action))
                .collect::<Result<Vec<_>, _>>()?;
            let full = model
                .predict_batch(&sensor, &actions)?
                .into_iter()
                .map(|p| p.value)
                .collect::<Vec<_>>();
            assert_eq!(full, original);
            assert_eq!(model.predict_batch_values(&sensor, &actions)?, original);
        }
    }
    Ok(())
}

#[test]
fn values_empty_and_over512_do_not_enter_native() -> ValueTestResult<()> {
    let (model, _) = values_fixture(
        /*sensors*/ 1, /*actions*/ 1, /*sensor_bytes*/ 8, /*action_bytes*/ 8,
    )?;
    let sensor = StableId::new("missing-sensor")?;
    let action = StableId::new("missing-action")?;
    assert_eq!(
        model.predict_batch_values(&sensor, &[])?,
        Vec::<FixedQ32>::new()
    );
    assert_eq!(
        model.predict_batch_values(&sensor, &vec![action; 513]),
        Err(TabularPayloadError::Bounds)
    );
    Ok(())
}

#[test]
fn values_first_missing_matches_full_prediction_errors() -> ValueTestResult<()> {
    let (model, _) = values_fixture(
        /*sensors*/ 2, /*actions*/ 128, /*sensor_bytes*/ 128,
        /*action_bytes*/ 128,
    )?;
    let sensor = StableId::new(values_key_name('s', /*bytes*/ 128, /*ordinal*/ 1))?;
    let hit = StableId::new(values_key_name('a', /*bytes*/ 128, /*ordinal*/ 0))?;
    let missing = StableId::new("missing-action")?;
    for actions in [
        vec![missing.clone(), hit.clone()],
        vec![hit.clone(), missing],
    ] {
        let full = model
            .predict_batch(&sensor, &actions)
            .map(|predictions| predictions.into_iter().map(|p| p.value).collect::<Vec<_>>());
        assert_eq!(full, Err(TabularPayloadError::UnsupportedCell));
        assert_eq!(model.predict_batch_values(&sensor, &actions), full);
    }
    let sensor = StableId::new("missing-sensor")?;
    assert_eq!(
        model.predict_batch_values(&sensor, &[hit]),
        Err(TabularPayloadError::UnsupportedCell)
    );
    Ok(())
}
