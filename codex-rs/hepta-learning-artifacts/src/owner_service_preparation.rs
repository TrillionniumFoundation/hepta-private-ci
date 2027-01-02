//! Explicitly stop the original publication writer before HEAD signing.
//!
//! The evidence can be reread, but only the fresh call returns a single-use
//! continuation tied to this service instance. Readback and cold opening never
//! recreate that continuation or complete an interrupted publication.

use std::cell::RefCell;
use std::error::Error as StdError;
use std::fmt;
use std::sync::Arc;
use std::sync::atomic::Ordering;
use std::time::SystemTime;
use std::time::UNIX_EPOCH;

use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use super::LearningArtifactOwnerService;
use super::LearningArtifactOwnerServiceError;
use super::PublicationClock;
use crate::ArtifactOwnerHostError;
use crate::ArtifactPublicationError;
use crate::ArtifactPublicationPhaseV1;
use crate::ArtifactPublicationReceiptV1;
use crate::ArtifactPublicationTransactionV1;
use crate::ArtifactRegistry;
use crate::LearningArtifactOwnerHost;
use crate::OriginalArtifactRegistryDurableV1;
use crate::SignedCurrentArtifactHeadV1;
use crate::WithdrawalBoundArtifactAdmissionV3;

/// An exact-operation expectation, not evidence or signing authority.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct OriginalArtifactPublicationContextV1 {
    pub operation_id: StableId,
    pub admission: WithdrawalBoundArtifactAdmissionV3,
    pub expected_registry_predecessor_head: Digest32,
}

/// The sole fresh continuation. It cannot be cloned, decoded, recovered from
/// evidence, or moved to a reopened writer with the same lease.
#[derive(Debug)]
pub struct OriginalArtifactPreparedPublicationV1 {
    original_instance: Arc<()>,
    context: OriginalArtifactPublicationContextV1,
    transaction: ArtifactPublicationTransactionV1,
    staged: ArtifactRegistry,
    observed: OriginalArtifactRegistryDurableV1,
}

impl OriginalArtifactPreparedPublicationV1 {
    pub fn registry_durable(&self) -> &OriginalArtifactRegistryDurableV1 {
        &self.observed
    }
}

#[derive(Debug)]
pub enum OriginalArtifactPreparationErrorV1 {
    Owner(ArtifactOwnerHostError),
    Publication(ArtifactPublicationError),
    Service(LearningArtifactOwnerServiceError),
    ReadbackRequired,
    NoCheckpoint,
    Pending(ArtifactPublicationPhaseV1),
    Context,
    ChangedDuringRead,
    Fenced,
    Clock,
}

impl fmt::Display for OriginalArtifactPreparationErrorV1 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}

impl StdError for OriginalArtifactPreparationErrorV1 {}

impl From<ArtifactOwnerHostError> for OriginalArtifactPreparationErrorV1 {
    fn from(value: ArtifactOwnerHostError) -> Self {
        Self::Owner(value)
    }
}

impl From<ArtifactPublicationError> for OriginalArtifactPreparationErrorV1 {
    fn from(value: ArtifactPublicationError) -> Self {
        Self::Publication(value)
    }
}

impl From<LearningArtifactOwnerServiceError> for OriginalArtifactPreparationErrorV1 {
    fn from(value: LearningArtifactOwnerServiceError) -> Self {
        Self::Service(value)
    }
}

impl LearningArtifactOwnerService {
    /// Persist a fresh original operation only through RegistryDurable.
    /// The returned private continuation is the sole entrance to HEAD and ACK.
    pub fn prepare_original_registry(
        &mut self,
        context: OriginalArtifactPublicationContextV1,
        payload: &[u8],
    ) -> Result<OriginalArtifactPreparedPublicationV1, OriginalArtifactPreparationErrorV1> {
        self.prepare_original_registry_with_clock(context, payload, &now_unix_millis)
    }

    /// Observe original files without beginning, resuming or repairing them.
    /// Pending never grants permission to write or recreate a continuation.
    pub fn read_original_registry_durable(
        &self,
        context: &OriginalArtifactPublicationContextV1,
    ) -> Result<OriginalArtifactRegistryDurableV1, OriginalArtifactPreparationErrorV1> {
        self.read_original_registry_durable_with_clock(context, &now_unix_millis)
    }

    /// Consume the one fresh continuation and the complete original HEAD.
    /// Loss or failure permanently consumes that particular continuation.
    pub fn finish_original_registry(
        &mut self,
        prepared: OriginalArtifactPreparedPublicationV1,
        signed: SignedCurrentArtifactHeadV1,
    ) -> Result<ArtifactPublicationReceiptV1, OriginalArtifactPreparationErrorV1> {
        self.finish_original_registry_with_clock(prepared, signed, &now_unix_millis)
    }

    fn prepare_original_registry_with_clock(
        &mut self,
        context: OriginalArtifactPublicationContextV1,
        payload: &[u8],
        source: &impl Fn() -> Result<u64, OriginalArtifactPreparationErrorV1>,
    ) -> Result<OriginalArtifactPreparedPublicationV1, OriginalArtifactPreparationErrorV1> {
        self.with_live_read_excluded(|service| {
            with_original_clock(service.last_now, source, |clock| {
                service.prepare_original_registry_inner(context, payload, clock)
            })
        })
    }

    fn prepare_original_registry_inner(
        &mut self,
        context: OriginalArtifactPublicationContextV1,
        payload: &[u8],
        clock: &dyn Fn() -> Result<u64, OriginalArtifactPreparationErrorV1>,
    ) -> Result<OriginalArtifactPreparedPublicationV1, OriginalArtifactPreparationErrorV1> {
        if self.original_preparation_fenced.load(Ordering::Acquire) {
            return Err(OriginalArtifactPreparationErrorV1::Fenced);
        }
        self.require_original_withdrawal()?;
        if self.draining {
            return Err(LearningArtifactOwnerServiceError::ShuttingDown.into());
        }
        self.host.require_no_pending_dataset_revocation()?;
        self.host
            .require_publication_capacity(&self.registry, Some(&context.operation_id))?;
        // A known terminal disposition must not recreate its cleared recovery
        // fence. An uncertain read still fences this exact operation.
        if let Err(error) = self.host.require_unretired_operation(&context.operation_id) {
            if !matches!(
                &error,
                ArtifactOwnerHostError::PublicationRetired
                    | ArtifactOwnerHostError::PublicationClosedWithoutAcknowledgement
            ) {
                self.recovery_required = Some(context.operation_id.clone());
                self.original_preparation_fenced
                    .store(true, Ordering::Release);
            }
            return Err(error.into());
        }
        let existing = match self
            .host
            .read_original_publication_checkpoint(&context.operation_id)
        {
            Ok(existing) => existing,
            Err(error) => {
                self.recovery_required = Some(context.operation_id.clone());
                self.original_preparation_fenced
                    .store(true, Ordering::Release);
                return Err(error.into());
            }
        };
        if self.recovery_required.is_some() || existing.is_some() {
            return Err(OriginalArtifactPreparationErrorV1::ReadbackRequired);
        }
        let started = self.sample_original_time(clock)?;
        let predecessor = LearningArtifactOwnerHost::read_original_registry_predecessor(
            &self.host,
            context.expected_registry_predecessor_head,
            self.storage_binding,
            started,
        )?;
        let manifest = &context.admission.validated_manifest.manifest;
        if manifest.producer_id != *self.host.producer_id()
            || manifest.bytes_digest != Digest32::of_bytes(payload)
            || manifest.encoded_size_bytes != payload.len() as u64
            || payload.len() > 64 * 1024 * 1024
        {
            return Err(OriginalArtifactPreparationErrorV1::Context);
        }
        if crate::pft_parameter_shards::is_pft_parameter_shards_v1(payload) {
            return Err(ArtifactOwnerHostError::ShardedPayloadRequired.into());
        }
        // The current complete-provenance and registry-projection checks run
        // on a pure preview before consuming the fresh write entrance.
        let now = self.sample_original_time(clock)?;
        let preview = ArtifactPublicationTransactionV1::begin_original_registry(
            context.operation_id.clone(),
            context.admission.clone(),
            &self.withdrawal_registry,
            &predecessor,
            context.expected_registry_predecessor_head,
            now,
        )?;
        let mut staged = predecessor.clone();
        let now = self.sample_original_time(clock)?;
        self.host
            .stage_compatibility_registration(&preview, &mut staged, now)?;
        crate::publication_registry_suffix::validate_registry_suffix(preview.intent(), &staged)?;
        self.ensure_observation_guard()?;
        self.require_original_withdrawal()?;
        let now = self.sample_original_time(clock)?;
        self.recovery_required = Some(context.operation_id.clone());
        self.original_preparation_active = Some(context.operation_id.clone());
        let mut transaction = LearningArtifactOwnerHost::begin_original_registry_publication(
            &self.host,
            context.operation_id.clone(),
            context.admission.clone(),
            &self.withdrawal_registry,
            &predecessor,
            context.expected_registry_predecessor_head,
            now,
        )?;
        let now = self.sample_original_time(clock)?;
        self.host
            .ensure_payload_durable(&mut transaction, &staged, payload, now)?;
        self.require_original_withdrawal()?;
        let now = self.sample_original_time(clock)?;
        self.host.ensure_registry_durable(
            &mut transaction,
            &staged,
            &self.withdrawal_registry,
            self.storage_binding,
            now,
        )?;
        let observed = self.read_original_registry_durable_inner(&context, clock)?;
        if observed.checkpoint().phase != ArtifactPublicationPhaseV1::RegistryDurable
            || observed.checkpoint().state_digest != transaction.state_digest()
            || observed.observed_unix_millis() < started
        {
            self.original_preparation_fenced
                .store(true, Ordering::Release);
            return Err(OriginalArtifactPreparationErrorV1::ChangedDuringRead);
        }
        self.last_now = observed.observed_unix_millis();
        Ok(OriginalArtifactPreparedPublicationV1 {
            original_instance: Arc::clone(&self.original_preparation_instance),
            context,
            transaction,
            staged,
            observed,
        })
    }

    fn read_original_registry_durable_with_clock(
        &self,
        context: &OriginalArtifactPublicationContextV1,
        source: &impl Fn() -> Result<u64, OriginalArtifactPreparationErrorV1>,
    ) -> Result<OriginalArtifactRegistryDurableV1, OriginalArtifactPreparationErrorV1> {
        with_original_clock(self.last_now, source, |clock| {
            self.read_original_registry_durable_inner(context, clock)
        })
    }

    fn read_original_registry_durable_inner(
        &self,
        context: &OriginalArtifactPublicationContextV1,
        clock: &dyn Fn() -> Result<u64, OriginalArtifactPreparationErrorV1>,
    ) -> Result<OriginalArtifactRegistryDurableV1, OriginalArtifactPreparationErrorV1> {
        if self.original_preparation_fenced.load(Ordering::Acquire) {
            return Err(OriginalArtifactPreparationErrorV1::Fenced);
        }
        self.require_original_withdrawal()?;
        let result = (|| {
            let mut observed = LearningArtifactOwnerHost::read_original_registry_durable(
                &self.host,
                context,
                &self.withdrawal_registry,
                self.storage_binding,
                clock,
            )?;
            // The floor read may wait on physical files. Revalidate all retained
            // writer/admission/head/provenance time limits after that last I/O.
            self.require_original_withdrawal()?;
            let fresh = clock()?;
            if fresh < self.last_now {
                return Err(OriginalArtifactPreparationErrorV1::Clock);
            }
            self.host.revalidate_original_registry_durable(
                &mut observed,
                context,
                &self.withdrawal_registry,
                fresh,
            )?;
            Ok(observed)
        })();
        if matches!(
            &result,
            Err(OriginalArtifactPreparationErrorV1::Owner(_)
                | OriginalArtifactPreparationErrorV1::Publication(_)
                | OriginalArtifactPreparationErrorV1::Service(_)
                | OriginalArtifactPreparationErrorV1::ChangedDuringRead
                | OriginalArtifactPreparationErrorV1::Clock)
        ) {
            self.original_preparation_fenced
                .store(true, Ordering::Release);
        }
        result
    }

    fn finish_original_registry_with_clock(
        &mut self,
        prepared: OriginalArtifactPreparedPublicationV1,
        signed: SignedCurrentArtifactHeadV1,
        source: &impl Fn() -> Result<u64, OriginalArtifactPreparationErrorV1>,
    ) -> Result<ArtifactPublicationReceiptV1, OriginalArtifactPreparationErrorV1> {
        self.with_live_read_excluded(|service| {
            let floor = service
                .last_now
                .max(prepared.observed.observed_unix_millis());
            with_original_clock(floor, source, |clock| {
                service.finish_original_registry_inner(prepared, signed, clock)
            })
        })
    }

    fn finish_original_registry_inner(
        &mut self,
        mut prepared: OriginalArtifactPreparedPublicationV1,
        signed: SignedCurrentArtifactHeadV1,
        clock: &dyn Fn() -> Result<u64, OriginalArtifactPreparationErrorV1>,
    ) -> Result<ArtifactPublicationReceiptV1, OriginalArtifactPreparationErrorV1> {
        if !Arc::ptr_eq(
            &prepared.original_instance,
            &self.original_preparation_instance,
        ) || self.recovery_required.as_ref() != Some(&prepared.context.operation_id)
            || self.original_preparation_active.as_ref() != Some(&prepared.context.operation_id)
        {
            return Err(OriginalArtifactPreparationErrorV1::ReadbackRequired);
        }
        if self.draining {
            return Err(LearningArtifactOwnerServiceError::ShuttingDown.into());
        }
        self.ensure_observation_guard()?;
        let before = self.read_original_registry_durable_inner(&prepared.context, clock)?;
        if before.observed_unix_millis() < prepared.observed.observed_unix_millis() {
            self.original_preparation_fenced
                .store(true, Ordering::Release);
            return Err(OriginalArtifactPreparationErrorV1::Clock);
        }
        if !before.same_original_read(&prepared.observed)
            || before.checkpoint().phase != ArtifactPublicationPhaseV1::RegistryDurable
            || signed.binding != self.storage_binding
            || signed.witness.head_digest != before.registry_receipt().head_digest
            || signed.witness.predecessor_head_digest
                != prepared.context.expected_registry_predecessor_head
            || signed.withdrawal_scope_digest != prepared.context.admission.withdrawal_scope_digest
        {
            return Err(OriginalArtifactPreparationErrorV1::Context);
        }
        self.last_now = before.observed_unix_millis();
        self.require_original_withdrawal()?;
        let now = self.sample_original_time(clock)?;
        self.host.ensure_witness_durable(
            &mut prepared.transaction,
            &signed,
            &self.withdrawal_registry,
            now,
        )?;
        self.require_original_withdrawal()?;
        let now = self.sample_original_time(clock)?;
        let receipt =
            self.host
                .acknowledge(&mut prepared.transaction, &self.withdrawal_registry, now)?;
        let after = self.read_original_registry_durable_inner(&prepared.context, clock)?;
        if after.checkpoint().phase != ArtifactPublicationPhaseV1::Acknowledged
            || after.checkpoint().state_digest != receipt.state_digest
            || after.current_head() != Some(&signed)
            || after.observed_unix_millis() < now
        {
            self.original_preparation_fenced
                .store(true, Ordering::Release);
            return Err(OriginalArtifactPreparationErrorV1::ChangedDuringRead);
        }
        self.last_now = after.observed_unix_millis();
        self.registry = prepared.staged;
        self.recovery_required = None;
        self.original_preparation_active = None;
        self.successful_requests = self.successful_requests.saturating_add(1);
        self.release_settled_observation()?;
        Ok(receipt)
    }

    fn sample_original_time(
        &mut self,
        clock: &dyn Fn() -> Result<u64, OriginalArtifactPreparationErrorV1>,
    ) -> Result<u64, OriginalArtifactPreparationErrorV1> {
        let now = clock()?;
        if now < self.last_now {
            return Err(OriginalArtifactPreparationErrorV1::Clock);
        }
        self.last_now = now;
        Ok(now)
    }
}

// Reuse the current PublicationClock for every invocation and all nested reads.
// A sample may never regress merely because it remains above the first sample.
fn with_original_clock<T>(
    floor: u64,
    source: &impl Fn() -> Result<u64, OriginalArtifactPreparationErrorV1>,
    run: impl FnOnce(
        &dyn Fn() -> Result<u64, OriginalArtifactPreparationErrorV1>,
    ) -> Result<T, OriginalArtifactPreparationErrorV1>,
) -> Result<T, OriginalArtifactPreparationErrorV1> {
    let mut source = || source().map_err(|_| LearningArtifactOwnerServiceError::ClockUnavailable);
    let clock = RefCell::new(PublicationClock::new(floor, &mut source));
    run(&|| {
        clock
            .borrow_mut()
            .sample()
            .map_err(|_| OriginalArtifactPreparationErrorV1::Clock)
    })
}

fn now_unix_millis() -> Result<u64, OriginalArtifactPreparationErrorV1> {
    let elapsed = SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .map_err(|_| OriginalArtifactPreparationErrorV1::Clock)?;
    u64::try_from(elapsed.as_millis()).map_err(|_| OriginalArtifactPreparationErrorV1::Clock)
}

#[cfg(all(test, target_os = "linux"))]
#[path = "owner_service_preparation_tests.rs"]
mod tests;
