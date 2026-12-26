//! Canonical independent current-check observations; never capabilities.
use super::super::CellHeadTrainingAuthorizationReadbackV1 as Observation;
use super::super::CellHeadTrainingErrorV1 as E;
use super::super::codec::AuthorizationWire;
use super::super::codec::auth_wire;
use super::super::codec::decode_auth;
use super::types::CellHeadDualTrainingCurrentObservationsV1;
use serde::Deserialize;
use serde::Serialize;

pub(super) type CheckedWire = Result<AuthorizationWire, String>;
#[derive(Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub(super) struct CurrentWire {
    sources: Vec<CheckedWire>,
    model_update: CheckedWire,
}
pub(super) fn error_name(error: &E) -> Result<String, E> {
    // Auth guards return bounded contract errors. An unsupported backend payload
    // is preserved in the live report but cannot be invented as a cold category.
    if matches!(error, E::Learner(crate::CellExecutionError::Backend(_))) {
        return Err(E::InvalidInput);
    }
    Ok(format!("{error:?}"))
}
pub(super) fn decode_error(name: String) -> Result<E, E> {
    use crate::CellExecutionError as L;
    let plain = [
        E::InvalidInput,
        E::ContextMismatch,
        E::CapacityExceeded,
        E::AttemptAlreadyAdmitted,
        E::SourceUseDenied,
        E::ModelUpdateDenied,
        E::AuthorizationUnavailable,
        E::AuthorizationChanged,
        E::OwnerUnavailable,
        E::CommitUncertain,
        E::JournalCorrupt,
        E::AcknowledgedHistoryMissing,
    ];
    if let Some(error) = plain.into_iter().find(|e| format!("{e:?}") == name) {
        return Ok(error);
    }
    let learner = [
        L::InvalidDefinition,
        L::InvalidInput,
        L::ScopeMismatch,
        L::IncompatibleBundle,
        L::IncompleteCandidates,
        L::StaleSource,
        L::DeadlineExceeded,
        L::CapacityExceeded,
        L::EncodingMismatch,
        L::ModelBindingMismatch,
        L::StateTransitionRejected,
        L::CommitConflict,
        L::OperationConflict,
        L::OperationAlreadyCommitted,
        L::InferencePending,
        L::InferenceNotAdmitted,
        L::UnmeasuredQueueCost,
        L::JournalCorrupt,
        L::AcknowledgedHistoryMissing,
        L::CommitUncertain,
        L::OwnerUnavailable,
    ];
    learner
        .into_iter()
        .map(E::Learner)
        .find(|e| format!("{e:?}") == name)
        .ok_or(E::JournalCorrupt)
}
pub(super) fn checked(value: &Result<Observation, E>) -> Result<CheckedWire, E> {
    Ok(match value {
        Ok(value) => Ok(auth_wire(value)),
        Err(error) => Err(error_name(error)?),
    })
}
pub(super) fn decode_checked(value: CheckedWire) -> Result<Result<Observation, E>, E> {
    match value {
        Ok(value) => Ok(Ok(decode_auth(value)?)),
        Err(error) => Ok(Err(decode_error(error)?)),
    }
}
pub(super) fn current(value: &CellHeadDualTrainingCurrentObservationsV1) -> Result<CurrentWire, E> {
    if !(1..=16).contains(&value.sources.len()) {
        return Err(E::ContextMismatch);
    }
    Ok(CurrentWire {
        sources: value
            .sources
            .iter()
            .map(checked)
            .collect::<Result<_, _>>()?,
        model_update: checked(&value.model_update)?,
    })
}
pub(super) fn decode_current(
    wire: CurrentWire,
) -> Result<CellHeadDualTrainingCurrentObservationsV1, E> {
    if !(1..=16).contains(&wire.sources.len()) {
        return Err(E::ContextMismatch);
    }
    Ok(CellHeadDualTrainingCurrentObservationsV1 {
        sources: wire
            .sources
            .into_iter()
            .map(decode_checked)
            .collect::<Result<_, _>>()?,
        model_update: decode_checked(wire.model_update)?,
    })
}
