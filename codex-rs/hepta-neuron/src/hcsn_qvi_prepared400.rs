//! One input preparation, an immutable root view, and a consuming complete route.
use crate::HcsnQviAllBoundaryActionV2;
use crate::HcsnQviAllBoundaryControlBindingV2;
use crate::HcsnQviAllBoundaryControlModelV2;
use crate::HcsnQviBoundaryOutputErrorV2;
use crate::HcsnQviBoundaryPairedOutputV2;
use crate::HcsnQviObservedImageV1;
use crate::hcsn_qvi;
use crate::hcsn_qvi_boundary_output::BoundaryCursor;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;

pub const HCSN_QVI_PREPARED400_BUDGET_V1: usize = 39;
pub const HCSN_QVI_PREPARED400_MAX_ROOT_TESTS_V1: usize = 4;
pub const HCSN_QVI_PREPARED400_PROFILE_V1: &str =
    "hepta.hcsn.qvi.prepared400.v1.same-carry.root15.AB16.caller-declared-tests.cap39";

/// Exact content and provenance binding of the captured model and observed input.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct HcsnQviPrepared400BindingV1 {
    pub control_digest: Digest32,
    pub model_binding: HcsnQviAllBoundaryControlBindingV2,
    pub source_digest: Digest32,
    pub input_digest: Digest32,
}

/// A complete refinement route: empty means Emit, and only codes 1=A, 2=B occur.
/// `caller_declared_root_tests` is accounting input, not an execution attestation.
#[derive(Clone, Debug)]
pub struct HcsnQviPrepared400RequestV1 {
    pub expected: HcsnQviPrepared400BindingV1,
    pub route_codes: Vec<u8>,
    pub caller_declared_root_tests: usize,
    pub token_uniform: f64,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum HcsnQviPrepared400ErrorV1 {
    Binding,
    Route,
    Budget,
    RandomVariate,
    Output(HcsnQviBoundaryOutputErrorV2),
}

impl std::fmt::Display for HcsnQviPrepared400ErrorV1 {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        write!(f, "Prepared400 rejected: {self:?}")
    }
}

impl std::error::Error for HcsnQviPrepared400ErrorV1 {}

impl From<HcsnQviBoundaryOutputErrorV2> for HcsnQviPrepared400ErrorV1 {
    fn from(value: HcsnQviBoundaryOutputErrorV2) -> Self {
        Self::Output(value)
    }
}

/// Affine owner of one actual full-law state, tied to an immutable model borrow.
/// There is no clone, mutable state access, state replacement, or second finish.
#[must_use]
pub struct HcsnQviPrepared400V1<'model> {
    owner: &'model HcsnQviAllBoundaryControlModelV2,
    cursor: BoundaryCursor<'model>,
    binding: HcsnQviPrepared400BindingV1,
    root_features: [f64; 15],
}

/// Output under the separate cap39 accounting profile; old cap38 APIs are intact.
#[derive(Clone, Debug)]
pub struct HcsnQviPrepared400ExecutionV1 {
    pub binding: HcsnQviPrepared400BindingV1,
    pub initial_state: hcsn_qvi::State,
    pub output: HcsnQviBoundaryPairedOutputV2,
    pub route: Vec<HcsnQviAllBoundaryActionV2>,
    pub token: u8,
    pub caller_declared_root_tests: usize,
    pub initialization_calls: usize,
    pub paired_head_calls: usize,
    pub legacy_actor_calls: usize,
    pub linear_critic_calls: usize,
    pub charged_units: usize,
    pub remaining_units: usize,
    pub authority: AuthorityPosture,
}

impl HcsnQviAllBoundaryControlModelV2 {
    /// Validate observed pixels, encode them, and initialize the full law once.
    /// The last two root features remain the trained constants 0 and 37/38;
    /// they are not the cap39 execution ledger's remaining-budget coordinates.
    pub fn prepare_observed(
        &self,
        input: &HcsnQviObservedImageV1,
    ) -> Result<HcsnQviPrepared400V1<'_>, HcsnQviPrepared400ErrorV1> {
        let cursor = self.output_model().start_cursor(input)?;
        let mut root_features = [0.0; 15];
        root_features[..8].copy_from_slice(&cursor.readout());
        root_features[8..13].copy_from_slice(&cursor.encoded());
        root_features[14] = 37.0 / 38.0;
        let binding = HcsnQviPrepared400BindingV1 {
            control_digest: self.digest(),
            model_binding: self.parameters().binding,
            source_digest: input.source_digest,
            input_digest: cursor.input_digest(),
        };
        Ok(HcsnQviPrepared400V1 {
            owner: self,
            cursor,
            binding,
            root_features,
        })
    }
}

impl HcsnQviPrepared400V1<'_> {
    pub fn binding(&self) -> HcsnQviPrepared400BindingV1 {
        self.binding
    }

    /// Read-only root15 in the exact order used by the frozen fee-aware trees.
    pub fn root_features(&self) -> &[f64; 15] {
        &self.root_features
    }

    /// Consume this carry, checking the entire request before any tick or head.
    /// Preparation has already cost one unit. Rejection consumes the owner too.
    pub fn finish(
        self,
        request: &HcsnQviPrepared400RequestV1,
    ) -> Result<HcsnQviPrepared400ExecutionV1, HcsnQviPrepared400ErrorV1> {
        if request.expected != self.binding {
            return Err(HcsnQviPrepared400ErrorV1::Binding);
        }
        if request.route_codes.len() > 2
            || request
                .route_codes
                .iter()
                .any(|code| !matches!(*code, 1 | 2))
        {
            return Err(HcsnQviPrepared400ErrorV1::Route);
        }
        if request.caller_declared_root_tests > HCSN_QVI_PREPARED400_MAX_ROOT_TESTS_V1 {
            return Err(HcsnQviPrepared400ErrorV1::Budget);
        }
        if !request.token_uniform.is_finite() || !(0.0..1.0).contains(&request.token_uniform) {
            return Err(HcsnQviPrepared400ErrorV1::RandomVariate);
        }
        let charged_units = 3 + 16 * request.route_codes.len() + request.caller_declared_root_tests;
        if charged_units > HCSN_QVI_PREPARED400_BUDGET_V1 {
            return Err(HcsnQviPrepared400ErrorV1::Budget);
        }
        let Self {
            owner,
            mut cursor,
            binding,
            ..
        } = self;
        let initial_state = cursor.state().clone();
        let encoded = cursor.encoded();
        let mut route = Vec::with_capacity(request.route_codes.len());
        for code in &request.route_codes {
            let action = if *code == 1 {
                HcsnQviAllBoundaryActionV2::A
            } else {
                HcsnQviAllBoundaryActionV2::B
            };
            let driver_index = usize::from(*code - 1);
            let driver = std::array::from_fn(|j| {
                encoded[j] + 0.25 * owner.parameters().driver_raw[driver_index][j].tanh()
            });
            cursor.advance_to(cursor.depth() + 16, driver)?;
            route.push(action);
        }
        let output = cursor.finish()?;
        let token = output.sample_token(request.token_uniform)?;
        Ok(HcsnQviPrepared400ExecutionV1 {
            binding,
            initial_state,
            output,
            route,
            token,
            caller_declared_root_tests: request.caller_declared_root_tests,
            initialization_calls: 1,
            paired_head_calls: 1,
            legacy_actor_calls: 0,
            linear_critic_calls: 0,
            charged_units,
            remaining_units: HCSN_QVI_PREPARED400_BUDGET_V1 - charged_units,
            authority: AuthorityPosture::DENY_ALL,
        })
    }
}

#[cfg(test)]
#[path = "hcsn_qvi_prepared400_tests.rs"]
mod tests;
