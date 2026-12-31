//! Test-only JSON-lines runner for the frozen parity closure and its trace.
//!
//! Every business value below is an existing Agentd/Intelligence/Intuition/Types
//! value. The deserialized records are only a fixture transport. This example
//! is built without hia-native, so its answers come from the original Rust.

use std::io::BufRead;
use std::io::Write;
use std::io::{self};

use codex_hepta_agentd::AgentdError;
use codex_hepta_agentd::AgentdIntelligenceProductOutcomeV1;
use codex_hepta_intelligence::AdvisoryDecisionV1;
use codex_hepta_intuition::AbstentionReasonV1;
use codex_hepta_intuition::CalibratedCandidatePropensityV1;
use codex_hepta_intuition::ProductionDispositionV1;
use codex_hepta_intuition::ProductionSlowPathReasonV1;
use codex_hepta_types::ProbabilityQ32;
use codex_hepta_types::StableId;
use serde::Deserialize;
use serde::Serialize;

mod frozen {
    use super::*;

    include!("../../../hia/tests/fixtures/agentd_intuition_parity/original_parity_closure.rs");
    include!("../../../hia/tests/fixtures/agentd_intuition_parity/parity_trace_oracle.rs");

    pub(super) fn decision(
        canonical: &AdvisoryDecisionV1,
        authenticated: &ProductionDispositionV1,
        rows: &[CalibratedCandidatePropensityV1],
    ) -> Result<(bool, Vec<usize>), String> {
        let original = require_decision_parity(canonical, authenticated, rows);
        let mut visited = Vec::new();
        let traced = require_decision_parity_trace(canonical, authenticated, rows, &mut visited);
        if original != traced {
            return Err("instrumented decision differs from the frozen closure".to_owned());
        }
        Ok((original, visited))
    }

    pub(super) fn outcome(
        canonical: &AgentdIntelligenceProductOutcomeV1,
        authenticated: &ProductionDispositionV1,
        rows: &[CalibratedCandidatePropensityV1],
    ) -> Result<(bool, Vec<usize>), String> {
        let original = require_outcome_parity(canonical, authenticated, rows);
        let mut visited = Vec::new();
        let traced = require_outcome_parity_trace(canonical, authenticated, rows, &mut visited);
        // Compare the complete success/error shape and the fixed Protocol text.
        if format!("{original:?}") != format!("{traced:?}") {
            return Err("instrumented outcome differs from the frozen closure".to_owned());
        }
        Ok((original.is_ok(), visited))
    }
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct FixtureRow {
    candidate_id: String,
    probability: u64,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct FixtureRequest {
    case_id: String,
    canonical: u8,
    authenticated: u8,
    canonical_id: String,
    authenticated_id: String,
    probability: u64,
    rows: Vec<FixtureRow>,
}

#[derive(Serialize)]
struct FixtureAnswer {
    case_id: String,
    matched: bool,
    visited: Vec<usize>,
    matching_positions: Vec<usize>,
    first_probability_equal: Option<bool>,
    original_and_trace_equal: bool,
}

fn evaluate(request: FixtureRequest) -> Result<FixtureAnswer, Box<dyn std::error::Error>> {
    let rows = request
        .rows
        .iter()
        .map(|row| {
            Ok(CalibratedCandidatePropensityV1 {
                candidate_id: StableId::new(&row.candidate_id)?,
                probability: ProbabilityQ32::from_raw(row.probability)?,
            })
        })
        .collect::<Result<Vec<_>, Box<dyn std::error::Error>>>()?;
    let authenticated = match request.authenticated {
        0 => ProductionDispositionV1::Selected(StableId::new(&request.authenticated_id)?),
        1 if request.authenticated_id.is_empty() => {
            ProductionDispositionV1::Abstained(AbstentionReasonV1::NoLegalCandidate)
        }
        2 if request.authenticated_id.is_empty() => {
            ProductionDispositionV1::SlowPath(ProductionSlowPathReasonV1::ProfileRiskRule)
        }
        _ => return Err("invalid authenticated fixture tag or unused ID".into()),
    };
    if request.canonical != 0 && (!request.canonical_id.is_empty() || request.probability != 0) {
        return Err("nonselected fixture carries selected metadata".into());
    }
    let (matched, visited) = match request.canonical {
        0 => frozen::decision(
            &AdvisoryDecisionV1::Selected {
                candidate_id: StableId::new(&request.canonical_id)?,
                propensity: ProbabilityQ32::from_raw(request.probability)?,
            },
            &authenticated,
            &rows,
        )?,
        1 => frozen::decision(&AdvisoryDecisionV1::Abstained, &authenticated, &rows)?,
        2 => frozen::decision(&AdvisoryDecisionV1::SlowPath, &authenticated, &rows)?,
        3 => frozen::outcome(
            &AgentdIntelligenceProductOutcomeV1::Abstained,
            &authenticated,
            &rows,
        )?,
        4 => frozen::outcome(
            &AgentdIntelligenceProductOutcomeV1::SlowPath,
            &authenticated,
            &rows,
        )?,
        _ => return Err("invalid canonical fixture tag".into()),
    };
    // These annotations describe rows the unchanged trace actually visited.
    // They do not compute parity or inspect the unvisited suffix.
    let matching_positions: Vec<_> = match &authenticated {
        ProductionDispositionV1::Selected(target) => visited
            .iter()
            .copied()
            .filter(|index| rows[*index].candidate_id == *target)
            .collect(),
        ProductionDispositionV1::Abstained(_) | ProductionDispositionV1::SlowPath(_) => Vec::new(),
    };
    let first_probability_equal = matching_positions
        .first()
        .map(|index| rows[*index].probability.raw() == request.probability);
    Ok(FixtureAnswer {
        case_id: request.case_id,
        matched,
        visited,
        matching_positions,
        first_probability_equal,
        original_and_trace_equal: true,
    })
}

fn main() -> Result<(), Box<dyn std::error::Error>> {
    if cfg!(feature = "hia-native") {
        return Err("the frozen parity oracle requires the original Rust feature lane".into());
    }
    let stdout = io::stdout();
    let mut output = io::BufWriter::new(stdout.lock());
    for line in io::stdin().lock().lines() {
        let request = serde_json::from_str::<FixtureRequest>(&line?)?;
        serde_json::to_writer(&mut output, &evaluate(request)?)?;
        writeln!(output)?;
    }
    output.flush()?;
    Ok(())
}
