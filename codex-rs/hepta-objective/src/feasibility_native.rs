#[cfg(test)]
use crate::AtomPrecedenceV1;
#[cfg(test)]
use crate::AtomPredicateV1;
#[cfg(test)]
use crate::FeasibleAssignmentV1;
#[cfg(test)]
use crate::IdentityValueV1;
#[cfg(test)]
use crate::RegisteredDomainV1;
#[cfg(test)]
use codex_hepta_types::StableId;
#[cfg(test)]
use std::collections::BTreeSet;
use std::time::Instant;

use codex_utils_hia_native::NativeAbiError;

use crate::ConstraintAtomV1;
use crate::FeasibilityOutcomeV1;
use crate::FeasibilityReceiptV1;
use crate::OracleBudgetV1;
use crate::RegisteredGrammarV1;

#[path = "feasibility_native_codec.rs"]
mod codec;
#[path = "feasibility_native_reply.rs"]
mod reply;

use reply::Reply;

/// The HIA state machine owns validation, ordering, solving, and core deletion.
/// This host retains the original clock/call-budget boundary around each solve.
pub fn check_feasibility_v1(
    registry: &RegisteredGrammarV1,
    atoms: Vec<ConstraintAtomV1>,
    budget: OracleBudgetV1,
) -> FeasibilityReceiptV1 {
    check_with(
        registry,
        atoms,
        budget,
        codex_utils_hia_native::objective_feasibility,
    )
}

fn check_with(
    registry: &RegisteredGrammarV1,
    atoms: Vec<ConstraintAtomV1>,
    budget: OracleBudgetV1,
    mut invoke: impl FnMut(&[u8], &mut [u8], &mut [u8]) -> Result<u32, NativeAbiError>,
) -> FeasibilityReceiptV1 {
    let start = Instant::now();
    let mut oracle_calls = 0;
    let outcome = evaluate(
        registry,
        &atoms,
        budget,
        start,
        &mut oracle_calls,
        &mut invoke,
    )
    .unwrap_or(FeasibilityOutcomeV1::NativeBoundary);
    let elapsed = start.elapsed();
    let outcome = if elapsed >= budget.wall_time
        && !matches!(
            outcome,
            FeasibilityOutcomeV1::Unsupported { .. } | FeasibilityOutcomeV1::NativeBoundary
        ) {
        FeasibilityOutcomeV1::Exhausted
    } else {
        outcome
    };
    FeasibilityReceiptV1 {
        schema_digest: registry.schema_digest,
        original_constraints: atoms,
        outcome,
        oracle_calls,
        elapsed,
    }
}

fn evaluate(
    registry: &RegisteredGrammarV1,
    atoms: &[ConstraintAtomV1],
    budget: OracleBudgetV1,
    start: Instant,
    oracle_calls: &mut u16,
    invoke: &mut impl FnMut(&[u8], &mut [u8], &mut [u8]) -> Result<u32, NativeAbiError>,
) -> Result<FeasibilityOutcomeV1, ()> {
    let source = codec::encode(registry, atoms)?;
    let mut output = vec![0_u8; codec::OUTPUT_BYTES];
    let mut workspace = vec![0_u8; codec::WORKSPACE_BYTES];
    let mut call = |calls| {
        let width = invoke(&source, &mut output, &mut workspace).map_err(|_| ())?;
        reply::decode(registry, atoms, &source, &output, width, calls)
    };
    match call(*oracle_calls)? {
        Reply::Outcome(outcome @ FeasibilityOutcomeV1::Unsupported { .. }) => return Ok(outcome),
        Reply::NeedOracle => {}
        _ => return Err(()),
    }
    loop {
        if *oracle_calls >= budget.max_calls.min(257) || start.elapsed() >= budget.wall_time {
            return Ok(FeasibilityOutcomeV1::Exhausted);
        }
        *oracle_calls += 1;
        if !matches!(call(*oracle_calls)?, Reply::OracleComplete) {
            return Err(());
        }
        if start.elapsed() >= budget.wall_time {
            return Ok(FeasibilityOutcomeV1::Exhausted);
        }
        match call(*oracle_calls)? {
            Reply::NeedOracle => {}
            Reply::Outcome(
                outcome @ (FeasibilityOutcomeV1::Feasible(_)
                | FeasibilityOutcomeV1::Infeasible { .. }),
            ) => return Ok(outcome),
            _ => return Err(()),
        }
    }
}

#[cfg(test)]
#[path = "feasibility_tests.rs"]
mod tests;

#[cfg(test)]
#[path = "feasibility_exhaustive_tests.rs"]
mod exhaustive_tests;

#[cfg(test)]
#[path = "feasibility_native_tests.rs"]
mod boundary_tests;
