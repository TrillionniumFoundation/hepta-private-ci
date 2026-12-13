use codex_hepta_neuron::hcsn_shadow_readout::FeatureOrigin;
use codex_hepta_neuron::hcsn_shadow_readout::FrozenFlowRow;
use codex_hepta_neuron::hcsn_shadow_readout::HcsnShadowReadoutV1;
use codex_hepta_neuron::hcsn_shadow_readout::ObservationLaw;
use codex_hepta_neuron::hcsn_shadow_readout::ReadoutError;
use codex_hepta_neuron::hcsn_shadow_readout::ReadoutScope;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use serde_json::Value;

const ARTIFACT: &[u8] = include_bytes!("fixtures/hcsn-readout-artifact.json");
const CONTRACT: &[u8] = include_bytes!("fixtures/hcsn-readout-contract.json");
const ROWS: &str = include_str!("fixtures/hcsn-readout-rows.json");

fn pin(s: &str) -> Digest32 {
    s.parse()
        .unwrap_or_else(|error| panic!("invalid frozen fixture digest: {error}"))
}

fn scope() -> ReadoutScope {
    ReadoutScope {
        artifact: pin("ab080b25cb96962c175cb94c99458024fdaa42b594510c63f046d38d83b153f4"),
        contract: pin("3938e14184cc480039927eaaf8f33254b66b54a172be9230da23dfee7119a0da"),
        origin: FeatureOrigin {
            observation_law: ObservationLaw::LegacyStepInitialActiveRisk,
            graph: pin("10cb32ee16ff7729f38d1841448e05cd76667b244dcd2d6d5d0f9b71e0157dad"),
            base_checkpoint: pin(
                "cfa0bb0d36956be45493263e34d3020b48a84f364f8a1d554d3beec65f4770e5",
            ),
        },
        support: pin("8e5aa7ea31bbb47c5d5f3a3bfcc60a7a1fd2f37f500c758629c320b30bac2926"),
        request: pin("16e61359d74386601a069a6ca2b07cf3ad061220cae4493eb443236eaca306c2"),
    }
}

fn row(v: &[f64]) -> FrozenFlowRow {
    FrozenFlowRow {
        expected_event_count: v[0],
        marked_event_count: [v[1], v[2]],
        initial_active_first_risk: v[3],
        margin: v[4],
        occupation_rate: v[5],
        continuation_value: v[6],
    }
}

#[test]
fn scores_48_real_frozen_rows_against_cold_pytorch() {
    assert_eq!(ARTIFACT.len(), 590);
    let raw_rows: Vec<[u64; 10]> = serde_json::from_str(ROWS).unwrap();
    assert_eq!(raw_rows.len(), 48);
    let bytes: Vec<_> = raw_rows
        .iter()
        .flatten()
        .flat_map(|v| v.to_le_bytes())
        .collect();
    assert_eq!(
        Digest32::of_bytes(&bytes),
        pin("d18bbe4f83ca66bf26bee56afe2088f290879cd55c76c664b715bf8b1467d928")
    );
    let scope = scope();
    let head = HcsnShadowReadoutV1::load(ARTIFACT, CONTRACT, scope).unwrap();
    assert_eq!(head.authority(), AuthorityPosture::DENY_ALL);
    let mut max_abs = 0.0_f64;
    let mut squared = 0.0;
    let mut base_squared = 0.0;
    for bits in raw_rows {
        let v = bits.map(f64::from_bits);
        let y = head.predict(scope.origin, row(&v)).unwrap();
        max_abs = max_abs.max((y - v[9]).abs());
        squared += (y - v[7]).powi(2);
        base_squared += (v[8] - v[7]).powi(2);
    }
    println!(
        "held=48 max_abs_py={max_abs:.17e} rust_mse={:.17} base_mse={:.17}",
        squared / 48.,
        base_squared / 48.
    );
    assert!(max_abs < 2e-15);
    assert!((squared / 48. - 0.043619512098774745).abs() < 1e-15);
    assert!((base_squared / 48. - 0.026641954926823152).abs() < 1e-15);
}

#[test]
fn rejects_bad_or_absent_pins() {
    for i in 0..6 {
        for identity in [Digest32::ZERO, Digest32::of_bytes(b"unbound")] {
            let mut s = scope();
            *[
                &mut s.artifact,
                &mut s.contract,
                &mut s.origin.graph,
                &mut s.origin.base_checkpoint,
                &mut s.support,
                &mut s.request,
            ][i] = identity;
            assert_eq!(
                HcsnShadowReadoutV1::load(ARTIFACT, CONTRACT, s).unwrap_err(),
                ReadoutError::Identity
            );
        }
    }
}

#[test]
fn rejects_mutated_artifact_even_with_independently_replaced_artifact_pin() {
    for (path, key, value, expected) in [
        ("", "extra", Value::Bool(true), ReadoutError::Schema),
        ("/readout", "extra", Value::Bool(true), ReadoutError::Schema),
        (
            "/readout/bias",
            "extra",
            Value::Bool(true),
            ReadoutError::Schema,
        ),
        ("/flow", "extra", Value::Null, ReadoutError::Schema),
        (
            "/readout/weight",
            "shape",
            serde_json::json!([7, 1]),
            ReadoutError::Geometry,
        ),
        (
            "/readout/weight",
            "bits",
            serde_json::json!([0]),
            ReadoutError::Geometry,
        ),
        (
            "/flow/drive.bias",
            "bits",
            serde_json::json!([1]),
            ReadoutError::FrozenFlow,
        ),
        (
            "/readout/bias",
            "bits",
            serde_json::json!([f64::INFINITY.to_bits()]),
            ReadoutError::NonFinite,
        ),
    ] {
        let mut a: Value = serde_json::from_slice(ARTIFACT).unwrap();
        a.pointer_mut(path).unwrap()[key] = value;
        let raw = serde_json::to_vec(&a).unwrap();
        let s = ReadoutScope {
            artifact: Digest32::of_bytes(&raw),
            ..scope()
        };
        assert_eq!(
            HcsnShadowReadoutV1::load(&raw, CONTRACT, s).unwrap_err(),
            expected
        );
    }
    let text = std::str::from_utf8(ARTIFACT).unwrap().replacen(
        "\"readout\":",
        "\"readout\":{},\"readout\":",
        1,
    );
    let s = ReadoutScope {
        artifact: Digest32::of_bytes(text.as_bytes()),
        ..scope()
    };
    assert_eq!(
        HcsnShadowReadoutV1::load(text.as_bytes(), CONTRACT, s).unwrap_err(),
        ReadoutError::Schema
    );
    assert_eq!(
        HcsnShadowReadoutV1::load(&[0; 4097], CONTRACT, scope()).unwrap_err(),
        ReadoutError::Size
    );
}

#[test]
fn rejects_changes_to_feature_source_or_training_identity() {
    for pointer in [
        "/graph/ordered_physical_features/1",
        "/base/flow/drive.bias/bits/0",
        "/request/dataset_digest",
        "/binding/request_digest",
    ] {
        let mut c: Value = serde_json::from_slice(CONTRACT).unwrap();
        *c.pointer_mut(pointer).unwrap() = Value::Null;
        let raw = serde_json::to_vec(&c).unwrap();
        let s = ReadoutScope {
            contract: Digest32::of_bytes(&raw),
            ..scope()
        };
        assert_eq!(
            HcsnShadowReadoutV1::load(ARTIFACT, &raw, s).unwrap_err(),
            ReadoutError::Identity
        );
    }
}

#[test]
fn rejects_wrong_row_origin_nonfinite_input_and_overflow() {
    let s = scope();
    let head = HcsnShadowReadoutV1::load(ARTIFACT, CONTRACT, s).unwrap();
    let other = FeatureOrigin {
        graph: Digest32::of_bytes(b"another basis"),
        ..s.origin
    };
    assert_eq!(
        head.predict(other, row(&[0.; 7])),
        Err(ReadoutError::Identity)
    );
    assert_eq!(
        head.predict(s.origin, row(&[f64::NAN; 7])),
        Err(ReadoutError::NonFinite)
    );
    let mut a: Value = serde_json::from_slice(ARTIFACT).unwrap();
    a["readout"]["weight"]["bits"] = serde_json::json!(vec![f64::MAX.to_bits(); 7]);
    let raw = serde_json::to_vec(&a).unwrap();
    let changed = HcsnShadowReadoutV1::load(
        &raw,
        CONTRACT,
        ReadoutScope {
            artifact: Digest32::of_bytes(&raw),
            ..s
        },
    )
    .unwrap();
    assert_eq!(
        changed.predict(s.origin, row(&[2.; 7])),
        Err(ReadoutError::NonFinite)
    );
}

#[test]
fn rejects_stale_request_digest_and_rehashed_column_permutation() {
    let mut c: Value = serde_json::from_slice(CONTRACT).unwrap();
    c["request"]["budget"]["maximum_steps"] = serde_json::json!(2);
    let raw = serde_json::to_vec(&c).unwrap();
    let s = ReadoutScope {
        contract: Digest32::of_bytes(&raw),
        ..scope()
    };
    assert_eq!(
        HcsnShadowReadoutV1::load(ARTIFACT, &raw, s).unwrap_err(),
        ReadoutError::Identity
    );

    let mut c: Value = serde_json::from_slice(CONTRACT).unwrap();
    c["graph"]["ordered_physical_features"]
        .as_array_mut()
        .unwrap()
        .swap(0, 4);
    c["graph"].sort_all_objects();
    let graph = Digest32::of_bytes(&serde_json::to_vec(&c["graph"]).unwrap());
    let mut base = serde_json::json!({"base":&c["base"],"basis":&c["graph"]});
    base.sort_all_objects();
    let base_checkpoint = Digest32::of_bytes(&serde_json::to_vec(&base).unwrap());
    c["graph_digest"] = serde_json::json!(graph.to_string());
    c["binding"]["base_checkpoint_digest"] = serde_json::json!(base_checkpoint.to_string());
    let raw = serde_json::to_vec(&c).unwrap();
    let s = ReadoutScope {
        contract: Digest32::of_bytes(&raw),
        origin: FeatureOrigin {
            graph,
            base_checkpoint,
            observation_law: ObservationLaw::LegacyStepInitialActiveRisk,
        },
        ..scope()
    };
    assert_eq!(
        HcsnShadowReadoutV1::load(ARTIFACT, &raw, s).unwrap_err(),
        ReadoutError::Geometry
    );
}

#[test]
fn shared_graph_digest_does_not_make_physical_and_legacy_rows_interchangeable() {
    let s = scope();
    let head = HcsnShadowReadoutV1::load(ARTIFACT, CONTRACT, s).unwrap();
    let physical = FeatureOrigin {
        observation_law: ObservationLaw::PhysicalStepFullPopulationRisk,
        ..s.origin
    };
    assert_eq!(
        head.predict(physical, row(&[0.; 7])),
        Err(ReadoutError::Identity)
    );
    assert_eq!(
        HcsnShadowReadoutV1::load(
            ARTIFACT,
            CONTRACT,
            ReadoutScope {
                origin: physical,
                ..s
            }
        )
        .unwrap_err(),
        ReadoutError::Geometry
    );
}
