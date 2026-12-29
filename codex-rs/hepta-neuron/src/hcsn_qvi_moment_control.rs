//! Pure bounded control of actual cursor advances; no production authority.
use super::*;
use crate::HcsnQviObservedImageV1;
use crate::HcsnQviPairedOutputV1;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum HcsnQviControlActionV1 {
    Emit,
    Continue,
}

#[derive(Clone, Debug, PartialEq)]
pub struct HcsnQviControlDecisionV1 {
    pub depth: usize,
    pub action: HcsnQviControlActionV1,
    pub visible_features: [f64; HCSN_QVI_CONTROL_FEATURES_V1],
    pub moments: Vec<f64>,
    pub values: Vec<f64>,
    pub legal_actions: Vec<bool>,
    pub charged_units: usize,
    pub remaining_after: usize,
    pub target_policy_id: String,
    pub critic_digest: Digest32,
}

#[derive(Clone, Debug)]
pub struct HcsnQviControlledOutputV1 {
    pub output: HcsnQviPairedOutputV1,
    pub policy_digest: Digest32,
    pub policy_checkpoint_digest: Digest32,
    pub controller_calls: usize,
    /// One fused 42-logit projection, representing two charged decoder outputs.
    pub head_projection_calls: usize,
    pub decisions: Vec<HcsnQviControlDecisionV1>,
}

impl Stage {
    fn predict(
        &self,
        features: &[f64; HCSN_QVI_CONTROL_FEATURES_V1],
    ) -> Result<Vec<f64>, HcsnQviControlErrorV1> {
        let actions = self.coefficients.len() / (HCSN_QVI_CONTROL_FEATURES_V1 + 1);
        let mut moments = self.coefficients[..actions].to_vec();
        for (i, feature) in features.iter().enumerate() {
            let normalized = (feature - self.center[i]) / self.scale[i];
            for (action, moment) in moments.iter_mut().enumerate() {
                *moment += normalized * self.coefficients[(i + 1) * actions + action];
            }
        }
        if moments.iter().any(|v| !v.is_finite()) {
            return Err(HcsnQviControlErrorV1::Prediction);
        }
        let floor = (-ETA * (HIGH - LOW)).exp();
        for moment in &mut moments {
            *moment = (*moment).clamp(floor, HIGH);
        }
        Ok(moments)
    }
}

impl HcsnQviVisibleMomentPolicyV1 {
    /// Predict from the actual current carry, charge once, then execute only
    /// the chosen continuation. Frozen moments already include all path fees.
    pub fn infer(
        &self,
        model: &HcsnQviOutputModelV1,
        input: &HcsnQviObservedImageV1,
    ) -> Result<HcsnQviControlledOutputV1, HcsnQviControlErrorV1> {
        if model.digest() != self.model_digest
            || model.parameters().checkpoint_digest != self.model_checkpoint_digest
        {
            return Err(HcsnQviControlErrorV1::ModelBinding);
        }
        let mut cursor = model.start_cursor(input)?;
        let mut decisions = Vec::with_capacity(self.stages.len());
        let mut spent = 1_usize;
        for (index, stage) in self.stages.iter().enumerate() {
            let depth = HCSN_QVI_OUTPUT_EXITS_V1[index];
            if cursor.depth() != depth || spent != 1 + depth + index {
                return Err(HcsnQviControlErrorV1::Budget);
            }
            let remaining = HCSN_QVI_CONTROL_BUDGET_V1
                .checked_sub(spent)
                .ok_or(HcsnQviControlErrorV1::Budget)?;
            let visible_features = cursor.visible_features(remaining)?;
            let mut spend = vec![2_usize];
            let mut reserve = vec![0_usize];
            if index < 3 {
                spend.push(HCSN_QVI_OUTPUT_EXITS_V1[index + 1] - depth);
                reserve.push(/*value*/ 3);
            }
            let legal_actions: Vec<_> = spend
                .iter()
                .zip(&reserve)
                .map(|(s, r)| 1 + s + r <= remaining)
                .collect();
            if !legal_actions.iter().any(|allowed| *allowed) {
                return Err(HcsnQviControlErrorV1::Budget);
            }
            let moments = stage.predict(&visible_features)?;
            let chosen = (0..moments.len())
                .filter(|action| legal_actions[*action])
                .min_by(|a, b| moments[*a].total_cmp(&moments[*b]).then(a.cmp(b)))
                .ok_or(HcsnQviControlErrorV1::Budget)?;
            let charged_units = 1 + spend[chosen];
            let remaining_after = remaining - charged_units;
            let action = if chosen == 0 {
                HcsnQviControlActionV1::Emit
            } else {
                HcsnQviControlActionV1::Continue
            };
            let decision = HcsnQviControlDecisionV1 {
                depth,
                action,
                visible_features,
                values: moments.iter().map(|m| LOW - m.ln() / ETA).collect(),
                moments,
                legal_actions,
                charged_units,
                remaining_after,
                target_policy_id: stage.target_policy_id.clone(),
                critic_digest: stage.digest,
            };
            match action {
                HcsnQviControlActionV1::Emit => {
                    let controller_calls = index + 1;
                    let output = cursor.finish(controller_calls)?;
                    if output.charged_units != spent + charged_units {
                        return Err(HcsnQviControlErrorV1::Budget);
                    }
                    decisions.push(decision);
                    return Ok(HcsnQviControlledOutputV1 {
                        output,
                        policy_digest: self.digest,
                        policy_checkpoint_digest: self.checkpoint_digest,
                        controller_calls,
                        head_projection_calls: 1,
                        decisions,
                    });
                }
                HcsnQviControlActionV1::Continue => {
                    cursor.advance_to(HCSN_QVI_OUTPUT_EXITS_V1[index + 1])?;
                    spent += charged_units;
                    decisions.push(decision);
                }
            }
        }
        Err(HcsnQviControlErrorV1::Budget)
    }
}
