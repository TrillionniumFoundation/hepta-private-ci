//! Complete-length transport for the original receipt-validation short circuits.

use super::super::CognitiveStoreError;
use super::super::LocalLeaseOutboxError;
use super::super::ProductionCognitiveMutationReceiptV1;
use super::super::ProductionWriterError;
use super::super::Sha256Digest;
use codex_utils_hia_native::NativeAbiError;

pub(super) const REQUEST_BYTES: usize = 208;
pub(super) const REPLY_BYTES: usize = 216;

#[derive(Clone, Copy)]
enum Phase {
    Header = 1,
    WriteDigest = 2,
    ReceiptDigest = 3,
}

pub(super) enum Decision {
    Proceed,
    Stale,
}

pub(super) struct Frame {
    source: [u8; REQUEST_BYTES],
    phase: Phase,
}

impl Frame {
    pub(super) fn header(
        receipt: &ProductionCognitiveMutationReceiptV1,
    ) -> Result<Self, ProductionWriterError> {
        let namespace = receipt.namespace.as_bytes();
        let mut frame = Self::new(
            Phase::Header,
            u64::from(receipt.schema_version),
            length(namespace)?,
            u64::from(receipt.external_effect),
        );
        let copied = namespace.len().min(/*other*/ 32);
        frame.source[48..48 + copied].copy_from_slice(&namespace[..copied]);
        Ok(frame)
    }

    pub(super) fn write_digest(
        claimed: &Sha256Digest,
        computed: &Sha256Digest,
    ) -> Result<Self, ProductionWriterError> {
        Self::digest(Phase::WriteDigest, claimed, computed)
    }

    pub(super) fn receipt_digest(
        claimed: &Sha256Digest,
        computed: &Sha256Digest,
    ) -> Result<Self, ProductionWriterError> {
        Self::digest(Phase::ReceiptDigest, claimed, computed)
    }

    fn digest(
        phase: Phase,
        claimed: &Sha256Digest,
        computed: &Sha256Digest,
    ) -> Result<Self, ProductionWriterError> {
        let claimed = claimed.as_str().as_bytes();
        let computed = computed.as_str().as_bytes();
        // Both original computation helpers always format a SHA-256 output
        // as 64 bytes. Claimed digests may be arbitrary deserialized strings;
        // retain their complete length so prefix equality cannot accept them.
        if computed.len() != 64 {
            return Err(boundary(
                "computed receipt digest is outside its native frame",
            ));
        }
        let mut frame = Self::new(
            phase,
            length(claimed)?,
            length(computed)?,
            /*external_effect*/ 0,
        );
        let copied = claimed.len().min(/*other*/ 64);
        frame.source[80..80 + copied].copy_from_slice(&claimed[..copied]);
        frame.source[144..208].copy_from_slice(computed);
        Ok(frame)
    }

    fn new(phase: Phase, first: u64, second: u64, external_effect: u64) -> Self {
        let mut source = [0_u8; REQUEST_BYTES];
        for (slot, word) in source[..48].chunks_exact_mut(/*chunk_size*/ 8).zip([
            1,
            phase as u64,
            first,
            second,
            external_effect,
            0,
        ]) {
            slot.copy_from_slice(&word.to_le_bytes());
        }
        Self { source, phase }
    }

    pub(super) fn invoke<F>(&self, call: &mut F) -> Result<Decision, ProductionWriterError>
    where
        F: FnMut(&[u8], &mut [u8], &mut [u8]) -> Result<u32, NativeAbiError>,
    {
        let mut output = [0_u8; REPLY_BYTES];
        let length = call(&self.source, &mut output, &mut []).map_err(|error| {
            boundary(&format!("cognitive receipt native call failed: {error:?}"))
        })?;
        if length as usize != REPLY_BYTES || output[..REQUEST_BYTES] != self.source {
            return Err(boundary(
                "cognitive receipt reply length or complete echo differs",
            ));
        }
        let code = u64::from_le_bytes(
            output[REQUEST_BYTES..]
                .try_into()
                .map_err(|_| boundary("cognitive receipt reply decision is incomplete"))?,
        );
        // Only the legal continuation is checked here. HIA owns every
        // schema, namespace, external-effect and digest-equality predicate.
        match (self.phase, code) {
            (Phase::Header, 1) | (Phase::WriteDigest, 2) | (Phase::ReceiptDigest, 3) => {
                Ok(Decision::Proceed)
            }
            (_, 16) => Ok(Decision::Stale),
            _ => Err(boundary(
                "cognitive receipt reply is not a permitted phase edge",
            )),
        }
    }
}

fn length(bytes: &[u8]) -> Result<u64, ProductionWriterError> {
    u64::try_from(bytes.len())
        .map_err(|_| boundary("cognitive receipt byte length does not fit its native frame"))
}

pub(super) fn boundary(message: &str) -> ProductionWriterError {
    ProductionWriterError::Local(LocalLeaseOutboxError::Store(
        CognitiveStoreError::NativeBoundary(message.to_string()),
    ))
}
