//! Measured agreement with direct control semantics on a known local replay panel.
//! No inference about future tasks or permission is made by these policy tests.
use crate::journal::{Journal, Spec};
use crate::*;
use codex_hepta_neuron::{CellDecisionReceiptV1, CellStepInputV1};
use codex_hepta_types::{
    AuthorityPosture, CellRoleMetricKindV1 as Kind, CellRoleMetricReceiptV1, CellRoleMetricV1,
    RoleMetricAcceptancePolicyV1 as Policy, RoleMetricDecisionDispositionV1 as Disposition,
    RoleMetricDirectionV1::{AtLeast, AtMost},
    RoleMetricThresholdV1 as Threshold,
};
use serde_json::Value;

#[derive(Default)]
pub struct Sample {
    transcript: Vec<u8>,
    n: i64,
    hits: i64,
    abstained: i64,
    propensity: i64,
    last: Option<CellStepInputV1>,
}
impl Sample {
    pub fn add(
        &mut self,
        s: &Spec,
        j: &Journal,
        op: &CellStepInputV1,
        r: &CellDecisionReceiptV1,
        action: usize,
        reference: usize,
    ) {
        let selected = r
            .policy
            .iter()
            .find(|x| x.candidate_id == r.selected_candidate)
            .unwrap();
        assert!(selected.allowed && selected.probability_ppm == 1_000_000);
        self.n += 1;
        self.hits += i64::from(action == reference);
        self.abstained += i64::from(action == 2);
        self.propensity += i64::from(selected.probability_ppm);
        let event = [action as u8, reference as u8];
        let evidence = s
            .definition
            .role_evidence_digest(j, op, hash(&event))
            .unwrap();
        self.transcript.extend_from_slice(evidence.as_array());
        self.last = Some(op.clone());
    }
    pub fn inspect(&self, s: &Spec, j: &Journal, require_exact: bool) -> Value {
        let d = &s.definition;
        let profile = d.native.metric_profile();
        let role = d.native.role();
        let artifact = hash(&self.transcript);
        let op = self.last.as_ref().unwrap();
        let ppm = 1_000_000;
        let n = self.n;
        let count = |kind| match kind {
            Kind::DecisionRegret => ((n - self.hits) << 32) / n,
            Kind::DecisionPropensity => self.propensity / n,
            Kind::DecisionCoverage => (n - self.abstained) * ppm / n,
            Kind::DecisionAbstention => self.abstained * ppm / n,
            Kind::DecisionTaskSuccess => self.hits * ppm / n,
            _ => panic!("unexpected role"),
        };
        let metrics = profile
            .required_metrics
            .iter()
            .map(|&kind| CellRoleMetricV1 {
                kind,
                unit: kind.unit(),
                value: count(kind),
                sample_count: n as u64,
                observation_digest: Digest32::of_parts(&[artifact.as_array(), &[kind.tag()]]),
            })
            .collect();
        let receipt = CellRoleMetricReceiptV1 {
            cell_id: role.cell_id.clone(),
            generation: role.generation,
            role: role.role,
            proposer_id: role.owner_module.clone(),
            evaluator_id: role.evidence_owner.clone(),
            profile_digest: profile.content_digest().unwrap(),
            baseline_digest: profile.no_change_baseline_digest,
            evaluation_window_digest: profile.future_window_digest,
            metrics,
            evidence_digest: d.role_evidence_digest(j, op, artifact).unwrap(),
            authority: AuthorityPosture::DENY_ALL,
        };
        d.check_role_metrics(j, op, artifact, &receipt).unwrap();
        assert!(
            d.check_role_metrics(j, op, tag("other-observation"), &receipt)
                .is_err()
        );
        let policy = |minimum_sample_count, allow_abstain| {
            let thresholds = profile
                .required_metrics
                .iter()
                .map(|&kind| {
                    let (direction, threshold_value) = match kind {
                        Kind::DecisionRegret => (AtMost, 0),
                        Kind::DecisionAbstention => (AtMost, if allow_abstain { ppm } else { 0 }),
                        Kind::DecisionPropensity | Kind::DecisionTaskSuccess => (AtLeast, ppm),
                        Kind::DecisionCoverage => (AtLeast, 0),
                        _ => panic!(),
                    };
                    Threshold {
                        kind,
                        direction,
                        threshold_value,
                        tolerance: 0,
                        minimum_sample_count,
                    }
                })
                .collect();
            Policy::new(profile, thresholds).unwrap()
        };
        let exact = policy(12, true);
        let decision = exact.evaluate(profile, &receipt).unwrap();
        assert_eq!(
            decision.disposition,
            if n == self.hits {
                Disposition::Pass
            } else {
                Disposition::Fail
            }
        );
        assert!(!decision.authority.grants_any());
        if require_exact {
            assert_eq!(decision.disposition, Disposition::Pass);
        }
        assert_eq!(
            policy(12, false)
                .evaluate(profile, &receipt)
                .unwrap()
                .disposition,
            Disposition::Fail
        );
        assert_eq!(
            policy(13, true)
                .evaluate(profile, &receipt)
                .unwrap()
                .disposition,
            Disposition::InsufficientEvidence
        );
        // A well-shaped but unmeasured metric can change the disposition.
        let mut inconsistent = receipt.clone();
        for m in &mut inconsistent.metrics {
            if m.kind == Kind::DecisionAbstention {
                m.value = 0;
            }
        }
        assert_ne!(receipt, inconsistent);
        d.check_role_metrics(j, op, artifact, &inconsistent)
            .unwrap();
        let altered = policy(12, false).evaluate(profile, &inconsistent).unwrap();
        if require_exact {
            assert_eq!(altered.disposition, Disposition::Pass);
        }
        assert!(receipt.metrics.iter().all(|m| m.value == count(m.kind)));
        assert!(
            !inconsistent
                .metrics
                .iter()
                .all(|m| m.value == count(m.kind))
        );
        json!({"agreement":self.hits,"abstentions":self.abstained,"policy":exact.policy_digest.to_string(),
      "agreement_rule":format!("{:?}",decision.disposition),"zero_abstention":"Fail",
      "minimum_13":"InsufficientEvidence","mismatched_observation_rejected":true,
      "unmeasured_metric_native_structure_accepted":true,"unmeasured_metric_zero_abstention":format!("{:?}",altered.disposition),
      "unmeasured_metric_host_rejected":true,"authority":false})
    }
}
