use pretty_assertions::assert_eq;

use super::*;
use crate::CellReadoutArtifactV1;
use crate::cell_test_support::checked;
use crate::cell_test_support::d;

fn coordinates(name: &str, width: usize) -> CellProjectionCoordinatesV1 {
    CellProjectionCoordinatesV1 {
        basis_digest: d(name).into_array(),
        coordinate_ids: (0..width).map(|j| format!("coordinate:{j}")).collect(),
    }
}

fn artifact(width: usize) -> CellProjectionArtifactV1 {
    checked(CellProjectionArtifactV1::new(
        "source".to_string(),
        d("source-bundle").into_array(),
        coordinates("source-basis", width),
        "destination".to_string(),
        coordinates("destination-basis", width),
        (0..width)
            .map(|j| {
                [j, j + width]
                    .into_iter()
                    .map(|column| CellProjectionTermV1 {
                        column: column as u16,
                        weight_q24: Q / 2,
                    })
                    .collect()
            })
            .collect(),
    ))
}

#[test]
fn cold_projection_uses_exact_matrix_and_rounds_whole_rows_once() {
    let a = artifact(1);
    let bytes = checked(a.to_bytes());
    let cold = checked(CellProjectionArtifactV1::from_bytes(&bytes, checked(a.digest())));
    assert_eq!(cold, a);
    // Independently specified exact answers, including cancellation and ties.
    // Per-term rounding would incorrectly return ±2 for the first two rows.
    for (drive, prediction, expected) in [
        (1, 1, 1),
        (-1, -1, -1),
        (1, 0, 1),
        (-1, 0, -1),
        (1, -1, 0),
        (8 * Q, 8 * Q, 8 * Q),
        (-8 * Q, -8 * Q, -8 * Q),
        (8 * Q, -8 * Q, 0),
    ] {
        assert_eq!(
            checked(cold.project(&CellRepresentationV1 {
                drive_q24: vec![drive],
                prediction_q24: vec![prediction],
            })),
            vec![expected]
        );
    }
    let mut subtract = a;
    subtract.rows[0][1].weight_q24 = -Q / 2;
    assert_eq!(
        checked(subtract.project(&CellRepresentationV1 {
            drive_q24: vec![8 * Q],
            prediction_q24: vec![-8 * Q],
        })),
        vec![8 * Q]
    );
}

#[test]
fn every_declared_identity_and_coordinate_order_changes_the_artifact_pin() {
    let base = artifact(2);
    let expected = checked(base.digest());
    let mutations: [fn(&mut CellProjectionArtifactV1); 8] = [
        |a| a.producer_cell_id = "another-source".to_string(),
        |a| a.producer_bundle_digest = d("another-bundle").into_array(),
        |a| a.input_coordinates.basis_digest = d("another-input-basis").into_array(),
        |a| a.input_coordinates.coordinate_ids.swap(0, 1),
        |a| a.consumer_cell_id = "another-consumer".to_string(),
        |a| a.output_coordinates.basis_digest = d("another-output-basis").into_array(),
        |a| a.output_coordinates.coordinate_ids.swap(0, 1),
        |a| a.rows[0][0].weight_q24 = Q / 4,
    ];
    for mutate in mutations {
        let mut changed = base.clone();
        mutate(&mut changed);
        assert_ne!(checked(changed.digest()), expected);
        assert!(CellProjectionArtifactV1::from_bytes(&checked(changed.to_bytes()), expected).is_err());
    }
    let mut other = base.input_coordinates.clone();
    other.basis_digest = d("different-declared-basis").into_array();
    assert_ne!(
        checked(other.state_schema_digest()),
        checked(base.input_coordinates.state_schema_digest())
    );
}

#[test]
fn missing_channels_and_ambiguous_or_unbounded_matrices_are_rejected() {
    let base = artifact(2);
    let mutations: [fn(&mut CellProjectionArtifactV1); 12] = [
        |a| { a.rows[0].pop(); },
        |a| a.rows[0][0].weight_q24 = 0,
        |a| a.rows[0][0].weight_q24 = i64::MIN,
        |a| a.rows[0][0].weight_q24 = Q,
        |a| a.rows[0][1].column = 0,
        |a| a.rows[0].reverse(),
        |a| a.rows[0][1].column = 4,
        |a| a.rows[0] = vec![a.rows[0][0].clone(); 9],
        |a| a.input_coordinates.coordinate_ids[1] = a.input_coordinates.coordinate_ids[0].clone(),
        |a| a.output_coordinates.basis_digest = [0; 32],
        |a| a.consumer_cell_id = String::new(),
        |a| a.rows.push(a.rows[0].clone()),
    ];
    for mutate in mutations {
        let mut changed = base.clone();
        mutate(&mut changed);
        assert!(changed.to_bytes().is_err());
        assert!(changed.project(&CellRepresentationV1 {
            drive_q24: vec![0; 2],
            prediction_q24: vec![0; 2],
        }).is_err());
    }
}

#[test]
fn complete_column_coverage_is_explicitly_lossy() {
    let a = artifact(2);
    let distinct = CellRepresentationV1 {
        drive_q24: vec![Q, -Q],
        prediction_q24: vec![-Q, Q],
    };
    let zero = CellRepresentationV1 {
        drive_q24: vec![0; 2],
        prediction_q24: vec![0; 2],
    };
    assert_ne!(distinct, zero);
    assert_eq!(checked(a.project(&distinct)), checked(a.project(&zero)));
}

#[test]
fn cold_codec_rejects_oversize_stale_and_noncanonical_profiles() {
    let a = artifact(2);
    let bytes = checked(a.to_bytes());
    let mut whitespace = bytes.clone();
    whitespace.push(b' ');
    assert!(CellProjectionArtifactV1::from_bytes(&whitespace, Digest32::of_bytes(&whitespace)).is_err());
    let mut unknown: serde_json::Value = checked(serde_json::from_slice(&bytes));
    unknown["unrecognized_permission"] = serde_json::json!(true);
    let unknown = checked(serde_json::to_vec(&unknown));
    assert!(CellProjectionArtifactV1::from_bytes(&unknown, Digest32::of_bytes(&unknown)).is_err());
    let huge = vec![b' '; MAX_BYTES + 1];
    assert!(CellProjectionArtifactV1::from_bytes(&huge, Digest32::of_bytes(&huge)).is_err());
    let mut wrong = a;
    wrong.schema.push_str("-new-profile");
    let wrong = checked(serde_json::to_vec(&wrong));
    assert!(CellProjectionArtifactV1::from_bytes(&wrong, Digest32::of_bytes(&wrong)).is_err());
}

#[test]
fn full_sparse_profile_is_bounded_without_clipping_invalid_observations() {
    let mut a = artifact(64);
    a.input_coordinates = coordinates("large-source", 256);
    a.rows = (0..64).map(|row| {
        (0..8).map(|offset| CellProjectionTermV1 {
            column: row * 8 + offset,
            weight_q24: Q / 8,
        }).collect()
    }).collect();
    let cold = checked(CellProjectionArtifactV1::from_bytes(&checked(a.to_bytes()), checked(a.digest())));
    let mut input = CellRepresentationV1 {
        drive_q24: vec![8 * Q; 256],
        prediction_q24: vec![-8 * Q; 256],
    };
    let output = checked(cold.project(&input));
    assert_eq!(output, [vec![8 * Q; 32], vec![-8 * Q; 32]].concat());
    input.drive_q24[0] += 1;
    assert!(cold.project(&input).is_err());
    input.drive_q24.pop();
    assert!(cold.project(&input).is_err());
    a.output_coordinates = coordinates("too-wide", 65);
    a.rows.push(a.rows[0].clone());
    assert!(a.to_bytes().is_err());
}

#[test]
fn cold_numerical_projection_and_diagonal_readout_chain_stays_five_wide() {
    let projection = artifact(5);
    let readout = checked(CellReadoutArtifactV1::new(
        checked(projection.digest()).into_array(),
        (0..5).map(|j| format!("weight:{j}")).collect(),
        vec![Q / 2; 5],
    ));
    let mut representation = CellRepresentationV1 {
        drive_q24: vec![Q; 5],
        prediction_q24: vec![Q / 2; 5],
    };
    let mut expected = Q;
    for _ in 0..5 {
        let cold = checked(CellProjectionArtifactV1::from_bytes(
            &checked(projection.to_bytes()), checked(projection.digest()),
        ));
        let features = checked(cold.project(&representation));
        expected = expected * 3 / 4;
        assert_eq!(features, vec![expected; 5]);
        let model = checked(CellReadoutArtifactV1::from_bytes(
            &checked(readout.to_bytes()), checked(readout.digest()),
        ));
        representation = CellRepresentationV1 {
            prediction_q24: checked(model.evaluate(&features)),
            drive_q24: features,
        };
    }
}
