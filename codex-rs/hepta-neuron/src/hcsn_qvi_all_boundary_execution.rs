//! Visible-only lazy control over the original 400-dimensional QVI carry.
use super::*;
use crate::HcsnQviBoundaryPairedOutputV2;
use crate::HcsnQviObservedImageV1;
use crate::hcsn_qvi as qvi;
use codex_hepta_types::AuthorityPosture;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
#[repr(u8)]
pub enum HcsnQviAllBoundaryActionV2 {
    Emit = 0,
    A = 1,
    B = 2,
}

#[derive(Clone, Copy, Debug, PartialEq)]
pub enum HcsnQviAllBoundarySelectionV2 {
    Sampled { policy_uniforms: [f64; 2] },
    Greedy,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum HcsnQviAllBoundaryRouteV2 {
    Emit,
    A,
    B,
    AA,
    AB,
    BA,
    BB,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum HcsnQviAllBoundaryExecutionKindV2 {
    Sampled,
    Greedy,
    Static,
}

#[derive(Clone, Debug)]
pub struct HcsnQviAllBoundaryDecisionV2 {
    pub generation: usize,
    pub state_before: qvi::State,
    pub actor_features: [f64; 15],
    pub logits: [f64; 3],
    pub probabilities: [f64; 3],
    pub action: HcsnQviAllBoundaryActionV2,
    pub budget_before_controller: usize,
    pub budget_after_action: usize,
    pub refinement_ticks: usize,
}

#[derive(Clone, Debug)]
pub struct HcsnQviAllBoundaryExecutionV2 {
    pub control_digest: Digest32,
    pub binding: HcsnQviAllBoundaryControlBindingV2,
    pub kind: HcsnQviAllBoundaryExecutionKindV2,
    pub output: HcsnQviBoundaryPairedOutputV2,
    pub route: Vec<HcsnQviAllBoundaryActionV2>,
    pub decisions: Vec<HcsnQviAllBoundaryDecisionV2>,
    pub token: u8,
    pub controller_calls: usize,
    pub initialization_calls: usize,
    pub paired_head_calls: usize,
    pub charged_units: usize,
    pub remaining_units: usize,
    pub authority: AuthorityPosture,
}

fn valid_uniforms(values: &[f64]) -> Result<(), HcsnQviAllBoundaryControlErrorV2> {
    if values
        .iter()
        .any(|value| !value.is_finite() || !(0.0..1.0).contains(value))
    {
        return Err(HcsnQviAllBoundaryControlErrorV2::RandomVariate);
    }
    Ok(())
}

impl HcsnQviAllBoundaryControlModelV2 {
    pub fn infer_controlled(
        &self,
        input: &HcsnQviObservedImageV1,
        selection: HcsnQviAllBoundarySelectionV2,
        token_uniform: f64,
    ) -> Result<HcsnQviAllBoundaryExecutionV2, HcsnQviAllBoundaryControlErrorV2> {
        valid_uniforms(&[token_uniform])?;
        let kind = match selection {
            HcsnQviAllBoundarySelectionV2::Sampled { policy_uniforms } => {
                valid_uniforms(&policy_uniforms)?;
                HcsnQviAllBoundaryExecutionKindV2::Sampled
            }
            HcsnQviAllBoundarySelectionV2::Greedy => HcsnQviAllBoundaryExecutionKindV2::Greedy,
        };
        let mut cursor = self.output.start_cursor(input)?;
        let encoded = cursor.encoded();
        let mut charged = 1;
        let mut decisions = Vec::new();
        let mut route = Vec::new();
        for generation in 0..3 {
            let remaining = HCSN_QVI_ALL_BOUNDARY_CONTROL_BUDGET_V2 - charged;
            if remaining < 3 {
                return Err(HcsnQviAllBoundaryControlErrorV2::Budget);
            }
            let readout = cursor.readout();
            let features = std::array::from_fn(|i| match i {
                0..8 => readout[i],
                8..13 => encoded[i - 8],
                13 => generation as f64 / 2.0,
                _ => remaining as f64 / 38.0,
            });
            #[cfg(test)]
            crate::hcsn_qvi_execution_spy::record(/*index*/ 3);
            let logits: [f64; 3] = std::array::from_fn(|j| {
                features
                    .iter()
                    .enumerate()
                    .map(|(i, value)| value * self.parameters.actor_weights[i][j])
                    .sum::<f64>()
                    + self.parameters.actor_bias[j]
            });
            if logits.iter().any(|value| !value.is_finite()) {
                return Err(HcsnQviAllBoundaryControlErrorV2::NumericalFailure);
            }
            let probabilities = if generation == 2 {
                [1.0, 0.0, 0.0]
            } else {
                let maximum = logits.iter().copied().fold(f64::NEG_INFINITY, f64::max);
                let mut policy = logits.map(|value| (value - maximum).exp());
                let total = policy.iter().sum::<f64>();
                for value in &mut policy {
                    *value /= total;
                }
                policy
            };
            let mut choice = 0;
            if generation < 2 {
                match selection {
                    HcsnQviAllBoundarySelectionV2::Greedy => {
                        for index in 1..3 {
                            if logits[index] > logits[choice] {
                                choice = index;
                            }
                        }
                    }
                    HcsnQviAllBoundarySelectionV2::Sampled { policy_uniforms } => {
                        let mut cumulative = 0.0;
                        choice = 2;
                        for (index, probability) in probabilities.iter().enumerate() {
                            cumulative += probability;
                            if policy_uniforms[generation] < cumulative {
                                choice = index;
                                break;
                            }
                        }
                    }
                }
            }
            charged += 1;
            let action = [
                HcsnQviAllBoundaryActionV2::Emit,
                HcsnQviAllBoundaryActionV2::A,
                HcsnQviAllBoundaryActionV2::B,
            ][choice];
            let state_before = cursor.state().clone();
            let refinement_ticks = if action == HcsnQviAllBoundaryActionV2::Emit {
                charged += 2;
                0
            } else {
                if generation == 2 || 38 - charged < HCSN_QVI_ALL_BOUNDARY_CONTROL_TICKS_V2 + 3 {
                    return Err(HcsnQviAllBoundaryControlErrorV2::Budget);
                }
                let driver = std::array::from_fn(|i| {
                    encoded[i] + DRIVER_OFFSET * self.parameters.driver_raw[choice - 1][i].tanh()
                });
                cursor.advance_to(
                    cursor.depth() + HCSN_QVI_ALL_BOUNDARY_CONTROL_TICKS_V2,
                    driver,
                )?;
                charged += HCSN_QVI_ALL_BOUNDARY_CONTROL_TICKS_V2;
                route.push(action);
                HCSN_QVI_ALL_BOUNDARY_CONTROL_TICKS_V2
            };
            decisions.push(HcsnQviAllBoundaryDecisionV2 {
                generation,
                state_before,
                actor_features: features,
                logits,
                probabilities,
                action,
                budget_before_controller: remaining,
                budget_after_action: 38 - charged,
                refinement_ticks,
            });
            if action == HcsnQviAllBoundaryActionV2::Emit {
                break;
            }
        }
        let output = cursor.finish()?;
        let token = output.sample_token(token_uniform)?;
        if charged != output.charged_units + decisions.len() || decisions.len() != route.len() + 1 {
            return Err(HcsnQviAllBoundaryControlErrorV2::Budget);
        }
        Ok(HcsnQviAllBoundaryExecutionV2 {
            control_digest: self.digest,
            binding: self.parameters.binding,
            kind,
            output,
            route,
            controller_calls: decisions.len(),
            decisions,
            token,
            initialization_calls: 1,
            paired_head_calls: 1,
            charged_units: charged,
            remaining_units: 38 - charged,
            authority: AuthorityPosture::DENY_ALL,
        })
    }

    pub fn infer_static(
        &self,
        input: &HcsnQviObservedImageV1,
        route: HcsnQviAllBoundaryRouteV2,
        token_uniform: f64,
    ) -> Result<HcsnQviAllBoundaryExecutionV2, HcsnQviAllBoundaryControlErrorV2> {
        use HcsnQviAllBoundaryActionV2::A;
        use HcsnQviAllBoundaryActionV2::B;
        valid_uniforms(&[token_uniform])?;
        let actions: &[HcsnQviAllBoundaryActionV2] = match route {
            HcsnQviAllBoundaryRouteV2::Emit => &[],
            HcsnQviAllBoundaryRouteV2::A => &[A],
            HcsnQviAllBoundaryRouteV2::B => &[B],
            HcsnQviAllBoundaryRouteV2::AA => &[A, A],
            HcsnQviAllBoundaryRouteV2::AB => &[A, B],
            HcsnQviAllBoundaryRouteV2::BA => &[B, A],
            HcsnQviAllBoundaryRouteV2::BB => &[B, B],
        };
        let mut cursor = self.output.start_cursor(input)?;
        let encoded = cursor.encoded();
        for action in actions {
            let driver = std::array::from_fn(|i| {
                encoded[i]
                    + DRIVER_OFFSET * self.parameters.driver_raw[*action as usize - 1][i].tanh()
            });
            cursor.advance_to(
                cursor.depth() + HCSN_QVI_ALL_BOUNDARY_CONTROL_TICKS_V2,
                driver,
            )?;
        }
        let output = cursor.finish()?;
        let token = output.sample_token(token_uniform)?;
        let charged = output.charged_units;
        Ok(HcsnQviAllBoundaryExecutionV2 {
            control_digest: self.digest,
            binding: self.parameters.binding,
            kind: HcsnQviAllBoundaryExecutionKindV2::Static,
            output,
            route: actions.to_vec(),
            decisions: Vec::new(),
            token,
            controller_calls: 0,
            initialization_calls: 1,
            paired_head_calls: 1,
            charged_units: charged,
            remaining_units: 38 - charged,
            authority: AuthorityPosture::DENY_ALL,
        })
    }
}
