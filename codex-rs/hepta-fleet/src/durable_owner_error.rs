use crate::CapacityObservationError;
use crate::FleetAuthorityError;
use crate::FleetClockError;
use crate::FleetRevocationSnapshotError;
use std::fmt;

#[derive(Debug)]
pub enum DurableFleetError {
    InvalidPath,
    InvalidOperationId,
    InvalidAuthorityWitness,
    MissingState,
    OwnerBusy,
    FinalUseConfigurationRequired,
    CorruptState,
    ArithmeticOverflow,
    OperationConflict(String),
    IndeterminateCommit {
        operation_id: String,
        generation: u64,
        detail: String,
    },
    Clock(FleetClockError),
    ClockRegressed,
    Capacity(CapacityObservationError),
    Ledger(crate::LeaseLedgerError),
    Authority(FleetAuthorityError),
    Revocation(FleetRevocationSnapshotError),
    Json(serde_json::Error),
    Io(std::io::Error),
}

impl fmt::Display for DurableFleetError {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}

impl std::error::Error for DurableFleetError {}

impl From<FleetClockError> for DurableFleetError {
    fn from(value: FleetClockError) -> Self {
        Self::Clock(value)
    }
}

impl From<CapacityObservationError> for DurableFleetError {
    fn from(value: CapacityObservationError) -> Self {
        Self::Capacity(value)
    }
}

impl From<crate::LeaseLedgerError> for DurableFleetError {
    fn from(value: crate::LeaseLedgerError) -> Self {
        Self::Ledger(value)
    }
}

impl From<FleetAuthorityError> for DurableFleetError {
    fn from(value: FleetAuthorityError) -> Self {
        Self::Authority(value)
    }
}

impl From<FleetRevocationSnapshotError> for DurableFleetError {
    fn from(value: FleetRevocationSnapshotError) -> Self {
        Self::Revocation(value)
    }
}

impl From<serde_json::Error> for DurableFleetError {
    fn from(value: serde_json::Error) -> Self {
        Self::Json(value)
    }
}

impl From<std::io::Error> for DurableFleetError {
    fn from(value: std::io::Error) -> Self {
        Self::Io(value)
    }
}
