//! Bounded canonical Cell input for already-admitted Q24 sequence features.
//! This decoder does not run a text/image/audio Encoder or admit a source.

use std::sync::Arc;

use codex_hepta_infer_core::sequence_feature_v3::FeatureCoordinatesV3;
use codex_hepta_infer_core::sequence_feature_v3::ImmutableFeatureSequenceV3;
use codex_hepta_neuron::CellEncodedInputV1;
use codex_hepta_neuron::CellEncodingRequestV1;
use codex_hepta_neuron::CellExecutionError;
use codex_hepta_neuron::CellInputEncoderV1;
use codex_hepta_neuron::CellKernelV1;

use super::CellSequenceReaderV1;

const TAG: &[u8; 8] = b"HCSQ0001";
const MAX_BYTES: usize = 8 + 32 + 8 + 4 + 512 * 8 + 256 * 13;

impl CellSequenceReaderV1<'_> {
    /// Preserve the original Sparse call with an untyped `checkpoint: None`.
    /// Typed population owners dispatch through `CellInputEncoderV1<K>`.
    pub fn encode(
        &self,
        request: &CellEncodingRequestV1<'_>,
    ) -> Result<CellEncodedInputV1, CellExecutionError> {
        <Self as CellInputEncoderV1>::encode(self, request)
    }

    /// Canonical values/mask/coordinates input for this selected immutable
    /// sequence. Its origin and source frontier still require host admission.
    pub fn observation_bytes(&self) -> Vec<u8> {
        let sequence = &self.provider.sequence;
        let (rows, width) = sequence.shape();
        let mut bytes = Vec::with_capacity(MAX_BYTES);
        bytes.extend_from_slice(TAG);
        bytes.extend_from_slice(self.sequence_identity_digest.as_array());
        bytes.extend_from_slice(&sequence.expires_at_ms().to_be_bytes());
        bytes.extend_from_slice(&(rows as u16).to_be_bytes());
        bytes.extend_from_slice(&(width as u16).to_be_bytes());
        for value in sequence.values_q24() {
            bytes.extend_from_slice(&value.to_be_bytes());
        }
        bytes.extend_from_slice(sequence.mask());
        for coordinate in sequence.coordinates() {
            bytes.extend_from_slice(&coordinate.x.to_be_bytes());
            bytes.extend_from_slice(&coordinate.y.to_be_bytes());
            bytes.extend_from_slice(&coordinate.time_micros.to_be_bytes());
        }
        bytes
    }
}

impl<K: CellKernelV1> CellInputEncoderV1<K> for CellSequenceReaderV1<'_> {
    fn encode(
        &self,
        request: &CellEncodingRequestV1<'_, K>,
    ) -> Result<CellEncodedInputV1, CellExecutionError> {
        let expected = &self.provider.sequence;
        if request.source_frontier != self.source_frontier
            || request.encoder_digest != expected.identity().base.encoder_digest
            || request.observation.len() > MAX_BYTES
        {
            return Err(CellExecutionError::EncodingMismatch);
        }
        let mut input = request.observation;
        if &take::<8>(&mut input)? != TAG
            || take::<32>(&mut input)?
                != *expected
                    .identity()
                    .digest()
                    .map_err(|_| CellExecutionError::EncodingMismatch)?
                    .as_array()
        {
            return Err(CellExecutionError::EncodingMismatch);
        }
        let expiry = u64::from_be_bytes(take(&mut input)?);
        let rows = usize::from(u16::from_be_bytes(take(&mut input)?));
        let width = usize::from(u16::from_be_bytes(take(&mut input)?));
        let cells = rows
            .checked_mul(width)
            .ok_or(CellExecutionError::CapacityExceeded)?;
        if rows == 0 || rows > 256 || width == 0 || width > 512 || cells > 512 {
            return Err(CellExecutionError::EncodingMismatch);
        }
        let values: Vec<i64> = (0..cells)
            .map(|_| take(&mut input).map(i64::from_be_bytes))
            .collect::<Result<_, _>>()?;
        let mask: Vec<u8> = (0..rows)
            .map(|_| take::<1>(&mut input).map(|value| value[0]))
            .collect::<Result<_, _>>()?;
        let coordinates = (0..rows)
            .map(|_| {
                Ok(FeatureCoordinatesV3 {
                    x: u16::from_be_bytes(take(&mut input)?),
                    y: u16::from_be_bytes(take(&mut input)?),
                    time_micros: u64::from_be_bytes(take(&mut input)?),
                })
            })
            .collect::<Result<Vec<_>, CellExecutionError>>()?;
        if !input.is_empty() {
            return Err(CellExecutionError::EncodingMismatch);
        }
        let rebuilt = ImmutableFeatureSequenceV3::build(
            expected.identity().clone(),
            expiry,
            rows,
            width,
            Arc::from(values.clone()),
            Arc::from(mask),
            Arc::from(coordinates),
        )
        .map_err(|_| CellExecutionError::EncodingMismatch)?;
        if &rebuilt != expected.as_ref() {
            return Err(CellExecutionError::EncodingMismatch);
        }
        Ok(CellEncodedInputV1 {
            encoder_digest: expected.identity().base.encoder_digest,
            feature_vector_q24: values,
            consumed_bytes: request.observation.len(),
            truncated_bytes: 0,
        })
    }
}

fn take<const N: usize>(input: &mut &[u8]) -> Result<[u8; N], CellExecutionError> {
    let (head, tail) = input
        .split_at_checked(N)
        .ok_or(CellExecutionError::EncodingMismatch)?;
    *input = tail;
    head.try_into()
        .map_err(|_| CellExecutionError::EncodingMismatch)
}
