//! A bounded root15 tree executes its own predicates before consuming one carry.
use crate::HcsnQviAllBoundaryActionV2;
use crate::HcsnQviAllBoundaryControlModelV2;
use crate::HcsnQviBoundaryOutputErrorV2;
use crate::HcsnQviBoundaryPairedOutputV2;
use crate::HcsnQviObservedImageV1;
use crate::HcsnQviPrepared400BindingV1;
use crate::HcsnQviRoot15TreeNodeV1;
use crate::HcsnQviRoot15TreeV1;
use crate::HcsnQviTree400CallLedgerV1;
use crate::hcsn_qvi;
use crate::hcsn_qvi_boundary_output::BoundaryCursor;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;

pub const HCSN_QVI_TREE400_BUDGET_V1: usize = 39;
pub const HCSN_QVI_TREE400_PROFILE_V1: &str =
    "hepta.hcsn.qvi.tree400.v1.same-carry.root15.rust-finite-le.actual-tests.cap39";
const ROUTES: [&[u8]; 7] = [&[], &[1], &[2], &[1, 1], &[1, 2], &[2, 1], &[2, 2]];

#[cfg(test)]
std::thread_local! {
    static PREDICATE_CALLS: std::cell::Cell<usize> = const { std::cell::Cell::new(0) };
}

fn finite_le(left: f64, right: f64) -> bool {
    #[cfg(test)]
    PREDICATE_CALLS.with(|calls| calls.set(calls.get() + 1));
    left <= right
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct HcsnQviTree400BindingV1 {
    pub prepared: HcsnQviPrepared400BindingV1,
    pub tree_digest: Digest32,
}

/// Post-execution transcript only: no method accepts a caller-built path.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct HcsnQviTree400PredicateV1 {
    pub node_index: usize,
    pub feature: u8,
    pub observed_bits: u64,
    pub threshold_bits: u64,
    /// Rust backend: 1 means finite <=, 0 means finite >. No HIA call is made.
    pub comparison_code: u32,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum HcsnQviTree400ErrorV1 {
    Binding,
    RandomVariate,
    NonFiniteFeature,
    Invariant,
    Output(HcsnQviBoundaryOutputErrorV2),
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct HcsnQviTree400FailureV1 {
    pub reason: HcsnQviTree400ErrorV1,
    pub calls: HcsnQviTree400CallLedgerV1,
    /// State commits and successful kernel calls are different quantities.
    pub committed_ticks: usize,
    pub path: Vec<HcsnQviTree400PredicateV1>,
}
impl std::fmt::Display for HcsnQviTree400FailureV1 {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        write!(
            f,
            "tree400 rejected: {:?}; calls={:?}",
            self.reason, self.calls
        )
    }
}
impl std::error::Error for HcsnQviTree400FailureV1 {}

/// No Clone, mutable state access, state replacement or public decision token.
#[must_use]
pub struct HcsnQviTree400V1<'model, 'tree> {
    owner: &'model HcsnQviAllBoundaryControlModelV2,
    tree: &'tree HcsnQviRoot15TreeV1,
    cursor: BoundaryCursor<'model>,
    binding: HcsnQviTree400BindingV1,
    root_features: [f64; 15],
    calls: HcsnQviTree400CallLedgerV1,
}

#[derive(Clone, Debug)]
pub struct HcsnQviTree400ExecutionV1 {
    pub binding: HcsnQviTree400BindingV1,
    pub root_features: [f64; 15],
    pub initial_state: hcsn_qvi::State,
    pub output: HcsnQviBoundaryPairedOutputV2,
    pub leaf_index: usize,
    pub route_index: u8,
    pub route: Vec<HcsnQviAllBoundaryActionV2>,
    pub path: Vec<HcsnQviTree400PredicateV1>,
    pub calls: HcsnQviTree400CallLedgerV1,
    pub token: u8,
    pub charged_units: usize,
    pub remaining_units: usize,
    pub authority: AuthorityPosture,
}

fn failure(
    reason: HcsnQviTree400ErrorV1,
    calls: HcsnQviTree400CallLedgerV1,
    committed_ticks: usize,
    path: Vec<HcsnQviTree400PredicateV1>,
) -> HcsnQviTree400FailureV1 {
    HcsnQviTree400FailureV1 {
        reason,
        calls,
        committed_ticks,
        path,
    }
}

impl HcsnQviAllBoundaryControlModelV2 {
    /// The immutable tree has already passed complete structural admission.
    /// Model binding is checked before initialization or any tree predicate.
    pub fn prepare_tree400<'model, 'tree>(
        &'model self,
        input: &HcsnQviObservedImageV1,
        tree: &'tree HcsnQviRoot15TreeV1,
    ) -> Result<HcsnQviTree400V1<'model, 'tree>, HcsnQviTree400FailureV1> {
        let mut calls = HcsnQviTree400CallLedgerV1::default();
        if tree.parameters().control_digest != self.digest()
            || tree.parameters().model_binding != self.parameters().binding
        {
            return Err(failure(
                HcsnQviTree400ErrorV1::Binding,
                calls,
                0,
                Vec::new(),
            ));
        }
        let cursor = self
            .output_model()
            .start_cursor_accounted(input, &mut calls)
            .map_err(|error| failure(HcsnQviTree400ErrorV1::Output(error), calls, 0, Vec::new()))?;
        let mut root_features = [0.0; 15];
        root_features[..8].copy_from_slice(&cursor.readout());
        root_features[8..13].copy_from_slice(&cursor.encoded());
        root_features[14] = 37.0 / 38.0;
        if root_features.iter().any(|value| !value.is_finite()) {
            return Err(failure(
                HcsnQviTree400ErrorV1::NonFiniteFeature,
                calls,
                0,
                Vec::new(),
            ));
        }
        let binding = HcsnQviTree400BindingV1 {
            prepared: HcsnQviPrepared400BindingV1 {
                control_digest: self.digest(),
                model_binding: self.parameters().binding,
                source_digest: input.source_digest,
                input_digest: cursor.input_digest(),
            },
            tree_digest: tree.digest(),
        };
        Ok(HcsnQviTree400V1 {
            owner: self,
            tree,
            cursor,
            binding,
            root_features,
            calls,
        })
    }
}

impl HcsnQviTree400V1<'_, '_> {
    pub fn binding(&self) -> HcsnQviTree400BindingV1 {
        self.binding
    }
    pub fn root_features(&self) -> &[f64; 15] {
        &self.root_features
    }

    /// The route and its predicate count are computed here, never supplied.
    /// Invalid uniforms consume an initialized owner but execute no new work.
    pub fn finish(
        self,
        token_uniform: f64,
    ) -> Result<HcsnQviTree400ExecutionV1, HcsnQviTree400FailureV1> {
        let Self {
            owner,
            tree,
            mut cursor,
            binding,
            root_features,
            mut calls,
        } = self;
        if !token_uniform.is_finite() || !(0.0..1.0).contains(&token_uniform) {
            return Err(failure(
                HcsnQviTree400ErrorV1::RandomVariate,
                calls,
                0,
                Vec::new(),
            ));
        }
        let mut index = 0;
        let mut path = Vec::new();
        let route_index = loop {
            match &tree.parameters().nodes[index] {
                HcsnQviRoot15TreeNodeV1::Leaf { route_index } => break *route_index,
                HcsnQviRoot15TreeNodeV1::Test {
                    feature,
                    threshold_bits,
                    left,
                    right,
                } => {
                    if path.len() >= 4 {
                        return Err(failure(HcsnQviTree400ErrorV1::Invariant, calls, 0, path));
                    }
                    let observed = root_features[usize::from(*feature)];
                    let threshold = f64::from_bits(*threshold_bits);
                    if !observed.is_finite() || !threshold.is_finite() {
                        return Err(failure(
                            HcsnQviTree400ErrorV1::NonFiniteFeature,
                            calls,
                            0,
                            path,
                        ));
                    }
                    calls.predicates.attempted += 1;
                    let go_left = finite_le(observed, threshold);
                    calls.predicates.completed += 1;
                    path.push(HcsnQviTree400PredicateV1 {
                        node_index: index,
                        feature: *feature,
                        observed_bits: observed.to_bits(),
                        threshold_bits: *threshold_bits,
                        comparison_code: u32::from(go_left),
                    });
                    index = if go_left { *left } else { *right };
                }
            }
        };
        let initial_state = cursor.state().clone();
        let encoded = cursor.encoded();
        let mut route = Vec::new();
        for code in ROUTES[usize::from(route_index)] {
            let driver = std::array::from_fn(|j| {
                encoded[j] + 0.25 * owner.parameters().driver_raw[usize::from(*code - 1)][j].tanh()
            });
            if let Err(error) = cursor.advance_accounted(cursor.depth() + 16, driver, &mut calls) {
                return Err(failure(
                    HcsnQviTree400ErrorV1::Output(error),
                    calls,
                    cursor.depth(),
                    path,
                ));
            }
            route.push(if *code == 1 {
                HcsnQviAllBoundaryActionV2::A
            } else {
                HcsnQviAllBoundaryActionV2::B
            });
        }
        let committed_ticks = cursor.depth();
        let output = cursor.finish_accounted(&mut calls).map_err(|error| {
            failure(
                HcsnQviTree400ErrorV1::Output(error),
                calls,
                committed_ticks,
                path.clone(),
            )
        })?;
        let token = output.sample_token(token_uniform).map_err(|error| {
            failure(
                HcsnQviTree400ErrorV1::Output(error),
                calls,
                committed_ticks,
                path.clone(),
            )
        })?;
        let charged_units = calls.attempted_units();
        if charged_units != 3 + committed_ticks + path.len()
            || charged_units != calls.completed_units()
            || charged_units > HCSN_QVI_TREE400_BUDGET_V1
        {
            return Err(failure(
                HcsnQviTree400ErrorV1::Invariant,
                calls,
                committed_ticks,
                path,
            ));
        }
        Ok(HcsnQviTree400ExecutionV1 {
            binding,
            root_features,
            initial_state,
            output,
            leaf_index: index,
            route_index,
            route,
            path,
            calls,
            token,
            charged_units,
            remaining_units: HCSN_QVI_TREE400_BUDGET_V1 - charged_units,
            authority: AuthorityPosture::DENY_ALL,
        })
    }
}

#[cfg(test)]
#[path = "hcsn_qvi_tree400_tests.rs"]
mod tests;
