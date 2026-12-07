use super::*;
use crate::cell_test_support::checked;
use crate::cell_test_support::d;
use pretty_assertions::assert_eq;

fn artifact() -> CellReadoutArtifactV1 {
    checked(CellReadoutArtifactV1::new(
        d("encoder").into_array(),
        vec!["head.a".to_owned(), "head.b".to_owned()],
        vec![1, -1],
    ))
}

#[test]
fn independent_cold_readout_preserves_signed_half_ties_and_rejects_bad_identity() {
    let original = artifact();
    let bytes = checked(original.to_bytes());
    let pinned = checked(original.digest());
    let cold = checked(CellReadoutArtifactV1::from_bytes(&bytes, pinned));
    assert_eq!(cold, original);
    assert_eq!(checked(cold.evaluate(&[Q / 2, Q / 2])), vec![1, -1]);
    assert_eq!(checked(cold.evaluate(&[-Q / 2, -Q / 2])), vec![-1, 1]);
    assert!(CellReadoutArtifactV1::from_bytes(&bytes, d("wrong")).is_err());
    let mut changed = bytes;
    changed.push(b'\n');
    assert!(CellReadoutArtifactV1::from_bytes(&changed, Digest32::of_bytes(&changed)).is_err());
    assert!(cold.evaluate(&[i64::MIN, 0]).is_err());
    assert!(rounded(i128::MIN, /*denominator*/ 1).is_err());
}

#[test]
fn canonical_data_binds_numeric_rows_and_disjoint_retention_probes() {
    let base = artifact();
    let mut data = CellReadoutDatasetV1 {
        scope_digest: d("scope").into_array(),
        source_frontier: d("frontier").into_array(),
        source_receipt_digest: d("admitted-source").into_array(),
        credit_profile_digest: d("credit").into_array(),
        fit_profile_digest: d("fitting-law").into_array(),
        feature_schema: base.feature_schema,
        base_artifact: checked(base.digest()).into_array(),
        samples: vec![CellReadoutSampleV1 {
            sample_id: "train".to_owned(),
            features_q24: vec![Q, 0],
            targets_q24: vec![1, 0],
        }],
        retention_probes: vec![CellReadoutProbeV1 {
            sample_id: "probe".to_owned(),
            features_q24: vec![0, Q],
        }],
    };
    checked(data.validate(&base));
    let original = checked(data.digest());
    data.samples[0].targets_q24[0] = 2;
    assert_ne!(checked(data.digest()), original);
    data.retention_probes[0].sample_id = "train".to_owned();
    assert!(data.to_bytes().is_err());
    data.retention_probes[0].sample_id = "probe".to_owned();
    data.samples[0].features_q24.push(/*value*/ 0);
    assert!(data.validate(&base).is_err());
}

#[test]
fn artifacts_require_bounded_named_weights_and_successor_lineage() {
    let mut value = artifact();
    value.parameter_ids[0] = "x".repeat(/*n*/ 129);
    assert!(value.to_bytes().is_err());
    value = artifact();
    value.weights_q24[0] = i64::MAX;
    assert!(value.to_bytes().is_err());
    value = artifact();
    value.generation = 2;
    assert!(value.to_bytes().is_err());
    let oversized = vec![b' '; MAX_BYTES + 1];
    assert!(CellReadoutArtifactV1::from_bytes(&oversized, Digest32::of_bytes(&oversized)).is_err());
}
