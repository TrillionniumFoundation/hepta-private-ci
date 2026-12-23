//! Preserve the original authority-validation effects around two HIA decisions.

use super::AgentId;
use super::ProductionAuthorityLease;
use super::ProductionWriterError;
use super::now_unix_seconds;
use codex_utils_hia_native::NativeAbiError;

#[path = "production_authority_codec.rs"]
mod codec;

use codec::Action;
use codec::Frame;

pub(super) fn validate(
    authority: &ProductionAuthorityLease,
    agent_id: &AgentId,
) -> Result<(), ProductionWriterError> {
    validate_with(
        authority,
        agent_id,
        now_unix_seconds,
        codex_utils_hia_native::production_authority_validation,
    )
}

fn validate_with<C, F>(
    authority: &ProductionAuthorityLease,
    agent_id: &AgentId,
    clock: C,
    mut call: F,
) -> Result<(), ProductionWriterError>
where
    C: FnOnce() -> Result<u64, ProductionWriterError>,
    F: FnMut(&[u8], &mut [u8], &mut [u8]) -> Result<u32, NativeAbiError>,
{
    match Frame::agent(&authority.agent_id, agent_id)?.invoke(&mut call)? {
        Action::ContinueToClock => {}
        Action::AgentMismatch => {
            return Err(ProductionWriterError::AuthorityAgentMismatch(
                agent_id.clone(),
            ));
        }
        Action::ContinueToToken | Action::Expired => {
            return Err(codec::boundary(
                "authority identity phase returned an expiry edge",
            ));
        }
    }
    // This is the original clock call at its original short-circuit position.
    let now = clock()?;
    match Frame::expiry(now, authority.lease_expires_at_unix_seconds).invoke(&mut call)? {
        Action::ContinueToToken => {}
        Action::Expired => {
            return Err(ProductionWriterError::AuthorityExpired {
                deadline: authority.lease_expires_at_unix_seconds,
            });
        }
        Action::ContinueToClock | Action::AgentMismatch => {
            return Err(codec::boundary(
                "authority expiry phase returned an identity edge",
            ));
        }
    }
    let _ = authority.fencing_token_digest()?;
    Ok(())
}

#[cfg(test)]
#[path = "production_authority_reference.rs"]
mod reference;

#[cfg(test)]
#[path = "production_authority_tests.rs"]
mod tests;
