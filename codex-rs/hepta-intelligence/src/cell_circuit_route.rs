//! Frozen numerical Cell routing. A decision contains an actual native head
//! evaluation, not caller-supplied logits. It grants no effect, publication,
//! currentness or topology authority. The host must durably record its route
//! before calling `evaluate_selected` and separately authorize any later effect.

use std::collections::BTreeSet;
use std::error::Error;
use std::fmt;

use codex_hepta_neuron::CellHeadError;
use codex_hepta_neuron::CellHeadOutputV1;
use codex_hepta_neuron::CellHeadV1;
use codex_hepta_neuron::MAX_CELL_HEAD_Q24_V1;
use codex_hepta_neuron::SharedFeatureBatchV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

/// One routed action and its immutable child. Explicit learned-stop mode
/// skips the stop output when assigning the child order.
#[derive(Clone, Debug)]
pub struct CellCircuitBranchV1 {
    pub edge_id: StableId,
    pub head: CellHeadV1,
}

/// A shared-encoder numerical composition. Schema digests are explicit contracts,
/// not a proof that independently trained latent spaces have equal semantics.
#[derive(Clone, Debug)]
pub struct CellCircuitRoutePolicyV1 {
    router: CellHeadV1,
    branches: Vec<CellCircuitBranchV1>,
    abstain_edge: StableId,
    learned_abstain_index: Option<usize>,
    minimum_margin_q24: i64,
    candidate_set_digest: Digest32,
    policy_digest: Digest32,
}

/// Only this module can construct a decision; public accessors are read-only.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellCircuitDecisionV1 {
    policy_digest: Digest32,
    request_id: StableId,
    input_digest: Digest32,
    feature_digest: Digest32,
    roster_digest: Digest32,
    selected: Option<usize>,
    selected_edge: StableId,
    learned_abstain: bool,
    router_output: CellHeadOutputV1,
    decision_digest: Digest32,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum CellCircuitRouteErrorV1 {
    EmptySchema,
    BranchCount,
    InvalidAbstainIndex,
    DuplicateIdentity,
    IncompatibleChild,
    InvalidMargin,
    DecisionBinding,
    Head(CellHeadError),
}

impl fmt::Display for CellCircuitRouteErrorV1 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}

impl Error for CellCircuitRouteErrorV1 {}

impl CellCircuitRoutePolicyV1 {
    pub fn new(
        router: CellHeadV1,
        branches: Vec<CellCircuitBranchV1>,
        abstain_edge: StableId,
        input_schema_digest: Digest32,
        output_schema_digest: Digest32,
        minimum_margin_q24: i64,
    ) -> Result<Self, CellCircuitRouteErrorV1> {
        if minimum_margin_q24 < 1 {
            return Err(CellCircuitRouteErrorV1::InvalidMargin);
        }
        Self::build(
            router,
            branches,
            abstain_edge,
            input_schema_digest,
            output_schema_digest,
            minimum_margin_q24,
        )
    }

    /// A complete router readout with one explicit learned stopping action.
    /// Branch order is action order with that output position removed. The
    /// stopping action has no child; uncertainty and margin rejection still
    /// select the same stop edge without being a learned-action decision.
    pub fn with_learned_abstain(
        router: CellHeadV1,
        branches: Vec<CellCircuitBranchV1>,
        abstain_edge: StableId,
        learned_abstain_index: usize,
        input_schema_digest: Digest32,
        output_schema_digest: Digest32,
        minimum_margin_q24: i64,
    ) -> Result<Self, CellCircuitRouteErrorV1> {
        if input_schema_digest.is_zero() || output_schema_digest.is_zero() {
            return Err(CellCircuitRouteErrorV1::EmptySchema);
        }
        if branches.is_empty() || branches.len() + 1 != router.action_width() {
            return Err(CellCircuitRouteErrorV1::BranchCount);
        }
        if learned_abstain_index >= router.action_width() {
            return Err(CellCircuitRouteErrorV1::InvalidAbstainIndex);
        }
        if !(1..=2 * MAX_CELL_HEAD_Q24_V1).contains(&minimum_margin_q24) {
            return Err(CellCircuitRouteErrorV1::InvalidMargin);
        }
        let mut edges = BTreeSet::from([abstain_edge.clone()]);
        let mut cells = BTreeSet::from([router.cell_id().clone()]);
        let mut candidates = b"hepta.cell-circuit.candidates.learned-abstain.v1\0".to_vec();
        candidates.extend_from_slice(&(router.action_width() as u64).to_be_bytes());
        candidates.extend_from_slice(&(learned_abstain_index as u64).to_be_bytes());
        for (child_index, branch) in branches.iter().enumerate() {
            if !edges.insert(branch.edge_id.clone()) || !cells.insert(branch.head.cell_id().clone())
            {
                return Err(CellCircuitRouteErrorV1::DuplicateIdentity);
            }
            if branch.head.encoder_digest() != router.encoder_digest()
                || branch.head.generation() != router.generation()
                || branch.head.input_width() != router.input_width()
                || branch.head.action_width() != branches[0].head.action_width()
            {
                return Err(CellCircuitRouteErrorV1::IncompatibleChild);
            }
            let action_index = child_index + usize::from(child_index >= learned_abstain_index);
            candidates.extend_from_slice(&(action_index as u64).to_be_bytes());
            append_id(&mut candidates, &branch.edge_id);
            candidates.extend_from_slice(branch.head.head_digest().as_array());
        }
        append_id(&mut candidates, &abstain_edge);
        let candidate_set_digest = Digest32::of_bytes(&candidates);
        let policy_digest = Digest32::of_parts(&[
            b"hepta.cell-circuit.route-policy.learned-abstain.v1\0",
            router.head_digest().as_array(),
            candidate_set_digest.as_array(),
            input_schema_digest.as_array(),
            output_schema_digest.as_array(),
            &minimum_margin_q24.to_be_bytes(),
        ]);
        Ok(Self {
            router,
            branches,
            abstain_edge,
            learned_abstain_index: Some(learned_abstain_index),
            minimum_margin_q24,
            candidate_set_digest,
            policy_digest,
        })
    }

    /// A utility router with a deterministic first-candidate tie break. Equal
    /// predicted utilities do not imply that both candidates have low utility.
    /// Candidate order must be frozen before evaluation. Native U abstention
    /// still stops dispatch; this rule grants no model or effect authority.
    pub fn greedy(
        router: CellHeadV1,
        branches: Vec<CellCircuitBranchV1>,
        abstain_edge: StableId,
        input_schema_digest: Digest32,
        output_schema_digest: Digest32,
    ) -> Result<Self, CellCircuitRouteErrorV1> {
        Self::build(
            router,
            branches,
            abstain_edge,
            input_schema_digest,
            output_schema_digest,
            /*minimum_margin_q24*/ 0,
        )
    }

    fn build(
        router: CellHeadV1,
        branches: Vec<CellCircuitBranchV1>,
        abstain_edge: StableId,
        input_schema_digest: Digest32,
        output_schema_digest: Digest32,
        minimum_margin_q24: i64,
    ) -> Result<Self, CellCircuitRouteErrorV1> {
        if input_schema_digest.is_zero() || output_schema_digest.is_zero() {
            return Err(CellCircuitRouteErrorV1::EmptySchema);
        }
        if branches.len() != router.action_width() || branches.is_empty() {
            return Err(CellCircuitRouteErrorV1::BranchCount);
        }
        if !(0..=2 * MAX_CELL_HEAD_Q24_V1).contains(&minimum_margin_q24) {
            return Err(CellCircuitRouteErrorV1::InvalidMargin);
        }
        let mut edges = BTreeSet::from([abstain_edge.clone()]);
        let mut cells = BTreeSet::from([router.cell_id().clone()]);
        let mut candidates = b"hepta.cell-circuit.candidates.v1\0".to_vec();
        for branch in &branches {
            if !edges.insert(branch.edge_id.clone()) || !cells.insert(branch.head.cell_id().clone())
            {
                return Err(CellCircuitRouteErrorV1::DuplicateIdentity);
            }
            if branch.head.encoder_digest() != router.encoder_digest()
                || branch.head.generation() != router.generation()
                || branch.head.input_width() != router.input_width()
                || branch.head.action_width() != branches[0].head.action_width()
            {
                return Err(CellCircuitRouteErrorV1::IncompatibleChild);
            }
            append_id(&mut candidates, &branch.edge_id);
            candidates.extend_from_slice(branch.head.head_digest().as_array());
        }
        append_id(&mut candidates, &abstain_edge);
        let candidate_set_digest = Digest32::of_bytes(&candidates);
        let policy_digest = Digest32::of_parts(&[
            b"hepta.cell-circuit.route-policy.v1\0",
            router.head_digest().as_array(),
            candidate_set_digest.as_array(),
            input_schema_digest.as_array(),
            output_schema_digest.as_array(),
            &minimum_margin_q24.to_be_bytes(),
        ]);
        Ok(Self {
            router,
            branches,
            abstain_edge,
            learned_abstain_index: None,
            minimum_margin_q24,
            candidate_set_digest,
            policy_digest,
        })
    }

    #[must_use]
    pub fn policy_digest(&self) -> Digest32 {
        self.policy_digest
    }

    #[must_use]
    pub fn candidate_set_digest(&self) -> Digest32 {
        self.candidate_set_digest
    }

    /// The complete route set, including abstention, for a frozen host graph.
    pub fn edge_ids(&self) -> impl Iterator<Item = &StableId> {
        self.branches
            .iter()
            .map(|branch| &branch.edge_id)
            .chain(std::iter::once(&self.abstain_edge))
    }

    /// Native Q24 router evaluation. Uncertainty or insufficient action margin
    /// selects abstention. The explicit greedy rule selects the first maximum.
    pub fn evaluate_route(
        &self,
        batch: &SharedFeatureBatchV1,
    ) -> Result<CellCircuitDecisionV1, CellCircuitRouteErrorV1> {
        let output = self
            .router
            .evaluate(batch)
            .map_err(CellCircuitRouteErrorV1::Head)?;
        let logits = &output.action_logits_q24;
        let winner = logits
            .iter()
            .enumerate()
            .max_by_key(|(index, score)| (**score, std::cmp::Reverse(*index)))
            .map(|(i, _)| i)
            .ok_or(CellCircuitRouteErrorV1::BranchCount)?;
        let winning_action = (!output.abstain
            && logits.iter().enumerate().all(|(i, score)| {
                i == winner || logits[winner] - score >= self.minimum_margin_q24
            }))
        .then_some(winner);
        let learned_abstain =
            winning_action.is_some() && winning_action == self.learned_abstain_index;
        let selected = winning_action.and_then(|action_index| match self.learned_abstain_index {
            Some(abstain_index) if action_index == abstain_index => None,
            Some(abstain_index) => Some(action_index - usize::from(action_index > abstain_index)),
            None => Some(action_index),
        });
        let selected_edge = selected.map_or_else(
            || self.abstain_edge.clone(),
            |i| self.branches[i].edge_id.clone(),
        );
        let roster_digest = batch_roster_digest(batch);
        let mut decision_bytes = b"hepta.cell-circuit.decision.v1\0".to_vec();
        decision_bytes.extend_from_slice(self.policy_digest.as_array());
        decision_bytes.extend_from_slice(output.action_digest.as_array());
        decision_bytes.extend_from_slice(roster_digest.as_array());
        append_id(&mut decision_bytes, batch.request_id());
        append_id(&mut decision_bytes, &selected_edge);
        let decision_digest = Digest32::of_bytes(&decision_bytes);
        Ok(CellCircuitDecisionV1 {
            policy_digest: self.policy_digest,
            request_id: batch.request_id().clone(),
            input_digest: batch.input_digest(),
            feature_digest: batch.feature_digest(),
            roster_digest,
            selected,
            selected_edge,
            learned_abstain,
            router_output: output,
            decision_digest,
        })
    }

    /// Evaluate exactly the selected child against the same immutable batch.
    /// This performs numerical inference only. The caller owns durable ordering
    /// and must not infer authorization from this method or its result.
    pub fn evaluate_selected(
        &self,
        decision: &CellCircuitDecisionV1,
        batch: &SharedFeatureBatchV1,
    ) -> Result<Option<CellHeadOutputV1>, CellCircuitRouteErrorV1> {
        if decision.policy_digest != self.policy_digest
            || decision.request_id != *batch.request_id()
            || decision.input_digest != batch.input_digest()
            || decision.feature_digest != batch.feature_digest()
            || decision.roster_digest != batch_roster_digest(batch)
            || batch.encoder_digest() != self.router.encoder_digest()
            || batch.generation() != self.router.generation()
        {
            return Err(CellCircuitRouteErrorV1::DecisionBinding);
        }
        decision
            .selected
            .map(|index| {
                self.branches[index]
                    .head
                    .evaluate(batch)
                    .map_err(CellCircuitRouteErrorV1::Head)
            })
            .transpose()
    }
}

impl CellCircuitDecisionV1 {
    #[must_use]
    pub fn policy_digest(&self) -> Digest32 {
        self.policy_digest
    }

    #[must_use]
    pub fn selected_edge(&self) -> &StableId {
        &self.selected_edge
    }

    /// True only when the explicit learned stop action wins the admitted
    /// margin. Native uncertainty or insufficient margin returns false.
    #[must_use]
    pub fn learned_abstain(&self) -> bool {
        self.learned_abstain
    }

    #[must_use]
    pub fn router_output(&self) -> &CellHeadOutputV1 {
        &self.router_output
    }

    #[must_use]
    pub fn decision_digest(&self) -> Digest32 {
        self.decision_digest
    }
}

fn append_id(bytes: &mut Vec<u8>, id: &StableId) {
    let raw = id.as_str().as_bytes();
    bytes.extend_from_slice(&(raw.len() as u64).to_be_bytes());
    bytes.extend_from_slice(raw);
}

fn batch_roster_digest(batch: &SharedFeatureBatchV1) -> Digest32 {
    let mut bytes = b"hepta.cell-circuit.batch-roster.v1\0".to_vec();
    for cell in batch.cell_ids() {
        append_id(&mut bytes, cell);
    }
    Digest32::of_bytes(&bytes)
}
