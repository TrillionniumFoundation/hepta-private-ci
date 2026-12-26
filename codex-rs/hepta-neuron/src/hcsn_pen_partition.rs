//! Exact ordinary-byte partition of the fixed HCSNPD01 image.
//! Pins identify bytes; this module grants no owner, selection or transport authority.

use std::collections::BTreeMap;
use std::collections::btree_map::Entry;
use std::error::Error;
use std::fmt;

use codex_hepta_types::Digest32;
use serde::Deserialize;
use serde::Serialize;

use crate::HcsnPenPhaseErrorV1;
use crate::HcsnPenPhaseV1;

const MODEL_BYTES: usize = 10664;
const SHARED_BYTES: usize = 8264;
const CELL_BYTES: usize = 100;
const CELLS: usize = 24;
const MAX_MANIFEST_BYTES: usize = 8192;
const SCHEMA: &str = "hepta.hcsn-pen-phase.parameter-partition.v1";

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum HcsnPenPartitionErrorV1 {
    ManifestSize,
    ManifestIdentity,
    ManifestFormat,
    PayloadBudget,
    ComponentSize,
    ComponentIdentity,
    Model(HcsnPenPhaseErrorV1),
}

impl fmt::Display for HcsnPenPartitionErrorV1 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}

impl Error for HcsnPenPartitionErrorV1 {
    fn source(&self) -> Option<&(dyn Error + 'static)> {
        match self {
            Self::Model(error) => Some(error),
            _ => None,
        }
    }
}

/// Keep the caller's original component-fetch error without retry or conversion.
#[derive(Debug)]
pub enum HcsnPenPartitionFetchErrorV1<E> {
    Partition(HcsnPenPartitionErrorV1),
    Fetch(E),
}

impl<E: fmt::Debug> fmt::Display for HcsnPenPartitionFetchErrorV1<E> {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}

impl<E: Error + 'static> Error for HcsnPenPartitionFetchErrorV1<E> {
    fn source(&self) -> Option<&(dyn Error + 'static)> {
        match self {
            Self::Partition(error) => Some(error),
            Self::Fetch(error) => Some(error),
        }
    }
}

impl<E> From<HcsnPenPartitionErrorV1> for HcsnPenPartitionFetchErrorV1<E> {
    fn from(error: HcsnPenPartitionErrorV1) -> Self {
        Self::Partition(error)
    }
}

// Field declaration order is the existing Python schema's canonical key order.
#[derive(Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
struct Shared {
    bytes: usize,
    sha256: String,
}

#[derive(Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
struct Cell {
    bytes: usize,
    index: usize,
    sha256: String,
}

#[derive(Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
struct Manifest {
    cells: Vec<Cell>,
    model_bytes: usize,
    model_sha256: String,
    schema: String,
    shared: Shared,
}

fn cell_offsets(index: usize) -> [usize; 25] {
    let mut offsets = [0; 25];
    offsets[..5].copy_from_slice(&[
        8224 + 8 * index,
        8228 + 8 * index,
        8416 + 4 * index,
        8512 + 4 * index,
        8608 + 4 * index,
    ]);
    for output in 0..10 {
        offsets[5 + output] = 8704 + 4 * (48 * output + index);
        offsets[15 + output] = 8704 + 4 * (48 * output + 24 + index);
    }
    offsets
}

/// Complete fixed-profile component bytes and their canonical manifest.
/// This is a bounded local value, not a content store service or model owner.
pub struct HcsnPenParameterPartitionV1 {
    manifest: Vec<u8>,
    components: BTreeMap<Digest32, Vec<u8>>,
}

impl HcsnPenParameterPartitionV1 {
    /// Validate through the original decoder, then partition all stored bytes.
    pub fn from_model(bytes: &[u8], expected: Digest32) -> Result<Self, HcsnPenPartitionErrorV1> {
        HcsnPenPhaseV1::load(bytes, expected).map_err(HcsnPenPartitionErrorV1::Model)?;
        let mut components = BTreeMap::new();
        let shared = [&bytes[..8224], &bytes[10624..]].concat();
        let shared_pin = Digest32::of_bytes(&shared);
        components.insert(shared_pin, shared);
        let mut cells = Vec::with_capacity(CELLS);
        for index in 0..CELLS {
            let mut data = Vec::with_capacity(CELL_BYTES);
            for offset in cell_offsets(index) {
                data.extend_from_slice(&bytes[offset..offset + 4]);
            }
            let pin = Digest32::of_bytes(&data);
            if let Some(old) = components.insert(pin, data.clone())
                && old != data
            {
                return Err(HcsnPenPartitionErrorV1::ComponentIdentity);
            }
            cells.push(Cell {
                bytes: CELL_BYTES,
                index,
                sha256: pin.to_string(),
            });
        }
        let manifest = Manifest {
            cells,
            model_bytes: MODEL_BYTES,
            model_sha256: expected.to_string(),
            schema: SCHEMA.to_owned(),
            shared: Shared {
                bytes: SHARED_BYTES,
                sha256: shared_pin.to_string(),
            },
        };
        let manifest =
            serde_json::to_vec(&manifest).map_err(|_| HcsnPenPartitionErrorV1::ManifestFormat)?;
        if manifest.len() > MAX_MANIFEST_BYTES {
            return Err(HcsnPenPartitionErrorV1::ManifestSize);
        }
        Ok(Self {
            manifest,
            components,
        })
    }

    pub fn manifest(&self) -> &[u8] {
        &self.manifest
    }

    pub fn components(&self) -> &BTreeMap<Digest32, Vec<u8>> {
        &self.components
    }
}

fn manifest(
    encoded: &[u8],
    pin: Digest32,
    model: Digest32,
    maximum: usize,
) -> Result<Manifest, HcsnPenPartitionErrorV1> {
    use HcsnPenPartitionErrorV1 as Failure;
    if encoded.is_empty() || encoded.len() > MAX_MANIFEST_BYTES {
        return Err(Failure::ManifestSize);
    }
    if pin.is_zero() || Digest32::of_bytes(encoded) != pin {
        return Err(Failure::ManifestIdentity);
    }
    if maximum < MODEL_BYTES {
        return Err(Failure::PayloadBudget);
    }
    let value: Manifest = serde_json::from_slice(encoded).map_err(|_| Failure::ManifestFormat)?;
    if model.is_zero() || value.model_sha256.parse::<Digest32>().ok() != Some(model) {
        return Err(Failure::Model(HcsnPenPhaseErrorV1::Identity));
    }
    if value.schema != SCHEMA
        || value.model_bytes != MODEL_BYTES
        || value.shared.bytes != SHARED_BYTES
        || value.shared.sha256.parse::<Digest32>().is_err()
        || value.cells.len() != CELLS
        || value.cells.iter().enumerate().any(|(index, cell)| {
            cell.index != index
                || cell.bytes != CELL_BYTES
                || cell.sha256.parse::<Digest32>().is_err()
        })
    {
        return Err(Failure::ManifestFormat);
    }
    let total = value
        .cells
        .iter()
        .try_fold(value.shared.bytes, |total, cell| {
            total.checked_add(cell.bytes)
        })
        .ok_or(Failure::PayloadBudget)?;
    if total != MODEL_BYTES || total > maximum {
        return Err(Failure::PayloadBudget);
    }
    if serde_json::to_vec(&value).map_err(|_| Failure::ManifestFormat)? != encoded {
        return Err(Failure::ManifestFormat);
    }
    Ok(value)
}

/// Assemble one complete original image with independently retained pins.
/// Metadata and logical budget precede every fetch and the model allocation.
/// Each unique component is requested at most once. Callback allocation, I/O,
/// locks and deadlines remain the caller's responsibility; effects are not rolled back.
pub fn assemble_hcsn_pen_phase_v1<E>(
    encoded: &[u8],
    expected_manifest: Digest32,
    expected_model: Digest32,
    maximum_total_payload_bytes: usize,
    mut fetch_component: impl FnMut(Digest32, usize) -> Result<Vec<u8>, E>,
) -> Result<Vec<u8>, HcsnPenPartitionFetchErrorV1<E>> {
    use HcsnPenPartitionErrorV1 as Failure;
    let metadata = manifest(
        encoded,
        expected_manifest,
        expected_model,
        maximum_total_payload_bytes,
    )?;
    let mut image = vec![0; MODEL_BYTES];
    let mut fetched = BTreeMap::new();
    for position in 0..=CELLS {
        let (pin, size) = if position == 0 {
            (&metadata.shared.sha256, SHARED_BYTES)
        } else {
            (&metadata.cells[position - 1].sha256, CELL_BYTES)
        };
        let pin = pin
            .parse::<Digest32>()
            .map_err(|_| Failure::ManifestFormat)?;
        let data = match fetched.entry(pin) {
            Entry::Occupied(entry) => entry.into_mut(),
            Entry::Vacant(entry) => {
                let data =
                    fetch_component(pin, size).map_err(HcsnPenPartitionFetchErrorV1::Fetch)?;
                if data.len() != size {
                    return Err(Failure::ComponentSize.into());
                }
                if Digest32::of_bytes(&data) != pin {
                    return Err(Failure::ComponentIdentity.into());
                }
                entry.insert(data)
            }
        };
        if data.len() != size {
            return Err(Failure::ComponentSize.into());
        }
        if position == 0 {
            image[..8224].copy_from_slice(&data[..8224]);
            image[10624..].copy_from_slice(&data[8224..]);
        } else {
            for (word, offset) in cell_offsets(position - 1).into_iter().enumerate() {
                image[offset..offset + 4].copy_from_slice(&data[4 * word..4 * word + 4]);
            }
        }
    }
    if Digest32::of_bytes(&image) != expected_model {
        return Err(Failure::Model(HcsnPenPhaseErrorV1::Identity).into());
    }
    if &image[..8] != b"HCSNPD01" {
        return Err(Failure::Model(HcsnPenPhaseErrorV1::Format).into());
    }
    Ok(image)
}

impl HcsnPenPhaseV1 {
    /// Reassemble the exact image and invoke the unchanged native f32 decoder.
    /// No model or partial image is returned if any component or model check fails.
    pub fn load_partition<E>(
        encoded: &[u8],
        expected_manifest: Digest32,
        expected_model: Digest32,
        maximum_total_payload_bytes: usize,
        fetch_component: impl FnMut(Digest32, usize) -> Result<Vec<u8>, E>,
    ) -> Result<Self, HcsnPenPartitionFetchErrorV1<E>> {
        let bytes = assemble_hcsn_pen_phase_v1(
            encoded,
            expected_manifest,
            expected_model,
            maximum_total_payload_bytes,
            fetch_component,
        )?;
        Self::load(&bytes, expected_model)
            .map_err(|error| HcsnPenPartitionErrorV1::Model(error).into())
    }
}
