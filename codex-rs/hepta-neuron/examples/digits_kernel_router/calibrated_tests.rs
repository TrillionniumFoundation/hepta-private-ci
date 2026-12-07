use super::*;
use pretty_assertions::assert_eq;
use std::path::PathBuf;
use std::sync::atomic::AtomicU64;
use std::sync::atomic::Ordering;

const MARGIN: i64 = -544627;
static NEXT_DIRECTORY: AtomicU64 = AtomicU64::new(/*v*/ 0);

struct Fixture {
    root: PathBuf,
    args: Vec<String>,
}

impl Drop for Fixture {
    fn drop(&mut self) {
        let _ = fs::remove_dir_all(&self.root);
    }
}

fn head_bytes(
    cell: &str,
    generation: u64,
    encoder: Digest32,
    action_width: usize,
    active: usize,
    bias_value: i64,
) -> Vec<u8> {
    let cell = StableId::new(cell).unwrap();
    let generation = Generation::new(generation).unwrap();
    let weights = vec![0; (action_width + 2) * D];
    let mut bias = vec![0; action_width + 2];
    bias[active] = bias_value;
    let digest = canonical_cell_head_digest_v1(
        &cell,
        generation,
        encoder,
        D,
        action_width,
        &weights,
        &bias,
        /*abstain_threshold_q24*/ 0,
    );
    CellHeadArtifactV1::from_head(
        CellHeadV1::new(
            cell,
            generation,
            encoder,
            digest,
            D,
            action_width,
            weights,
            bias,
            /*abstain_threshold_q24*/ 0,
        )
        .unwrap(),
    )
    .to_bytes()
    .unwrap()
}

fn fixture() -> Fixture {
    let root = std::env::temp_dir().join(format!(
        "hepta-calibrated-control-{}-{}",
        std::process::id(),
        NEXT_DIRECTORY.fetch_add(/*val*/ 1, Ordering::Relaxed)
    ));
    fs::create_dir(&root).unwrap();
    let mut fixture = Fixture { root, args: vec![] };
    let centers: Vec<_> = (0..kernel::TRAINING_ROWS)
        .map(|index| {
            let mut pixels = vec![0; D];
            pixels[0] = (index % 17) as i64;
            pixels[1] = (index / 17) as i64;
            (index as u64, pixels)
        })
        .collect();
    let rows: Vec<_> = centers
        .iter()
        .map(|(index, pixels)| (*index, pixels.as_slice()))
        .collect();
    let (encoder, _) = kernel::prepare(&rows).unwrap();
    let identity = Digest32::of_bytes(b"hepta.public-digits.pixel-over-16.identity.v1");
    let mut second = vec![0; D];
    second[0] = 1;
    let input = json!({
        "schema":"hepta.digits-router.evaluation.v1",
        "rows":[
            {"index":201,"pixels":vec![0; D],"label":2},
            {"index":202,"pixels":second,"label":7}
        ]
    });
    for (name, bytes) in [
        ("data.json", serde_json::to_vec(&input).unwrap()),
        ("encoder.json", encoder.bytes().to_vec()),
        (
            "parent.json",
            head_bytes(
                "public-digits-head",
                /*generation*/ 2,
                identity,
                /*action_width*/ 10,
                /*active*/ 2,
                Q,
            ),
        ),
        (
            "child.json",
            head_bytes(
                "public-digits-head",
                /*generation*/ 3,
                identity,
                /*action_width*/ 10,
                /*active*/ 7,
                Q,
            ),
        ),
        (
            "router.json",
            head_bytes(
                "public-digits-kernel-router",
                /*generation*/ 2,
                encoder.digest(),
                /*action_width*/ 2,
                /*active*/ 1,
                MARGIN,
            ),
        ),
    ] {
        write_new(&fixture.root.join(name), &bytes).unwrap();
    }
    fixture.args = vec![
        "digits_kernel_router".into(),
        "predict_calibrated".into(),
        fixture.root.join("data.json").display().to_string(),
        fixture.root.join("parent.json").display().to_string(),
        fixture.root.join("child.json").display().to_string(),
        fixture.root.join("router.json").display().to_string(),
        fixture.root.join("encoder.json").display().to_string(),
        "full".into(),
        MARGIN.to_string(),
        "intact".into(),
        fixture.root.join("out").display().to_string(),
    ];
    fixture
}

#[test]
fn calibrated_integer_range_and_negative_ties_use_actual_cold_heads() {
    let mut fixture = fixture();
    for threshold in [-Q, MARGIN - 1, MARGIN, MARGIN + 1, Q] {
        fixture.args[8] = threshold.to_string();
        let result = predict(&fixture.args).unwrap();
        assert_eq!(
            result["schema"],
            "hepta.digits-kernel-router.calibrated-predictions.v1"
        );
        assert_eq!(
            result["calibration_profile"],
            "hepta.digits-kernel-router.continuous-integer-calibration.v1"
        );
        assert_eq!(result["authority"], "DENY_ALL");
        assert_eq!(result["predictions"].as_array().unwrap().len(), 2);
        assert_eq!(result["head_forwards"], 6);
        assert_eq!(result["encoder_forwards"], 6);
        assert_eq!(result["router_encoder"]["distance_terms"], 8192);
        assert_eq!(result["router_encoder"]["integer_divisions"], 128);
        for row in result["predictions"].as_array().unwrap() {
            assert_eq!(row["route_margin_q24"], MARGIN.to_string());
            assert_eq!(row["child_selected"], MARGIN > threshold);
            assert_eq!(row["parent"], 2);
            assert_eq!(row["child"], 7);
            assert_eq!(row["predicted"], if MARGIN > threshold { 7 } else { 2 });
        }
    }
    let encoder_path = fixture.root.join("encoder.json");
    let mut raw = fs::read(&encoder_path).unwrap();
    raw.push(b' ');
    fs::write(encoder_path, raw).unwrap();
    assert_eq!(
        predict(&fixture.args).unwrap_err().to_string(),
        "kernel canonical profile"
    );
}

#[test]
fn frozen_predict_keeps_all_seven_thresholds_and_original_schema() {
    let mut fixture = fixture();
    for threshold in THRESHOLDS {
        fixture.args[8] = threshold.to_string();
        fixture.args[1] = "predict".into();
        let original = predict(&fixture.args).unwrap();
        fixture.args[1] = "predict_calibrated".into();
        let calibrated = predict(&fixture.args).unwrap();
        assert_eq!(
            original["schema"],
            "hepta.digits-kernel-router.predictions.v1"
        );
        assert!(original.get("calibration_profile").is_none());
        for field in [
            "predictions",
            "input_sha256",
            "parent_sha256",
            "child_sha256",
            "router_sha256",
            "encoder_sha256",
            "threshold_q24",
            "authority",
        ] {
            assert_eq!(&original[field], &calibrated[field]);
        }
    }
    fixture.args[1] = "predict".into();
    fixture.args[8] = MARGIN.to_string();
    assert_eq!(
        predict(&fixture.args).unwrap_err().to_string(),
        "route outside frozen protocol"
    );
}

#[test]
fn calibrated_profile_rejects_range_nonintegers_and_unknown_modes() {
    let mut fixture = fixture();
    for threshold in [-Q - 1, Q + 1, i64::MIN, i64::MAX] {
        fixture.args[8] = threshold.to_string();
        assert_eq!(
            predict(&fixture.args).unwrap_err().to_string(),
            "route outside calibrated protocol"
        );
    }
    for invalid in ["1.0", "NaN", "9223372036854775808"] {
        fixture.args[8] = invalid.into();
        assert!(predict(&fixture.args).is_err());
    }
    fixture.args[8] = MARGIN.to_string();
    fixture.args[7] = "all_masks".into();
    assert_eq!(
        predict(&fixture.args).unwrap_err().to_string(),
        "route outside calibrated protocol"
    );
    fixture.args[7] = "full".into();
    fixture.args[9] = "unknown".into();
    assert_eq!(
        predict(&fixture.args).unwrap_err().to_string(),
        "route outside calibrated protocol"
    );
    assert!(!fixture.root.join("out/RESULT.json").exists());
}

#[test]
fn calibrated_label_changes_preserve_all_four_intervention_predictions() {
    let fixture = fixture();
    let path = fixture.root.join("data.json");
    let original = fs::read(&path).unwrap();
    let mut changed: Value = serde_json::from_slice(&original).unwrap();
    for row in changed["rows"].as_array_mut().unwrap() {
        row["label"] = json!((row["label"].as_u64().unwrap() + 3) % 10);
    }
    let changed = serde_json::to_vec(&changed).unwrap();
    for mode in ["intact", "cut_parent", "cut_child", "mismatch"] {
        let mut args = fixture.args.clone();
        args[9] = mode.into();
        fs::write(&path, &original).unwrap();
        let before = predict(&args).unwrap();
        fs::write(&path, &changed).unwrap();
        let after = predict(&args).unwrap();
        assert_ne!(before["input_sha256"], after["input_sha256"]);
        assert_eq!(before["predictions"].as_array().unwrap().len(), 2);
        assert_eq!(after["predictions"].as_array().unwrap().len(), 2);
        for (left, right) in before["predictions"]
            .as_array()
            .unwrap()
            .iter()
            .zip(after["predictions"].as_array().unwrap())
        {
            assert_eq!(
                (left["actual"].as_u64().unwrap() + 3) % 10,
                right["actual"].as_u64().unwrap()
            );
            for field in [
                "index",
                "parent",
                "child",
                "route_margin_q24",
                "child_selected",
                "predicted",
            ] {
                assert_eq!(&left[field], &right[field]);
            }
        }
    }
}
