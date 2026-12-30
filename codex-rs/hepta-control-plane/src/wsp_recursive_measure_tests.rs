//! Synthetic scalar contract tests only: no models, DP, scientific datasets,
//! frozen worlds, GPU/provider, or actual HIA execution. Mock owner records
//! and registered zero prices below are not production observations.
use super::*;
use crate::WeightCostBasis;
use crate::WeightF64Interval;
use crate::WeightMeasureAggregation;
use crate::WeightPriceAuthority;
use crate::WeightPriceRegistration;
use crate::encode_weight_measure;
use crate::wsp_pricing::pricing_bytes;
use codex_hepta_ndu::RecursiveUtilityError;
use codex_hepta_ndu::RecursiveUtilityPath;
use codex_hepta_ndu::SubjectClass;
use codex_hepta_ndu::UtilityEvent;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::Generation;
use codex_hepta_types::Revision;
use codex_hepta_types::StableId;
use pretty_assertions::assert_eq;
use std::collections::BTreeMap;

const S: i64 = 1_i64 << 32;
fn id(s: &str) -> StableId {
    StableId::new(s).unwrap()
}
fn d(s: &str) -> Digest32 {
    Digest32::of_bytes(s.as_bytes())
}
fn q(raw: i64) -> FixedQ32 {
    FixedQ32::from_raw(raw)
}

fn context() -> RecursiveContextBindingV1 {
    let classes = [
        SubjectClass::System,
        SubjectClass::Domain,
        SubjectClass::Agent,
        SubjectClass::Episode,
    ];
    let names = ["system", "domain", "agent", "episode"];
    RecursiveContextBindingV1 {
        owner_id: id("synthetic-semantic-owner"),
        subject_class: SubjectClass::Episode,
        subject_id: id("episode"),
        generation: Generation::new(/*value*/ 1).unwrap(),
        parent_revision: Revision::new(/*value*/ 1).unwrap(),
        registered_profile_digest: d("synthetic-profile-episode"),
        objective_digest: d("synthetic-objective"),
        coefficient_digest: d("synthetic-coefficient"),
        preference_profile_digest: d("synthetic-preference-profile"),
        units_digest: d("synthetic-units"),
        source_unit: id("synthetic-recursive-unit"),
        outcome_observer_digest: d("synthetic-independent-observer"),
        law_digest: d("synthetic-law"),
        coupling_profile_digest: d("synthetic-coupling"),
        baseline_artifact_digest: d("synthetic-parent"),
        candidate_artifact_digest: d("synthetic-candidate"),
        lower: q(i64::MIN),
        upper: q(i64::MAX),
        hierarchy: std::array::from_fn(|i| RecursiveSubjectProfileV1 {
            subject_class: classes[i],
            subject_id: id(names[i]),
            objective_digest: d("synthetic-objective"),
            profile_digest: d(&format!("synthetic-profile-{}", names[i])),
            aggregation_policy_digest: d(&format!("synthetic-aggregation-{}", names[i])),
        }),
        hierarchy_composition_digest: d("synthetic-hierarchy"),
        hia_target: Some(RecursiveHiaTargetV1 {
            owner_id: id("synthetic-hia-owner"),
            kernel: RecursiveHiaKernelV1::FullPathQ32V1,
            source_digest: d("synthetic-hia-source"),
            artifact_digest: d("synthetic-hia-artifact"),
            runtime_digest: d("synthetic-hia-runtime"),
            qualification_digest: d("synthetic-hia-qualification"),
        }),
    }
}
fn accounts() -> Vec<RecursiveCostAccountV1> {
    ["dispatch", "inference", "research"]
        .into_iter()
        .enumerate()
        .map(|(i, name)| RecursiveCostAccountV1 {
            accounting_id: id(name),
            owner_id: id("synthetic-cost-owner"),
            utility_axis: id("synthetic-utility"),
            physical_unit: id("synthetic-work"),
            arm: RecursiveCostArmV1::Shared,
            stage: [
                RecursiveCostStageV1::Dispatch,
                RecursiveCostStageV1::Inference,
                RecursiveCostStageV1::ProposalSearch,
            ][i],
            treatment: RecursiveCostTreatmentV1::PendingExternalPrice,
        })
        .collect()
}
fn path(root: usize, pair: usize, arm: &str, instant: i64) -> RecursiveUtilityPath {
    RecursiveUtilityPath {
        objective_digest: d("synthetic-objective"),
        episode_digest: d(&format!("synthetic-episode-{root}-{pair}-{arm}")),
        coefficient_digest: d("synthetic-coefficient"),
        units_digest: d("synthetic-units"),
        terminal_outcome_digest: d(&format!("synthetic-outcome-{root}-{pair}-{arm}")),
        terminal: q(/*raw*/ 0),
        lower: q(i64::MIN),
        upper: q(i64::MAX),
        events: vec![UtilityEvent {
            sequence: 1,
            event_digest: d(&format!("synthetic-event-{root}-{pair}-{arm}")),
            preference_digest: d("synthetic-event-preference"),
            instant: q(instant),
            discount: q(/*raw*/ 0),
        }],
    }
}
/// rows[r][j] = (conditional integer mass, baseline raw, candidate raw).
fn fixture(
    rows: &[Vec<(u64, i64, i64)>],
    root_masses: &[u64],
    common_mass: u64,
) -> (RecursiveMeasureSpecV1, Vec<RecursivePathPairInputV1>) {
    let mut roots = Vec::new();
    let mut inputs = Vec::new();
    for (r, row) in rows.iter().enumerate() {
        let root_id = id(&format!("root-{r:04}"));
        let mut pairs = Vec::new();
        for (j, &(mass, baseline, candidate)) in row.iter().enumerate() {
            let input = RecursivePathPairInputV1 {
                root_id: root_id.clone(),
                path_pair_id: id(&format!("pair-{j:04}")),
                baseline: path(r, j, "baseline", baseline),
                candidate: path(r, j, "candidate", candidate),
            };
            pairs.push(RecursivePathPairSpecV1 {
                path_pair_id: input.path_pair_id.clone(),
                mass,
                baseline_input_digest: recursive_path_input_digest_v1(&input.baseline).unwrap(),
                candidate_input_digest: recursive_path_input_digest_v1(&input.candidate).unwrap(),
                baseline_event_count: 1,
                candidate_event_count: 1,
            });
            inputs.push(input);
        }
        roots.push(RecursiveRootSpecV1 {
            root_id,
            mass: root_masses[r],
            path_pairs: pairs,
        });
    }
    (
        RecursiveMeasureSpecV1 {
            context: context(),
            path_measure_kind: RecursivePathMeasureKindV1::FrozenEmpiricalMeasure,
            root_weighting: RecursiveRootWeightingV1::PositiveIntegerMasses,
            execution_policy: RecursiveExecutionPolicyV1::ReferenceOnly,
            common_path_mass: common_mass,
            costs: RecursiveCostLedgerBindingV1 {
                ledger_digest: d("synthetic-whole-campaign-ledger"),
                decision_point_digest: d("synthetic-decision-point"),
                pricing_digest: None,
                accounts: accounts(),
            },
            roots,
        },
        inputs,
    )
}

fn repin(spec: &mut RecursiveMeasureSpecV1, inputs: &[RecursivePathPairInputV1]) {
    for input in inputs {
        let root = spec
            .roots
            .iter_mut()
            .find(|r| r.root_id == input.root_id)
            .unwrap();
        let pair = root
            .path_pairs
            .iter_mut()
            .find(|p| p.path_pair_id == input.path_pair_id)
            .unwrap();
        pair.baseline_input_digest = recursive_path_input_digest_v1(&input.baseline).unwrap();
        pair.candidate_input_digest = recursive_path_input_digest_v1(&input.candidate).unwrap();
        pair.baseline_event_count = input.baseline.events.len() as u16;
        pair.candidate_event_count = input.candidate.events.len() as u16;
    }
}
fn evaluate_pairs(
    prepared: &PreparedRecursiveMeasureV1,
    inputs: &[RecursivePathPairInputV1],
) -> Vec<RecursivePairReceiptV1> {
    inputs
        .iter()
        .map(|input| evaluate_recursive_path_pair_reference_v1(prepared, input).unwrap())
        .collect()
}
fn all_in_one(
    prepared: &PreparedRecursiveMeasureV1,
    inputs: &[RecursivePathPairInputV1],
) -> RecursiveCohortReceiptV1 {
    let shard = make_recursive_shard_v1(prepared, evaluate_pairs(prepared, inputs)).unwrap();
    merge_recursive_shards_v1(prepared, &[shard]).unwrap()
}
fn synthetic_prices() -> Vec<WeightPriceRegistration> {
    accounts()
        .into_iter()
        .enumerate()
        .map(|(i, account)| WeightPriceRegistration {
            accounting_id: account.accounting_id,
            owner_id: account.owner_id,
            utility_axis: account.utility_axis,
            physical_unit: account.physical_unit,
            utility_source_unit: id("synthetic-recursive-unit"),
            price_per_unit: WeightF64Interval::new(/*lower*/ 0.0, /*upper*/ 0.0)
                .unwrap()
                .directed_q32()
                .unwrap(),
            basis: [
                WeightCostBasis::Dispatch,
                WeightCostBasis::Inference,
                WeightCostBasis::OneTimeAmortized { comparisons: 7 },
            ][i],
            authority: WeightPriceAuthority::ProvenZeroRegisteredPricing {
                registration_digest: d(&format!("synthetic-zero-registration-{i}")),
            },
        })
        .collect()
}
struct SyntheticContextSource(Option<RegisteredRecursiveContextV1>);
impl RecursiveMeasureContextSourceV1 for SyntheticContextSource {
    fn read_registered_context(
        &self,
        _: Digest32,
    ) -> Result<Option<RegisteredRecursiveContextV1>, RecursiveMeasureErrorV1> {
        Ok(self.0.clone())
    }
}
fn registered(
    prepared: &PreparedRecursiveMeasureV1,
    prices: Vec<WeightPriceRegistration>,
) -> SyntheticContextSource {
    SyntheticContextSource(Some(RegisteredRecursiveContextV1 {
        binding_digest: prepared.binding_digest(),
        owner_id: prepared.spec.context.owner_id.clone(),
        registered_profile_digest: prepared.spec.context.registered_profile_digest,
        ledger_observation_digest: prepared.spec.costs.ledger_digest,
        source_receipt_digest: d("synthetic-owner-source-record"),
        pricing: prices,
        hia_target: prepared.spec.context.hia_target.clone(),
    }))
}
fn mock_hia_observation(
    prepared: &PreparedRecursiveMeasureV1,
    reference: &RecursiveScalarReferenceV1,
    name: &str,
) -> HiaRecursiveObservationV1 {
    HiaRecursiveObservationV1 {
        target: prepared.spec.context.hia_target.clone().unwrap(),
        request_digest: reference.hia_request().request_digest(),
        execution_receipt_digest: d(name),
        status: 0,
        // Explicit mock; copied reference bytes do not prove native execution.
        output: reference.expected_output().to_vec(),
    }
}

#[test]
fn separate_version_accepts_128_129_177_without_changing_old_wire() {
    let (_, old_record) = crate::wsp_test_support::fixture();
    for count in [128_usize, 129, 177] {
        let rows = vec![vec![(1, 0, 1)]; count];
        let (mut spec, inputs) = fixture(&rows, &vec![1; count], /*common_mass*/ 1);
        spec.root_weighting = RecursiveRootWeightingV1::Uniform;
        let prepared = prepare_recursive_measure_v1(spec).unwrap();
        let receipt = all_in_one(&prepared, &inputs);
        assert_eq!(receipt.roots().len(), count);
        assert_eq!(receipt.delta().numerator_raw(), count as i128);
        assert_eq!(receipt.delta().denominator(), count as u64);
        assert_eq!(&receipt.canonical_bytes()[..8], b"HWPRRC01");
        assert_eq!(receipt.hia_owner_port_pairs(), 0);
        assert_eq!(receipt.pending_external_accounts(), 3);
        assert!(!receipt.authority().grants_any());
        assert!(!receipt.external_net_costs_applied());
        assert!(!receipt.global_ndu_comparison_evaluated());
        assert!(!receipt.native_execution_authenticated_by_this_module());
        let mut old_measure = old_record.binding.measure.clone();
        old_measure.aggregation = WeightMeasureAggregation::UniformCohortRootMean {
            world_count: count as u16,
        };
        assert_eq!(encode_weight_measure(&old_measure).is_ok(), count <= 128);
    }
}

#[test]
fn nonuniform_root_mu_is_distinct_from_uniform_and_path_mass() {
    let (spec, inputs) = fixture(
        &[vec![(2, 0, 2)], vec![(2, 0, 6)]],
        &[1, 3],
        /*common_mass*/ 2,
    );
    let prepared = prepare_recursive_measure_v1(spec).unwrap();
    let receipt = all_in_one(&prepared, &inputs);
    assert_eq!(receipt.candidate().numerator_raw(), 40);
    assert_eq!(receipt.candidate().denominator(), 8);
    assert_eq!(
        receipt.candidate().directed_raw_band().unwrap(),
        RecursiveDirectedRawBandV1 {
            lower_raw: 5,
            upper_raw: 5
        }
    );
    let mut uniform = prepared.spec().clone();
    uniform.root_weighting = RecursiveRootWeightingV1::Uniform;
    uniform.roots[1].mass = 1;
    let uniform = prepare_recursive_measure_v1(uniform).unwrap();
    assert_ne!(uniform.binding_digest(), prepared.binding_digest());
    assert_eq!(
        all_in_one(&uniform, &inputs)
            .candidate()
            .directed_raw_band()
            .unwrap(),
        RecursiveDirectedRawBandV1 {
            lower_raw: 4,
            upper_raw: 4
        }
    );
}

#[test]
fn unequal_conditional_denominators_reject_and_exact_common_mass_preserves_mean() {
    // Root means 2/2 and 0/3: equal-root value 1/2, pooled value 2/5.
    let rows = [vec![(1, 0, 2), (1, 0, 0)], vec![(1, 0, 0); 3]];
    let (bad, _) = fixture(&rows, &[1, 1], /*common_mass*/ 2);
    assert!(prepare_recursive_measure_v1(bad).is_err());
    // Equal-root 1/2 differs from pooled 2/5; conversion below preserves 1/2.
    // Exact common denominator 6: first-root weights 3, second-root weights 2.
    let rows = [vec![(3, 0, 2), (3, 0, 0)], vec![(2, 0, 0); 3]];
    let (good, inputs) = fixture(&rows, &[1, 1], /*common_mass*/ 6);
    let prepared = prepare_recursive_measure_v1(good).unwrap();
    let result = all_in_one(&prepared, &inputs);
    assert_eq!(result.candidate().numerator_raw(), 6);
    assert_eq!(result.candidate().denominator(), 12);
    assert_eq!(result.roots()[0].candidate().numerator_raw(), 6);
    assert_eq!(result.roots()[1].candidate().numerator_raw(), 0);
}

#[test]
fn sharding_preserves_unrounded_statistics_and_pair_order() {
    let (spec, inputs) = fixture(
        &[vec![(1, 0, 0), (1, 0, 1), (1, 0, 1)]],
        &[1],
        /*common_mass*/ 3,
    );
    let prepared = prepare_recursive_measure_v1(spec).unwrap();
    let pairs = evaluate_pairs(&prepared, &inputs);
    let one = merge_recursive_shards_v1(
        &prepared,
        &[make_recursive_shard_v1(&prepared, pairs.clone()).unwrap()],
    )
    .unwrap();
    let a = make_recursive_shard_v1(&prepared, vec![pairs[1].clone(), pairs[0].clone()]).unwrap();
    let b = make_recursive_shard_v1(&prepared, vec![pairs[2].clone()]).unwrap();
    let split = merge_recursive_shards_v1(&prepared, &[b, a]).unwrap();
    assert_eq!(one, split);
    assert_eq!(split.candidate().numerator_raw(), 2);
    assert_eq!(split.candidate().denominator(), 3);
    assert_eq!(
        split.delta().directed_raw_band().unwrap(),
        RecursiveDirectedRawBandV1 {
            lower_raw: 0,
            upper_raw: 1
        }
    );
    // RNE of shard means first maps (0+1)/2 to 0, incorrectly yielding
    // weighted 1/3 instead of the exact 2/3.
    assert_ne!(split.candidate().numerator_raw(), 1);
}

#[test]
fn duplicate_missing_root_and_pair_coverage_reject() {
    let (spec, inputs) = fixture(
        &[vec![(1, 0, 1)], vec![(1, 0, 2)]],
        &[1, 1],
        /*common_mass*/ 1,
    );
    let prepared = prepare_recursive_measure_v1(spec).unwrap();
    let pairs = evaluate_pairs(&prepared, &inputs);
    assert_eq!(
        make_recursive_shard_v1(&prepared, vec![pairs[0].clone(), pairs[0].clone()]).unwrap_err(),
        RecursiveMeasureErrorV1::DuplicatePathPair
    );
    let first = make_recursive_shard_v1(&prepared, vec![pairs[0].clone()]).unwrap();
    assert_eq!(
        merge_recursive_shards_v1(&prepared, std::slice::from_ref(&first)).unwrap_err(),
        RecursiveMeasureErrorV1::MissingPathPair
    );
    assert_eq!(
        merge_recursive_shards_v1(&prepared, &[first.clone(), first]).unwrap_err(),
        RecursiveMeasureErrorV1::DuplicatePathPair
    );
    let mut duplicate_spec = prepared.spec().clone();
    duplicate_spec.roots[1].root_id = duplicate_spec.roots[0].root_id.clone();
    assert!(prepare_recursive_measure_v1(duplicate_spec).is_err());
}

#[test]
fn exact_delta_keeps_terminal_boundary_and_wide_raw_difference() {
    let (mut spec, mut inputs) = fixture(&[vec![(1, 0, 0)]], &[1], /*common_mass*/ 1);
    inputs[0].baseline.events[0].discount = q(S);
    inputs[0].candidate.events[0].discount = q(S);
    inputs[0].baseline.terminal = q(/*raw*/ -7);
    inputs[0].candidate.terminal = q(/*raw*/ 11);
    repin(&mut spec, &inputs);
    let prepared = prepare_recursive_measure_v1(spec).unwrap();
    let receipt = all_in_one(&prepared, &inputs);
    assert_eq!(receipt.baseline().numerator_raw(), -7);
    assert_eq!(receipt.candidate().numerator_raw(), 11);
    assert_eq!(receipt.delta().numerator_raw(), 18);
    let (spec, inputs) = fixture(
        &[vec![(1, i64::MIN, i64::MAX)]],
        &[1],
        /*common_mass*/ 1,
    );
    let prepared = prepare_recursive_measure_v1(spec).unwrap();
    let receipt = all_in_one(&prepared, &inputs);
    let expected = i128::from(i64::MAX) - i128::from(i64::MIN);
    assert_eq!(receipt.delta().numerator_raw(), expected);
    assert_eq!(expected, (1_i128 << 64) - 1);
    assert_eq!(
        receipt.delta().directed_raw_band().unwrap(),
        RecursiveDirectedRawBandV1 {
            lower_raw: expected,
            upper_raw: expected
        }
    );
    assert!(i64::try_from(expected).is_err());
}

#[test]
fn paired_difference_is_not_difference_of_rounded_means() {
    let (spec, inputs) = fixture(
        &[vec![(1, 0, 1), (1, 1, 1), (1, 0, 0)]],
        &[1],
        /*common_mass*/ 3,
    );
    let prepared = prepare_recursive_measure_v1(spec).unwrap();
    let receipt = all_in_one(&prepared, &inputs);
    assert_eq!(receipt.baseline().numerator_raw(), 1);
    assert_eq!(receipt.candidate().numerator_raw(), 2);
    assert_eq!(receipt.delta().numerator_raw(), 1);
    assert_eq!(receipt.delta().denominator(), 3);
    assert_eq!(
        receipt.delta().directed_raw_band().unwrap(),
        RecursiveDirectedRawBandV1 {
            lower_raw: 0,
            upper_raw: 1
        }
    );
    // RNE(2/3)-RNE(1/3)=1, not the exact paired difference 1/3.
    assert_ne!(
        receipt.delta().numerator_raw(),
        i128::from(receipt.delta().denominator())
    );
}

#[test]
fn negative_rounding_and_a_harmed_root_remain_visible() {
    let (spec, inputs) = fixture(
        &[vec![(1, 0, -1)], vec![(1, 0, 4)]],
        &[1, 1],
        /*common_mass*/ 1,
    );
    let prepared = prepare_recursive_measure_v1(spec).unwrap();
    let receipt = all_in_one(&prepared, &inputs);
    assert!(receipt.delta().numerator_raw() > 0);
    assert_eq!(receipt.roots()[0].delta().numerator_raw(), -1);
    assert_eq!(receipt.roots()[1].delta().numerator_raw(), 4);
    let (spec, inputs) = fixture(&[vec![(1, 0, -1), (2, 0, 0)]], &[1], /*common_mass*/ 3);
    let prepared = prepare_recursive_measure_v1(spec).unwrap();
    assert_eq!(
        all_in_one(&prepared, &inputs)
            .delta()
            .directed_raw_band()
            .unwrap(),
        RecursiveDirectedRawBandV1 {
            lower_raw: -1,
            upper_raw: 0
        }
    );
}

#[test]
fn rne_half_ties_clip_and_wide_addition_match_hand_values() {
    for (terminal, expected) in [(1, 0), (3, 2), (-1, 0), (-3, -2)] {
        let mut value = path(0, 0, "rne", 0);
        value.terminal = q(terminal);
        value.events[0].discount = q(S / 2);
        let receipt = reference_recursive_scalar_v1(&value).unwrap();
        assert_eq!(receipt.values()[0].raw(), expected);
        assert_eq!(receipt.projection_count(), 0);
    }
    for raw in [i64::MIN, i64::MAX] {
        let mut value = path(0, 0, "clip", raw);
        value.terminal = q(raw);
        value.events[0].discount = q(S);
        let receipt = reference_recursive_scalar_v1(&value).unwrap();
        assert_eq!(receipt.values()[0].raw(), raw);
        assert_eq!(receipt.projection_count(), 1);
    }
    let mut bad = path(0, 0, "bad", 0);
    bad.events[0].discount = q(S + 1);
    assert_eq!(
        reference_recursive_scalar_v1(&bad).unwrap_err(),
        RecursiveMeasureErrorV1::ScalarPath(RecursiveUtilityError::InvalidDiscount)
    );
}

#[test]
fn caps_hierarchy_and_uniform_mass_reject_without_evaluation() {
    let (spec, _) = fixture(&[vec![(1, 0, 1)]], &[1], /*common_mass*/ 1);
    let mut bad = spec.clone();
    bad.common_path_mass = MAX_RECURSIVE_INTEGER_MASS_V1 + 1;
    assert!(prepare_recursive_measure_v1(bad).is_err());
    let mut bad = spec.clone();
    bad.roots[0].mass = u64::MAX;
    assert!(prepare_recursive_measure_v1(bad).is_err());
    let mut bad = spec.clone();
    bad.root_weighting = RecursiveRootWeightingV1::Uniform;
    bad.roots[0].mass = 2;
    assert!(prepare_recursive_measure_v1(bad).is_err());
    let mut bad = spec.clone();
    bad.context.hierarchy.swap(0, 1);
    assert!(prepare_recursive_measure_v1(bad).is_err());
    let mut bad = spec;
    bad.roots[0].path_pairs[0].candidate_event_count = 513;
    assert!(prepare_recursive_measure_v1(bad).is_err());
    let rows = vec![vec![(1, 0, 0)]; 65];
    let (mut bad, _) = fixture(&rows, &vec![1; 65], /*common_mass*/ 1);
    for root in &mut bad.roots {
        root.path_pairs[0].baseline_event_count = 512;
        root.path_pairs[0].candidate_event_count = 512;
    }
    assert_eq!(
        prepare_recursive_measure_v1(bad).unwrap_err(),
        RecursiveMeasureErrorV1::LimitExceeded("total events")
    );
}

#[test]
fn raw_path_change_and_cross_law_shard_mix_reject() {
    let (spec, mut inputs) = fixture(&[vec![(1, 0, 1)]], &[1], /*common_mass*/ 1);
    let prepared = prepare_recursive_measure_v1(spec).unwrap();
    let pairs = evaluate_pairs(&prepared, &inputs);
    let shard = make_recursive_shard_v1(&prepared, pairs).unwrap();
    inputs[0].candidate.events[0].instant = q(/*raw*/ 2);
    assert_eq!(
        evaluate_recursive_path_pair_reference_v1(&prepared, &inputs[0]).unwrap_err(),
        RecursiveMeasureErrorV1::BindingMismatch
    );
    let mut other = prepared.spec().clone();
    other.context.law_digest = d("another-law");
    let other = prepare_recursive_measure_v1(other).unwrap();
    assert_eq!(
        merge_recursive_shards_v1(&other, &[shard]).unwrap_err(),
        RecursiveMeasureErrorV1::BindingMismatch
    );
}

#[test]
fn hia_numeric_wire_checks_all_reserved_bytes_and_failure_preimage() {
    let mut value = path(0, 0, "wire", 0);
    value.terminal = q(/*raw*/ -3);
    value.events[0].discount = q(S / 2);
    let reference = reference_recursive_scalar_v1(&value).unwrap();
    assert_eq!(reference.hia_request().input().len(), 88);
    assert_eq!(reference.expected_output().len(), 80);
    assert_eq!(&reference.hia_request().input()[..8], b"NDUREC01");
    assert_eq!(&reference.expected_output()[..8], b"NDURSO01");
    assert_eq!(
        &reference.expected_output()[64..72],
        &(-2_i64).to_le_bytes()
    );
    assert_eq!(
        &reference.expected_output()[72..80],
        &(-3_i64).to_le_bytes()
    );
    assert!(
        check_hia_recursive_numeric_output_v1(&reference, 0, reference.expected_output()).is_ok()
    );
    let mut corrupt = reference.expected_output().to_vec();
    corrupt[32] = 1;
    assert_eq!(
        check_hia_recursive_numeric_output_v1(&reference, 0, &corrupt).unwrap_err(),
        RecursiveMeasureErrorV1::HiaOutputMismatch
    );
    let initial = reference.hia_request().initial_output();
    for status in 1..=6 {
        assert_eq!(
            check_hia_recursive_numeric_output_v1(&reference, status, initial).unwrap_err(),
            RecursiveMeasureErrorV1::HiaStatus(status)
        );
    }
    let mut changed = initial.to_vec();
    changed[0] ^= 1;
    assert_eq!(
        check_hia_recursive_numeric_output_v1(&reference, 4, &changed).unwrap_err(),
        RecursiveMeasureErrorV1::InvalidHiaBytes
    );
    assert_eq!(
        check_hia_recursive_numeric_output_v1(&reference, 7, initial).unwrap_err(),
        RecursiveMeasureErrorV1::InvalidHiaBytes
    );
}

#[test]
fn unknown_owner_unknown_price_and_incomplete_price_categories_reject() {
    let (spec, _) = fixture(&[vec![(1, 0, 1)]], &[1], /*common_mass*/ 1);
    let prepared = prepare_recursive_measure_v1(spec).unwrap();
    assert_eq!(
        resolve_recursive_measure_context_v1(&prepared, &SyntheticContextSource(None)).unwrap_err(),
        RecursiveMeasureErrorV1::UnknownOwner
    );
    let source = registered(&prepared, synthetic_prices());
    assert_eq!(
        resolve_recursive_measure_context_v1(&prepared, &source).unwrap_err(),
        RecursiveMeasureErrorV1::UnknownPricing
    );

    let mut spec = prepared.spec().clone();
    let prices = synthetic_prices();
    spec.costs.pricing_digest = Some(Digest32::of_bytes(&pricing_bytes(Some(&prices)).unwrap()));
    let prepared = prepare_recursive_measure_v1(spec).unwrap();
    let mut source = registered(&prepared, prices.clone());
    assert!(
        !resolve_recursive_measure_context_v1(&prepared, &source)
            .unwrap()
            .conditional_prices()
    );
    source.0.as_mut().unwrap().owner_id = id("unregistered-owner");
    assert_eq!(
        resolve_recursive_measure_context_v1(&prepared, &source).unwrap_err(),
        RecursiveMeasureErrorV1::UnknownOwner
    );
    let mut source = registered(&prepared, prices);
    source.0.as_mut().unwrap().pricing.pop();
    assert_eq!(
        resolve_recursive_measure_context_v1(&prepared, &source).unwrap_err(),
        RecursiveMeasureErrorV1::UnknownPricing
    );
}

#[test]
fn declared_scenario_prices_remain_conditional_and_duplicate_costs_reject() {
    let (mut spec, _) = fixture(&[vec![(1, 0, 1)]], &[1], /*common_mass*/ 1);
    let mut prices = synthetic_prices();
    prices[0].authority = WeightPriceAuthority::DeclaredScenario {
        declaration_digest: d("synthetic-declared-scenario"),
    };
    spec.costs.pricing_digest = Some(Digest32::of_bytes(&pricing_bytes(Some(&prices)).unwrap()));
    let prepared = prepare_recursive_measure_v1(spec).unwrap();
    assert!(
        resolve_recursive_measure_context_v1(&prepared, &registered(&prepared, prices))
            .unwrap()
            .conditional_prices()
    );
    let mut bad = prepared.spec().clone();
    bad.costs.accounts[1].accounting_id = bad.costs.accounts[0].accounting_id.clone();
    assert!(prepare_recursive_measure_v1(bad).is_err());
    let mut bad = prepared.spec().clone();
    bad.costs.accounts[0].treatment = RecursiveCostTreatmentV1::SharedSunkAtDecision;
    bad.costs.accounts[0].arm = RecursiveCostArmV1::Candidate;
    assert!(prepare_recursive_measure_v1(bad).is_err());
}

struct SyntheticHiaPort(BTreeMap<[u8; 32], HiaRecursiveObservationV1>);
impl RecursiveHiaOwnerPortV1 for SyntheticHiaPort {
    fn execute_recursive_scalar(
        &mut self,
        request: &HiaRecursiveRequestV1,
    ) -> Result<HiaRecursiveObservationV1, RecursiveMeasureErrorV1> {
        self.0
            .get(request.request_digest().as_array())
            .cloned()
            .ok_or(RecursiveMeasureErrorV1::BindingMismatch)
    }
}

#[test]
fn owner_port_agreement_is_explicit_and_never_native_authentication() {
    let (mut spec, inputs) = fixture(&[vec![(1, 0, 1)]], &[1], /*common_mass*/ 1);
    spec.execution_policy = RecursiveExecutionPolicyV1::RequireHiaOwnerPortAgreement;
    let prices = synthetic_prices();
    spec.costs.pricing_digest = Some(Digest32::of_bytes(&pricing_bytes(Some(&prices)).unwrap()));
    let prepared = prepare_recursive_measure_v1(spec).unwrap();
    let context =
        resolve_recursive_measure_context_v1(&prepared, &registered(&prepared, prices)).unwrap();
    let pair = evaluate_recursive_path_pair_reference_v1(&prepared, &inputs[0]).unwrap();
    assert_eq!(
        make_recursive_shard_v1(&prepared, vec![pair.clone()]).unwrap_err(),
        RecursiveMeasureErrorV1::MissingHiaEvidence
    );
    let observations = [
        mock_hia_observation(&prepared, pair.baseline(), "synthetic-exec-parent"),
        mock_hia_observation(&prepared, pair.candidate(), "synthetic-exec-candidate"),
    ];
    let mut port = SyntheticHiaPort(
        observations
            .iter()
            .map(|observation| (*observation.request_digest.as_array(), observation.clone()))
            .collect(),
    );
    let returned = [
        port.execute_recursive_scalar(pair.baseline().hia_request())
            .unwrap(),
        port.execute_recursive_scalar(pair.candidate().hia_request())
            .unwrap(),
    ];
    let native = bind_hia_recursive_pair_v1(&prepared, &context, pair.clone(), returned).unwrap();
    let cohort = merge_recursive_shards_v1(
        &prepared,
        &[make_recursive_shard_v1(&prepared, vec![native]).unwrap()],
    )
    .unwrap();
    assert_eq!(cohort.hia_owner_port_pairs(), 1);
    assert!(!cohort.native_execution_authenticated_by_this_module());
    assert!(!cohort.global_ndu_comparison_evaluated());
    assert!(!cohort.authority().grants_any());

    let mut wrong = observations.clone();
    wrong[0].target.owner_id = id("unknown-hia-owner");
    assert_eq!(
        bind_hia_recursive_pair_v1(&prepared, &context, pair.clone(), wrong).unwrap_err(),
        RecursiveMeasureErrorV1::UnknownHiaOwner
    );
    let mut wrong = observations.clone();
    wrong[0].request_digest = d("wrong-request");
    assert_eq!(
        bind_hia_recursive_pair_v1(&prepared, &context, pair.clone(), wrong).unwrap_err(),
        RecursiveMeasureErrorV1::BindingMismatch
    );
    let mut wrong = observations;
    wrong[1].output[64] ^= 1;
    assert_eq!(
        bind_hia_recursive_pair_v1(&prepared, &context, pair, wrong).unwrap_err(),
        RecursiveMeasureErrorV1::HiaOutputMismatch
    );
}

#[test]
fn counts_mass_and_wide_accumulator_have_explicit_limits() {
    let (spec, _) = fixture(&[vec![(1, 0, 0)]], &[1], /*common_mass*/ 1);
    let mut bad = spec.clone();
    bad.roots = vec![bad.roots[0].clone(); MAX_RECURSIVE_ROOTS_V1 + 1];
    assert_eq!(
        prepare_recursive_measure_v1(bad).unwrap_err(),
        RecursiveMeasureErrorV1::LimitExceeded("roots")
    );
    let mut bad = spec;
    bad.roots[0].path_pairs =
        vec![bad.roots[0].path_pairs[0].clone(); MAX_RECURSIVE_PATH_PAIRS_V1 + 1];
    assert_eq!(
        prepare_recursive_measure_v1(bad).unwrap_err(),
        RecursiveMeasureErrorV1::LimitExceeded("path pairs")
    );
    let mass = MAX_RECURSIVE_INTEGER_MASS_V1;
    let (spec, inputs) = fixture(&[vec![(mass, i64::MIN, i64::MAX)]], &[mass], mass);
    let prepared = prepare_recursive_measure_v1(spec).unwrap();
    let result = all_in_one(&prepared, &inputs);
    let denominator = mass * mass;
    let difference = i128::from(i64::MAX) - i128::from(i64::MIN);
    assert_eq!(result.delta().denominator(), denominator);
    assert_eq!(
        result.delta().numerator_raw(),
        i128::from(denominator) * difference
    );
    assert_eq!(
        result.delta().directed_raw_band().unwrap().upper_raw,
        difference
    );
    let (bad, _) = fixture(
        &[vec![(1, 0, 0)], vec![(1, 0, 0)]],
        &[1, u64::MAX],
        /*common_mass*/ 1,
    );
    assert_eq!(
        prepare_recursive_measure_v1(bad).unwrap_err(),
        RecursiveMeasureErrorV1::Arithmetic
    );
}

#[test]
fn complete_path_expectation_keeps_clip_inside_each_path() {
    let (mut spec, mut inputs) =
        fixture(&[vec![(1, 0, 0), (1, 0, 0)]], &[1], /*common_mass*/ 2);
    spec.context.lower = q(/*raw*/ 0);
    spec.context.upper = q(S);
    for (j, input) in inputs.iter_mut().enumerate() {
        for path in [&mut input.baseline, &mut input.candidate] {
            path.lower = q(/*raw*/ 0);
            path.upper = q(S);
            path.events[0].instant = q(S / 2);
            path.events[0].discount = q(S);
            path.terminal = q(if j == 0 { 0 } else { S });
        }
    }
    repin(&mut spec, &inputs);
    let prepared = prepare_recursive_measure_v1(spec).unwrap();
    let result = all_in_one(&prepared, &inputs);
    assert_eq!(result.candidate().numerator_raw(), i128::from(3 * S / 2));
    assert_eq!(result.candidate().denominator(), 2);
    assert_eq!(
        result.candidate().directed_raw_band().unwrap().lower_raw,
        i128::from(3 * S / 4)
    );
    let mut wrong_nested = inputs[0].candidate.clone();
    wrong_nested.terminal = q(S / 2);
    assert_eq!(
        reference_recursive_scalar_v1(&wrong_nested)
            .unwrap()
            .values()[0]
            .raw(),
        S
    );
}

#[test]
fn discounted_recursive_value_does_not_relabel_undiscounted_gain() {
    let (mut spec, mut inputs) = fixture(&[vec![(1, 0, 0)]], &[1], /*common_mass*/ 1);
    spec.context.lower = q(-4 * S);
    spec.context.upper = q(4 * S);
    let pair = &mut inputs[0];
    for (is_candidate, path) in [(false, &mut pair.baseline), (true, &mut pair.candidate)] {
        path.lower = q(-4 * S);
        path.upper = q(4 * S);
        path.events[0].instant = q(if is_candidate { -S } else { 0 });
        path.events[0].discount = q(S / 4);
        path.events.push(UtilityEvent {
            sequence: 2,
            event_digest: d(if is_candidate {
                "candidate-second"
            } else {
                "parent-second"
            }),
            preference_digest: d("synthetic-event-preference"),
            instant: q(if is_candidate { 9 * S / 4 } else { S }),
            discount: q(/*raw*/ 0),
        });
    }
    repin(&mut spec, &inputs);
    let prepared = prepare_recursive_measure_v1(spec).unwrap();
    let result = all_in_one(&prepared, &inputs);
    assert_eq!(result.baseline().numerator_raw(), i128::from(S / 4));
    assert_eq!(result.candidate().numerator_raw(), i128::from(-7 * S / 16));
    assert!(result.delta().numerator_raw() < 0);
    // The undiscounted sum would improve from S to 5*S/4.
}

#[test]
fn single_step_entry_is_separate_and_rejects_long_paths() {
    let value = path(0, 0, "single", 17);
    let full = reference_recursive_scalar_v1(&value).unwrap();
    let single = reference_recursive_single_step_v1(&value).unwrap();
    assert_eq!(full.expected_output(), single.expected_output());
    assert_eq!(full.hia_request().input(), single.hia_request().input());
    assert_eq!(
        single.hia_request().entrypoint(),
        "wsp_recursive_step_q32_v1"
    );
    assert_ne!(
        full.hia_request().request_digest(),
        single.hia_request().request_digest()
    );
    let mut long = value;
    let mut second = long.events[0].clone();
    second.sequence = 2;
    second.event_digest = d("synthetic-second-event");
    long.events.push(second);
    assert_eq!(
        reference_recursive_single_step_v1(&long).unwrap_err(),
        RecursiveMeasureErrorV1::LimitExceeded("single-step horizon")
    );
    let (mut spec, mut inputs) = fixture(&[vec![(1, 0, 1)]], &[1], /*common_mass*/ 1);
    spec.execution_policy = RecursiveExecutionPolicyV1::RequireHiaOwnerPortAgreement;
    spec.context.hia_target.as_mut().unwrap().kernel = RecursiveHiaKernelV1::SingleStepQ32V1;
    let prepared = prepare_recursive_measure_v1(spec.clone()).unwrap();
    let pair = evaluate_recursive_path_pair_reference_v1(&prepared, &inputs[0]).unwrap();
    assert_eq!(
        pair.baseline().hia_request().entrypoint(),
        HIA_RECURSIVE_STEP_ENTRY_V1
    );
    inputs[0].candidate = long;
    repin(&mut spec, &inputs);
    assert_eq!(
        prepare_recursive_measure_v1(spec).unwrap_err(),
        RecursiveMeasureErrorV1::LimitExceeded("single-step horizon")
    );
}
