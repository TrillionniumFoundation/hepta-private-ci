//! Opt-in graph execution with a private episode counter and bound table tokens.
//! Reports from the legacy graph remain inspectable but never become admission.

use codex_hepta_bellman_operator::JointWorldModelV1;

#[path = "riccati_task_head_pullback.rs"]
mod task_head_pullback;
pub use task_head_pullback::RiccatiFeatureLayoutPullbackErrorV1;
pub use task_head_pullback::RiccatiFeatureLayoutPullbackProgressV1;
pub use task_head_pullback::RiccatiTaskHeadPullbackErrorV1;
pub use task_head_pullback::RiccatiTaskHeadPullbackProgressV1;

#[path = "riccati_affine_vjp.rs"]
mod affine_vjp;
pub use affine_vjp::ContinuousAffineBackendV1;
pub use affine_vjp::ContinuousAffineBindingV1;
pub use affine_vjp::ContinuousAffineDyadicQ56V1;
pub use affine_vjp::ContinuousAffineRowV1;
pub use affine_vjp::ContinuousAffineSeedV1;
pub use affine_vjp::ContinuousAffineVjpErrorV1;
pub use affine_vjp::ContinuousAffineVjpProgressV1;

#[path = "riccati_graph_credit.rs"]
mod credit;
pub use credit::RiccatiCotangentQ32V1;
pub use credit::RiccatiGraphCreditErrorV1;
pub use credit::RiccatiGraphCreditProgressV1;
pub use credit::RiccatiNodeCotangentV1;
pub use credit::RiccatiProbabilityCotangentV1;
pub use credit::RiccatiRowCotangentV1;

use super::RiccatiGraphErrorV1;
use super::RiccatiGraphProgressV1;
use super::RiccatiGraphSolutionV1;
use super::RiccatiGraphV1;
use super::solve;
use super::tables;
use crate::CountedPortfolioActionMapV1;
use crate::CountedPortfolioTableV1;
use crate::ModalityPortfolioSnapshotV1;
use crate::episode_work::EpisodeCounter;
use crate::episode_work::EpisodeWorkAccountV1;
use crate::episode_work::EpisodeWorkFailureV1;
use crate::episode_work_meter::EpisodeWorkMeter;

// Bounded shape-field walk before the legacy validator's measured copy/hash
// charge. This does not claim to price arbitrary caller-side graph construction.
const GRAPH_SHAPE_WORK: u64 = 64 * 4096 + 32 * 16_384;

/// A completed internal handoff, bound to the exact account that paid for it.
/// The original table is available only by immutable inspection. No public
/// constructor or conversion accepts a detached table or an alleged work total.
#[derive(Debug)]
pub struct EpisodeCountedPortfolioTableV1 {
    account: EpisodeWorkAccountV1,
    table: CountedPortfolioTableV1,
}

impl EpisodeCountedPortfolioTableV1 {
    pub fn table(&self) -> &CountedPortfolioTableV1 {
        &self.table
    }

    pub(crate) fn belongs_to(&self, account: &EpisodeWorkAccountV1) -> bool {
        self.account.same(account)
    }
}

/// One graph attempt. No Clone, mutable progress accessor, or report importer.
#[derive(Debug)]
pub struct EpisodeRiccatiGraphV1 {
    counter: EpisodeCounter,
    progress: RiccatiGraphProgressV1,
    solution: Option<RiccatiGraphSolutionV1>,
    handoff_error: Option<RiccatiGraphErrorV1>,
}

// A provider unwind fences the account even when the caller retains this handle.
struct SolveGuard {
    account: EpisodeWorkAccountV1,
    returned: bool,
}
impl Drop for SolveGuard {
    fn drop(&mut self) {
        if !self.returned {
            self.account
                .reject(EpisodeWorkFailureV1::Consumer("unwound graph solve"));
        }
    }
}

impl EpisodeRiccatiGraphV1 {
    pub fn new(account: &EpisodeWorkAccountV1) -> Result<Self, RiccatiGraphErrorV1> {
        let counter = account.counter().map_err(RiccatiGraphErrorV1::Episode)?;
        let progress = RiccatiGraphProgressV1::with_spent_work(counter.spent());
        Ok(Self {
            counter,
            progress,
            solution: None,
            handoff_error: None,
        })
    }

    pub fn progress(&self) -> &RiccatiGraphProgressV1 {
        &self.progress
    }

    pub fn solution(&self) -> Option<&RiccatiGraphSolutionV1> {
        self.solution.as_ref()
    }

    pub fn handoff_error(&self) -> Option<&RiccatiGraphErrorV1> {
        self.handoff_error.as_ref()
    }

    pub fn local_spent_units(&self) -> u64 {
        self.counter.spent()
    }

    pub fn solve(
        &mut self,
        model: &JointWorldModelV1,
        graph: &RiccatiGraphV1,
    ) -> Result<&RiccatiGraphSolutionV1, RiccatiGraphErrorV1> {
        self.solve_port(model, graph, None)
    }

    /// Same private episode counter; bridge work and the original numeric row
    /// share this meter. Returned observations alone never grant authority.
    pub fn solve_with_numeric_port(
        &mut self,
        model: &JointWorldModelV1,
        graph: &RiccatiGraphV1,
        port: &mut dyn crate::CountedRiccatiNumericPortV1,
    ) -> Result<&RiccatiGraphSolutionV1, RiccatiGraphErrorV1> {
        self.solve_port(model, graph, Some(port))
    }

    fn solve_port(
        &mut self,
        model: &JointWorldModelV1,
        graph: &RiccatiGraphV1,
        port: Option<&mut dyn crate::CountedRiccatiNumericPortV1>,
    ) -> Result<&RiccatiGraphSolutionV1, RiccatiGraphErrorV1> {
        let mut guard = SolveGuard {
            account: self.counter.account().clone(),
            returned: false,
        };
        let result = (|| {
            self.counter
                .charge(GRAPH_SHAPE_WORK)
                .map_err(RiccatiGraphErrorV1::Episode)?;
            let mut meter =
                EpisodeWorkMeter::new(&mut self.counter, self.progress.cumulative_work_units)
                    .map_err(solve::meter_error)?;
            super::solve_metered(model, graph, &mut meter, &mut self.progress, port)
        })();
        // A normal Err is distinct from an unwind; both retain the first cause.
        guard.returned = true;
        match result {
            Ok(solution) => {
                self.solution = Some(solution);
                self.solution.as_ref().ok_or(RiccatiGraphErrorV1::Shape)
            }
            Err(error) => {
                self.counter
                    .reject(EpisodeWorkFailureV1::Consumer("graph solve"));
                Err(error)
            }
        }
    }

    /// The caller still must establish the observed node and the original
    /// ledger clock/cost/menu match. Account identity does not authenticate law.
    pub fn node_table(
        &mut self,
        node_index: usize,
        snapshot: ModalityPortfolioSnapshotV1,
        action_map: &CountedPortfolioActionMapV1,
    ) -> Result<EpisodeCountedPortfolioTableV1, RiccatiGraphErrorV1> {
        let result = self
            .counter
            .charge(1)
            .map_err(RiccatiGraphErrorV1::Episode)
            .and_then(|()| self.node_table_inner(node_index, snapshot, action_map));
        if let Err(error) = &result {
            self.handoff_error.get_or_insert_with(|| error.clone());
            self.counter
                .reject(EpisodeWorkFailureV1::Consumer("graph handoff"));
        }
        result
    }

    fn node_table_inner(
        &mut self,
        node_index: usize,
        snapshot: ModalityPortfolioSnapshotV1,
        action_map: &CountedPortfolioActionMapV1,
    ) -> Result<EpisodeCountedPortfolioTableV1, RiccatiGraphErrorV1> {
        let solution = self
            .solution
            .as_ref()
            .ok_or(RiccatiGraphErrorV1::ProgressBinding)?;
        let mut report = self.counter.spent();
        let mut meter =
            EpisodeWorkMeter::new(&mut self.counter, report).map_err(solve::meter_error)?;
        let table = tables::node_table_metered(
            solution,
            &self.progress,
            node_index,
            snapshot,
            action_map,
            &mut meter,
            &mut report,
        )?;
        Ok(EpisodeCountedPortfolioTableV1 {
            account: self.counter.account().clone(),
            table,
        })
    }
}

impl Drop for EpisodeRiccatiGraphV1 {
    fn drop(&mut self) {
        if self.solution.is_none() {
            self.counter
                .reject(EpisodeWorkFailureV1::Consumer("unfinished graph dropped"));
        }
    }
}
