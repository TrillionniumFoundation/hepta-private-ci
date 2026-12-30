// Offline structure probes. No actual observations are converted into receipts.
// The synthetic cases always miss the test policy's minimum sample count.
use CellRoleGateErrorV1 as Gate;
use CellRoleMetricKindV1 as Metric;
use CellRoleMetricUnitV1 as Unit;
use RoleSplitMetricBindingErrorV1 as Binding;
use RoleMetricPolicyErrorV1 as PolicyError;
const DENY: AuthorityPosture = AuthorityPosture::DENY_ALL;

fn token(label: &str) -> Digest32 {
    Digest32::of_parts(&[b"fixture.only.", label.as_bytes()])
}
fn id(label: &str) -> StableId { StableId::new(label).unwrap() }

fn exercise(role: CellRoleV1, kinds: &[Metric]) {
    let profile = CellRoleMetricProfileV1::standard_for_role(
        role, token("objective"), token("baseline"), token("policy-spec"), token("future"));
    profile.validate().unwrap();
    let receipt = CellRoleMetricReceiptV1 {
        cell_id: id("fixture.cell"), role, generation: Generation::new(3).unwrap(),
        proposer_id: id("fixture.a"), evaluator_id: id("fixture.b"),
        profile_digest: profile.content_digest().unwrap(), baseline_digest: profile.no_change_baseline_digest,
        evaluation_window_digest: profile.future_window_digest,
        metrics: kinds.iter().map(|&kind| CellRoleMetricV1 {
            kind, unit: kind.unit(), value: 0, sample_count: 1,
            observation_digest: token(&format!("observation.{}",kind.tag())),
        }).collect(),
        evidence_digest: token("evidence"), authority: DENY,
    };
    let policy = RoleMetricAcceptancePolicyV1::new(&profile,
        kinds.iter().map(|&kind| RoleMetricThresholdV1 {
            kind, direction: RoleMetricDirectionV1::AtLeast,
            threshold_value: 1, tolerance: 0, minimum_sample_count: 2,
        }).collect()).unwrap();
    let insufficient = policy.evaluate(&profile,&receipt).unwrap();
    assert_eq!(insufficient.disposition, RoleMetricDecisionDispositionV1::InsufficientEvidence);
    assert_eq!(insufficient.insufficient_metrics, kinds);
    assert_eq!(insufficient.authority, DENY);
    insufficient.validate_against(&policy,&profile,&receipt).unwrap();
    let mut changed = receipt.clone();
    for m in &mut changed.metrics { m.sample_count = 2; }
    let failed = policy.evaluate(&profile,&changed).unwrap();
    assert_eq!(failed.disposition, RoleMetricDecisionDispositionV1::Fail);
    assert_eq!(failed.failed_metrics, kinds);
    assert_eq!(failed.authority, DENY);
    let bindings = RoleSplitMetricBindingSetV1 {
        role, profile_digest: receipt.profile_digest,
        metric_receipt_digest: receipt.content_digest(&profile).unwrap(),
        observations: receipt.metrics.iter().map(|m| RoleSplitMetricObservationBindingV1 {
            kind: m.kind, observation_digest: m.observation_digest,
        }).collect(), authority: DENY,
    };
    bindings.validate_against(&profile,&receipt).unwrap();
    for (i, &kind) in kinds.iter().enumerate() {
        let mut incomplete = profile.clone();
        incomplete.required_metrics.remove(i);
        assert_eq!(incomplete.validate(), Err(Gate::MissingCanonicalMetric(kind)));
        let mut bad = receipt.clone();
        bad.metrics.remove(i);
        assert_eq!(bad.validate_structure_against(&profile), Err(Gate::MissingMetric(kind)));
        let mut duplicate = receipt.clone();
        duplicate.metrics.push(receipt.metrics[i].clone());
        assert_eq!(duplicate.validate_structure_against(&profile), Err(Gate::DuplicateMetric(kind)));
        let mut item = receipt.metrics[i].clone();
        item.unit = if item.unit == Unit::Ppm { Unit::Count } else { Unit::Ppm };
        assert_eq!(item.validate(), Err(Gate::MetricUnitMismatch(kind)));
        item.unit = kind.unit();
        item.sample_count = 0;
        assert_eq!(item.validate(), Err(Gate::ZeroSampleCount(kind)));
        item.sample_count = 1;
        item.observation_digest = Digest32::ZERO;
        assert!(item.validate().is_err());
        item.observation_digest = token("different");
        item.value = -1;
        assert_eq!(item.validate().is_ok(),kind == Metric::ValueBias);
        if kind.unit() == Unit::Ppm {
            item.value = 1_000_000;
            item.validate().unwrap();
            item.value += 1;
            assert_eq!(item.validate(), Err(Gate::InvalidMetricValue(kind)));
        }
        let mut b = bindings.clone();
        b.observations[i].observation_digest = token("swapped");
        assert_eq!(b.validate_against(&profile,&receipt), Err(Binding::ObservationMismatch(kind)));
        b.observations.remove(i);
        assert_eq!(b.validate_against(&profile,&receipt), Err(Binding::ObservationSetIncomplete));
    }

    let other = *ROLES.iter().find(|&&r| r != role).unwrap();
    let mut bad = receipt.clone();
    bad.role = other;
    assert!(matches!(bad.validate_structure_against(&profile),Err(Gate::MetricRoleMismatch { .. })));
    let mut bad = receipt.clone();
    bad.metrics[0].kind = Metric::standard_for_role(other)[0];
    bad.metrics[0].unit = bad.metrics[0].kind.unit();
    assert!(matches!(bad.validate_structure_against(&profile),Err(Gate::MetricRoleMismatch { .. })));
    let mut bad = receipt.clone();
    bad.proposer_id = bad.evaluator_id.clone();
    assert_eq!(bad.validate_structure_against(&profile),Err(Gate::EvaluatorIsProposer));
    let mut bad = receipt.clone();
    bad.evaluation_window_digest = token("other.window");
    assert_eq!(bad.validate_structure_against(&profile),Err(Gate::FutureWindowDigestMismatch));
    let mut bad = receipt.clone();
    bad.baseline_digest = token("other.baseline");
    assert_eq!(bad.validate_structure_against(&profile),Err(Gate::BaselineDigestMismatch));
    let mut bad = policy.clone();
    bad.thresholds.pop();
    assert_eq!(bad.validate_against(&profile), Err(PolicyError::MetricSetMismatch));
    // The same measurement is replayable for audit. Reuse across these
    // changed contexts must fail both decision and split binding checks.
    for change in 0..4 {
        let mut current = receipt.clone();
        match change {
            0 => current.generation = receipt.generation.next().unwrap(),
            1 => current.cell_id = id("fixture.other"),
            2 => current.evidence_digest = token("other.evidence"),
            _ => current.metrics[0].observation_digest = token("other.observation"),
        }
        assert_eq!(insufficient.validate_against(&policy,&profile,&current),
                   Err(PolicyError::DecisionBinding));
        assert_eq!(bindings.validate_against(&profile,&current),
                   Err(Binding::MetricReceiptDigestMismatch));
    }
}

fn main() {
    let mut tags = std::collections::BTreeSet::new();
    for &family in FAMILIES {
        println!("family\t{:?}\t{}", family, family.tag());
    }
    for &role in ROLES {
        let k = Metric::standard_for_role(role);
        let allowed = FAMILIES.iter().filter(|f| f.admits(role))
            .map(|f| format!("{f:?}")).collect::<Vec<_>>();
        assert_eq!(allowed.len(), if role == CellRoleV1::Communication { 7 } else { 1 });
        println!("role\t{role:?}\t{}\t{}",role.tag(),allowed.join(","));
        for &item in k {
            assert_eq!(item.role(), role);
            assert!(tags.insert(item.tag()));
            println!("metric\t{role:?}\t{item:?}\t{}\t{:?}\t{}",
                     item.tag(), item.unit(), item.permits_negative());
        }
        exercise(role,k);
    }
    assert_eq!((FAMILIES.len(), ROLES.len(), tags.len()),(7,11,56));
    assert_eq!(KINDS.len(),tags.len());
    for kind in KINDS { assert!(Metric::standard_for_role(kind.role()).contains(kind)); }
    println!("complete");
}
