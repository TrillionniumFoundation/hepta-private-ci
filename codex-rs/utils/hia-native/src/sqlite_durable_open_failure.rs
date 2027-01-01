//! Typed extraction of original v5 initializer errors.
//! No ordinary SQLx error is invented from HSB_OK, ACK25, an absent handle
//! message, or a configuration success flag. The retained Effect remains
//! available with PRIMARY and CLEANUP as distinct owned facts.
//! Exact SqliteError/ColumnDecode/Store conversion stays in the original
//! Memory consumer; this module must not call its old Open-only classifier.
use super::super::BoundaryError;
use super::super::ErrorFacts;
use super::DurableOpenEffect;

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum InitializerFailure {
    OpenReturnedNoHandle,
    Sqlite {
        stage: InitializerStage,
        facts: ErrorFacts,
    },
}
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum InitializerStage {
    Open,
    BusyTimeout,
    Pragmas,
}

impl DurableOpenEffect {
    /// Only classifies the original initializer failure. None is NOT proof
    /// of OPENED: original ACK, physical slots and UNKNOWN remain separate.
    pub fn original_primary_failure(&self) -> Result<Option<InitializerFailure>, BoundaryError> {
        let rejected = |message: &str| BoundaryError::Rejected(message.into());
        let r = self
            .effect
            .result
            .as_ref()
            .ok_or_else(|| rejected("initializer has no captured original result"))?;
        let p = &self.profile;
        if self.effect.returned != 0
            || r.bridge_status != 0
            || r.semantic_code != 0
            || r.request_event != 1
            || p.version != 1
            || p.status != 1
        {
            return Err(rejected(
                "initializer admission/return requires original boundary handling",
            ));
        }
        if p.open_had_handle == 0 && p.first_failure_stage == 1 {
            if r.acknowledgement_event != 3
                || r.connection_slot_live != 0
                || p.extended_codes_called != 0
                || p.busy_timeout_called != 0
                || p.pragmas_called != 0
                || p.configuration_calls_succeeded != 0
                || p.first_failure_rc != r.sqlite_rc
            {
                return Err(rejected("NULL initializer handle evidence is inconsistent"));
            }
            // Original ConnectionHandle::open maps every NULL handle to its
            // exact Io(OutOfMemory), even when the provider's raw rc was zero.
            return Ok(Some(InitializerFailure::OpenReturnedNoHandle));
        }
        if p.open_had_handle != 1 {
            return Err(rejected("invalid initializer handle observation"));
        }
        let (stage, returned) = match p.first_failure_stage {
            0 if r.sqlite_rc == 0
                && p.extended_codes_called == 1
                && p.busy_timeout_called == 1
                && p.busy_timeout_rc == 0
                && p.pragmas_called == 1
                && p.pragmas_rc == 0
                && p.configuration_calls_succeeded == 1 =>
            {
                return Ok(None);
            }
            1 if r.sqlite_rc != 0
                && p.extended_codes_called == 0
                && p.busy_timeout_called == 0
                && p.pragmas_called == 0 =>
            {
                (InitializerStage::Open, r.sqlite_rc)
            }
            2 if r.sqlite_rc == 0
                && p.extended_codes_called == 1
                && p.busy_timeout_called == 1
                && p.busy_timeout_rc != 0
                && p.pragmas_called == 0 =>
            {
                (InitializerStage::BusyTimeout, p.busy_timeout_rc)
            }
            3 if r.sqlite_rc == 0
                && p.extended_codes_called == 1
                && p.busy_timeout_called == 1
                && p.busy_timeout_rc == 0
                && p.pragmas_called == 1
                && p.pragmas_rc != 0 =>
            {
                (InitializerStage::Pragmas, p.pragmas_rc)
            }
            _ => {
                return Err(rejected(
                    "initializer stage/return evidence is inconsistent",
                ));
            }
        };
        if p.configuration_calls_succeeded != 0
            || p.first_failure_rc != returned
            || !matches!(r.acknowledgement_event, 3 | 25)
        {
            return Err(rejected(
                "initializer failure cannot be used as successful open",
            ));
        }
        let errors = self
            .effect
            .errors
            .as_ref()
            .map_err(|_| rejected("initializer detached error capture was incomplete"))?;
        let facts = &errors[0];
        if facts.capture_status != 1 || facts.returned != returned || facts.extended == 0 {
            return Err(rejected(
                "initializer original SQLite error is not fully captured",
            ));
        }
        Ok(Some(InitializerFailure::Sqlite {
            stage,
            facts: facts.clone(),
        }))
    }
}
