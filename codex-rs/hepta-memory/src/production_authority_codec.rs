//! Fixed transport for the two original authority-validation decisions.

use super::super::AgentId;
use super::super::CognitiveStoreError;
use super::super::LocalLeaseOutboxError;
use super::super::ProductionWriterError;
use codex_utils_hia_native::NativeAbiError;

pub(super) const REQUEST_BYTES: usize = 104;
pub(super) const REPLY_BYTES: usize = 112;
const AGENT_BYTES: usize = 36;

#[derive(Clone, Copy)]
enum Phase {
    Agent = 1,
    Expiry = 2,
}

pub(super) enum Action {
    ContinueToClock,
    AgentMismatch,
    ContinueToToken,
    Expired,
}

pub(super) struct Frame {
    source: [u8; REQUEST_BYTES],
    phase: Phase,
}

impl Frame {
    pub(super) fn agent(
        actual: &AgentId,
        expected: &AgentId,
    ) -> Result<Self, ProductionWriterError> {
        let actual = actual.as_str().as_bytes();
        let expected = expected.as_str().as_bytes();
        if actual.len() != AGENT_BYTES || expected.len() != AGENT_BYTES {
            return Err(boundary(
                "authority AgentId is outside its fixed native frame",
            ));
        }
        let mut frame = Self::new(Phase::Agent, /*now*/ 0, /*expiry*/ 0);
        frame.source[32..68].copy_from_slice(actual);
        frame.source[68..104].copy_from_slice(expected);
        Ok(frame)
    }

    pub(super) fn expiry(now: u64, expiry: u64) -> Self {
        Self::new(Phase::Expiry, now, expiry)
    }

    fn new(phase: Phase, now: u64, expiry: u64) -> Self {
        let mut source = [0_u8; REQUEST_BYTES];
        for (slot, word) in
            source[..32]
                .chunks_exact_mut(/*chunk_size*/ 8)
                .zip([1, phase as u64, now, expiry])
        {
            slot.copy_from_slice(&word.to_le_bytes());
        }
        Self { source, phase }
    }

    pub(super) fn invoke<F>(&self, call: &mut F) -> Result<Action, ProductionWriterError>
    where
        F: FnMut(&[u8], &mut [u8], &mut [u8]) -> Result<u32, NativeAbiError>,
    {
        let mut output = [0_u8; REPLY_BYTES];
        let length = call(&self.source, &mut output, &mut []).map_err(|error| {
            boundary(&format!(
                "authority validation native call failed: {error:?}"
            ))
        })?;
        if length as usize != REPLY_BYTES || output[..REQUEST_BYTES] != self.source {
            return Err(boundary(
                "authority validation reply length or complete echo differs",
            ));
        }
        let code = u64::from_le_bytes(
            output[REQUEST_BYTES..]
                .try_into()
                .map_err(|_| boundary("authority validation reply decision is incomplete"))?,
        );
        // This checks the legal reply edge, not either business predicate.
        // Full identity comparison and unsigned expiry comparison are in HIA.
        match (self.phase, code) {
            (Phase::Agent, 1) => Ok(Action::ContinueToClock),
            (Phase::Agent, 16) => Ok(Action::AgentMismatch),
            (Phase::Expiry, 2) => Ok(Action::ContinueToToken),
            (Phase::Expiry, 17) => Ok(Action::Expired),
            _ => Err(boundary(
                "authority validation reply is not a permitted phase edge",
            )),
        }
    }
}

pub(super) fn boundary(message: &str) -> ProductionWriterError {
    ProductionWriterError::Local(LocalLeaseOutboxError::Store(
        CognitiveStoreError::NativeBoundary(message.to_string()),
    ))
}
