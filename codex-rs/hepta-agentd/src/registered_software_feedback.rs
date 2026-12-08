//! Closed host-selected feedback branches. Neither variant is constructed from
//! daemon request bytes, and reception cannot silently turn into model fitting.
use crate::ObservedGoalErrorFeedbackConsumerV1;
use crate::RegisteredSoftwareActionRequestV1;
use crate::RegisteredSoftwareOutcomeReceiptV1;
use crate::SemanticPredictionResultV1;
use crate::registered_software_outcome::RegisteredProgramReceptionOwnerV1;
use std::sync::Arc;

pub(crate) enum RegisteredSoftwareFeedbackV1 {
    ObservedGoalError(Arc<ObservedGoalErrorFeedbackConsumerV1>),
    NativeOriginalReception(Arc<RegisteredProgramReceptionOwnerV1>),
}

impl RegisteredSoftwareFeedbackV1 {
    pub(crate) async fn consume_original(
        &self,
        request: &RegisteredSoftwareActionRequestV1,
        receipt: &RegisteredSoftwareOutcomeReceiptV1,
    ) -> SemanticPredictionResultV1<serde_json::Value> {
        match self {
            Self::ObservedGoalError(owner) => Ok(serde_json::to_value(
                owner.consume_original(request, receipt).await?,
            )?),
            Self::NativeOriginalReception(owner) => Ok(serde_json::to_value(
                owner.consume_original(request, receipt).await?,
            )?),
        }
    }
}
