//! Separate bounded dense mask and request; never an old scalar CellUpdate request.
use crate::CellExecutionError as E;
use crate::CellHeadV1;
use crate::CellScopeV1;
use crate::CellUpdateBudgetV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct CellHeadDualActionMaskV1 {
    input_width: u16,
    action_width: u8,
}
impl CellHeadDualActionMaskV1 {
    pub fn for_head(head: &CellHeadV1) -> Result<Self, E> {
        Self::from_shape(head.input_width(), head.action_width())
    }
    pub(crate) fn from_shape(input: usize, actions: usize) -> Result<Self, E> {
        if !(1..=4096).contains(&input) || !(1..=16).contains(&actions) {
            return Err(E::InvalidInput);
        }
        Ok(Self {
            input_width: input as u16,
            action_width: actions as u8,
        })
    }
    pub fn input_width(self) -> usize {
        usize::from(self.input_width)
    }
    pub fn action_width(self) -> usize {
        usize::from(self.action_width)
    }
    /// Row-major weights then that row's bias; at most 16*(4096+1) scalars.
    pub fn scalar_count(self) -> u32 {
        u32::from(self.action_width) * (u32::from(self.input_width) + 1)
    }
    pub fn digest(self) -> Digest32 {
        Digest32::of_parts(&[
            b"hepta.cell.dual-action-only.dense-mask.v1",
            &self.input_width.to_be_bytes(),
            &[self.action_width],
        ])
    }
}

/// Constructed by the new learner; public descriptions issue no authority.
/// No conversion into the <=1024 scalar CellUpdateRequestV1 exists.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellHeadDualUpdateRequestV1 {
    pub(crate) proposal_id: StableId,
    pub(crate) objective_profile: String,
    pub(crate) scope: CellScopeV1,
    pub(crate) base_binding_digest: Digest32,
    pub(crate) source_frontier: Digest32,
    pub(crate) dataset_digest: Digest32,
    pub(crate) dataset_bytes: u64,
    pub(crate) credit_profile_digest: Digest32,
    pub(crate) action_mask: CellHeadDualActionMaskV1,
    pub(crate) from_generation: Generation,
    pub(crate) candidate_generation: Generation,
    pub(crate) budget: CellUpdateBudgetV1,
}
impl CellHeadDualUpdateRequestV1 {
    pub fn objective_profile(&self) -> &str {
        &self.objective_profile
    }
    pub fn proposal_id(&self) -> &StableId {
        &self.proposal_id
    }
    pub fn scope(&self) -> &CellScopeV1 {
        &self.scope
    }
    pub fn base_binding_digest(&self) -> Digest32 {
        self.base_binding_digest
    }
    pub fn source_frontier(&self) -> Digest32 {
        self.source_frontier
    }
    pub fn dataset_digest(&self) -> Digest32 {
        self.dataset_digest
    }
    pub fn dataset_bytes(&self) -> u64 {
        self.dataset_bytes
    }
    pub fn credit_profile_digest(&self) -> Digest32 {
        self.credit_profile_digest
    }
    pub fn action_mask(&self) -> CellHeadDualActionMaskV1 {
        self.action_mask
    }
    pub fn from_generation(&self) -> Generation {
        self.from_generation
    }
    pub fn candidate_generation(&self) -> Generation {
        self.candidate_generation
    }
    pub fn budget(&self) -> &CellUpdateBudgetV1 {
        &self.budget
    }
    pub fn digest(&self) -> Result<Digest32, E> {
        Ok(Digest32::of_bytes(&encode(self)?))
    }
}
pub(crate) fn encode(r: &CellHeadDualUpdateRequestV1) -> Result<Vec<u8>, E> {
    if ![
        crate::CELL_HEAD_DUAL_ACTION_ONLY_RIDGE_PROFILE_V1,
        crate::CELL_HEAD_GATED_MARGIN_PROGRAM_PROFILE_V1,
    ]
    .contains(&r.objective_profile.as_str())
        || r.scope.principal_digest.is_zero()
        || [
            r.base_binding_digest,
            r.source_frontier,
            r.dataset_digest,
            r.credit_profile_digest,
        ]
        .into_iter()
        .any(Digest32::is_zero)
        || r.dataset_bytes == 0
        || r.dataset_bytes > 1_048_576
        || r.from_generation.get().checked_add(1) != Some(r.candidate_generation.get())
        || r.budget.maximum_dataset_bytes < r.dataset_bytes
        || r.budget.maximum_steps == 0
        || r.budget.maximum_working_bytes == 0
        || r.budget.maximum_elapsed_micros == 0
    {
        return Err(E::InvalidInput);
    }
    super::material::encode(
        &(
            "hepta.cell.dual-action-only.update-request.v1",
            &r.objective_profile,
            [
                r.proposal_id.as_str(),
                r.scope.agent_id.as_str(),
                r.scope.cell_id.as_str(),
                r.scope.run_id.as_str(),
            ],
            [
                r.scope.principal_digest.into_array(),
                r.base_binding_digest.into_array(),
                r.source_frontier.into_array(),
                r.dataset_digest.into_array(),
                r.credit_profile_digest.into_array(),
                r.action_mask.digest().into_array(),
            ],
            [
                r.dataset_bytes,
                r.from_generation.get(),
                r.candidate_generation.get(),
                r.budget.maximum_dataset_bytes,
                r.budget.maximum_steps,
                r.budget.maximum_elapsed_micros,
                r.budget.maximum_working_bytes,
            ],
            [
                r.action_mask.input_width() as u64,
                r.action_mask.action_width() as u64,
            ],
        ),
        8192,
    )
}

pub(crate) fn decode(bytes: &[u8]) -> Result<CellHeadDualUpdateRequestV1, E> {
    if bytes.is_empty() || bytes.len() > 8192 {
        return Err(E::CapacityExceeded);
    }
    type Wire = (
        String,
        String,
        [String; 4],
        [[u8; 32]; 6],
        [u64; 7],
        [u64; 2],
    );
    let (domain, objective, ids, hashes, numbers, shape): Wire =
        serde_json::from_slice(bytes).map_err(|_| E::InvalidInput)?;
    if domain != "hepta.cell.dual-action-only.update-request.v1"
        || ![
            crate::CELL_HEAD_DUAL_ACTION_ONLY_RIDGE_PROFILE_V1,
            crate::CELL_HEAD_GATED_MARGIN_PROGRAM_PROFILE_V1,
        ]
        .contains(&objective.as_str())
    {
        return Err(E::InvalidInput);
    }
    let [proposal, agent, cell, run] = ids;
    let [principal, base, frontier, dataset, credit, mask] = hashes.map(Digest32::from_array);
    let [
        dataset_bytes,
        from,
        next,
        maximum_dataset_bytes,
        maximum_steps,
        maximum_elapsed_micros,
        maximum_working_bytes,
    ] = numbers;
    let id = |s| StableId::new(s).map_err(|_| E::InvalidInput);
    let generation = |g| Generation::new(g).map_err(|_| E::InvalidInput);
    let action_mask = CellHeadDualActionMaskV1::from_shape(
        usize::try_from(shape[0]).map_err(|_| E::InvalidInput)?,
        usize::try_from(shape[1]).map_err(|_| E::InvalidInput)?,
    )?;
    if action_mask.digest() != mask {
        return Err(E::InvalidInput);
    }
    let request = CellHeadDualUpdateRequestV1 {
        proposal_id: id(proposal)?,
        objective_profile: objective,
        scope: CellScopeV1 {
            agent_id: id(agent)?,
            cell_id: id(cell)?,
            run_id: id(run)?,
            principal_digest: principal,
        },
        base_binding_digest: base,
        source_frontier: frontier,
        dataset_digest: dataset,
        dataset_bytes,
        credit_profile_digest: credit,
        action_mask,
        from_generation: generation(from)?,
        candidate_generation: generation(next)?,
        budget: CellUpdateBudgetV1 {
            maximum_dataset_bytes,
            maximum_steps,
            maximum_elapsed_micros,
            maximum_working_bytes,
        },
    };
    if encode(&request)? != bytes {
        return Err(E::InvalidInput);
    }
    Ok(request)
}
