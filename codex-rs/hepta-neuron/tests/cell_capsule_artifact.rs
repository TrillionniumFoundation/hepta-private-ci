use std::error::Error;

use codex_hepta_neuron::CellCapsuleArtifactErrorV1;
use codex_hepta_neuron::CellCapsuleCheckpointV1;
use codex_hepta_neuron::CellCapsuleFilePinsV1;
use codex_hepta_neuron::CellCapsuleFilesV1;
use codex_hepta_neuron::CellRawArrayBundleV1;
use codex_hepta_types::Digest32;
use pretty_assertions::assert_eq;

fn fixture() -> Result<(CellCapsuleFilesV1, CellRawArrayBundleV1), Box<dyn Error>> {
    let files = CellCapsuleFilesV1 {
        contract: include_bytes!("../fixtures/population-capsule-v1/capsule/CONTRACT.json")
            .to_vec(),
        arrays_npz: include_bytes!("../fixtures/population-capsule-v1/capsule/arrays.npz").to_vec(),
        manifest: include_bytes!("../fixtures/population-capsule-v1/capsule/MANIFEST.json")
            .to_vec(),
        anchor: include_bytes!("../fixtures/population-capsule-v1/ANCHOR.json").to_vec(),
    };
    let arrays = CellRawArrayBundleV1::from_parts(
        include_bytes!("../fixtures/population-capsule-v1/raw/INDEX.json").to_vec(),
        include_bytes!("../fixtures/population-capsule-v1/raw/ARRAYS.bin").to_vec(),
    )?;
    Ok((files, arrays))
}

fn pins(files: &CellCapsuleFilesV1) -> CellCapsuleFilePinsV1 {
    CellCapsuleFilePinsV1 {
        manifest: Digest32::of_bytes(&files.manifest),
        anchor: Digest32::of_bytes(&files.anchor),
    }
}

#[test]
fn retains_one_real_complete_context_and_checks_physical_clock() -> Result<(), Box<dyn Error>> {
    let (files, arrays) = fixture()?;
    let expected = pins(&files);
    let original = files.clone();
    let checkpoint = CellCapsuleCheckpointV1::from_complete_files(files, arrays, expected)?;
    assert_eq!(checkpoint.files().arrays_npz, original.arrays_npz);
    assert_eq!(checkpoint.files().contract, original.contract);
    assert_eq!(checkpoint.arrays().arrays().len(), 32);
    assert_eq!(checkpoint.physical_time_ns(), 1_000_000_000);
    assert_eq!(checkpoint.checked_target_ticks(1_025_000_000)?, vec![41]);
    for time in [999_999_999, 1_000_000_001, u64::MAX] {
        assert_eq!(
            checkpoint.checked_target_ticks(time),
            Err(CellCapsuleArtifactErrorV1::Clock)
        );
    }
    Ok(())
}

#[test]
fn payload_changes_and_rehashed_missing_state_cannot_be_complete() -> Result<(), Box<dyn Error>> {
    let (mut files, arrays) = fixture()?;
    let expected = pins(&files);
    files.arrays_npz[0] ^= 1;
    assert_eq!(
        CellCapsuleCheckpointV1::from_complete_files(files, arrays, expected),
        Err(CellCapsuleArtifactErrorV1::Identity)
    );
    let (mut files, arrays) = fixture()?;
    let mut contract: serde_json::Value = serde_json::from_slice(&files.contract)?;
    let removed = contract["models"][0]["arrays"]
        .as_object_mut()
        .ok_or("fixture arrays")?
        .remove("fast.matched");
    assert!(removed.is_some());
    files.contract = serde_json::to_vec(&contract)?;
    let mut manifest: serde_json::Value = serde_json::from_slice(&files.manifest)?;
    manifest["CONTRACT.json"] = Digest32::of_bytes(&files.contract).to_string().into();
    files.manifest = serde_json::to_vec(&manifest)?;
    let mut anchor: serde_json::Value = serde_json::from_slice(&files.anchor)?;
    anchor["manifest_sha256"] = Digest32::of_bytes(&files.manifest).to_string().into();
    files.anchor = serde_json::to_vec(&anchor)?;
    let self_consistent = pins(&files);
    assert_eq!(
        CellCapsuleCheckpointV1::from_complete_files(files, arrays, self_consistent),
        Err(CellCapsuleArtifactErrorV1::IncompleteState)
    );
    Ok(())
}
