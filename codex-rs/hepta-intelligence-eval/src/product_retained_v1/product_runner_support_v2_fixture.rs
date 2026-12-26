//! Literal outputs of actual SNIPS-Q64-v2 public owners, never re-sealed here.
//! The restored Witness is the captured authored TEST authority, not a host.

use super::*;
use pretty_assertions::assert_eq;

macro_rules! captured {
    ($case:literal, $name:literal) => {
        include_bytes!(concat!(
            "../../tests/fixtures/support_v2_history/",
            $case,
            "/",
            $name
        ))
    };
}

pub(super) struct SavedCase {
    namespace: &'static str,
    files: &'static [(&'static str, &'static [u8])],
    holdout: &'static [u8],
    witness: &'static [u8],
}

pub(super) const E2: SavedCase = SavedCase {
    namespace: "support-v2-e2",
    files: &[
        ("inputs", captured!("e2-complete", "files/inputs")),
        (
            "support-v2-e2-holdout",
            captured!("e2-complete", "files/support-v2-e2-holdout"),
        ),
    ],
    holdout: captured!("e2-complete", "holdout-anchor.bin"),
    witness: captured!("e2-complete", "evaluation-witness.bin"),
};

pub(super) const COMPLETE: SavedCase = SavedCase {
    namespace: "support-v2-e3-e4",
    files: &[
        (
            "evaluation",
            captured!("e3-e4-complete", "files/evaluation"),
        ),
        (
            "publication",
            captured!("e3-e4-complete", "files/publication"),
        ),
        (
            "support-v2-e3-e4-holdout",
            captured!("e3-e4-complete", "files/support-v2-e3-e4-holdout"),
        ),
    ],
    holdout: captured!("e3-e4-complete", "holdout-anchor.bin"),
    witness: captured!("e3-e4-complete", "evaluation-witness.bin"),
};

pub(super) const NO_RESULT: SavedCase = SavedCase {
    namespace: "support-v2-e3-no-result",
    files: &[
        ("evaluation", captured!("e3-no-result", "files/evaluation")),
        (
            "support-v2-e3-no-result-holdout",
            captured!("e3-no-result", "files/support-v2-e3-no-result-holdout"),
        ),
    ],
    holdout: captured!("e3-no-result", "holdout-anchor.bin"),
    witness: captured!("e3-no-result", "evaluation-witness.bin"),
};

pub(super) struct Bytes<'a>(&'a [u8]);

impl<'a> Bytes<'a> {
    pub(super) fn domain(bytes: &'a [u8], domain: &[u8; 8]) -> Self {
        let mut reader = Self(bytes);
        assert_eq!(&reader.take::<8>(), domain);
        reader
    }
    pub(super) fn take<const N: usize>(&mut self) -> [u8; N] {
        let (head, tail) = self.0.split_at(N);
        self.0 = tail;
        head.try_into().expect("complete captured fixture field")
    }
    pub(super) fn end(self) {
        assert!(self.0.is_empty());
    }
}

fn witness(bytes: &[u8]) -> Witness {
    let mut reader = Bytes::domain(bytes, b"HPTWIT01");
    let count = u32::from_le_bytes(reader.take());
    assert_eq!(count, 1);
    let anchors = vec![(
        Digest32::from_array(reader.take()),
        HoldoutAnchorV1 {
            sequence: u64::from_le_bytes(reader.take()),
            head: Digest32::from_array(reader.take()),
        },
    )];
    let anchor_reads = u64::from_le_bytes(reader.take());
    let cas_calls = u64::from_le_bytes(reader.take());
    let reject = reader.take::<1>()[0];
    let commit_then_error = u64::from_le_bytes(reader.take());
    assert_eq!((reject, commit_then_error), (0, 0));
    reader.end();
    Witness {
        anchors: Arc::new(Mutex::new(anchors)),
        anchor_reads: Arc::new(AtomicU64::new(anchor_reads)),
        anchor_cas_calls: Arc::new(AtomicU64::new(cas_calls)),
        reject_finish_once: Arc::new(AtomicBool::new(false)),
        commit_then_error_on: Arc::new(AtomicU64::new(0)),
    }
}

pub(super) fn restore(saved: &SavedCase) -> TestResult<(Case, Runner)> {
    let mut case = quantized_support_case()?;
    for (name, bytes) in saved.files {
        fs::write(case.files.0.join(name), bytes)?;
    }
    case.witness = witness(saved.witness);
    let mut reader = Bytes::domain(saved.holdout, b"HEPTHA01");
    let minimum = FinalHoldoutCasAnchorV1 {
        fence_generation: u64::from_le_bytes(reader.take()),
        record_count: u64::from_le_bytes(reader.take()),
        state_digest: Digest32::from_array(reader.take()),
    };
    reader.end();
    // This original owner fence transition precedes each no-append snapshot.
    let runner = case.reopen_runner(saved.namespace, minimum)?;
    Ok((case, runner))
}

pub(super) fn snips_q64_evaluation(case: &Case, runner: &Runner) -> RetentionResult<RetainedV2> {
    runner.recover_snips_q64_retained_evaluation_v2_readonly(
        ProductInputRetentionStorageV1 {
            file: case
                .files
                .open("evaluation")
                .map_err(|error| ProductInputRetentionErrorV1::Io(error.kind()))?,
            authority: case.witness.clone(),
        },
        &case.frozen,
        &case.fixture.candidate_plan,
        &case.fixture.baseline_plan,
        case.v2_policy(),
    )
}

pub(super) fn publication_case() -> PublicationCase {
    let mut case = PublicationCase::new("publication");
    case.witness.inner = witness(captured!("e3-e4-complete", "publication-witness.bin"));
    assert_eq!(
        captured!("e3-e4-complete", "publication-reject-flag.bin"),
        &[0]
    );
    case
}

pub(super) const RESULT: &[u8] = captured!("e3-e4-complete", "product-result.bin");
pub(super) const METADATA: &[u8] = captured!("e3-e4-complete", "result-metadata.bin");
pub(super) const CAPSULE: &[u8] = captured!("e3-e4-complete", "qualification-capsule.bin");

pub(super) fn tiny_current_case() -> TestResult<Case> {
    let mut case = Case::new()?;
    let inputs = case
        .fixture
        .provider
        .inputs
        .as_mut()
        .expect("fresh fixture");
    inputs.targets.truncate(2);
    inputs.assignments.truncate(2);
    for rows in [
        &mut inputs.candidate_observations,
        &mut inputs.baseline_observations,
    ] {
        rows.truncate(2);
        for row in rows {
            row.finalized_outcome = Some(FixedQ32::from_raw(1 << 31));
            row.actions[0].behavior_probability = ProbabilityQ32::from_raw(3 << 30)?;
            row.actions[1].behavior_probability = ProbabilityQ32::from_raw(1 << 30)?;
            row.actions[0].evaluation_probability = ProbabilityQ32::from_raw(1)?;
            row.actions[1].evaluation_probability = ProbabilityQ32::from_raw((1 << 32) - 1)?;
        }
    }
    Ok(case)
}

#[derive(Default)]
pub(super) struct UntouchedProvider {
    pub(super) manifest_calls: usize,
    pub(super) release_calls: usize,
}

impl FinalHoldoutProviderV1 for UntouchedProvider {
    fn manifest_digest(&mut self) -> Result<Digest32, ProductProviderErrorV1> {
        self.manifest_calls += 1;
        Err(ProductProviderErrorV1::Rejected)
    }
    fn release_after_consumption(
        &mut self,
        _: &FinalHoldoutJournalReceiptV1,
    ) -> Result<TemporalComparisonInputsV1, ProductProviderErrorV1> {
        self.release_calls += 1;
        Err(ProductProviderErrorV1::Rejected)
    }
}

pub(super) fn quantized_support_case() -> TestResult<Case> {
    let mut case = Case::new()?;
    let inputs = case
        .fixture
        .provider
        .inputs
        .as_mut()
        .ok_or_else(|| std::io::Error::other("unreleased original fixture"))?;
    inputs.targets.truncate(2);
    inputs.assignments.truncate(2);
    for observations in [
        &mut inputs.candidate_observations,
        &mut inputs.baseline_observations,
    ] {
        observations.truncate(2);
        // Authored probability fixture: rounded weights both equal 2 raw,
        // but true ESS is 83953181896914028609/44600127879872266169 < 2.
        for (row, (behavior, evaluation)) in observations
            .iter_mut()
            .zip([(2_863_311_530_u64, 1_u64), (3_435_973_837_u64, 2_u64)])
        {
            row.finalized_outcome = Some(FixedQ32::from_raw(1 << 31));
            row.actions[0].behavior_probability = ProbabilityQ32::from_raw(behavior)?;
            row.actions[1].behavior_probability = ProbabilityQ32::from_raw((1 << 32) - behavior)?;
            row.actions[0].evaluation_probability = ProbabilityQ32::from_raw(evaluation)?;
            row.actions[1].evaluation_probability =
                ProbabilityQ32::from_raw((1 << 32) - evaluation)?;
        }
    }
    // These are new authored plans, frozen before any owner or retained file.
    // The unchosen action in row 2 requires the original all-action cap of 5.
    for plan in [
        &mut case.fixture.candidate_plan,
        &mut case.fixture.baseline_plan,
    ] {
        plan.ope.minimum_ess = FixedQ32::from_raw(2_i64 << 32);
        plan.ope.maximum_weight = FixedQ32::from_raw(5_i64 << 32);
        plan.plan_digest = plan.canonical_digest()?;
    }
    case.frozen = freeze_product_evaluation_plan_v1(
        case.fixture.cross_fold.clone(),
        case.fixture.roles.clone(),
        case.fixture.sources.clone(),
        &case.fixture.candidate_plan,
        &case.fixture.baseline_plan,
    )?;
    Ok(case)
}
