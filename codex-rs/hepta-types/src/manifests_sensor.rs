//! Sensor calibration bounds and deterministic manifest identity.

use super::MAX_CLOCK_DOMAIN_BYTES_V1;
use super::MAX_CONFIDENCE_PPM_V1;
use super::MAX_OPERATING_UNIT_BYTES_V1;
use super::ManifestContractErrorV1;
use super::UtcTimestampV1;
use super::manifest_type_id;
use super::require_digest;
use crate::BoundedText;
use crate::CanonicalFieldV1;
use crate::CanonicalMapEntryV1;
use crate::CanonicalValueV1;
use crate::Digest32;
use crate::Generation;
use crate::StableId;
use crate::canonical_digest_v1;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum SensorClassV1 {
    PhysicalSensor,
    BrowserSession,
    MatrixSession,
    ProviderRuntime,
    FilesystemMount,
    ServiceAdapter,
    Simulator,
}

impl SensorClassV1 {
    #[must_use]
    pub const fn id(self) -> &'static str {
        match self {
            Self::PhysicalSensor => "physical_sensor",
            Self::BrowserSession => "browser_session",
            Self::MatrixSession => "matrix_session",
            Self::ProviderRuntime => "provider_runtime",
            Self::FilesystemMount => "filesystem_mount",
            Self::ServiceAdapter => "service_adapter",
            Self::Simulator => "simulator",
        }
    }

    pub fn from_id(value: &str) -> Result<Self, ManifestContractErrorV1> {
        match value {
            "physical_sensor" => Ok(Self::PhysicalSensor),
            "browser_session" => Ok(Self::BrowserSession),
            "matrix_session" => Ok(Self::MatrixSession),
            "provider_runtime" => Ok(Self::ProviderRuntime),
            "filesystem_mount" => Ok(Self::FilesystemMount),
            "service_adapter" => Ok(Self::ServiceAdapter),
            "simulator" => Ok(Self::Simulator),
            _ => Err(ManifestContractErrorV1::InvalidEnum("sensor_class")),
        }
    }
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum UncertaintyDistributionV1 {
    BoundedInterval,
    NormalApproximation,
    EmpiricalQuantiles,
}

impl UncertaintyDistributionV1 {
    #[must_use]
    pub const fn id(self) -> &'static str {
        match self {
            Self::BoundedInterval => "bounded_interval",
            Self::NormalApproximation => "normal_approximation",
            Self::EmpiricalQuantiles => "empirical_quantiles",
        }
    }

    pub fn from_id(value: &str) -> Result<Self, ManifestContractErrorV1> {
        match value {
            "bounded_interval" => Ok(Self::BoundedInterval),
            "normal_approximation" => Ok(Self::NormalApproximation),
            "empirical_quantiles" => Ok(Self::EmpiricalQuantiles),
            _ => Err(ManifestContractErrorV1::InvalidEnum(
                "uncertainty_distribution",
            )),
        }
    }
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum SensorFailurePolicyV1 {
    Reject,
    Degrade,
    Abstain,
    ReflexStop,
}

impl SensorFailurePolicyV1 {
    #[must_use]
    pub const fn id(self) -> &'static str {
        match self {
            Self::Reject => "reject",
            Self::Degrade => "degrade",
            Self::Abstain => "abstain",
            Self::ReflexStop => "reflex_stop",
        }
    }

    pub fn from_id(value: &str) -> Result<Self, ManifestContractErrorV1> {
        match value {
            "reject" => Ok(Self::Reject),
            "degrade" => Ok(Self::Degrade),
            "abstain" => Ok(Self::Abstain),
            "reflex_stop" => Ok(Self::ReflexStop),
            _ => Err(ManifestContractErrorV1::InvalidEnum("failure_policy")),
        }
    }
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct SensorUncertaintyProfileV1 {
    distribution_class: UncertaintyDistributionV1,
    lower_q32: i64,
    upper_q32: i64,
    confidence_ppm: u32,
}

impl SensorUncertaintyProfileV1 {
    pub fn new(
        distribution_class: UncertaintyDistributionV1,
        lower_q32: i64,
        upper_q32: i64,
        confidence_ppm: u32,
    ) -> Result<Self, ManifestContractErrorV1> {
        if lower_q32 > upper_q32 {
            return Err(ManifestContractErrorV1::InvalidUncertaintyRange);
        }
        if confidence_ppm == 0 || confidence_ppm > MAX_CONFIDENCE_PPM_V1 {
            return Err(ManifestContractErrorV1::InvalidConfidencePpm);
        }
        Ok(Self {
            distribution_class,
            lower_q32,
            upper_q32,
            confidence_ppm,
        })
    }

    #[must_use]
    pub const fn distribution_class(self) -> UncertaintyDistributionV1 {
        self.distribution_class
    }

    #[must_use]
    pub const fn lower_q32(self) -> i64 {
        self.lower_q32
    }

    #[must_use]
    pub const fn upper_q32(self) -> i64 {
        self.upper_q32
    }

    #[must_use]
    pub const fn confidence_ppm(self) -> u32 {
        self.confidence_ppm
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct SensorOperatingRangeV1 {
    unit: BoundedText<MAX_OPERATING_UNIT_BYTES_V1>,
    minimum_q32: i64,
    maximum_q32: i64,
}

impl SensorOperatingRangeV1 {
    pub fn new(
        unit: &str,
        minimum_q32: i64,
        maximum_q32: i64,
    ) -> Result<Self, ManifestContractErrorV1> {
        if minimum_q32 > maximum_q32 {
            return Err(ManifestContractErrorV1::InvalidOperatingRange);
        }
        Ok(Self {
            unit: BoundedText::try_from_str(unit)
                .map_err(|_| ManifestContractErrorV1::InvalidText("operating_unit"))?,
            minimum_q32,
            maximum_q32,
        })
    }

    #[must_use]
    pub fn unit(&self) -> &str {
        self.unit.as_str()
    }

    #[must_use]
    pub const fn minimum_q32(&self) -> i64 {
        self.minimum_q32
    }

    #[must_use]
    pub const fn maximum_q32(&self) -> i64 {
        self.maximum_q32
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct SensorCalibrationManifestV1 {
    sensor_id: StableId,
    sensor_class: SensorClassV1,
    hardware_or_adapter_digest: Digest32,
    calibration_generation: Generation,
    clock_domain: BoundedText<MAX_CLOCK_DOMAIN_BYTES_V1>,
    valid_from: UtcTimestampV1,
    valid_until: UtcTimestampV1,
    uncertainty_profile: SensorUncertaintyProfileV1,
    operating_range: SensorOperatingRangeV1,
    failure_policy: SensorFailurePolicyV1,
}

impl SensorCalibrationManifestV1 {
    #[allow(clippy::too_many_arguments)]
    pub fn new(
        sensor_id: StableId,
        sensor_class: SensorClassV1,
        hardware_or_adapter_digest: Digest32,
        calibration_generation: Generation,
        clock_domain: &str,
        valid_from: &str,
        valid_until: &str,
        uncertainty_profile: SensorUncertaintyProfileV1,
        operating_range: SensorOperatingRangeV1,
        failure_policy: SensorFailurePolicyV1,
    ) -> Result<Self, ManifestContractErrorV1> {
        let value = Self {
            sensor_id,
            sensor_class,
            hardware_or_adapter_digest,
            calibration_generation,
            clock_domain: BoundedText::try_from_str(clock_domain)
                .map_err(|_| ManifestContractErrorV1::InvalidText("clock_domain"))?,
            valid_from: UtcTimestampV1::new(valid_from)
                .map_err(|_| ManifestContractErrorV1::InvalidTimestamp("valid_from"))?,
            valid_until: UtcTimestampV1::new(valid_until)
                .map_err(|_| ManifestContractErrorV1::InvalidTimestamp("valid_until"))?,
            uncertainty_profile,
            operating_range,
            failure_policy,
        };
        value.validate()?;
        Ok(value)
    }

    pub fn validate(&self) -> Result<(), ManifestContractErrorV1> {
        require_digest(
            self.hardware_or_adapter_digest,
            "hardware_or_adapter_digest",
        )?;
        if !self.valid_from.is_before(&self.valid_until) {
            return Err(ManifestContractErrorV1::InvalidValidityWindow);
        }
        Ok(())
    }

    pub fn semantic_digest(&self) -> Result<Digest32, ManifestContractErrorV1> {
        self.validate()?;
        let type_id = manifest_type_id("platform.types:sensor-calibration-manifest-v1")?;
        let uncertainty_entries = [
            CanonicalMapEntryV1 {
                key: "confidence_ppm",
                value: CanonicalValueV1::U64(u64::from(self.uncertainty_profile.confidence_ppm)),
            },
            CanonicalMapEntryV1 {
                key: "distribution_class",
                value: CanonicalValueV1::Text(self.uncertainty_profile.distribution_class.id()),
            },
            CanonicalMapEntryV1 {
                key: "lower_q32",
                value: CanonicalValueV1::I64(self.uncertainty_profile.lower_q32),
            },
            CanonicalMapEntryV1 {
                key: "upper_q32",
                value: CanonicalValueV1::I64(self.uncertainty_profile.upper_q32),
            },
        ];
        let operating_entries = [
            CanonicalMapEntryV1 {
                key: "maximum_q32",
                value: CanonicalValueV1::I64(self.operating_range.maximum_q32),
            },
            CanonicalMapEntryV1 {
                key: "minimum_q32",
                value: CanonicalValueV1::I64(self.operating_range.minimum_q32),
            },
            CanonicalMapEntryV1 {
                key: "unit",
                value: CanonicalValueV1::Text(self.operating_range.unit.as_str()),
            },
        ];
        let fields = [
            CanonicalFieldV1 {
                name: "calibration_generation",
                value: CanonicalValueV1::U64(self.calibration_generation.get()),
            },
            CanonicalFieldV1 {
                name: "clock_domain",
                value: CanonicalValueV1::Text(self.clock_domain.as_str()),
            },
            CanonicalFieldV1 {
                name: "failure_policy",
                value: CanonicalValueV1::Text(self.failure_policy.id()),
            },
            CanonicalFieldV1 {
                name: "hardware_or_adapter_digest",
                value: CanonicalValueV1::Digest(self.hardware_or_adapter_digest),
            },
            CanonicalFieldV1 {
                name: "operating_range",
                value: CanonicalValueV1::Map(&operating_entries),
            },
            CanonicalFieldV1 {
                name: "sensor_class",
                value: CanonicalValueV1::Text(self.sensor_class.id()),
            },
            CanonicalFieldV1 {
                name: "sensor_id",
                value: CanonicalValueV1::StableId(&self.sensor_id),
            },
            CanonicalFieldV1 {
                name: "uncertainty_profile",
                value: CanonicalValueV1::Map(&uncertainty_entries),
            },
            CanonicalFieldV1 {
                name: "valid_from",
                value: CanonicalValueV1::Text(self.valid_from.as_str()),
            },
            CanonicalFieldV1 {
                name: "valid_until",
                value: CanonicalValueV1::Text(self.valid_until.as_str()),
            },
        ];
        canonical_digest_v1(&type_id, /*schema_version*/ 1, &fields)
            .map_err(ManifestContractErrorV1::Canonical)
    }

    #[must_use]
    pub fn sensor_id(&self) -> &StableId {
        &self.sensor_id
    }

    #[must_use]
    pub const fn sensor_class(&self) -> SensorClassV1 {
        self.sensor_class
    }

    #[must_use]
    pub const fn hardware_or_adapter_digest(&self) -> Digest32 {
        self.hardware_or_adapter_digest
    }

    #[must_use]
    pub const fn calibration_generation(&self) -> Generation {
        self.calibration_generation
    }

    #[must_use]
    pub fn clock_domain(&self) -> &str {
        self.clock_domain.as_str()
    }

    #[must_use]
    pub fn valid_from(&self) -> &UtcTimestampV1 {
        &self.valid_from
    }

    #[must_use]
    pub fn valid_until(&self) -> &UtcTimestampV1 {
        &self.valid_until
    }

    #[must_use]
    pub const fn uncertainty_profile(&self) -> SensorUncertaintyProfileV1 {
        self.uncertainty_profile
    }

    #[must_use]
    pub fn operating_range(&self) -> &SensorOperatingRangeV1 {
        &self.operating_range
    }

    #[must_use]
    pub const fn failure_policy(&self) -> SensorFailurePolicyV1 {
        self.failure_policy
    }
}

#[cfg(test)]
#[path = "manifests_sensor_tests.rs"]
mod tests;
