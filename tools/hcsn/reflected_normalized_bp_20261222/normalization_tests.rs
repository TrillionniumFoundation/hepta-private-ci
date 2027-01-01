use crate::batch;
use crate::coordinates;
use crate::data;
use crate::network;
use crate::original_batch;
use crate::records;
use crate::reverse;
use crate::INITIALIZER;
use std::collections::BTreeSet;

fn initializer() -> [f64; 166] {
    std::array::from_fn(|i| f64::from_le_bytes(INITIALIZER[i * 8..i * 8 + 8].try_into().unwrap()))
}

#[test]
fn zero_keeps_bits_and_does_not_move_any_parameter() {
    let gradient = [[-0.0; 8]; 4];
    let normalized = batch::unit_gradient(&gradient).unwrap();
    assert_eq!(
        normalized.map(|r| r.map(f64::to_bits)),
        gradient.map(|r| r.map(f64::to_bits))
    );
    let start = initializer();
    let direction = normalized.map(|r| r.map(|v| -batch::STEP * v));
    let actual = coordinates::shifted(&start, &direction, 1.0).unwrap();
    assert_eq!(actual.map(f64::to_bits), start.map(f64::to_bits));
}

#[test]
fn normalized_direction_preserves_ray_at_small_and_large_scales() {
    for scale in [1e-300, 1.0, 1e300] {
        let gradient = std::array::from_fn(|i| std::array::from_fn(|j| (8 * i + j) as f64 * scale));
        let direction = batch::unit_gradient(&gradient)
            .unwrap()
            .map(|r| r.map(|v| -batch::STEP * v));
        assert_eq!(coordinates::infinity_norm(&direction), 0.01);
        for (j, value) in direction.iter().flatten().enumerate() {
            assert!((*value + 0.01 * j as f64 / 31.0).abs() < 1e-17);
        }
        assert_eq!(coordinates::cap_direction(&direction).unwrap().0, direction);
    }
}

#[test]
fn subnormal_gradient_survives_normalization_before_step() {
    let mut gradient = [[0.0; 8]; 4];
    gradient[1][3] = f64::from_bits(1);
    let unit = batch::unit_gradient(&gradient).unwrap();
    assert_eq!(unit[1][3], 1.0);
    assert_eq!(-batch::STEP * unit[1][3], -0.01);
}

#[test]
fn nonfinite_gradient_is_rejected_at_every_effective_coordinate() {
    for index in 0..32 {
        for invalid in [f64::NAN, f64::INFINITY, f64::NEG_INFINITY] {
            let mut gradient = [[1.0; 8]; 4];
            gradient[index / 8][index % 8] = invalid;
            assert!(batch::unit_gradient(&gradient).is_err());
        }
    }
}

#[test]
fn full166_vjp_normalization_changes_only_the32_allowed_coordinates() {
    let start = initializer();
    let net = network::Network::from_research_initializer(start).unwrap();
    let inputs = vec![[0.1, 0.2, -0.1, 0.05, 1.0]; 80];
    let linearization = reverse::Linearization::new(&net, &inputs).unwrap();
    let seed = data::cross_entropy(&linearization.primal().logits, 2).1;
    let raw = linearization.pullback(&seed).unwrap();
    assert_eq!(
        (raw.parameters.len(), raw.inputs.len(), raw.reverse_steps),
        (166, 80, 80)
    );
    assert!(raw
        .parameters
        .iter()
        .chain(raw.inputs.iter().flatten())
        .all(|v| v.is_finite()));
    let effective = coordinates::effective_gradient(&start, &raw.parameters).unwrap();
    let direction = batch::unit_gradient(&effective)
        .unwrap()
        .map(|r| r.map(|v| -batch::STEP * v));
    assert_eq!(coordinates::infinity_norm(&direction), 0.01);
    let actual = coordinates::shifted(&start, &direction, 0.125).unwrap();
    let support: BTreeSet<_> = (0..4)
        .flat_map(|i| (0..8).map(move |j| coordinates::parameter_index(i, j)))
        .collect();
    assert_eq!(support.len(), 32);
    let frozen: Vec<_> = (0..166).filter(|i| !support.contains(i)).collect();
    assert_eq!(frozen.len(), 134);
    assert_eq!(
        frozen
            .iter()
            .map(|i| actual[*i].to_bits())
            .collect::<Vec<_>>(),
        frozen
            .iter()
            .map(|i| start[*i].to_bits())
            .collect::<Vec<_>>()
    );
    assert!(coordinates::frozen_equal(&start, &actual));
    assert_ne!(actual.map(f64::to_bits), start.map(f64::to_bits));
}

#[test]
fn wrapper_keeps_the_full_vjp_and_checks_batch_shape_before_work() {
    let suffix = std::time::SystemTime::now()
        .duration_since(std::time::UNIX_EPOCH)
        .unwrap()
        .as_nanos();
    let directory = std::env::temp_dir().join(format!(
        "hcsn-normalized-test-{}-{suffix}",
        std::process::id()
    ));
    std::fs::create_dir(&directory).unwrap();
    let old_path = directory.join("original");
    let new_path = directory.join("normalized");
    let mut old_ledger = records::Ledger::new(&old_path, "test_original").unwrap();
    let mut new_ledger = records::Ledger::new(&new_path, "test_normalized").unwrap();
    let net = network::Network::from_research_initializer(initializer()).unwrap();
    let mut samples: Vec<_> = (0..32)
        .map(|i| batch::Sample {
            index: i,
            label: i % 10,
            inputs: vec![[0.1, 0.2, -0.1, 0.05, 1.0]; 80],
        })
        .collect();
    assert!(batch::baseline(
        &net,
        &samples[..31],
        batch::Arm::BpSearch,
        &new_path,
        &mut new_ledger
    )
    .is_err());
    samples[0].inputs.pop();
    assert!(batch::baseline(
        &net,
        &samples,
        batch::Arm::BpSearch,
        &new_path,
        &mut new_ledger
    )
    .is_err());
    samples[0].inputs.push([0.1, 0.2, -0.1, 0.05, 1.0]);
    assert_eq!(
        (
            new_ledger.work.vjp_attempts,
            new_ledger.work.retained_attempts
        ),
        (0, 0)
    );
    let original = original_batch::baseline(
        &net,
        &samples,
        batch::Arm::BpSearch,
        &old_path,
        &mut old_ledger,
    )
    .unwrap();
    let normalized = batch::baseline(
        &net,
        &samples,
        batch::Arm::BpSearch,
        &new_path,
        &mut new_ledger,
    )
    .unwrap();
    assert_eq!(
        std::fs::read(old_path.join("GRADIENT.json")).unwrap(),
        std::fs::read(new_path.join("GRADIENT.json")).unwrap()
    );
    assert_eq!(original.metric.json(), normalized.metric.json());
    assert_eq!(
        normalized.effective_gradient.unwrap(),
        batch::unit_gradient(&original.effective_gradient.unwrap()).unwrap()
    );
    assert_eq!(
        (new_ledger.work.vjp_successes, new_ledger.work.reverse_steps),
        (32, 32 * 80)
    );
    assert!(new_path.join("NORMALIZATION.json").is_file());
    std::fs::remove_dir_all(directory).unwrap();
}
