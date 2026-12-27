//! Paired one-shot/reusable routing with identical native call instrumentation.
use std::time::Instant;

use codex_hepta_neuron::CellHeadOutputV1;
use codex_hepta_neuron::SharedFeatureBatchV1;

use crate::native_input::Result;
use crate::route::CellCircuitDecisionV1;
use crate::route::CellCircuitRouteErrorV1;
use crate::route::CellCircuitRoutePolicyV1;
#[cfg(hepta_reusable_group)]
use crate::route::CellCircuitRouterGroupV1;
use crate::Counts;

pub enum Routing {
    Static,
    #[cfg(hepta_reusable_group)]
    Reusable(CellCircuitRouterGroupV1),
    #[cfg(not(hepta_reusable_group))]
    OneShot(Vec<CellCircuitRoutePolicyV1>),
}

impl Routing {
    pub fn new(policies: Vec<CellCircuitRoutePolicyV1>, counts: &mut Counts) -> Result<Self> {
        if policies.is_empty() {
            return Ok(Self::Static);
        }
        #[cfg(hepta_reusable_group)]
        {
            counts.group_attempts += 1;
            let start = Instant::now();
            let result = CellCircuitRouterGroupV1::new(policies);
            counts.group_constructor_ns += start.elapsed().as_nanos();
            let group = result?;
            counts.group_completed += 1;
            Ok(Self::Reusable(group))
        }
        #[cfg(not(hepta_reusable_group))]
        {
            let _ = counts;
            Ok(Self::OneShot(policies))
        }
    }

    pub fn evaluate(
        &self,
        batch: &SharedFeatureBatchV1,
        counts: &mut Counts,
    ) -> Result<Vec<CellCircuitDecisionV1>> {
        if matches!(self, Self::Static) {
            return Ok(Vec::new());
        }
        counts.route_attempts += 1;
        let start = Instant::now();
        let result = match self {
            Self::Static => unreachable!("static mode returned before native routing"),
            #[cfg(hepta_reusable_group)]
            Self::Reusable(group) => group.evaluate(batch),
            #[cfg(not(hepta_reusable_group))]
            Self::OneShot(policies) => {
                CellCircuitRoutePolicyV1::evaluate_routes_shared_router(policies, batch)
            }
        };
        counts.route_api_ns += start.elapsed().as_nanos();
        let decisions = result?;
        counts.route_completed += 1;
        counts.policy_decisions_completed += decisions.len() as u64;
        Ok(decisions)
    }

    pub fn evaluate_selected(
        &self,
        index: usize,
        decision: &CellCircuitDecisionV1,
        batch: &SharedFeatureBatchV1,
    ) -> std::result::Result<Option<CellHeadOutputV1>, CellCircuitRouteErrorV1> {
        match self {
            Self::Static => Err(CellCircuitRouteErrorV1::DecisionBinding),
            #[cfg(hepta_reusable_group)]
            Self::Reusable(group) => group.evaluate_selected(index, decision, batch),
            #[cfg(not(hepta_reusable_group))]
            Self::OneShot(policies) => policies
                .get(index)
                .ok_or(CellCircuitRouteErrorV1::DecisionBinding)?
                .evaluate_selected(decision, batch),
        }
    }
}
