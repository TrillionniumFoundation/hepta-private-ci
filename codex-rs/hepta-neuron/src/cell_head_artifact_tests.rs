use pretty_assertions::assert_eq;

use super::*;
use crate::*;

struct IdentityEncoder;

impl SharedEncoderDriver for IdentityEncoder {
    fn encode(
        &mut self,
        request: &SharedEncoderRequestV1,
    ) -> Result<SharedEncoderOutputV1, SharedEncoderDriverError> {
        Ok(SharedEncoderOutputV1 {
            request_id: request.request_id.clone(),
            generation: request.generation,
            encoder_digest: request.encoder_digest,
            input_digest: request.input_digest,
            feature_digest: canonical_shared_encoder_feature_digest_v1(&request.input_features_q24),
            feature_vector_q24: request.input_features_q24.clone(),
        })
    }
}

fn head() -> Result<CellHeadV1, Box<dyn std::error::Error>> {
    let q = 1_i64 << 24;
    let cell = StableId::new("cell:dense-artifact")?;
    let generation = Generation::new(/*value*/ 1)?;
    let encoder = Digest32::of_bytes(b"identity-artifact");
    let weights = vec![0, q, q / 2, 0, 0, 0];
    let bias = vec![q / 4, 0, q / 2];
    let digest = canonical_cell_head_digest_v1(
        &cell, generation, encoder, /*input_width*/ 2, /*action_width*/ 1, &weights,
        &bias, /*abstain_threshold_q24*/ q,
    );
    Ok(CellHeadV1::new(
        cell, generation, encoder, digest, /*input_width*/ 2, /*action_width*/ 1,
        weights, bias, /*abstain_threshold_q24*/ q,
    )?)
}

#[test]
fn dense_artifact_cold_load_evaluates_fresh_shared_encoder_inputs()
-> Result<(), Box<dyn std::error::Error>> {
    let q = 1_i64 << 24;
    let original = head()?;
    let artifact = CellHeadArtifactV1::from_head(original.clone());
    let bytes = artifact.to_bytes()?;
    let loaded = CellHeadArtifactV1::from_bytes(&bytes)?.into_head();
    assert_eq!(loaded, original);
    assert_eq!(
        CellHeadArtifactV1::from_head(loaded.clone()).to_bytes()?,
        bytes
    );
    let mut owner = SharedEncoderOwnerV1::new(
        loaded.encoder_digest(),
        loaded.generation(),
        IdentityEncoder,
    )?;
    let mut outputs = Vec::new();
    for (index, features) in [vec![2 * q, -q], vec![-q, 2 * q]].into_iter().enumerate() {
        let batch = owner.encode_for_cells(
            &SharedEncoderRequestV1 {
                request_id: StableId::new(format!("execution:artifact-{index}"))?,
                generation: loaded.generation(),
                encoder_digest: loaded.encoder_digest(),
                input_digest: canonical_shared_encoder_input_digest_v1(&features),
                input_features_q24: features,
            },
            std::slice::from_ref(loaded.cell_id()),
        )?;
        let output = loaded.evaluate(&batch)?;
        assert_eq!(output, original.evaluate(&batch)?);
        outputs.push(output);
    }
    assert_eq!(
        outputs
            .iter()
            .map(|output| output.action_logits_q24[0])
            .collect::<Vec<_>>(),
        vec![-3 * q / 4, 9 * q / 4]
    );
    assert_ne!(outputs[0].action_digest, outputs[1].action_digest);
    Ok(())
}

#[test]
fn artifact_rejects_tampering_shape_profile_identity_and_noncanonical_bytes()
-> Result<(), Box<dyn std::error::Error>> {
    let bytes = CellHeadArtifactV1::from_head(head()?).to_bytes()?;
    let original: serde_json::Value = serde_json::from_slice(&bytes)?;
    let cases = [
        (
            "weights_q24",
            serde_json::json!([0]),
            CellHeadArtifactError::Head(CellHeadError::ParameterShapeMismatch),
        ),
        (
            "bias_q24",
            serde_json::json!([1, 0, 8388608]),
            CellHeadArtifactError::Head(CellHeadError::ParameterDigestMismatch),
        ),
        (
            "profile",
            serde_json::json!("cell-diagonal-q24-v1"),
            CellHeadArtifactError::Profile,
        ),
        (
            "generation",
            serde_json::json!(0),
            CellHeadArtifactError::Identity,
        ),
        (
            "cell_id",
            serde_json::json!("bad cell"),
            CellHeadArtifactError::Identity,
        ),
        (
            "unknown",
            serde_json::json!(1),
            CellHeadArtifactError::Encoding,
        ),
    ];
    for (field, value, expected) in cases {
        let mut changed = original.clone();
        changed[field] = value;
        assert_eq!(
            CellHeadArtifactV1::from_bytes(&serde_json::to_vec(&changed)?),
            Err(expected)
        );
    }
    let mut padded = bytes.clone();
    padded.push(b' ');
    assert_eq!(
        CellHeadArtifactV1::from_bytes(&padded),
        Err(CellHeadArtifactError::NonCanonical)
    );
    assert_eq!(
        CellHeadArtifactV1::from_bytes(&bytes[..bytes.len() - 1]),
        Err(CellHeadArtifactError::Encoding)
    );
    assert_eq!(
        CellHeadArtifactV1::from_bytes(&vec![b' '; MAX_CELL_HEAD_ARTIFACT_BYTES_V1 + 1]),
        Err(CellHeadArtifactError::ByteLimit)
    );
    Ok(())
}
