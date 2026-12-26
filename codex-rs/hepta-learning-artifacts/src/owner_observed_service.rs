//! Observations around the current fenced owner service.
//!
//! The wrapper delegates every operation to the existing service. Metrics do not
//! authenticate requests or grant publication, recovery, read or shutdown rights.
//! In particular, draining still rejects all writes; historical ACKs use the
//! service's separate read-only API. Successful drain completion consumes and
//! drops the actual owner before its telemetry is marked complete.

use std::sync::Arc;

use crate::ArtifactOwnerActionV1;
use crate::ArtifactOwnerOperationalMetricsV1;
use crate::ArtifactOwnerOperationalSnapshotV1;
use crate::ArtifactOwnerStageV1;
use crate::ArtifactPublicationReceiptV1;
use crate::DatasetWithdrawalRegistry;
use crate::LearningArtifactOwnerService;
use crate::LearningArtifactOwnerServiceConfigV1;
use crate::LearningArtifactOwnerServiceError;
use crate::LearningArtifactPublishRequestV1;
use crate::PftParameterShardPayloadV1;
use crate::VerifiedPftParameterShardsV1;
use crate::owner_service::LearningArtifactOwnerServiceStatusV1;
use crate::stage_for_artifact_owner_action;

#[derive(Debug)]
pub struct ObservedLearningArtifactOwnerServiceV1 {
    inner: LearningArtifactOwnerService,
    operational: Arc<ArtifactOwnerOperationalMetricsV1>,
}

impl ObservedLearningArtifactOwnerServiceV1 {
    pub fn open(
        config: LearningArtifactOwnerServiceConfigV1,
        operational: Arc<ArtifactOwnerOperationalMetricsV1>,
    ) -> Result<Self, LearningArtifactOwnerServiceError> {
        Self::open_with(config, operational, LearningArtifactOwnerService::open)
    }

    pub fn open_with_durable_withdrawals(
        config: LearningArtifactOwnerServiceConfigV1,
        operational: Arc<ArtifactOwnerOperationalMetricsV1>,
    ) -> Result<Self, LearningArtifactOwnerServiceError> {
        Self::open_with(
            config,
            operational,
            LearningArtifactOwnerService::open_with_durable_withdrawals,
        )
    }

    fn open_with(
        config: LearningArtifactOwnerServiceConfigV1,
        operational: Arc<ArtifactOwnerOperationalMetricsV1>,
        open: fn(
            LearningArtifactOwnerServiceConfigV1,
        )
            -> Result<LearningArtifactOwnerService, LearningArtifactOwnerServiceError>,
    ) -> Result<Self, LearningArtifactOwnerServiceError> {
        let now = config.now;
        let opened = {
            let _timer = operational.start_stage(ArtifactOwnerStageV1::StartupRecoveryScan);
            open(config)
        };
        match opened {
            Ok(inner) => {
                let observed = Self { inner, operational };
                observed.refresh_observations(now);
                Ok(observed)
            }
            Err(error) => {
                operational.observe_failure(error.failure_class(), now);
                Err(error)
            }
        }
    }

    /// Read-only access preserves all current view, identity and time checks.
    #[must_use]
    pub fn service(&self) -> &LearningArtifactOwnerService {
        &self.inner
    }

    #[must_use]
    pub fn status(&self, now: u64) -> LearningArtifactOwnerServiceStatusV1 {
        self.refresh_observations(now);
        self.inner.status(now)
    }

    #[must_use]
    pub fn operational_metrics(&self) -> &Arc<ArtifactOwnerOperationalMetricsV1> {
        &self.operational
    }

    #[must_use]
    pub fn operational_snapshot(&self, now: u64) -> ArtifactOwnerOperationalSnapshotV1 {
        self.refresh_observations(now);
        self.operational.snapshot(now)
    }

    pub fn publish(
        &mut self,
        request: LearningArtifactPublishRequestV1,
    ) -> Result<ArtifactPublicationReceiptV1, LearningArtifactOwnerServiceError> {
        let now = request.now;
        let stage = self.publication_stage();
        self.execute(stage, now, |service| service.publish(request))
    }

    pub fn publish_pft_shards<'a>(
        &mut self,
        request: LearningArtifactPublishRequestV1,
        verified: &'a VerifiedPftParameterShardsV1,
        payloads: &'a [PftParameterShardPayloadV1<'a>],
    ) -> Result<ArtifactPublicationReceiptV1, LearningArtifactOwnerServiceError> {
        let now = request.now;
        let stage = self.publication_stage();
        self.execute(stage, now, |service| {
            service.publish_pft_shards(request, verified, payloads)
        })
    }

    pub fn acknowledged_publication_receipt(
        &self,
        request: &LearningArtifactPublishRequestV1,
    ) -> Result<Option<ArtifactPublicationReceiptV1>, LearningArtifactOwnerServiceError> {
        let result = {
            let _timer = self
                .operational
                .start_stage(ArtifactOwnerStageV1::RecoveryReconciliation);
            self.inner.acknowledged_publication_receipt(request)
        };
        self.observe_result(&result, request.now);
        result
    }

    pub fn install_withdrawal_frontier(
        &mut self,
        next: DatasetWithdrawalRegistry,
        now: u64,
    ) -> Result<(), LearningArtifactOwnerServiceError> {
        let result = self.execute(
            ArtifactOwnerStageV1::WithdrawalPersistence,
            now,
            |service| service.install_withdrawal_frontier(next),
        );
        if result.is_ok() {
            self.operational.clear_withdrawal_block();
        }
        result
    }

    pub fn begin_drain(&mut self, now: u64) {
        let _timer = self
            .operational
            .start_stage(ArtifactOwnerStageV1::DrainTransition);
        self.inner.begin_drain();
        self.refresh_observations(now);
    }

    pub fn begin_drain_durable(
        &mut self,
        now: u64,
    ) -> Result<(), LearningArtifactOwnerServiceError> {
        self.execute(
            ArtifactOwnerStageV1::DrainTransition,
            now,
            LearningArtifactOwnerService::begin_drain_durable,
        )
    }

    /// Returns this same retained owner when a drain remains uncertain or pending.
    /// Success drops the owner first. It is local completion, not a deployment,
    /// filesystem power-loss, backup-erasure or external authorization claim.
    pub fn try_finish_drained(
        self,
        now: u64,
    ) -> Result<ArtifactOwnerOperationalSnapshotV1, Box<Self>> {
        if !self.inner.is_drained() {
            return Err(Box::new(self));
        }
        let Self { inner, operational } = self;
        drop(inner);
        operational.finish_drain();
        Ok(operational.snapshot(now))
    }

    fn publication_stage(&self) -> ArtifactOwnerStageV1 {
        if self.inner.recovery_required().is_some() {
            stage_for_artifact_owner_action(ArtifactOwnerActionV1::RecoverPublish)
        } else {
            stage_for_artifact_owner_action(ArtifactOwnerActionV1::Publish)
        }
    }

    fn execute<T>(
        &mut self,
        stage: ArtifactOwnerStageV1,
        now: u64,
        operation: impl FnOnce(
            &mut LearningArtifactOwnerService,
        ) -> Result<T, LearningArtifactOwnerServiceError>,
    ) -> Result<T, LearningArtifactOwnerServiceError> {
        let result = {
            let _timer = self.operational.start_stage(stage);
            operation(&mut self.inner)
        };
        self.observe_result(&result, now);
        result
    }

    fn observe_result<T>(&self, result: &Result<T, LearningArtifactOwnerServiceError>, now: u64) {
        if let Err(error) = result {
            self.operational.observe_failure(error.failure_class(), now);
        }
        self.refresh_observations(now);
    }

    fn refresh_observations(&self, now: u64) {
        if self.inner.recovery_required().is_some() {
            self.operational.mark_pending_attempt(now);
        } else {
            self.operational.clear_pending_attempts();
        }
        if self.inner.status(now).draining {
            self.operational.begin_drain(now);
        }
    }
}
