//! Complete population checkpoints. Integrity binding does not establish current source.

use std::collections::BTreeMap;
use std::collections::BTreeSet;
use std::error::Error;
use std::fmt;
use std::sync::Arc;

use codex_hepta_types::Digest32;
use serde::Deserialize;

use crate::CellRawArrayBundleV1;
use crate::CellRawArrayDTypeV1;
use crate::MAX_CELL_RAW_ARRAY_BYTES_V1;

const SCHEMA: &str = "hepta.coordinate-dynamics-capsule.v1";
const COMPONENTS: [&str; 13] = [
    "clock",
    "coordinates",
    "environment",
    "geometry",
    "normalizer",
    "parameters",
    "prior",
    "prior_metric",
    "qualification",
    "readout",
    "source_sha256",
    "state",
    "target_identity",
];
const REQUIRED_ARRAYS: [&str; 20] = [
    "params.input",
    "params.bias",
    "params.recurrent",
    "params.base_recurrent",
    "params.basis",
    "params.eta",
    "model.features",
    "physics.constants",
    "head.weights",
    "head.scale",
    "head.output_scale",
    "head.metric",
    "memory.weights",
    "memory.center",
    "memory.scale",
    "slow.value",
    "slow.total",
    "slow.duration",
    "slow.previous",
    "slow.age",
];

/// All original files are retained alongside the directly consumable raw arrays.
#[derive(Clone, Eq, PartialEq)]
pub struct CellCapsuleFilesV1 {
    pub contract: Vec<u8>,
    pub arrays_npz: Vec<u8>,
    pub manifest: Vec<u8>,
    pub anchor: Vec<u8>,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct CellCapsuleFilePinsV1 {
    pub manifest: Digest32,
    pub anchor: Digest32,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellCapsuleClockV1 {
    pub model_id: String,
    pub tick: u64,
    pub period_ns: u64,
    pub input_factor: u64,
}

#[derive(Clone, Eq, PartialEq)]
pub struct CellCapsuleCheckpointV1 {
    files: Arc<CellCapsuleFilesV1>,
    arrays: CellRawArrayBundleV1,
    pins: CellCapsuleFilePinsV1,
    components: BTreeMap<String, Digest32>,
    clocks: Vec<CellCapsuleClockV1>,
    physical_time_ns: u64,
    digest: Digest32,
}

impl fmt::Debug for CellCapsuleCheckpointV1 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        formatter
            .debug_struct("CellCapsuleCheckpointV1")
            .field("digest", &self.digest)
            .field("physical_time_ns", &self.physical_time_ns)
            .field("arrays", &self.arrays)
            .finish()
    }
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Manifest {
    #[serde(rename = "CONTRACT.json")]
    contract: String,
    #[serde(rename = "arrays.npz")]
    arrays: String,
}

#[derive(Deserialize)]
struct Anchor {
    schema: String,
    manifest_sha256: String,
    components: BTreeMap<String, String>,
    model_ids: Vec<String>,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct ArrayRecord {
    dtype: CellRawArrayDTypeV1,
    shape: Vec<u64>,
    sha256: String,
}

#[derive(Deserialize)]
struct Model {
    id: String,
    backend: String,
    tracks: Vec<String>,
    dt: f64,
    tick: u64,
    input_factor: u64,
    phase: String,
    populations: u64,
    coordinate_stage: String,
    arrays: BTreeMap<String, ArrayRecord>,
}

#[derive(Deserialize)]
struct Contract {
    schema: String,
    models: Vec<Model>,
}

impl CellCapsuleCheckpointV1 {
    /// Check full file and per-array integrity, roster, dtype, shape and clocks.
    /// A caller's pins do not authorize source currency or adoption. The frozen
    /// backend still verifies source/runtime, domain invariants and qualification.
    pub fn from_complete_files(
        files: CellCapsuleFilesV1,
        arrays: CellRawArrayBundleV1,
        pins: CellCapsuleFilePinsV1,
    ) -> Result<Self, CellCapsuleArtifactErrorV1> {
        if files.contract.len() > 512 * 1024
            || files.anchor.len() > 16 * 1024
            || files.manifest.len() > 4096
            || files.arrays_npz.len() > MAX_CELL_RAW_ARRAY_BYTES_V1
        {
            return Err(CellCapsuleArtifactErrorV1::ByteLimit);
        }
        if pins.manifest.is_zero()
            || pins.anchor.is_zero()
            || Digest32::of_bytes(&files.manifest) != pins.manifest
            || Digest32::of_bytes(&files.anchor) != pins.anchor
        {
            return Err(CellCapsuleArtifactErrorV1::Identity);
        }
        let manifest: Manifest = serde_json::from_slice(&files.manifest)
            .map_err(|_| CellCapsuleArtifactErrorV1::Encoding)?;
        let anchor: Anchor = serde_json::from_slice(&files.anchor)
            .map_err(|_| CellCapsuleArtifactErrorV1::Encoding)?;
        let contract: Contract = serde_json::from_slice(&files.contract)
            .map_err(|_| CellCapsuleArtifactErrorV1::Encoding)?;
        if contract.schema != SCHEMA || anchor.schema != SCHEMA {
            return Err(CellCapsuleArtifactErrorV1::Profile);
        }
        let npz_digest = Digest32::of_bytes(&files.arrays_npz);
        if parse_digest(&manifest.contract)? != Digest32::of_bytes(&files.contract)
            || parse_digest(&manifest.arrays)? != npz_digest
            || arrays.source_digest() != npz_digest
            || parse_digest(&anchor.manifest_sha256)? != pins.manifest
        {
            return Err(CellCapsuleArtifactErrorV1::Identity);
        }
        if anchor.components.len() != COMPONENTS.len()
            || COMPONENTS
                .iter()
                .any(|key| !anchor.components.contains_key(*key))
        {
            return Err(CellCapsuleArtifactErrorV1::Identity);
        }
        let components = anchor
            .components
            .iter()
            .map(|(key, value)| Ok((key.clone(), parse_digest(value)?)))
            .collect::<Result<BTreeMap<_, _>, _>>()?;
        if !(1..=128).contains(&contract.models.len())
            || anchor.model_ids
                != contract
                    .models
                    .iter()
                    .map(|m| m.id.clone())
                    .collect::<Vec<_>>()
            || anchor.model_ids.iter().collect::<BTreeSet<_>>().len() != anchor.model_ids.len()
        {
            return Err(CellCapsuleArtifactErrorV1::IncompleteState);
        }
        let mut roster = BTreeMap::new();
        let mut clocks = Vec::new();
        let mut times = BTreeSet::new();
        for model in &contract.models {
            if model.id.is_empty()
                || model.id.len() > 128
                || !model
                    .id
                    .bytes()
                    .all(|c| c.is_ascii_alphanumeric() || b"_.:-".contains(&c))
            {
                return Err(CellCapsuleArtifactErrorV1::IncompleteState);
            }
            let (tracks, specific): (&[&str], &[&str]) = match model.backend.as_str() {
                "hcsn" => (&["real", "matched"], &["geo.dx", "geo.force", "geo.reset"]),
                "ordinary_linear" => (
                    &["single"],
                    &[
                        "model.gain",
                        "model.threshold",
                        "clock.half_alpha",
                        "clock.alpha",
                    ],
                ),
                _ => return Err(CellCapsuleArtifactErrorV1::Profile),
            };
            if model.tracks.iter().map(String::as_str).collect::<Vec<_>>() != tracks
                || REQUIRED_ARRAYS
                    .iter()
                    .chain(specific)
                    .any(|name| !model.arrays.contains_key(*name))
                || tracks.iter().any(|track| {
                    ["fast", "eligibility"]
                        .iter()
                        .any(|prefix| !model.arrays.contains_key(&format!("{prefix}.{track}")))
                })
            {
                return Err(CellCapsuleArtifactErrorV1::IncompleteState);
            }
            let period_ns = match model.dt {
                0.025 => 25_000_000,
                0.0125 => 12_500_000,
                _ => return Err(CellCapsuleArtifactErrorV1::Clock),
            };
            if model.phase != "after_full_step"
                || model.input_factor != 25_000_000 / period_ns
                || model.tick % model.input_factor != 0
                || !matches!(
                    (model.coordinate_stage.as_str(), model.populations),
                    ("base" | "merged", 8) | ("split", 9)
                )
            {
                return Err(CellCapsuleArtifactErrorV1::Clock);
            }
            times.insert(
                model
                    .tick
                    .checked_mul(period_ns)
                    .ok_or(CellCapsuleArtifactErrorV1::Clock)?,
            );
            clocks.push(CellCapsuleClockV1 {
                model_id: model.id.clone(),
                tick: model.tick,
                period_ns,
                input_factor: model.input_factor,
            });
            for (name, record) in &model.arrays {
                if name.is_empty()
                    || name.len() > 128
                    || roster.len() == 512
                    || !name
                        .bytes()
                        .all(|c| c.is_ascii_alphanumeric() || b"_.:-".contains(&c))
                    || roster
                        .insert(format!("{}__{name}", model.id), record)
                        .is_some()
                {
                    return Err(CellCapsuleArtifactErrorV1::IncompleteState);
                }
            }
        }
        if times.len() != 1 || roster.len() != arrays.arrays().len() {
            return Err(CellCapsuleArtifactErrorV1::IncompleteState);
        }
        for array in arrays.arrays() {
            let record = roster
                .get(array.name)
                .ok_or(CellCapsuleArtifactErrorV1::IncompleteState)?;
            if record.dtype != array.dtype
                || record.shape != array.shape
                || parse_digest(&record.sha256)? != Digest32::of_bytes(array.bytes)
            {
                return Err(CellCapsuleArtifactErrorV1::IncompleteState);
            }
        }
        let physical_time_ns = times
            .into_iter()
            .next()
            .ok_or(CellCapsuleArtifactErrorV1::Clock)?;
        let mut identity = b"hepta.cell.complete-population-checkpoint.v1".to_vec();
        identity.extend_from_slice(pins.manifest.as_array());
        identity.extend_from_slice(pins.anchor.as_array());
        identity.extend_from_slice(arrays.digest().as_array());
        Ok(Self {
            files: Arc::new(files),
            arrays,
            pins,
            components,
            clocks,
            physical_time_ns,
            digest: Digest32::of_bytes(&identity),
        })
    }

    pub fn digest(&self) -> Digest32 {
        self.digest
    }
    pub fn file_pins(&self) -> CellCapsuleFilePinsV1 {
        self.pins
    }
    pub fn files(&self) -> &CellCapsuleFilesV1 {
        &self.files
    }
    pub fn arrays(&self) -> &CellRawArrayBundleV1 {
        &self.arrays
    }
    pub fn components(&self) -> &BTreeMap<String, Digest32> {
        &self.components
    }
    pub fn clocks(&self) -> &[CellCapsuleClockV1] {
        &self.clocks
    }
    pub fn physical_time_ns(&self) -> u64 {
        self.physical_time_ns
    }

    pub fn checked_target_ticks(
        &self,
        target_ns: u64,
    ) -> Result<Vec<u64>, CellCapsuleArtifactErrorV1> {
        if target_ns < self.physical_time_ns {
            return Err(CellCapsuleArtifactErrorV1::Clock);
        }
        self.clocks
            .iter()
            .map(|clock| {
                if !target_ns.is_multiple_of(clock.period_ns)
                    || !(target_ns / clock.period_ns).is_multiple_of(clock.input_factor)
                {
                    return Err(CellCapsuleArtifactErrorV1::Clock);
                }
                Ok(target_ns / clock.period_ns)
            })
            .collect()
    }
}

fn parse_digest(value: &str) -> Result<Digest32, CellCapsuleArtifactErrorV1> {
    let digest: Digest32 = value
        .parse()
        .map_err(|_| CellCapsuleArtifactErrorV1::Identity)?;
    if digest.is_zero() {
        return Err(CellCapsuleArtifactErrorV1::Identity);
    }
    Ok(digest)
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum CellCapsuleArtifactErrorV1 {
    ByteLimit,
    Encoding,
    Profile,
    Identity,
    IncompleteState,
    Clock,
}

impl fmt::Display for CellCapsuleArtifactErrorV1 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}

impl Error for CellCapsuleArtifactErrorV1 {}
