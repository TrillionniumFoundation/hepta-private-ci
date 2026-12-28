//! Continuous-model credit from an actual completed canonical graph attempt.
//! This differentiates F_exp(u)(sum p V), never its Q32 rounding or an Encoder.
//! Conditional probabilities, terminal net values and u=log(E) are independent
//! coordinates here. Model/Encoder VJPs and parameter adoption remain external.

use std::collections::BTreeMap;
use std::error::Error;
use std::fmt;

use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;

use super::EpisodeRiccatiGraphV1;
use crate::RiccatiIntervalV1;
use crate::episode_work::EpisodeCounter;
use crate::episode_work::EpisodeWorkAccountV1;
use crate::episode_work::EpisodeWorkFailureV1;
use crate::riccati_graph::RiccatiGraphProgressV1;

#[path = "riccati_credit_bounds.rs"]
mod bounds;

/// Signed outward Q32 bounds, in continuous derivative units, not weight units.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct RiccatiCotangentQ32V1 {
    pub lower_raw: i64,
    pub upper_raw: i64,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct RiccatiNodeCotangentV1 {
    pub node_index: u16,
    pub evidence_digest: Digest32,
    pub value: RiccatiIntervalV1,
    pub terminal: bool,
    /// At a terminal: dJ/d(gross-C). The cost derivative is its negative.
    pub cotangent: RiccatiCotangentQ32V1,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct RiccatiProbabilityCotangentV1 {
    pub atom_index: u16,
    pub atom_digest: Digest32,
    pub child_node_index: u16,
    pub count: u32,
    pub sample_count: u32,
    /// Ambient dJ/dp_i. Feasible law directions must satisfy sum_i dp_i=0.
    pub cotangent: RiccatiCotangentQ32V1,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct RiccatiRowCotangentV1 {
    pub node_index: u16,
    pub action_index: u8,
    pub evidence_digest: Digest32,
    /// None means a singleton catalog, not a measured zero gap.
    pub strict_gap_q32: Option<FixedQ32>,
    pub exponent_numerator_q38: u64,
    pub mean_value: RiccatiIntervalV1,
    pub mean: RiccatiCotangentQ32V1,
    pub log_exponent: RiccatiCotangentQ32V1,
    pub probabilities: Vec<RiccatiProbabilityCotangentV1>,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum RiccatiGraphCreditErrorV1 {
    IncompleteGraph,
    ReusedAttempt,
    Unwound,
    AmbiguousPolicy { node_index: u16 },
    Binding,
    Arithmetic,
    Work(EpisodeWorkFailureV1),
}

impl fmt::Display for RiccatiGraphCreditErrorV1 {
    fn fmt(&self, out: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(out, "{self:?}")
    }
}
impl Error for RiccatiGraphCreditErrorV1 {}

/// One private, non-Clone attempt. Err retains completed node/row prefixes.
/// It has no parameter-update, authority or source-authentication capability.
#[derive(Debug, Default)]
pub struct RiccatiGraphCreditProgressV1 {
    started: bool,
    in_flight: bool,
    completed: bool,
    graph_digest: Option<Digest32>,
    nodes: Vec<RiccatiNodeCotangentV1>,
    rows: Vec<RiccatiRowCotangentV1>,
    first_error: Option<RiccatiGraphCreditErrorV1>,
    charged_work_units: u64,
}

impl RiccatiGraphCreditProgressV1 {
    pub fn completed(&self) -> bool {
        self.completed
    }
    pub fn graph_digest(&self) -> Option<Digest32> {
        self.graph_digest
    }
    pub fn nodes(&self) -> &[RiccatiNodeCotangentV1] {
        &self.nodes
    }
    pub fn rows(&self) -> &[RiccatiRowCotangentV1] {
        &self.rows
    }
    /// A caught unwind retains work and partial rows; a recorded Err wins.
    /// This exclusive attempt is not externally observable while running.
    pub fn first_error(&self) -> Option<&RiccatiGraphCreditErrorV1> {
        self.first_error.as_ref().or(self
            .in_flight
            .then_some(&RiccatiGraphCreditErrorV1::Unwound))
    }
    pub fn charged_work_units(&self) -> u64 {
        self.charged_work_units
    }
}

struct CreditGuard {
    account: EpisodeWorkAccountV1,
    returned: bool,
}
impl Drop for CreditGuard {
    fn drop(&mut self) {
        if !self.returned {
            self.account
                .reject(EpisodeWorkFailureV1::Consumer("unwound graph credit"));
        }
    }
}

impl EpisodeRiccatiGraphV1 {
    /// Reuse the same private account and completed primal. No detached graph,
    /// prediction, solution report, mutable counter or new account is accepted.
    /// Strict selection is required on every positive-mass selected-policy node.
    /// A boundary terminal value gives only feasible one-sided directions; this
    /// API supplies no derivative for RNE, clipping, reset or discrete topology.
    pub fn continuous_value_pullback(
        &mut self,
        output: &mut RiccatiGraphCreditProgressV1,
    ) -> Result<(), RiccatiGraphCreditErrorV1> {
        if output.started {
            return Err(RiccatiGraphCreditErrorV1::ReusedAttempt);
        }
        output.started = true;
        output.in_flight = true;
        let initial = self.counter.spent();
        let mut guard = CreditGuard {
            account: self.counter.account().clone(),
            returned: false,
        };
        let result = run(&self.progress, &mut self.counter, initial, output);
        guard.returned = true;
        output.in_flight = false;
        output.charged_work_units = self.counter.spent() - initial;
        match &result {
            Ok(()) => output.completed = true,
            Err(error) => {
                output.first_error = Some(error.clone());
                self.counter
                    .reject(EpisodeWorkFailureV1::Consumer("graph credit"));
            }
        }
        result
    }
}

fn run(
    primal: &RiccatiGraphProgressV1,
    counter: &mut EpisodeCounter,
    initial: u64,
    output: &mut RiccatiGraphCreditProgressV1,
) -> Result<(), RiccatiGraphCreditErrorV1> {
    use RiccatiGraphCreditErrorV1 as Failure;
    counter.charge(/*units*/ 1).map_err(Failure::Work)?;
    output.charged_work_units = counter.spent() - initial;
    if !primal.completed || primal.first_error.is_some() || primal.nodes.is_empty() {
        return Err(Failure::IncompleteGraph);
    }
    let graph_digest = primal.graph_digest.ok_or(Failure::Binding)?;
    output.graph_digest = Some(graph_digest);
    let n = primal.nodes.len();
    if n > crate::RICCATI_GRAPH_MAX_NODES_V1 || primal.rows.len() > crate::RICCATI_GRAPH_MAX_ROWS_V1
    {
        return Err(Failure::Binding);
    }
    // Prepay bounded indexing/allocation before inspecting/copying each node.
    // These structural units are not measured CPU time or utility fees.
    counter
        .charge(1024 + 256 * n as u64 + 128 * primal.rows.len() as u64)
        .map_err(Failure::Work)?;
    output.charged_work_units = counter.spent() - initial;
    let mut by_evidence = BTreeMap::new();
    let mut selected_rows = vec![None; n];
    let mut other_upper: Vec<Option<FixedQ32>> = vec![None; n];
    for (index, node) in primal.nodes.iter().enumerate() {
        let node = node.as_ref().ok_or(Failure::Binding)?;
        if by_evidence.insert(node.evidence_digest, index).is_some() {
            return Err(Failure::Binding);
        }
    }
    for row in &primal.rows {
        let index = usize::from(row.node_index);
        let node = primal
            .nodes
            .get(index)
            .and_then(Option::as_ref)
            .ok_or(Failure::Binding)?;
        if node.selected_catalog_index == Some(row.action_index) {
            if selected_rows[index].replace(row).is_some() {
                return Err(Failure::Binding);
            }
        } else {
            let upper = row.receipt.numeric.value.upper;
            other_upper[index] = Some(other_upper[index].map_or(upper, |old| old.max(upper)));
        }
    }
    let zero = bounds::interval(/*lower*/ 0, /*upper*/ 0)?;
    let mut adjoints = vec![zero; n];
    adjoints[0] = bounds::interval(bounds::Q, bounds::Q)?;
    output.nodes.reserve(n);
    output.rows.reserve(primal.rows.len());
    for (index, source) in primal.nodes.iter().enumerate() {
        counter.checkpoint().map_err(Failure::Work)?;
        #[cfg(test)]
        unwind_tests::after_checkpoint();
        let lambda = adjoints[index];
        if lambda.upper_raw == 0 {
            continue;
        }
        let node = source.as_ref().ok_or(Failure::Binding)?;
        output.nodes.push(RiccatiNodeCotangentV1 {
            node_index: index as u16,
            evidence_digest: node.evidence_digest,
            value: node.value,
            terminal: node.selected_catalog_index.is_none(),
            cotangent: lambda,
        });
        let Some(action_index) = node.selected_catalog_index else {
            continue;
        };
        if !node.strict_first_action {
            return Err(Failure::AmbiguousPolicy {
                node_index: index as u16,
            });
        }
        let row = selected_rows[index].ok_or(Failure::Binding)?;
        if row.request.context.continuation_digest != graph_digest
            || row.receipt.service.children.len() != row.request.continuations.len()
        {
            return Err(Failure::Binding);
        }
        let strict_gap_q32 = other_upper[index]
            .map(|upper| {
                let gap = row
                    .receipt
                    .numeric
                    .value
                    .lower
                    .raw()
                    .checked_sub(upper.raw())
                    .ok_or(Failure::Arithmetic)?;
                if gap <= 0 {
                    return Err(Failure::Binding);
                }
                Ok(FixedQ32::from_raw(gap))
            })
            .transpose()?;
        let total = row.receipt.numeric.sample_count;
        counter
            .charge(1024 + 512 * row.request.continuations.len() as u64)
            .map_err(Failure::Work)?;
        output.charged_work_units = counter.spent() - initial;
        let (a, b) = bounds::derivatives(
            row.receipt.numeric.mean_interval,
            row.receipt.numeric.exp_lower_q48,
            row.receipt.numeric.exp_upper_q48,
        )?;
        let mean = bounds::product(lambda, a)?;
        let log_exponent = bounds::product(lambda, b)?;
        output.rows.push(RiccatiRowCotangentV1 {
            node_index: index as u16,
            action_index,
            evidence_digest: row.receipt.numeric.evidence_digest,
            strict_gap_q32,
            exponent_numerator_q38: row.receipt.numeric.exponent_numerator_q38,
            mean_value: row.receipt.numeric.mean_interval,
            mean,
            log_exponent,
            probabilities: Vec::with_capacity(row.request.continuations.len()),
        });
        for (atom_index, (continuation, atom)) in row
            .request
            .continuations
            .iter()
            .zip(&row.receipt.service.children)
            .enumerate()
        {
            let child = *by_evidence
                .get(&continuation.evidence_digest)
                .ok_or(Failure::Binding)?;
            if child <= index
                || continuation.value != primal.nodes[child].as_ref().ok_or(Failure::Binding)?.value
            {
                return Err(Failure::Binding);
            }
            let child_value = bounds::interval(
                i128::from(continuation.value.lower.raw()),
                i128::from(continuation.value.upper.raw()),
            )?;
            let law = bounds::product(mean, child_value)?;
            let incoming = bounds::probability(mean, atom.count, total)?;
            adjoints[child] = bounds::add(adjoints[child], incoming)?;
            output
                .rows
                .last_mut()
                .ok_or(Failure::Binding)?
                .probabilities
                .push(RiccatiProbabilityCotangentV1 {
                    atom_index: atom_index as u16,
                    atom_digest: atom.atom_digest,
                    child_node_index: child as u16,
                    count: atom.count,
                    sample_count: total,
                    cotangent: law,
                });
        }
    }
    counter.checkpoint().map_err(Failure::Work)?;
    #[cfg(test)]
    unwind_tests::after_checkpoint();
    Ok(())
}

#[cfg(test)]
#[path = "riccati_graph_credit_unwind_tests.rs"]
mod unwind_tests;
