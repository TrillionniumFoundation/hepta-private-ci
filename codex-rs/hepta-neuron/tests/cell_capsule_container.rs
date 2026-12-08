use std::error::Error;

use codex_hepta_neuron::CellCapsuleArtifactErrorV1;
use codex_hepta_neuron::CellCapsuleCheckpointV1;
use codex_hepta_types::Digest32;
use pretty_assertions::assert_eq;

#[path = "support/cell_capsule_fixture.rs"]
mod fixture;

#[test]
fn original_state_roundtrips_as_one_complete_artifact_payload() -> Result<(), Box<dyn Error>> {
    let original = fixture::complete(None)?;
    let payload = original.to_bytes()?;
    let restored = CellCapsuleCheckpointV1::from_bytes(&payload, Digest32::of_bytes(&payload))?;
    assert_eq!(restored, original);
    assert_eq!(restored.to_bytes()?, payload);
    Ok(())
}

#[test]
fn wrong_pins_and_rehashed_truncation_or_lengths_do_not_recover() -> Result<(), Box<dyn Error>> {
    let payload = fixture::complete(None)?.to_bytes()?;
    assert_eq!(
        CellCapsuleCheckpointV1::from_bytes(
            &payload,
            Digest32::of_bytes(b"different-owner-payload")
        ),
        Err(CellCapsuleArtifactErrorV1::Identity)
    );
    for trim in [1, 20] {
        let changed = &payload[..payload.len() - trim];
        assert_eq!(
            CellCapsuleCheckpointV1::from_bytes(changed, Digest32::of_bytes(changed)),
            Err(CellCapsuleArtifactErrorV1::Encoding)
        );
    }
    let mut changed = payload;
    changed[8..16].copy_from_slice(&u64::MAX.to_be_bytes());
    assert_eq!(
        CellCapsuleCheckpointV1::from_bytes(&changed, Digest32::of_bytes(&changed)),
        Err(CellCapsuleArtifactErrorV1::ByteLimit)
    );
    Ok(())
}
