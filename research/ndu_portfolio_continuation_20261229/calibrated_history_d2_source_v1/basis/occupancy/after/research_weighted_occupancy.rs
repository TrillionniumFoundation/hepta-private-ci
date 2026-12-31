//! Exact D=2 occupancy-weighted path-TV bound for a declared finite model.
//! Calibration and Cell ownership remain external obligations; no dispatch occurs.
use std::error::Error;
use std::fmt;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use crate::ResearchMomentTaskV1;
use crate::StochasticFiniteNduErrorV1;
use crate::WorkControlError;
use crate::WorkControlV1;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum ResearchOccupancyRadiusV1 {
    Known(u64),
    Unknown,
}

/// Fixed arrays use canonical zero padding outside the declared dimensions.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct ResearchOccupancyModelV1 {
    dimensions: [u8; 2],
    bits: [u8; 2],
    initial: [u64; 4],
    joint: [[[u64; 4]; 4]; 4],
}
impl ResearchOccupancyModelV1 {
    /// dimensions=[latent states, visible observations], bits=[q,s].
    /// joint[i][j][y] is the first-stage joint next-state/observation mass.
    pub fn new(
        dimensions: [u8; 2],
        bits: [u8; 2],
        initial: [u64; 4],
        joint: [[[u64; 4]; 4]; 4],
    ) -> Self {
        Self { dimensions, bits, initial, joint }
    }
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct ResearchOccupancyRadiiV1 {
    initial: ResearchOccupancyRadiusV1,
    first: [ResearchOccupancyRadiusV1; 4],
    second: [[ResearchOccupancyRadiusV1; 4]; 4],
}
impl ResearchOccupancyRadiiV1 {
    /// Initial-law d; first[i]; second[j][y]. Inactive entries must be Known(0).
    pub fn new(
        initial: ResearchOccupancyRadiusV1,
        first: [ResearchOccupancyRadiusV1; 4],
        second: [[ResearchOccupancyRadiusV1; 4]; 4],
    ) -> Self {
        Self { initial, first, second }
    }
}

/// A complete deterministic policy on the task's visible history tree.
/// The second table indexes FIRST ACTION and VISIBLE OBSERVATION, never latent state.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct ResearchOccupancyPolicyV1 {
    first: u8,
    second: [[u8; 4]; 4],
}
impl ResearchOccupancyPolicyV1 {
    pub fn new(first: u8, second_by_action_and_observation: [[u8; 4]; 4]) -> Self {
        Self { first, second: second_by_action_and_observation }
    }
}

/// Declared identities, not authenticated calibration or owner evidence.
/// Clock digests must name epoch, units and the physical/decision mapping.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct ResearchOccupancyBindingsV1 {
    cell: [Digest32; 2],
    encoder: Digest32,
    models: [Digest32; 2],
    joint_outcomes: Digest32,
    calibration: (Digest32, u64),
    clocks: [Digest32; 2],
    at: [u64; 2],
}
impl ResearchOccupancyBindingsV1 {
    /// cell=[scope,frontier], models=[first,second], calibration=[lineage,revision],
    /// clocks and at use [physical,decision] order. All digest slots are required.
    pub fn new(
        cell: [Digest32; 2],
        encoder: Digest32,
        models: [Digest32; 2],
        joint_outcomes: Digest32,
        calibration: (Digest32, u64),
        clocks: [Digest32; 2],
        at: [u64; 2],
    ) -> Self {
        Self { cell, encoder, models, joint_outcomes, calibration, clocks, at }
    }
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct ResearchOccupancyScopeV1 {
    task: Digest32,
    policy: Digest32,
    model: Digest32,
    bindings: ResearchOccupancyBindingsV1,
    digest: Digest32,
}
impl ResearchOccupancyScopeV1 {
    pub fn identity(&self) -> Digest32 { self.digest }
    pub fn task_identity(&self) -> Digest32 { self.task }
    pub fn policy_identity(&self) -> Digest32 { self.policy }
    pub fn model_input_identity(&self) -> Digest32 { self.model }
    pub fn bindings(&self) -> &ResearchOccupancyBindingsV1 { &self.bindings }
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct ResearchOccupancyRequestV1 {
    scope: ResearchOccupancyScopeV1,
    policy: ResearchOccupancyPolicyV1,
    model: ResearchOccupancyModelV1,
    radii: ResearchOccupancyRadiiV1,
}
impl ResearchOccupancyRequestV1 {
    pub fn new(
        scope: ResearchOccupancyScopeV1,
        policy: ResearchOccupancyPolicyV1,
        model: ResearchOccupancyModelV1,
        radii: ResearchOccupancyRadiiV1,
    ) -> Self {
        Self { scope, policy, model, radii }
    }
}

/// Exact rational bound conditional on the declared simultaneous radius event.
/// The numerator is already min(Z,Q^2 R); no NDU solve or floating conversion occurs.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct ResearchOccupancyResultV1 {
    scope: ResearchOccupancyScopeV1,
    input_digest: Digest32,
    numerator: u64,
    denominator: u64,
    raw_z: u64,
    unknown_mask: u32,
    arithmetic: [u64; 2],
    completed_operations: u64,
}
impl ResearchOccupancyResultV1 {
    pub fn scope(&self) -> &ResearchOccupancyScopeV1 { &self.scope }
    pub fn input_identity(&self) -> Digest32 { self.input_digest }
    pub fn ratio(&self) -> [u64; 2] { [self.numerator, self.denominator] }
    pub fn unclipped_numerator(&self) -> u64 { self.raw_z }
    /// bit 0: d; bits 1+i: first[i]; bits 5+4*j+y: second[j][y].
    pub fn unknown_mask(&self) -> u32 { self.unknown_mask }
    /// [multiplications, additions] for Z ONLY; validation and hashing are additional.
    pub fn contraction_operations(&self) -> [u64; 2] { self.arithmetic }
    pub fn completed_operations(&self) -> u64 { self.completed_operations }
    pub fn authority(&self) -> AuthorityPosture { AuthorityPosture::DENY_ALL }
    pub fn owner_dispatch_verified(&self) -> bool { false }
    pub fn method(&self) -> &'static str { "hepta.occupancy.d2.exact-u64.v1" }
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum ResearchOccupancyErrorV1 {
    InvalidInput(&'static str),
    BindingMismatch,
    VisibleLawMismatch,
    Arithmetic,
    Moment(StochasticFiniteNduErrorV1),
    WorkControl(WorkControlError),
}
impl fmt::Display for ResearchOccupancyErrorV1 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}
impl Error for ResearchOccupancyErrorV1 {}
type E = ResearchOccupancyErrorV1;

fn charge(control: &WorkControlV1, completed: &mut u64) -> Result<(), E> {
    *completed = completed.checked_add(1).ok_or(E::Arithmetic)?;
    control.checkpoint(*completed).map_err(E::WorkControl)
}

/// Bind a task, complete visible policy, exact model input and external identities.
/// Preparing this identity is a separate bounded call; it grants no authority.
pub fn bind_research_occupancy_scope_controlled_v1(
    task: &ResearchMomentTaskV1,
    policy: &ResearchOccupancyPolicyV1,
    model: &ResearchOccupancyModelV1,
    bindings: ResearchOccupancyBindingsV1,
    control: &WorkControlV1,
) -> Result<ResearchOccupancyScopeV1, E> {
    binding::bind(task, policy, model, bindings, control, &mut 0)
}

/// Revalidates the entire task and the caller's exact expected scope before arithmetic.
/// Failure returns no result and mutates no caller-owned state.
pub fn evaluate_research_occupancy_controlled_v1(
    task: &ResearchMomentTaskV1,
    request: &ResearchOccupancyRequestV1,
    expected: &ResearchOccupancyScopeV1,
    control: &WorkControlV1,
) -> Result<ResearchOccupancyResultV1, E> {
    let mut completed = 0;
    charge(control, &mut completed)?;
    if request.scope != *expected {
        return Err(E::BindingMismatch);
    }
    let scope = binding::bind(
        task, &request.policy, &request.model, request.scope.bindings, control, &mut completed,
    )?;
    if scope != request.scope {
        return Err(E::BindingMismatch);
    }
    let (values, unknown_mask, input_digest) = core::radii(request, control, &mut completed)?;
    let (raw_z, denominator, arithmetic) =
        core::contract(&request.model, values, control, &mut completed)?;
    charge(control, &mut completed)?;
    Ok(ResearchOccupancyResultV1 {
        scope, input_digest, numerator: raw_z.min(denominator), denominator,
        raw_z, unknown_mask, arithmetic, completed_operations: completed,
    })
}

#[path = "research_weighted_occupancy_core.rs"]
mod core;
#[path = "research_weighted_occupancy_binding.rs"]
mod binding;
#[cfg(test)]
#[path = "research_weighted_occupancy_tests.rs"]
mod tests;
