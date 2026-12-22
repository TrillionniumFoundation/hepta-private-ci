//! Explicit Calculator attachment to an independently recovered production host.
//! No public request selects descriptors, creates a source owner, or issues grants.

use std::os::unix::net::UnixDatagram;
use std::os::unix::net::UnixStream;
use std::sync::Arc;

use codex_hepta_contracts::FinalUseAuthority;
use codex_hepta_memory::CalculatorTargetIdentity;
use codex_hepta_memory::ProductionCalculatorRecoveryTarget;
use codex_hepta_memory::ProductionCalculatorTarget;

use crate::AgentdCalculatorChannel;
use crate::AgentdCalculatorRecoveryChannel;
use crate::AgentdCalculatorStateObserver;
use crate::AgentdError;
use crate::AgentdFinalUseGrantProvider;
use crate::AgentdProductionWriterHost;

impl AgentdProductionWriterHost {
    /// Attach one explicit current incarnation and return a read-only observer.
    /// The inherited endpoints and existing FinalUse provider are mandatory.
    pub async fn attach_calculator_target(
        self,
        identity: CalculatorTargetIdentity,
        effect: UnixStream,
        recovery: UnixDatagram,
        final_use: FinalUseAuthority,
        grants: Arc<dyn AgentdFinalUseGrantProvider>,
    ) -> Result<(Self, AgentdCalculatorStateObserver), AgentdError> {
        let (target, observer) = self.calculator_target(identity, effect, recovery).await?;
        Ok((
            self.attach_target(final_use, Arc::new(target), grants)?,
            observer,
        ))
    }

    /// Keep the original provider and primary destination while adding this
    /// exact incarnation. This does not create a fallback authority.
    pub async fn attach_additional_calculator_target(
        self,
        identity: CalculatorTargetIdentity,
        effect: UnixStream,
        recovery: UnixDatagram,
        final_use: FinalUseAuthority,
    ) -> Result<(Self, AgentdCalculatorStateObserver), AgentdError> {
        if !self.has_target() {
            return Err(AgentdError::Invalid(
                "additional Calculator destination requires the original grant provider"
                    .to_string(),
            ));
        }
        let (target, observer) = self.calculator_target(identity, effect, recovery).await?;
        Ok((
            self.attach_additional_target(final_use, Arc::new(target))?,
            observer,
        ))
    }

    async fn calculator_target(
        &self,
        identity: CalculatorTargetIdentity,
        effect: UnixStream,
        recovery: UnixDatagram,
    ) -> Result<(ProductionCalculatorTarget, AgentdCalculatorStateObserver), AgentdError> {
        if self.production_mutation().is_none() {
            return Err(AgentdError::Invalid(
                "Calculator requires the independently recovered production writer".to_string(),
            ));
        }
        self.writer().verify_current_authority().await?;
        let channel = AgentdCalculatorChannel::from_private_channels(effect, recovery)?;
        let target = ProductionCalculatorTarget::new(identity, Arc::new(channel))
            .map_err(AgentdError::Invalid)?;
        let observer = AgentdCalculatorStateObserver::new(target.state_observer());
        Ok((target, observer))
    }

    /// Reattach only one retained original operation, without an effect
    /// descriptor. The original owner validates topic, intent, payload and
    /// operation state before any recovery I/O can occur.
    pub async fn calculator_recovery_target_for_retained_operation(
        &self,
        identity: CalculatorTargetIdentity,
        operation_id: &str,
        recovery: UnixDatagram,
    ) -> Result<ProductionCalculatorRecoveryTarget, AgentdError> {
        if self.production_mutation().is_none() {
            return Err(AgentdError::Invalid(
                "Calculator recovery requires the independently recovered production writer"
                    .to_string(),
            ));
        }
        let channel = AgentdCalculatorRecoveryChannel::from_private_channel(recovery)?;
        self.writer()
            .calculator_recovery_target_for_retained_operation(
                identity,
                operation_id,
                Arc::new(channel),
            )
            .await
            .map_err(Into::into)
    }
}
