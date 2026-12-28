use super::super::tests::digest;
use super::super::tests::id;
use super::*;

fn uncertainty() -> SensorUncertaintyProfileV1 {
    SensorUncertaintyProfileV1::new(
        UncertaintyDistributionV1::BoundedInterval,
        /*lower_q32*/ -100,
        /*upper_q32*/ 100,
        /*confidence_ppm*/ 950_000,
    )
    .expect("uncertainty")
}

fn operating_range() -> SensorOperatingRangeV1 {
    SensorOperatingRangeV1::new(
        "metres-per-second",
        /*minimum_q32*/ -1_000,
        /*maximum_q32*/ 1_000,
    )
    .expect("operating range")
}

fn sensor_manifest() -> SensorCalibrationManifestV1 {
    SensorCalibrationManifestV1::new(
        id("sensor-1"),
        SensorClassV1::PhysicalSensor,
        digest("hardware"),
        Generation::new(/*value*/ 7).expect("generation"),
        "monotonic-host-clock",
        "2026-09-25T00:00:00Z",
        "2026-10-25T00:00:00Z",
        uncertainty(),
        operating_range(),
        SensorFailurePolicyV1::ReflexStop,
    )
    .expect("sensor manifest")
}

#[test]
fn sensor_calibration_manifest_binds_generation_range_and_uncertainty() {
    let value = sensor_manifest();
    assert_eq!(value.calibration_generation().get(), 7);
    assert_eq!(value.uncertainty_profile().confidence_ppm(), 950_000);
    assert_eq!(value.operating_range().unit(), "metres-per-second");
    let digest = value.semantic_digest().expect("digest");
    let mut changed = value;
    changed.failure_policy = SensorFailurePolicyV1::Reject;
    assert_ne!(digest, changed.semantic_digest().expect("changed digest"));
}

#[test]
fn sensor_calibration_manifest_rejects_invalid_ranges_windows_and_enums() {
    assert_eq!(
        SensorClassV1::from_id("camera"),
        Err(ManifestContractErrorV1::InvalidEnum("sensor_class"))
    );
    assert_eq!(
        UncertaintyDistributionV1::from_id("gaussian"),
        Err(ManifestContractErrorV1::InvalidEnum(
            "uncertainty_distribution"
        ))
    );
    assert_eq!(
        SensorFailurePolicyV1::from_id("continue"),
        Err(ManifestContractErrorV1::InvalidEnum("failure_policy"))
    );
    assert_eq!(
        SensorUncertaintyProfileV1::new(
            UncertaintyDistributionV1::BoundedInterval,
            /*lower_q32*/ 2,
            /*upper_q32*/ 1,
            /*confidence_ppm*/ 1,
        ),
        Err(ManifestContractErrorV1::InvalidUncertaintyRange)
    );
    assert_eq!(
        SensorUncertaintyProfileV1::new(
            UncertaintyDistributionV1::BoundedInterval,
            /*lower_q32*/ 0,
            /*upper_q32*/ 1,
            /*confidence_ppm*/ 1_000_001,
        ),
        Err(ManifestContractErrorV1::InvalidConfidencePpm)
    );
    assert_eq!(
        SensorOperatingRangeV1::new("metres", /*minimum_q32*/ 2, /*maximum_q32*/ 1),
        Err(ManifestContractErrorV1::InvalidOperatingRange)
    );
    assert!(matches!(
        SensorCalibrationManifestV1::new(
            id("sensor"),
            SensorClassV1::Simulator,
            digest("hardware"),
            Generation::new(/*value*/ 1).expect("generation"),
            "clock",
            "2026-10-01T00:00:00Z",
            "2026-09-01T00:00:00Z",
            uncertainty(),
            operating_range(),
            SensorFailurePolicyV1::Reject,
        ),
        Err(ManifestContractErrorV1::InvalidValidityWindow)
    ));
}
