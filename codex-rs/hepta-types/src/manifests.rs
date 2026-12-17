//! Bounded, authority-free manifest values and canonical content digests.

use std::error::Error;
use std::fmt;

use crate::BoundedText;
use crate::CanonicalDigestError;
use crate::CanonicalFieldV1;
use crate::CanonicalValueV1;
use crate::Digest32;
use crate::StableId;
use crate::canonical_digest_v1;

pub const MAX_MANIFEST_ENUM_BYTES_V1: usize = 64;
pub const MAX_MANIFEST_VERSION_BYTES_V1: usize = 64;
pub const MAX_MANIFEST_TIMESTAMP_BYTES_V1: usize = 64;
pub const MAX_CLOCK_DOMAIN_BYTES_V1: usize = 128;
pub const MAX_OPERATING_UNIT_BYTES_V1: usize = 64;
pub const MAX_CONFIDENCE_PPM_V1: u32 = 1_000_000;

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum ManifestContractErrorV1 {
    InvalidText(&'static str),
    InvalidEnum(&'static str),
    EmptyDigest(&'static str),
    InvalidCounterRange,
    InvalidTimestamp(&'static str),
    InvalidValidityWindow,
    InvalidUncertaintyRange,
    InvalidConfidencePpm,
    InvalidOperatingRange,
    InvalidTypeIdentity,
    Canonical(CanonicalDigestError),
}

impl fmt::Display for ManifestContractErrorV1 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}

impl Error for ManifestContractErrorV1 {}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct UtcTimestampV1 {
    text: BoundedText<MAX_MANIFEST_TIMESTAMP_BYTES_V1>,
    sort_key: [u32; 7],
}

impl UtcTimestampV1 {
    pub fn new(value: &str) -> Result<Self, ManifestContractErrorV1> {
        let text = BoundedText::try_from_str(value)
            .map_err(|_| ManifestContractErrorV1::InvalidTimestamp("timestamp"))?;
        let sort_key = parse_utc_timestamp(value)
            .ok_or(ManifestContractErrorV1::InvalidTimestamp("timestamp"))?;
        Ok(Self { text, sort_key })
    }

    #[must_use]
    pub fn as_str(&self) -> &str {
        self.text.as_str()
    }

    fn is_before(&self, other: &Self) -> bool {
        self.sort_key < other.sort_key
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct RandomStreamManifestV1 {
    manifest_id: StableId,
    root_seed_digest: Digest32,
    algorithm_namespace: BoundedText<MAX_MANIFEST_ENUM_BYTES_V1>,
    episode_id: StableId,
    decision_id: StableId,
    stream_id: StableId,
    counter_start: u64,
    counter_end_exclusive: u64,
    generator_id: BoundedText<MAX_MANIFEST_ENUM_BYTES_V1>,
    generator_version: BoundedText<MAX_MANIFEST_VERSION_BYTES_V1>,
}

impl RandomStreamManifestV1 {
    #[allow(clippy::too_many_arguments)]
    pub fn new(
        manifest_id: StableId,
        root_seed_digest: Digest32,
        algorithm_namespace: &str,
        episode_id: StableId,
        decision_id: StableId,
        stream_id: StableId,
        counter_start: u64,
        counter_end_exclusive: u64,
        generator_id: &str,
        generator_version: &str,
    ) -> Result<Self, ManifestContractErrorV1> {
        let value = Self {
            manifest_id,
            root_seed_digest,
            algorithm_namespace: bounded_enum(algorithm_namespace, "algorithm_namespace")?,
            episode_id,
            decision_id,
            stream_id,
            counter_start,
            counter_end_exclusive,
            generator_id: bounded_enum(generator_id, "generator_id")?,
            generator_version: BoundedText::try_from_str(generator_version)
                .map_err(|_| ManifestContractErrorV1::InvalidText("generator_version"))?,
        };
        value.validate()?;
        Ok(value)
    }

    pub fn validate(&self) -> Result<(), ManifestContractErrorV1> {
        require_digest(self.root_seed_digest, "root_seed_digest")?;
        if self.counter_end_exclusive <= self.counter_start {
            return Err(ManifestContractErrorV1::InvalidCounterRange);
        }
        Ok(())
    }

    pub fn semantic_digest(&self) -> Result<Digest32, ManifestContractErrorV1> {
        self.validate()?;
        let type_id = manifest_type_id("platform.types:random-stream-manifest-v1")?;
        let fields = [
            CanonicalFieldV1 {
                name: "algorithm_namespace",
                value: CanonicalValueV1::Text(self.algorithm_namespace.as_str()),
            },
            CanonicalFieldV1 {
                name: "counter_end_exclusive",
                value: CanonicalValueV1::U64(self.counter_end_exclusive),
            },
            CanonicalFieldV1 {
                name: "counter_start",
                value: CanonicalValueV1::U64(self.counter_start),
            },
            CanonicalFieldV1 {
                name: "decision_id",
                value: CanonicalValueV1::StableId(&self.decision_id),
            },
            CanonicalFieldV1 {
                name: "episode_id",
                value: CanonicalValueV1::StableId(&self.episode_id),
            },
            CanonicalFieldV1 {
                name: "generator_id",
                value: CanonicalValueV1::Text(self.generator_id.as_str()),
            },
            CanonicalFieldV1 {
                name: "generator_version",
                value: CanonicalValueV1::Text(self.generator_version.as_str()),
            },
            CanonicalFieldV1 {
                name: "manifest_id",
                value: CanonicalValueV1::StableId(&self.manifest_id),
            },
            CanonicalFieldV1 {
                name: "root_seed_digest",
                value: CanonicalValueV1::Digest(self.root_seed_digest),
            },
            CanonicalFieldV1 {
                name: "stream_id",
                value: CanonicalValueV1::StableId(&self.stream_id),
            },
        ];
        canonical_digest_v1(&type_id, /*schema_version*/ 1, &fields)
            .map_err(ManifestContractErrorV1::Canonical)
    }

    #[must_use]
    pub fn manifest_id(&self) -> &StableId {
        &self.manifest_id
    }

    #[must_use]
    pub const fn root_seed_digest(&self) -> Digest32 {
        self.root_seed_digest
    }

    #[must_use]
    pub fn algorithm_namespace(&self) -> &str {
        self.algorithm_namespace.as_str()
    }

    #[must_use]
    pub fn episode_id(&self) -> &StableId {
        &self.episode_id
    }

    #[must_use]
    pub fn decision_id(&self) -> &StableId {
        &self.decision_id
    }

    #[must_use]
    pub fn stream_id(&self) -> &StableId {
        &self.stream_id
    }

    #[must_use]
    pub const fn counter_start(&self) -> u64 {
        self.counter_start
    }

    #[must_use]
    pub const fn counter_end_exclusive(&self) -> u64 {
        self.counter_end_exclusive
    }

    #[must_use]
    pub fn generator_id(&self) -> &str {
        self.generator_id.as_str()
    }

    #[must_use]
    pub fn generator_version(&self) -> &str {
        self.generator_version.as_str()
    }
}

fn manifest_type_id(value: &str) -> Result<StableId, ManifestContractErrorV1> {
    StableId::new(value).map_err(|_| ManifestContractErrorV1::InvalidTypeIdentity)
}

fn require_digest(digest: Digest32, field: &'static str) -> Result<(), ManifestContractErrorV1> {
    if digest.is_zero() {
        return Err(ManifestContractErrorV1::EmptyDigest(field));
    }
    Ok(())
}

fn bounded_enum(
    value: &str,
    field: &'static str,
) -> Result<BoundedText<MAX_MANIFEST_ENUM_BYTES_V1>, ManifestContractErrorV1> {
    let bytes = value.as_bytes();
    if bytes.is_empty()
        || bytes.len() > MAX_MANIFEST_ENUM_BYTES_V1
        || !bytes[0].is_ascii_lowercase()
        || !bytes[bytes.len() - 1].is_ascii_alphanumeric()
        || bytes.iter().any(|byte| {
            !(byte.is_ascii_lowercase()
                || byte.is_ascii_digit()
                || matches!(byte, b'.' | b'_' | b'-' | b':'))
        })
    {
        return Err(ManifestContractErrorV1::InvalidEnum(field));
    }
    BoundedText::try_from_str(value).map_err(|_| ManifestContractErrorV1::InvalidEnum(field))
}

fn parse_utc_timestamp(value: &str) -> Option<[u32; 7]> {
    let bytes = value.as_bytes();
    if !(20..=27).contains(&bytes.len()) || !bytes.is_ascii() {
        return None;
    }
    if bytes.get(4) != Some(&b'-')
        || bytes.get(7) != Some(&b'-')
        || bytes.get(10) != Some(&b'T')
        || bytes.get(13) != Some(&b':')
        || bytes.get(16) != Some(&b':')
        || bytes.last() != Some(&b'Z')
    {
        return None;
    }
    let year = parse_digits(bytes, /*start*/ 0, /*count*/ 4)?;
    let month = parse_digits(bytes, /*start*/ 5, /*count*/ 2)?;
    let day = parse_digits(bytes, /*start*/ 8, /*count*/ 2)?;
    let hour = parse_digits(bytes, /*start*/ 11, /*count*/ 2)?;
    let minute = parse_digits(bytes, /*start*/ 14, /*count*/ 2)?;
    let second = parse_digits(bytes, /*start*/ 17, /*count*/ 2)?;
    if year == 0
        || !(1..=12).contains(&month)
        || day == 0
        || day > days_in_month(year, month)
        || hour > 23
        || minute > 59
        || second > 59
    {
        return None;
    }
    let micros = if bytes.len() == 20 {
        0
    } else {
        if bytes.get(19) != Some(&b'.') {
            return None;
        }
        let digits = bytes.len() - 21;
        if !(1..=6).contains(&digits) {
            return None;
        }
        let fraction = parse_digits(bytes, /*start*/ 20, digits)?;
        fraction.checked_mul(10_u32.pow(u32::try_from(6 - digits).ok()?))?
    };
    Some([year, month, day, hour, minute, second, micros])
}

fn parse_digits(bytes: &[u8], start: usize, count: usize) -> Option<u32> {
    let mut value = 0_u32;
    for byte in bytes.get(start..start.checked_add(count)?)? {
        if !byte.is_ascii_digit() {
            return None;
        }
        value = value
            .checked_mul(/*rhs*/ 10)?
            .checked_add(u32::from(byte - b'0'))?;
    }
    Some(value)
}

const fn days_in_month(year: u32, month: u32) -> u32 {
    match month {
        1 | 3 | 5 | 7 | 8 | 10 | 12 => 31,
        4 | 6 | 9 | 11 => 30,
        2 if is_leap_year(year) => 29,
        2 => 28,
        _ => 0,
    }
}

const fn is_leap_year(year: u32) -> bool {
    year.is_multiple_of(/*rhs*/ 4)
        && (!year.is_multiple_of(/*rhs*/ 100) || year.is_multiple_of(/*rhs*/ 400))
}

#[path = "manifests_external.rs"]
mod external;
#[path = "manifests_sensor.rs"]
mod sensor;

pub use external::ExternalSystemClassV1;
pub use external::ExternalSystemManifestV1;
pub use sensor::SensorCalibrationManifestV1;
pub use sensor::SensorClassV1;
pub use sensor::SensorFailurePolicyV1;
pub use sensor::SensorOperatingRangeV1;
pub use sensor::SensorUncertaintyProfileV1;
pub use sensor::UncertaintyDistributionV1;

#[cfg(test)]
#[path = "manifests_tests.rs"]
mod tests;
