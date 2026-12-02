//! Stable failure evidence codes. No text is parsed back into numerical errors.

use super::super::CellCircuitEvidenceErrorV1;
use super::super::CellCircuitFailureV1;
use codex_hepta_neuron::CellActionHeadErrorV1;
use codex_hepta_neuron::CellHeadArtifactError;
use codex_hepta_neuron::CellHeadError;
use codex_hepta_neuron::SharedEncoderDriverError;
use codex_hepta_neuron::SharedEncoderError;

fn detail(value: &str) -> Result<String, CellCircuitEvidenceErrorV1> {
    if value.len() > 256 || value.contains('\0') {
        return Err(CellCircuitEvidenceErrorV1::Semantic);
    }
    Ok(value.to_owned())
}

pub(in super::super) fn failure(
    error: &CellActionHeadErrorV1,
) -> Result<CellCircuitFailureV1, CellCircuitEvidenceErrorV1> {
    let (stage, code, text) = match error {
        CellActionHeadErrorV1::Binding => (0, 0, String::new()),
        CellActionHeadErrorV1::Request => (0, 1, String::new()),
        CellActionHeadErrorV1::Encoding => (0, 2, String::new()),
        CellActionHeadErrorV1::DispatchFenced => (0, 3, String::new()),
        CellActionHeadErrorV1::Artifact(e) => {
            let (code, text) = match e {
                CellHeadArtifactError::ByteLimit => (0, String::new()),
                CellHeadArtifactError::Encoding => (1, String::new()),
                CellHeadArtifactError::Profile => (2, String::new()),
                CellHeadArtifactError::Identity => (3, String::new()),
                CellHeadArtifactError::NonCanonical => (4, String::new()),
                CellHeadArtifactError::Head(head) => {
                    let (code, text) = head_code(head)?;
                    (5, format!("{code}:{text}"))
                }
            };
            (1, code, text)
        }
        CellActionHeadErrorV1::Encoder(e) => {
            let (code, text) = match e {
                SharedEncoderError::EmptyDigest(label) => (0, detail(label)?),
                SharedEncoderError::InputDigestMismatch => (1, String::new()),
                SharedEncoderError::EncoderBindingMismatch => (2, String::new()),
                SharedEncoderError::GenerationMismatch => (3, String::new()),
                SharedEncoderError::EmptyInput => (4, String::new()),
                SharedEncoderError::InputLimitExceeded(n) => (5, n.to_string()),
                SharedEncoderError::EmptyCells => (6, String::new()),
                SharedEncoderError::CellLimitExceeded(n) => (7, n.to_string()),
                SharedEncoderError::DuplicateCellId(id) => (8, detail(id)?),
                SharedEncoderError::OutputDigestMismatch => (9, String::new()),
                SharedEncoderError::EmptyOutput => (10, String::new()),
                SharedEncoderError::OutputLimitExceeded(n) => (11, n.to_string()),
                SharedEncoderError::InputRangeViolation => (12, String::new()),
                SharedEncoderError::OutputRangeViolation => (13, String::new()),
                SharedEncoderError::InvalidFeatureWidth(n) => (14, n.to_string()),
                SharedEncoderError::OutputWidthMismatch { expected, actual } => {
                    (15, format!("{expected}:{actual}"))
                }
                SharedEncoderError::Driver(SharedEncoderDriverError::Unavailable) => {
                    (16, String::new())
                }
                SharedEncoderError::Driver(SharedEncoderDriverError::Rejected) => {
                    (17, String::new())
                }
                SharedEncoderError::Driver(SharedEncoderDriverError::Indeterminate) => {
                    (18, String::new())
                }
            };
            (2, code, text)
        }
        CellActionHeadErrorV1::Head(e) => {
            let (code, text) = head_code(e)?;
            (3, code, text)
        }
    };
    Ok(CellCircuitFailureV1 {
        stage,
        code,
        detail: detail(&text)?,
    })
}

fn head_code(error: &CellHeadError) -> Result<(u8, String), CellCircuitEvidenceErrorV1> {
    Ok(match error {
        CellHeadError::EmptyDigest(label) => (0, detail(label)?),
        CellHeadError::InvalidInputWidth => (1, String::new()),
        CellHeadError::InvalidActionWidth => (2, String::new()),
        CellHeadError::ParameterLimitExceeded(n) => (3, n.to_string()),
        CellHeadError::ParameterShapeMismatch => (4, String::new()),
        CellHeadError::ParameterDigestMismatch => (5, String::new()),
        CellHeadError::ParameterRangeViolation => (6, String::new()),
        CellHeadError::ThresholdRangeViolation => (7, String::new()),
        CellHeadError::EncoderBindingMismatch => (8, String::new()),
        CellHeadError::GenerationMismatch => (9, String::new()),
        CellHeadError::CellNotInBatch => (10, String::new()),
        CellHeadError::FeatureWidthMismatch => (11, String::new()),
        CellHeadError::ArithmeticOverflow => (12, String::new()),
        CellHeadError::OutputRangeViolation => (13, String::new()),
    })
}
