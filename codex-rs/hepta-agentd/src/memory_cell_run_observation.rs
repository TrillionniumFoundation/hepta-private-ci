//! Host-declared input contract, not a source capability or a use grant.
//! Concrete host providers must obtain bytes from their actual observation
//! owners. Independent model selection still binds the complete run support.
use codex_hepta_types::Digest32;

use super::failure;
use crate::AgentdError;

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct AgentdMemoryCellHostObservationV1 {
    profile_digest: Digest32,
    source_digest: Digest32,
    bytes: Vec<u8>,
}

impl AgentdMemoryCellHostObservationV1 {
    pub fn new(
        profile_digest: Digest32,
        source_digest: Digest32,
        bytes: Vec<u8>,
    ) -> Result<Self, AgentdError> {
        if profile_digest.is_zero()
            || source_digest.is_zero()
            || bytes.is_empty()
            || bytes.len() > 65_536
        {
            return Err(failure("invalid host observation descriptor"));
        }
        Ok(Self {
            profile_digest,
            source_digest,
            bytes,
        })
    }

    pub fn profile_digest(&self) -> Digest32 {
        self.profile_digest
    }
    pub fn source_digest(&self) -> Digest32 {
        self.source_digest
    }
    pub fn bytes(&self) -> &[u8] {
        &self.bytes
    }

    pub(super) fn bind_support(&self, original: Digest32) -> Digest32 {
        Digest32::of_parts(&[
            b"hepta.agentd.memory-cell-host-observation.v1",
            original.as_array(),
            self.profile_digest.as_array(),
            self.source_digest.as_array(),
            Digest32::of_bytes(&self.bytes).as_array(),
        ])
    }
}
