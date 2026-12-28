//! Actual immutable sequence-head values mapped to explicitly declared NDU units.
//! These model values are not learned-quality certificates or physical charges.

use super::NativeGenerationNduPolicyV1;
use super::NativeGenerationStepQueryV1;
use super::Result;
use super::projection::NativeEncodedQueryV1;
use super::projection::NativeProjectionWorkV1;
use crate::model_worker::SequenceCellHeadV3;
use crate::model_worker::SequenceReadFenceV3;
use crate::model_worker::evaluate_sequence_heads_v3;
use codex_hepta_ndu::AxisDirection;
use codex_hepta_ndu::AxisValue;
use codex_hepta_ndu::ContributionSet;
use codex_hepta_ndu::FeasibilityPosture;
use codex_hepta_ndu::UtilityContribution;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::StableId;
use std::collections::BTreeMap;
use std::collections::BTreeSet;
use std::sync::Arc;

pub struct NativeProjectionConsequenceModelV1 {
    heads: BTreeMap<StableId, Arc<SequenceCellHeadV3>>,
    organ: StableId,
    utility_axis: StableId,
    modeled_units_axis: StableId,
    uncertainty_scale: FixedQ32,
    registry: Digest32,
    normalization: Digest32,
    digest: Digest32,
}

#[derive(Clone)]
pub(super) struct NumericObservation {
    rows: Vec<(StableId, FixedQ32, u32, bool)>,
    evidence: serde_json::Value,
    digest: Digest32,
}

impl NativeProjectionConsequenceModelV1 {
    /// Artifact head cell IDs are an explicit one-to-one native candidate map.
    /// "abstain" has its own real head. No Cell.selected_candidate is converted.
    pub fn new(
        heads: Vec<Arc<SequenceCellHeadV3>>,
        organ: StableId,
        utility_axis: StableId,
        modeled_units_axis: StableId,
        declared_uncertainty_scale: FixedQ32,
        axis_registry_digest: Digest32,
        normalization_manifest_digest: Digest32,
    ) -> Result<Self> {
        if heads.is_empty()
            || heads.len() > 32
            || utility_axis == modeled_units_axis
            || declared_uncertainty_scale <= FixedQ32::ZERO
            || axis_registry_digest.is_zero()
            || normalization_manifest_digest.is_zero()
        {
            return Err("explicit native numeric profile is incomplete".into());
        }
        let mut map = BTreeMap::new();
        for head in heads {
            if map.insert(head.cell_id().clone(), head).is_some() {
                return Err("native numeric candidate has duplicate heads".into());
            }
        }
        if !map.contains_key(&StableId::new("abstain")?) {
            return Err("native numeric model lacks its real abstain head".into());
        }
        let rows: Vec<_> = map
            .iter()
            .map(|(id, h)| (id.as_str(), h.digest().to_string()))
            .collect();
        let digest = Digest32::of_bytes(&serde_json::to_vec(&(
            "hepta.native-projection.consequence-model.v1",
            rows,
            organ.as_str(),
            utility_axis.as_str(),
            modeled_units_axis.as_str(),
            declared_uncertainty_scale.raw(),
            axis_registry_digest.to_string(),
            normalization_manifest_digest.to_string(),
            "utility=actual-head-q24*256;resource=declared-action-units;uncertainty=declared-scale",
        ))?);
        Ok(Self {
            heads: map,
            organ,
            utility_axis,
            modeled_units_axis,
            uncertainty_scale: declared_uncertainty_scale,
            registry: axis_registry_digest,
            normalization: normalization_manifest_digest,
            digest,
        })
    }

    pub fn digest(&self) -> Digest32 {
        self.digest
    }

    fn require_policy(&self, policy: &NativeGenerationNduPolicyV1) -> Result<()> {
        let p = policy.utility();
        if policy.consequence_model_digest() != Some(self.digest)
            || p.dimensions != vec![(self.utility_axis.clone(), AxisDirection::Maximize)]
            || !p.risk_ceilings.is_empty()
            || p.resource_ceilings.len() != 1
            || p.resource_ceilings[0].axis != self.modeled_units_axis
            || p.required_organs.organ_ids != vec![self.organ.clone()]
            || p.axis_registry_digest != self.registry
            || p.normalization_manifest_digest != self.normalization
        {
            return Err(
                "numeric consequence/axis/organ contract differs from native NDU policy".into(),
            );
        }
        Ok(())
    }

    pub(super) fn observe(
        &self,
        policy: &NativeGenerationNduPolicyV1,
        query: &NativeGenerationStepQueryV1,
        encoded: &NativeEncodedQueryV1,
        now_ms: u64,
        work: &mut NativeProjectionWorkV1,
    ) -> Result<NumericObservation> {
        self.require_policy(policy)?;
        encoded.require_query(query, now_ms)?;
        let mut menu: BTreeMap<_, _> = query
            .catalog()
            .iter()
            .map(|row| {
                (
                    row.candidate_id.clone(),
                    (row.modeled_cost_units, row.eligible),
                )
            })
            .collect();
        if menu.insert(StableId::new("abstain")?, (0, true)).is_some() {
            return Err("native action catalog collides with abstain".into());
        }
        let heads: Vec<_> = menu
            .keys()
            .map(|id| {
                self.heads
                    .get(id)
                    .cloned()
                    .ok_or("native current action has no numeric head")
            })
            .collect::<std::result::Result<_, _>>()?;
        let sequence = encoded.sequence();
        let (rows, width) = sequence.shape();
        let active = sequence.mask().iter().filter(|m| **m == 1).count() as u64;
        let mut pairs = 0_u64;
        for head in &heads {
            if !head.compatible_with(sequence.identity(), width) {
                return Err("native numeric head is incompatible with the actual encoder".into());
            }
            pairs = pairs
                .checked_add(head.attention_pairs_for(active))
                .ok_or("attention overflow")?;
        }
        if heads.len() > 32 || pairs == 0 || pairs > 2_000_000 {
            return Err("native numerical attention cap".into());
        }
        let dot_macs = 4 * active * width as u64 * heads.len() as u64;
        let calls = work
            .reader_calls_reserved
            .checked_add(1)
            .ok_or("reader calls overflow")?;
        let dots = work
            .reader_dot_macs_reserved
            .checked_add(dot_macs)
            .ok_or("reader MAC overflow")?;
        let products = work
            .reader_attention_products_reserved
            .checked_add(2 * pairs)
            .ok_or("attention work overflow")?;
        work.reader_calls_reserved = calls;
        work.reader_dot_macs_reserved = dots;
        work.reader_attention_products_reserved = products;
        let observation = evaluate_sequence_heads_v3(
            &SequenceReadFenceV3 {
                now_ms,
                expected_identity: sequence.identity().clone(),
                expected_content_digest: sequence.content_digest(),
                maximum_attention_pairs: pairs,
            },
            sequence,
            &heads,
        )?;
        if observation.attention_pairs != pairs
            || observation.cells.len() != heads.len()
            || observation
                .cells
                .iter()
                .map(|row| row.cell_id.clone())
                .collect::<BTreeSet<_>>()
                != menu.keys().cloned().collect()
        {
            return Err("original sequence numeric result is incomplete".into());
        }
        work.reader_calls_completed = work
            .reader_calls_completed
            .checked_add(1)
            .ok_or("reader completed count overflow")?;
        let mut numeric = Vec::new();
        let mut evidence_rows = Vec::new();
        for row in &observation.cells {
            let (units, eligible) = menu[&row.cell_id];
            let q32 = row
                .score_q24
                .checked_mul(256)
                .ok_or("exact Q24 to Q32 overflow")?;
            numeric.push((
                row.cell_id.clone(),
                FixedQ32::from_raw(q32),
                units,
                eligible,
            ));
            evidence_rows.push(serde_json::json!({
                "candidate_id": row.cell_id.as_str(), "head_digest": row.head_digest.to_string(),
                "score_q24": row.score_q24.to_string(), "utility_raw_q32": q32.to_string(),
                "modeled_units": units, "eligible": eligible,
                "attention_pairs": row.attention_pairs.to_string(),
            }));
        }
        let evidence = serde_json::json!({
            "model_digest": self.digest.to_string(), "rows": evidence_rows,
            "original_observation_digest": observation.observation_digest.to_string(),
            "original_observation": serde_json::json!({
                "now_ms": now_ms.to_string(), "maximum_attention_pairs": pairs.to_string(),
                "actual_attention_pairs": observation.attention_pairs.to_string(),
                "feature_identity_digest": observation.feature_identity_digest.to_string(),
                "feature_content_digest": observation.feature_content_digest.to_string(),
                "feature_payload_bytes": observation.feature_payload_bytes.to_string(),
                "source_expires_at_ms": sequence.expires_at_ms().to_string(),
            }),
            "sequence_shape": [rows, width], "reader_dot_macs": dot_macs.to_string(),
            "attention_products": (2 * pairs).to_string(),
            "declared_uncertainty_raw_q32": self.uncertainty_scale.raw().to_string(),
            "uncertainty_is_statistical_bound": false,
            "resource_semantics": "declared finite-profile units, not physical resource charges",
            "physical_complete_cost": serde_json::Value::Null,
        });
        let digest = Digest32::of_bytes(&serde_json::to_vec(&evidence)?);
        Ok(NumericObservation {
            rows: numeric,
            evidence,
            digest,
        })
    }

    pub(super) fn contributions(
        &self,
        observation: &NumericObservation,
        objective: Digest32,
        generation: codex_hepta_types::Generation,
    ) -> Result<ContributionSet> {
        let mut contributions = Vec::new();
        for (id, value, units, eligible) in &observation.rows {
            let resource = i64::from(*units)
                .checked_mul(1_i64 << 32)
                .ok_or("modeled action units cannot be represented in signed Q32")?;
            contributions.push(UtilityContribution {
                candidate_id: id.clone(),
                organ_id: self.organ.clone(),
                objective_digest: objective,
                generation,
                feasibility: if *eligible {
                    FeasibilityPosture::Feasible
                } else {
                    FeasibilityPosture::HardConstraintViolation
                },
                utility: vec![AxisValue {
                    axis: self.utility_axis.clone(),
                    value: *value,
                }],
                risk: vec![],
                resource: vec![AxisValue {
                    axis: self.modeled_units_axis.clone(),
                    value: FixedQ32::from_raw(resource),
                }],
                uncertainty: vec![AxisValue {
                    axis: self.utility_axis.clone(),
                    value: self.uncertainty_scale,
                }],
                support_digest: Digest32::of_parts(&[
                    b"hepta.native-current-numeric-contribution.v1\0",
                    self.digest.as_array(),
                    observation.digest.as_array(),
                    objective.as_array(),
                ]),
            });
        }
        Ok(ContributionSet {
            objective_digest: objective,
            generation,
            contributions,
        })
    }
}

impl NumericObservation {
    pub(super) fn evidence(&self) -> &serde_json::Value {
        &self.evidence
    }
}
