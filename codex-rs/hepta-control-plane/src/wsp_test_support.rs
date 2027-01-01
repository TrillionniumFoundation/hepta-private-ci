//! Synthetic owner capabilities for adapter controls; no deployed profiles.
use codex_hepta_ndu::AggregationOperator;
use codex_hepta_ndu::AxisDirection;
use codex_hepta_ndu::AxisLimit;
use codex_hepta_ndu::ContributionSet;
use codex_hepta_ndu::RequiredOrganSet;
use codex_hepta_ndu::UtilityProfile;
use codex_hepta_ndu::legacy_evaluation_policy;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::Generation;
use codex_hepta_types::Revision;
use codex_hepta_types::StableId;

use crate::GlobalStateSnapshotV1;
use crate::NduPlanningInputV1;
use crate::OwnerReadinessV1;
use crate::OwnerSummaryV1;
use crate::PlanCandidateV1;
use crate::PlannerAxisValueV1;
use crate::PlanningRequestV1;
use crate::PreparedPlanInputV1;
use crate::ResourceReservationV1;
use crate::SnapshotRequestV1;
use crate::canonical_ndu_planning_policy_digest;
use crate::collect_snapshot;
use crate::planner_weight::weight_owner_observation_digest;
use crate::planner_weight::weight_resource_profile_digest;
use crate::prepare_plan;
use crate::wsp_context::*;
use crate::wsp_evidence::*;
use crate::wsp_fixed::*;
use crate::wsp_measure::*;
use crate::wsp_pricing::*;

pub(crate) fn id(value: &str) -> StableId {
    StableId::new(value).unwrap()
}
pub(crate) fn digest(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}
pub(crate) fn band(lower: f64, upper: f64) -> WeightF64Interval {
    WeightF64Interval::new(lower, upper).unwrap()
}
pub(crate) fn q(value: f64) -> FixedQ32 {
    band(value, value).directed_q32().unwrap().lower()
}

pub(crate) struct Source {
    pub scope: WeightObservationScope,
    pub bytes: Vec<u8>,
    pub profile: bool,
}

impl ImmutableResearchEvidenceSource for Source {
    fn scope(&self) -> Result<WeightObservationScope, WeightEvidenceError> {
        Ok(self.scope.clone())
    }
    fn qualified_profile(&self, _: Digest32) -> bool {
        self.profile
    }
    fn read_record(
        &self,
        _: Digest32,
        destination: &mut [u8],
    ) -> Result<usize, WeightEvidenceError> {
        let length = self.bytes.len().min(destination.len());
        destination[..length].copy_from_slice(&self.bytes[..length]);
        Ok(length)
    }
}

pub(crate) fn fixture() -> (Source, WeightEvidenceRecord) {
    let record = WeightEvidenceRecord {
        binding: WeightEvidenceBinding {
            measure: WeightMeasureBinding {
                semantic_profile: digest("synthetic-pin-0"),
                metric: WeightMetricKind::GrossPolicyValueDelta,
                law: WeightEvaluatedLaw::RowNormalizedStoredLaw,
                aggregation: WeightMeasureAggregation::UniformCohortRootMean { world_count: 2 },
                normalization_order: WeightNormalizationOrder::AggregateThenNormalize,
                cost_placement: WeightQualityCostPlacement::AfterQualityNormalization,
                source_unit: id("reward"),
                source_unit_definition: digest("synthetic-policy-reward-definition"),
                quality_axis: id("quality"),
                normalized_unit: id("normalized-reward"),
                axis_registry_digest: digest("unresolved-synthetic-registry"),
                normalization_manifest_digest: digest("unresolved-synthetic-normalization"),
            },
            kind: WeightCandidateKind::StructuralProgram,
            pins: std::array::from_fn(|index| {
                Digest32::of_bytes(format!("synthetic-pin-{index}").as_bytes())
            }),
            world_count: 2,
            state_count: 4,
            original_parameter_words_changed: 0,
            all_state_gross_noninferiority: true,
        },
        gross_delta: WeightF64Interval::new(/*lower*/ 0.25, /*upper*/ 0.25).unwrap(),
        absolute_quality: Some([
            WeightF64Interval::new(/*lower*/ 0.0, /*upper*/ 0.0).unwrap(),
            WeightF64Interval::new(/*lower*/ 0.25, /*upper*/ 0.25).unwrap(),
        ]),
        declared_edit_cost: 0.0,
        already_subtracted_accounting_ids: vec![],
    };
    let source = Source {
        scope: WeightObservationScope {
            owner_id: StableId::new("quality-owner").unwrap(),
            objective_digest: Digest32::of_bytes(b"synthetic-objective"),
            generation: Generation::new(/*value*/ 1).unwrap(),
            observed_at_micros: 100,
            expires_at_micros: 200,
            source_frontier_digest: Digest32::of_bytes(b"synthetic-source-frontier"),
        },
        bytes: encode_weight_evidence(&record).unwrap(),
        profile: true,
    };
    (source, record)
}

pub(crate) struct ContextSource(pub WeightUtilityContextRecord);
impl WeightUtilityContextSource for ContextSource {
    fn read_registered_context(&self) -> Result<WeightUtilityContextRecord, WeightContextError> {
        Ok(self.0.clone())
    }
}
pub(crate) struct CostSource(pub Vec<WeightOwnerCostObservation>);
impl WeightCostObservationSource for CostSource {
    fn read_cost_observations(
        &self,
    ) -> Result<Vec<WeightOwnerCostObservation>, WeightContextError> {
        Ok(self.0.clone())
    }
}

pub(crate) struct Fixture {
    pub evidence: WeightEvidenceRecord,
    pub scope: WeightObservationScope,
    pub context: WeightUtilityContextRecord,
    pub costs: Vec<WeightOwnerCostObservation>,
}

pub(crate) fn context_policy(record: &WeightUtilityContextRecord) -> Digest32 {
    canonical_ndu_planning_policy_digest(&NduPlanningInputV1 {
        profile: record.profile.clone(),
        policy: record.policy.clone(),
        scalarization: record.scalarization.clone(),
        contributions: ContributionSet {
            objective_digest: record.scope.objective_digest,
            generation: record.scope.generation,
            contributions: vec![],
        },
    })
    .unwrap()
}

pub(crate) fn refresh_context(record: &mut WeightUtilityContextRecord) {
    record.profile.axis_registry_digest =
        weight_axis_registry_digest(&record.axis_registry).unwrap();
    record.profile.normalization_manifest_digest =
        weight_normalization_digest(&record.normalizations, record.pricing.as_deref()).unwrap();
    record.quality_measure.axis_registry_digest = record.profile.axis_registry_digest;
    record.quality_measure.normalization_manifest_digest =
        record.profile.normalization_manifest_digest;
}

/// Explicitly reissue a synthetic evidence/context mapping after fixture changes.
/// Production has no such default; both real owners must authenticate the new binding.
pub(crate) fn refresh_fixture(fixture: &mut Fixture) {
    refresh_context(&mut fixture.context);
    fixture.evidence.binding.measure = fixture.context.quality_measure.clone();
}

pub(crate) fn full_fixture(extra_axis: bool) -> Fixture {
    let (source, mut evidence) = fixture();
    let quality_owner = id("quality-owner");
    let cost_owner = id("cost-owner");
    let quality_axis = id("quality");
    let mut dimensions = vec![(quality_axis.clone(), AxisDirection::Maximize)];
    if extra_axis {
        dimensions.push((id("latency"), AxisDirection::Minimize));
    }
    dimensions.sort_by(|a, b| a.0.cmp(&b.0));
    let mut registry = vec![
        WeightAxisRegistration {
            class: WeightAxisClass::Utility,
            axis: quality_axis.clone(),
            source_unit: id("reward"),
            normalized_unit: id("normalized-reward"),
            offset_owner: quality_owner.clone(),
            direction: Some(AxisDirection::Maximize),
        },
        WeightAxisRegistration {
            class: WeightAxisClass::Risk,
            axis: id("risk"),
            source_unit: id("risk-unit"),
            normalized_unit: id("risk-unit"),
            offset_owner: cost_owner.clone(),
            direction: None,
        },
        WeightAxisRegistration {
            class: WeightAxisClass::Resource,
            axis: id("work"),
            source_unit: id("work-unit"),
            normalized_unit: id("work-unit"),
            offset_owner: cost_owner.clone(),
            direction: None,
        },
    ];
    if extra_axis {
        registry.push(WeightAxisRegistration {
            class: WeightAxisClass::Utility,
            axis: id("latency"),
            source_unit: id("milliseconds"),
            normalized_unit: id("milliseconds"),
            offset_owner: cost_owner.clone(),
            direction: Some(AxisDirection::Minimize),
        });
    }
    registry.sort_by(|a, b| (a.class, &a.axis).cmp(&(b.class, &b.axis)));
    let normalizations = registry
        .iter()
        .map(|row| WeightNormalizationRecord {
            class: row.class,
            axis: row.axis.clone(),
            source_unit: row.source_unit.clone(),
            normalized_unit: row.normalized_unit.clone(),
            rule: WeightNormalization::AffineAbsolute {
                scale: FixedQ32::ONE,
                offset: FixedQ32::ZERO,
            },
        })
        .collect();
    let prices = [
        ("dispatch", 0.015625, WeightCostBasis::Dispatch),
        ("inference", 0.0625, WeightCostBasis::Inference),
        (
            "one-time",
            0.25,
            WeightCostBasis::OneTimeAmortized { comparisons: 8 },
        ),
    ]
    .into_iter()
    .map(|(name, price, basis)| WeightPriceRegistration {
        accounting_id: id(name),
        owner_id: cost_owner.clone(),
        utility_axis: quality_axis.clone(),
        physical_unit: id("operation"),
        utility_source_unit: id("reward"),
        price_per_unit: WeightQ32Interval::point(q(price)),
        basis,
        authority: WeightPriceAuthority::CalibratedInterval {
            calibration_digest: digest(&format!("synthetic-calibration-{name}")),
        },
    })
    .collect();
    let profile = UtilityProfile {
        profile_id: id("synthetic-weight-profile"),
        axis_registry_digest: digest("placeholder"),
        normalization_manifest_digest: digest("placeholder"),
        dimensions,
        risk_ceilings: vec![AxisLimit {
            axis: id("risk"),
            maximum: q(/*value*/ 4.0),
        }],
        resource_ceilings: vec![AxisLimit {
            axis: id("work"),
            maximum: q(/*value*/ 128.0),
        }],
        required_organs: RequiredOrganSet {
            organ_ids: vec![cost_owner.clone(), quality_owner.clone()],
        },
    };
    let mut policy = legacy_evaluation_policy(&profile).unwrap();
    policy.policy_id = id("synthetic-weight-interval-sum");
    for rules in [
        &mut policy.utility_rules,
        &mut policy.risk_rules,
        &mut policy.resource_rules,
        &mut policy.uncertainty_rules,
    ] {
        for rule in rules {
            rule.operator = AggregationOperator::Sum;
        }
    }
    let mut context_scope = source.scope.clone();
    context_scope.owner_id = id("utility-owner");
    context_scope.source_frontier_digest = digest("synthetic-registered-context");
    let mut context = WeightUtilityContextRecord {
        scope: context_scope,
        profile,
        policy,
        scalarization: None,
        axis_registry: registry,
        normalizations,
        pricing: Some(prices),
        quality_measure: evidence.binding.measure.clone(),
        quality_owner: quality_owner.clone(),
        quality_axis: quality_axis.clone(),
        candidate_id: id("qualified-candidate"),
    };
    refresh_context(&mut context);
    evidence.binding.measure = context.quality_measure.clone();
    let mut costs = vec![];
    for owner in [&cost_owner, &quality_owner] {
        for candidate in [false, true] {
            let candidate_id = if candidate {
                context.candidate_id.clone()
            } else {
                id("abstain")
            };
            let mut scope = source.scope.clone();
            scope.owner_id = owner.clone();
            if owner == &cost_owner {
                scope.source_frontier_digest = digest("synthetic-cost-frontier");
            }
            let mut utility = vec![];
            if owner == &cost_owner {
                utility.push(WeightAxisObservation {
                    axis: quality_axis.clone(),
                    source_unit: id("reward"),
                    value: band(/*lower*/ 0.0, /*upper*/ 0.0),
                });
            }
            if extra_axis {
                let value = if owner == &cost_owner {
                    if candidate { 2.0 } else { 1.0 }
                } else {
                    0.0
                };
                utility.push(WeightAxisObservation {
                    axis: id("latency"),
                    source_unit: id("milliseconds"),
                    value: band(value, value),
                });
            }
            utility.sort_by(|a, b| a.axis.cmp(&b.axis));
            let risk = if owner == &cost_owner { 0.25 } else { 0.0 };
            let work = if owner == &cost_owner {
                if candidate { 11.0 } else { 10.0 }
            } else {
                0.0
            };
            let priced_work = if owner == &cost_owner {
                [
                    ("dispatch", 1.0),
                    ("inference", if candidate { 3.0 } else { 2.0 }),
                    ("one-time", if candidate { 1.0 } else { 0.0 }),
                ]
                .into_iter()
                .map(|(name, quantity)| WeightPhysicalCostObservation {
                    accounting_id: id(name),
                    physical_unit: id("operation"),
                    quantity: band(quantity, quantity),
                    support_digest: digest(&format!("synthetic-{candidate}-{name}")),
                })
                .collect()
            } else {
                vec![]
            };
            costs.push(WeightOwnerCostObservation {
                scope,
                candidate_id,
                utility,
                risk: vec![WeightAxisObservation {
                    axis: id("risk"),
                    source_unit: id("risk-unit"),
                    value: band(risk, risk),
                }],
                resource: vec![WeightAxisObservation {
                    axis: id("work"),
                    source_unit: id("work-unit"),
                    value: band(work, work),
                }],
                priced_work,
                support_digest: digest(&format!("synthetic-observation-{owner}-{candidate}")),
            });
        }
    }
    Fixture {
        evidence,
        scope: source.scope,
        context,
        costs,
    }
}

pub(crate) fn admit_evidence(fixture: &Fixture) -> VerifiedWspEvidence {
    let source = Source {
        scope: fixture.scope.clone(),
        bytes: encode_weight_evidence(&fixture.evidence).unwrap(),
        profile: true,
    };
    verify_weight_evidence(
        &source,
        Digest32::of_bytes(&source.bytes),
        &fixture.evidence.binding,
        &fixture.scope,
        /*now_micros*/ 101,
    )
    .unwrap()
}

pub(crate) fn resolve_context(fixture: &Fixture) -> ResolvedWeightUtilityContext {
    resolve_weight_utility_context(
        &ContextSource(fixture.context.clone()),
        &fixture.context.scope,
        context_policy(&fixture.context),
        /*now_micros*/ 101,
    )
    .unwrap()
}

pub(crate) fn freeze(
    fixture: &Fixture,
) -> (
    VerifiedWspEvidence,
    ResolvedWeightUtilityContext,
    VerifiedWeightCostObservations,
    GlobalStateSnapshotV1,
    PreparedPlanInputV1,
) {
    let evidence = admit_evidence(fixture);
    let context = resolve_context(fixture);
    let costs = verify_weight_cost_observations(
        &CostSource(fixture.costs.clone()),
        &evidence,
        &context,
        /*now_micros*/ 101,
    )
    .unwrap();
    let owners = &context.profile().required_organs.organ_ids;
    let summaries = owners
        .iter()
        .map(|owner| {
            let scope = &fixture
                .costs
                .iter()
                .find(|row| &row.scope.owner_id == owner)
                .unwrap()
                .scope;
            OwnerSummaryV1 {
                owner_id: owner.clone(),
                revision: Revision::new(/*value*/ 1).unwrap(),
                objective_digest: scope.objective_digest,
                body_generation: scope.generation,
                configuration_digest: context.policy_digest(),
                observed_at_micros: scope.observed_at_micros,
                expires_at_micros: scope.expires_at_micros,
                readiness: OwnerReadinessV1::Ready,
                source_frontier_digest: scope.source_frontier_digest,
                support_digest: weight_owner_observation_digest(&costs, owner).unwrap(),
            }
        })
        .collect();
    let snapshot = collect_snapshot(
        SnapshotRequestV1 {
            objective_digest: fixture.scope.objective_digest,
            body_generation: fixture.scope.generation,
            configuration_digest: context.policy_digest(),
            revocation_frontier_digest: digest("synthetic-revocation"),
            snapshot_policy_digest: digest("synthetic-snapshot-policy"),
            collected_at_micros: 101,
            maximum_owner_age_micros: 10,
            expires_at_micros: 190,
            required_owner_ids: owners.clone(),
        },
        summaries,
    )
    .unwrap();
    let candidates = [false, true]
        .into_iter()
        .map(|candidate| {
            let candidate_id = if candidate {
                context.candidate_id().clone()
            } else {
                id("abstain")
            };
            let work = fixture
                .costs
                .iter()
                .filter(|row| row.candidate_id == candidate_id)
                .map(|row| row.resource[0].value.directed_q32().unwrap().upper().raw())
                .sum();
            PlanCandidateV1 {
                candidate_id: candidate_id.clone(),
                operation_id: candidate_id,
                required_owner_ids: owners.clone(),
                plan_digest: fixture.evidence.binding.pin(if candidate {
                    WeightEvidencePin::CandidateArtifact
                } else {
                    WeightEvidencePin::BaseContainer
                }),
                final_payload_digests: vec![],
                resource_costs: vec![PlannerAxisValueV1 {
                    axis: id("work"),
                    value: FixedQ32::from_raw(work),
                }],
            }
        })
        .collect();
    let prepared = prepare_plan(
        &snapshot,
        PlanningRequestV1 {
            plan_id: id("synthetic-weight-comparison"),
            now_micros: 101,
            deadline_micros: 180,
            evaluation_policy_digest: context.policy_digest(),
            resource_profile_digest: weight_resource_profile_digest(&context),
            candidates,
            resource_reservations: vec![ResourceReservationV1 {
                axis: id("work"),
                endowment: q(/*value*/ 128.0),
                essential_floor: FixedQ32::ZERO,
            }],
        },
    )
    .unwrap();
    (evidence, context, costs, snapshot, prepared)
}
