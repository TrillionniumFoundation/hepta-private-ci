//! Deadline bounds carry no authority; callers still authenticate the RunStart.

use crate::AgentdError;
use crate::AgentdIntelligenceProductError;
use codex_hepta_learning_ledger::RunStartRecordV1;

pub(crate) fn require_live_objective_deadline(
    record: &RunStartRecordV1,
    now_ms: u64,
) -> Result<u64, AgentdError> {
    // Runtime admission uses milliseconds. Rounding down cannot extend the
    // durable microsecond deadline, including an unexpected fractional value.
    let deadline_ms = record.admission.deadline_unix_micros / 1_000;
    if deadline_ms <= now_ms {
        return Err(AgentdError::Invalid(
            "durable objective deadline has expired".to_string(),
        ));
    }
    Ok(deadline_ms)
}

pub(crate) enum PreparationDeadline {
    BudgetOnly,
    #[cfg(test)]
    DurableObjective {
        deadline_ms: u64,
    },
}

impl PreparationDeadline {
    pub(crate) fn cap(
        self,
        started_ms: u64,
        budget_micros: u64,
    ) -> Result<u64, AgentdIntelligenceProductError> {
        let budget_deadline_ms = started_ms
            .checked_add(budget_micros.div_ceil(1_000).max(1))
            .ok_or(AgentdIntelligenceProductError::Clock)?;
        let deadline_ms = match self {
            Self::BudgetOnly => budget_deadline_ms,
            #[cfg(test)]
            Self::DurableObjective { deadline_ms } => deadline_ms.min(budget_deadline_ms),
        };
        if deadline_ms <= started_ms {
            return Err(AgentdIntelligenceProductError::TimedOut);
        }
        Ok(deadline_ms)
    }
}

#[cfg(test)]
#[path = "objective_deadline_tests.rs"]
mod tests;
