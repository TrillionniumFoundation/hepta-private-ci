use super::*;
use pretty_assertions::assert_eq;

const SOURCES: [&[u8]; 5] = [
    b"synthetic trainer",
    b"identity-design ridge solver",
    b"synthetic two-cell graph",
    b"theta[11];derived W[3,2]",
    b"synthetic targets",
];

fn numbers(values: &[f64]) -> Vec<u8> {
    values
        .iter()
        .flat_map(|value| value.to_bits().to_be_bytes())
        .collect()
}

fn fixture() -> (HcsnHybridBindingV2, Vec<f64>, Vec<f64>) {
    let y = [1.2, 2.4, 3.6, 4.8, 6.0, 7.2];
    let digest = Digest32::of_bytes(b"synthetic admitted identity");
    let binding = HcsnHybridBindingV2 {
        operation_id: StableId::new("hybrid-fixture").expect("valid id"),
        request_digest: digest,
        training_code_digest: Digest32::of_bytes(SOURCES[0]),
        solver_code_digest: Digest32::of_bytes(SOURCES[1]),
        runtime_tuple_digest: digest,
        graph_digest: Digest32::of_bytes(SOURCES[2]),
        parameter_layout_digest: Digest32::of_bytes(SOURCES[3]),
        dataset_digest: Digest32::of_bytes(SOURCES[4]),
        target_matrix_digest: Digest32::of_bytes(&numbers(&y)),
        base_checkpoint_digest: digest,
        target_generation: Generation::new(2).expect("positive generation"),
        optimizer_steps: 2,
        logical_cells: 2,
        independent_parameters: 11,
        training_rows: 3,
        head_features: 3,
        head_outputs: 2,
        ridge_lambda: 0.2,
        stationarity_atol: 1e-12,
        stationarity_rtol: 1e-12,
    };
    let mut candidate = vec![0.1; 11];
    candidate.extend(y.iter().map(|target| target / (1.0 + binding.ridge_lambda)));
    // H=I gives an independently calculated ridge head. Gradient entries are
    // explicitly synthetic: this unit fixture is not an executed training job.
    let mut witness = vec![0.2; 22];
    witness.extend([1.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 1.0]);
    witness.extend(y);
    (binding, candidate, witness)
}

struct Wire {
    candidate: Vec<u8>,
    witness: Vec<u8>,
    receipt: Vec<u8>,
    handoff: Vec<u8>,
}

impl Wire {
    fn seal(&mut self, binding: &HcsnHybridBindingV2) {
        self.handoff = HANDOFF.to_vec();
        for digest in [
            binding.canonical_digest().expect("valid binding"),
            Digest32::of_bytes(&self.candidate),
            Digest32::of_bytes(&self.witness),
            Digest32::of_bytes(&self.receipt),
        ] {
            self.handoff.extend_from_slice(digest.as_array());
        }
    }

    fn evidence(&self) -> HcsnHybridEvidenceV2<'_> {
        HcsnHybridEvidenceV2 {
            training_source: SOURCES[0],
            solver_source: SOURCES[1],
            graph: SOURCES[2],
            parameter_layout: SOURCES[3],
            dataset: SOURCES[4],
            candidate: &self.candidate,
            witness: &self.witness,
            receipt: &self.receipt,
            handoff: &self.handoff,
        }
    }
}

fn wire(binding: &HcsnHybridBindingV2, candidate: &[f64], witness: &[f64]) -> Wire {
    let digest = binding.canonical_digest().expect("valid binding");
    let candidate = [CANDIDATE, digest.as_array(), &numbers(candidate)].concat();
    let witness = [
        WITNESS,
        digest.as_array(),
        Digest32::of_bytes(&candidate).as_array(),
        &u64::from(binding.optimizer_steps).to_be_bytes(),
        &u64::from(binding.logical_cells).to_be_bytes(),
        &numbers(witness),
    ]
    .concat();
    let mut wire = Wire {
        candidate,
        witness,
        receipt: b"synthetic receipt, no real training".to_vec(),
        handoff: Vec::new(),
    };
    wire.seal(binding);
    wire
}

#[test]
fn validates_separate_roles_and_recomputed_ridge_witness_without_authority() {
    let (binding, c, w) = fixture();
    let wire = wire(&binding, &c, &w);
    let result =
        validate_hcsn_hybrid_v2(&binding, &wire.evidence()).expect("valid numeric witness");
    assert_eq!(
        (
            result.independent_parameters,
            result.derived_parameters,
            result.total_parameters,
            result.posture
        ),
        (11, 6, 17, NonAuthorizingPosture::DENY_ALL)
    );
    assert!(result.normal_residual_max < 1e-14 && result.residual_budget_ratio_max <= 1.0);
    assert_eq!(
        crate::decode_hcsn_handoff_v1(&binding.operation_id, &wire.handoff),
        Err(crate::HcsnCandidateErrorV1::InvalidHandoff)
    );
}

#[test]
fn missing_or_changed_source_and_missing_identity_reject() {
    let (mut binding, c, w) = fixture();
    let wire = wire(&binding, &c, &w);
    let mut evidence = wire.evidence();
    evidence.training_source = &[];
    assert_eq!(
        validate_hcsn_hybrid_v2(&binding, &evidence),
        Err(HcsnHybridErrorV2::EvidenceLimit)
    );
    evidence.training_source = b"different source";
    assert_eq!(
        validate_hcsn_hybrid_v2(&binding, &evidence),
        Err(HcsnHybridErrorV2::SourceMismatch)
    );
    binding.solver_code_digest = Digest32::ZERO;
    assert_eq!(
        validate_hcsn_hybrid_v2(&binding, &wire.evidence()),
        Err(HcsnHybridErrorV2::InvalidBinding)
    );
}

#[test]
fn changed_policy_shape_and_wrong_solution_cannot_be_relabelled() {
    let (mut binding, mut c, w) = fixture();
    let original = wire(&binding, &c, &w);
    binding.ridge_lambda = 0.3;
    assert_eq!(
        validate_hcsn_hybrid_v2(&binding, &original.evidence()),
        Err(HcsnHybridErrorV2::IdentityMismatch)
    );
    let relabelled = wire(&binding, &c, &w);
    assert_eq!(
        validate_hcsn_hybrid_v2(&binding, &relabelled.evidence()),
        Err(HcsnHybridErrorV2::StationarityMismatch)
    );
    binding.ridge_lambda = 0.2;
    c[11] += 0.01;
    let altered = wire(&binding, &c, &w);
    assert_eq!(
        validate_hcsn_hybrid_v2(&binding, &altered.evidence()),
        Err(HcsnHybridErrorV2::StationarityMismatch)
    );
    binding.head_features = 4;
    let wrong_shape = wire(&binding, &c, &w);
    assert_eq!(
        validate_hcsn_hybrid_v2(&binding, &wrong_shape.evidence()),
        Err(HcsnHybridErrorV2::InvalidWire)
    );
}

#[test]
fn changed_bytes_duplicates_and_unconsumed_tail_reject() {
    let (binding, c, w) = fixture();
    for which in 0..4 {
        let mut changed = wire(&binding, &c, &w);
        let target = match which {
            0 => &mut changed.candidate,
            1 => &mut changed.witness,
            2 => &mut changed.receipt,
            3 => &mut changed.handoff,
            _ => unreachable!(),
        };
        target.push(0);
        assert_eq!(
            validate_hcsn_hybrid_v2(&binding, &changed.evidence()),
            Err(HcsnHybridErrorV2::IdentityMismatch)
        );
    }
    let mut duplicate = wire(&binding, &c, &w);
    duplicate.handoff.extend(duplicate.handoff.clone());
    assert_eq!(
        validate_hcsn_hybrid_v2(&binding, &duplicate.evidence()),
        Err(HcsnHybridErrorV2::IdentityMismatch)
    );
    let mut tail = wire(&binding, &c, &w);
    tail.witness.extend(0.0_f64.to_be_bytes());
    tail.seal(&binding);
    assert_eq!(
        validate_hcsn_hybrid_v2(&binding, &tail.evidence()),
        Err(HcsnHybridErrorV2::InvalidWire)
    );
}

#[test]
fn finite_canonical_values_target_identity_and_gradient_coverage_are_required() {
    let (binding, c, w) = fixture();
    for (index, value, error) in [
        (0, f64::NAN, HcsnHybridErrorV2::NonFinite),
        (0, -0.0, HcsnHybridErrorV2::InvalidWire),
        (31, 1.3, HcsnHybridErrorV2::TargetMismatch),
    ] {
        let mut changed = w.clone();
        changed[index] = value;
        let wire = wire(&binding, &c, &changed);
        assert_eq!(
            validate_hcsn_hybrid_v2(&binding, &wire.evidence()),
            Err(error)
        );
    }
    let short = wire(&binding, &c, &w[1..]);
    assert_eq!(
        validate_hcsn_hybrid_v2(&binding, &short.evidence()),
        Err(HcsnHybridErrorV2::InvalidWire)
    );
    let mut partial_cells = wire(&binding, &c, &w);
    let cells_start = WITNESS.len() + 64 + 8;
    partial_cells.witness[cells_start..cells_start + 8].copy_from_slice(&1u64.to_be_bytes());
    partial_cells.seal(&binding);
    assert_eq!(
        validate_hcsn_hybrid_v2(&binding, &partial_cells.evidence()),
        Err(HcsnHybridErrorV2::InvalidWire)
    );
    let mut overflow_c = c;
    let mut overflow_w = w;
    overflow_c[11] = 1e308;
    overflow_w[22] = 1e308;
    let overflow = wire(&binding, &overflow_c, &overflow_w);
    assert_eq!(
        validate_hcsn_hybrid_v2(&binding, &overflow.evidence()),
        Err(HcsnHybridErrorV2::NonFinite)
    );
}

#[test]
fn excessive_numeric_policy_dimensions_work_and_bytes_reject() {
    let (binding, c, w) = fixture();
    let original = wire(&binding, &c, &w);
    let edits: [fn(&mut HcsnHybridBindingV2); 6] = [
        |b| b.ridge_lambda = f64::INFINITY,
        |b| b.stationarity_rtol = 1e-7,
        |b| b.stationarity_atol = -0.0,
        |b| b.independent_parameters = u32::MAX,
        |b| {
            b.training_rows = u32::MAX;
            b.head_features = u32::MAX;
            b.head_outputs = u32::MAX;
        },
        |b| b.logical_cells = 1,
    ];
    for edit in edits {
        let mut altered = binding.clone();
        edit(&mut altered);
        assert_eq!(
            validate_hcsn_hybrid_v2(&altered, &original.evidence()),
            Err(HcsnHybridErrorV2::InvalidBinding)
        );
    }
    let huge = vec![0; MAX_BLOB + 1];
    let mut evidence = original.evidence();
    evidence.receipt = &huge;
    assert_eq!(
        validate_hcsn_hybrid_v2(&binding, &evidence),
        Err(HcsnHybridErrorV2::EvidenceLimit)
    );
}
