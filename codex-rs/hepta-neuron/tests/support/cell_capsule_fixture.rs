use std::error::Error;

use codex_hepta_neuron::CellCapsuleCheckpointV1;
use codex_hepta_neuron::CellCapsuleFilePinsV1;
use codex_hepta_neuron::CellCapsuleFilesV1;
use codex_hepta_neuron::CellRawArrayBundleV1;
use codex_hepta_types::Digest32;

pub fn complete(
    changed_component: Option<(&str, Digest32)>,
) -> Result<CellCapsuleCheckpointV1, Box<dyn Error>> {
    let mut files = CellCapsuleFilesV1 {
        contract: include_bytes!("../../fixtures/population-capsule-v1/capsule/CONTRACT.json")
            .to_vec(),
        arrays_npz: include_bytes!("../../fixtures/population-capsule-v1/capsule/arrays.npz")
            .to_vec(),
        manifest: include_bytes!("../../fixtures/population-capsule-v1/capsule/MANIFEST.json")
            .to_vec(),
        anchor: include_bytes!("../../fixtures/population-capsule-v1/ANCHOR.json").to_vec(),
    };
    if let Some((name, digest)) = changed_component {
        let mut anchor: serde_json::Value = serde_json::from_slice(&files.anchor)?;
        anchor["components"][name] = digest.to_string().into();
        files.anchor = serde_json::to_vec(&anchor)?;
    }
    let pins = CellCapsuleFilePinsV1 {
        manifest: Digest32::of_bytes(&files.manifest),
        anchor: Digest32::of_bytes(&files.anchor),
    };
    let arrays = CellRawArrayBundleV1::from_parts(
        include_bytes!("../../fixtures/population-capsule-v1/raw/INDEX.json").to_vec(),
        include_bytes!("../../fixtures/population-capsule-v1/raw/ARRAYS.bin").to_vec(),
    )?;
    Ok(CellCapsuleCheckpointV1::from_complete_files(
        files, arrays, pins,
    )?)
}
