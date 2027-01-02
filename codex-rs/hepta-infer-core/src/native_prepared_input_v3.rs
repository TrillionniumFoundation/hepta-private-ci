//! Explicit retained input for an opt-in persistent App Server thread.
//! This is data and digest validation, not execution or disclosure authority.

use codex_hepta_types::Digest32;
use serde::Deserialize;
use serde::Serialize;

use super::Error;
use super::NativePreparedInputV2;
use super::NativeRequest;
use super::validate_digest;

/// The complete persistent-history policy currently accepted by the driver.
/// No default or omitted field can turn ephemeral execution into retained
/// history, or enable either independent App Server memory path.
#[derive(Clone, Copy, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct NativePersistentHistoryPolicyV1 {
    pub schema_version: u32,
    pub ephemeral: bool,
    pub features_memories: bool,
    pub memories_generate_memories: bool,
}

impl NativePersistentHistoryPolicyV1 {
    /// An explicit caller opt-in; it is never the driver's default.
    pub const ISOLATED: Self = Self {
        schema_version: 1,
        ephemeral: false,
        features_memories: false,
        memories_generate_memories: false,
    };

    pub fn validate(&self) -> Result<(), Error> {
        if *self != Self::ISOLATED {
            return Err(Error::InvalidIdentity(
                "native persistent history policy v1",
            ));
        }
        Ok(())
    }

    /// Bind the same domain and ordered config tuple already used by explicit
    /// persistent-history callers. The domain fixes ephemeral=false; validation
    /// rejects every other policy rather than hashing an unrequested variant.
    pub fn bind_payload_digest(&self, source_digest: String) -> Result<String, Error> {
        self.validate()?;
        validate_digest(&source_digest, "native source payload")?;
        let config = [
            ("features.memories", self.features_memories),
            (
                "memories.generate_memories",
                self.memories_generate_memories,
            ),
        ];
        let bytes = serde_json::to_vec(&(
            "hepta.native-persistent-thread-history.v1",
            source_digest,
            config,
        ))
        .map_err(|_| Error::InvalidIdentity("native persistent history policy encoding"))?;
        Ok(Digest32::of_bytes(&bytes).to_string())
    }
}

/// Version 3 adds the complete explicit history policy around unchanged V2
/// original input. Legacy V2 serialization, request domains and replay remain
/// unchanged; a V2 or digest-only record is never inferred to carry this policy.
#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct NativePreparedInputV3 {
    pub schema_version: u32,
    pub original_input: NativePreparedInputV2,
    pub history_policy: NativePersistentHistoryPolicyV1,
}

impl NativePreparedInputV3 {
    pub fn payload_digest(&self) -> Result<String, Error> {
        if self.schema_version != 3 {
            return Err(Error::InvalidIdentity("native prepared input v3"));
        }
        self.history_policy.validate()?;
        self.history_policy
            .bind_payload_digest(self.original_input.payload_digest()?)
    }

    pub fn validate_request(&self, request: &NativeRequest) -> Result<(), Error> {
        if self.payload_digest()? != request.payload_digest {
            return Err(Error::Conflict);
        }
        Ok(())
    }
}
