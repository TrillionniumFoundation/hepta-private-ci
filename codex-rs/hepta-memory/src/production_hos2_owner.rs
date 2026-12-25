//! HOS2 acknowledgement derives only from the original durable source owner.

use super::*;
use crate::Hos2DeliveryId;
use crate::Hos2InstallBudgetV1;
use crate::ProductionHos2Target;
use crate::production_hos2::Hos2TerminalReceipt;

/// A borrowed, non-serializable authorization to acknowledge one original
/// namespace prefix. Only the live production writer constructs this value,
/// after reading every immutable binding and durable terminal observation.
/// The digest is provenance, not a signature or a kernel capability.
pub struct Hos2RetirementPermit {
    through: Hos2DeliveryId,
    source_owner: AgentId,
    source_generation: u64,
    terminal_chain_sha256: Sha256Digest,
}

impl Hos2RetirementPermit {
    pub fn through(&self) -> &Hos2DeliveryId {
        &self.through
    }
    pub fn source_owner(&self) -> &AgentId {
        &self.source_owner
    }
    pub fn source_generation(&self) -> u64 {
        self.source_generation
    }
    pub fn terminal_chain_sha256(&self) -> &Sha256Digest {
        &self.terminal_chain_sha256
    }
}

/// Native observation only; constructing this value grants no retirement
/// authority and cannot construct a `Hos2RetirementPermit`.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct Hos2RetirementObservation {
    pub retired_through: u64,
    pub next_sequence: u64,
}

/// Read-only original source terminal. This DTO is neither a dispatch grant
/// nor a retirement permit, and cannot append/reconcile another event.
#[derive(Clone, Debug, serde::Serialize, serde::Deserialize)]
#[serde(deny_unknown_fields)]
pub struct ProductionRetainedHos2Terminal {
    pub occurrence_key: String,
    pub request_json: String,
    pub terminal_json: String,
    pub local_event_id: String,
    pub state: LocalOutcomeState,
}

impl ProductionDurableWriter {
    /// Observe the exact original durable K/D terminal under the live original
    /// writer and one original SQLite barrier. Never dispatch or append.
    pub async fn retained_hos2_terminal(
        &self,
        operation_id: &str,
    ) -> Result<ProductionRetainedHos2Terminal, ProductionWriterError> {
        self.verify_authority().await?;
        let mut transaction = self
            .store
            .pool
            .begin_with("BEGIN IMMEDIATE")
            .await
            .map_err(|error| ProductionWriterError::Durability(error.to_string()))?;
        let retained = self
            .lease
            .retained_hos2_terminal(&mut transaction, operation_id)
            .await?;
        self.verify_hos2_observation_owner()?;
        transaction
            .rollback()
            .await
            .map_err(|error| ProductionWriterError::Durability(error.to_string()))?;
        self.verify_authority().await?;
        self.verify_hos2_observation_owner()?;
        Ok(retained)
    }
    /// Read the next namespace sequence from the ORIGINAL immutable source
    /// outbox and complete verified native-terminal prefix. No counter is
    /// cached or reserved. A concurrent admission may invalidate this observed
    /// value; the original preparation still rejects a stale/non-next D.
    pub async fn next_hos2_delivery_sequence(
        &self,
        boot_id: [u8; 16],
        space_id: [u8; 16],
    ) -> Result<u64, ProductionWriterError> {
        self.verify_authority().await?;
        let probe = Hos2DeliveryId::new(boot_id, space_id, /*sequence*/ 1)
            .map_err(ProductionWriterError::Invalid)?;
        let mut transaction = self
            .store
            .pool
            .begin_with("BEGIN IMMEDIATE")
            .await
            .map_err(|error| ProductionWriterError::Durability(error.to_string()))?;
        let next = self
            .lease
            .next_hos2_delivery_sequence(&mut transaction, &probe)
            .await?;
        self.verify_hos2_observation_owner()?;
        transaction
            .rollback()
            .await
            .map_err(|error| ProductionWriterError::Durability(error.to_string()))?;
        self.verify_authority().await?;
        self.verify_hos2_observation_owner()?;
        Ok(next)
    }

    fn verify_hos2_observation_owner(&self) -> Result<(), ProductionWriterError> {
        self.authority
            .validate_for_agent(self.store.owner_agent_id())?;
        self.live_verifier
            .as_ref()
            .ok_or(ProductionWriterError::LiveVerifierRequired)?
            .verify(&self.authority, self.store.owner_agent_id())
            .map_err(ProductionWriterError::AuthorityRejected)
    }

    pub(super) async fn settle_hos2_protocol_conflict(
        &self,
        request: ProductionDispatchRequest,
        evidence: &crate::Hos2ProtocolConflict,
    ) -> Result<ProductionDispatchReceipt, ProductionWriterError> {
        self.verify_authority().await?;
        if request.topic != crate::HOS2_INSTALL_TOPIC_V1
            || request.operation_destination_id != crate::HOS2_DESTINATION_V1
        {
            return Err(ProductionWriterError::Invalid(
                "HOS2 contradiction targets another destination".to_string(),
            ));
        }
        evidence
            .matches(&request.occurrence_key, &request.payload_json)
            .map_err(ProductionWriterError::Invalid)?;
        let reason = evidence.to_json().map_err(ProductionWriterError::Invalid)?;
        let local = self
            .lease
            .record_hos2_protocol_conflict(&request.occurrence_key, evidence)
            .await?;
        Ok(ProductionDispatchReceipt {
            request,
            state: LocalOutcomeState::RolledBack,
            target_disposition: ProductionTargetDisposition::Indeterminate,
            target_receipt: None,
            target_reason: Some(reason),
            local_event_id: local.event_id,
            external_effect: false,
        })
    }

    pub(super) async fn settle_hos2_terminal(
        &self,
        request: &ProductionDispatchRequest,
        evidence: &str,
        expected_outcome: LocalReconcileOutcome,
    ) -> Result<ProductionOutcomeReceipt, ProductionWriterError> {
        self.verify_authority().await?;
        let payload = Hos2InstallBudgetV1::from_json(&request.payload_json)
            .map_err(ProductionWriterError::Invalid)?;
        let receipt = Hos2TerminalReceipt::from_json(evidence, &payload)
            .map_err(ProductionWriterError::Invalid)?;
        if receipt.outcome() != expected_outcome {
            return Err(ProductionWriterError::Invalid(
                "HOS2 target disposition differs from terminal evidence".to_string(),
            ));
        }
        Ok(self
            .lease
            .reconcile_hos2_terminal(&request.occurrence_key, &receipt)
            .await?
            .into())
    }

    /// Acknowledge the exact requested prefix using the target's retained
    /// history capability. A lost native acknowledgement can repeat this
    /// method: the source proof is rebuilt from the same immutable journal,
    /// and the kernel's original frontier operation is idempotent.
    pub async fn retire_hos2_through(
        &self,
        target: &ProductionHos2Target,
        through: &Hos2DeliveryId,
    ) -> Result<Hos2RetirementObservation, ProductionWriterError> {
        self.verify_readonly_authority().await?;
        let attempt = self.store.commit_gate.transition_attempt();
        let mut acquisition = Box::pin(self.store.begin_checkpoint_barrier());
        let acquisition_attempt = attempt;
        let mut transaction = acquisition
            .as_mut()
            .await
            .map_err(|error| ProductionWriterError::Durability(error.to_string()))?;
        drop(acquisition);
        let settlement = acquisition_attempt;
        let retirement = async {
            let terminal_chain_sha256 = self
                .lease
                .hos2_durable_prefix_in_transaction(&mut transaction, through)
                .await?;
            if self.store.commit_gate.is_managed() {
                // The original physical writer lock protects the entire prefix
                // through independent Current acknowledgement and native entry.
                self.acknowledge_bound_owner_transaction(&mut transaction)
                    .await?;
            }
            let permit = Hos2RetirementPermit {
                through: through.clone(),
                source_owner: self.owner_agent_id().clone(),
                source_generation: self.generation(),
                terminal_chain_sha256,
            };
            // Unmanaged owners retain the original live-authority contract.
            // They do not claim a protected Current acknowledgement.
            self.retirement_live_check()?;
            let observation = target
                .retire(&permit)
                .map_err(ProductionWriterError::Durability)?;
            let requested = through.sequence().map_err(ProductionWriterError::Invalid)?;
            if observation.retired_through < requested
                || observation.next_sequence <= observation.retired_through
            {
                return Err(ProductionWriterError::Durability(
                    "native retirement acknowledgement is invalid".to_string(),
                ));
            }
            Ok(observation)
        }
        .await;
        // Return the application result only after the real rollback has
        // completed. Cancellation or uncertain settlement keeps the gate fenced.
        let mut pending = Box::pin(transaction.rollback());
        let rollback_attempt = settlement;
        pending
            .as_mut()
            .await
            .map_err(|error| ProductionWriterError::Durability(error.to_string()))?;
        rollback_attempt.acknowledge();
        self.retirement_live_check()?;
        retirement
    }
}

// Explicit Source16d observation order; these methods only read original rows.
// Retirement and permit construction remain on the complete Current path above.
impl ProductionDurableWriter {
    /// Observe the exact original durable K/D terminal under the live original
    /// writer and one original SQLite barrier. Never dispatch or append.
    pub async fn retained_hos2_terminal_source16d_v1(
        &self,
        operation_id: &str,
    ) -> Result<ProductionRetainedHos2Terminal, ProductionWriterError> {
        self.verify_authority().await?;
        let mut transaction = self
            .store
            .begin_checkpoint_barrier()
            .await
            .map_err(|error| ProductionWriterError::Durability(error.to_string()))?;
        let retained = self
            .lease
            .retained_hos2_terminal(&mut transaction, operation_id)
            .await?;
        self.retirement_live_check()?;
        transaction
            .rollback()
            .await
            .map_err(|error| ProductionWriterError::Durability(error.to_string()))?;
        self.verify_authority().await?;
        Ok(retained)
    }
    /// Read the next namespace sequence from the ORIGINAL immutable source
    /// outbox and complete verified native-terminal prefix. No counter is
    /// cached or reserved. A concurrent admission may invalidate this observed
    /// value; the original preparation still rejects a stale/non-next D.
    pub async fn next_hos2_delivery_sequence_source16d_v1(
        &self,
        boot_id: [u8; 16],
        space_id: [u8; 16],
    ) -> Result<u64, ProductionWriterError> {
        self.verify_authority().await?;
        let probe = Hos2DeliveryId::new(boot_id, space_id, /*sequence*/ 1)
            .map_err(ProductionWriterError::Invalid)?;
        let mut transaction = self
            .store
            .begin_checkpoint_barrier()
            .await
            .map_err(|error| ProductionWriterError::Durability(error.to_string()))?;
        let next = self
            .lease
            .next_hos2_delivery_sequence(&mut transaction, &probe)
            .await?;
        self.retirement_live_check()?;
        transaction
            .rollback()
            .await
            .map_err(|error| ProductionWriterError::Durability(error.to_string()))?;
        Ok(next)
    }
}
