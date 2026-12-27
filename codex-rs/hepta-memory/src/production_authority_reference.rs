//! Original full authority validation, retained only as independent test authority.

use super::super::*;

impl ProductionAuthorityLease {
    pub(super) fn validate_for_agent_original(
        &self,
        agent_id: &AgentId,
    ) -> Result<(), ProductionWriterError> {
        if &self.agent_id != agent_id {
            return Err(ProductionWriterError::AuthorityAgentMismatch(
                agent_id.clone(),
            ));
        }
        let now = now_unix_seconds()?;
        if self.is_expired_at(now) {
            return Err(ProductionWriterError::AuthorityExpired {
                deadline: self.lease_expires_at_unix_seconds,
            });
        }
        let _ = self.fencing_token_digest()?;
        Ok(())
    }

    pub(super) fn validate_for_agent_with_clock_original(
        &self,
        agent_id: &AgentId,
        clock: impl FnOnce() -> Result<u64, ProductionWriterError>,
    ) -> Result<(), ProductionWriterError> {
        if &self.agent_id != agent_id {
            return Err(ProductionWriterError::AuthorityAgentMismatch(
                agent_id.clone(),
            ));
        }
        let now = clock()?;
        if self.is_expired_at(now) {
            return Err(ProductionWriterError::AuthorityExpired {
                deadline: self.lease_expires_at_unix_seconds,
            });
        }
        let _ = self.fencing_token_digest()?;
        Ok(())
    }
}
