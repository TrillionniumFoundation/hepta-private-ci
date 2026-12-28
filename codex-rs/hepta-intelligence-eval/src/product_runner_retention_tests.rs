//! Real runner and File lifecycle checks. The independently surviving in-process
//! test authority implements the original contract; it is not a deployed authority.
use super::*;

use std::fs;
use std::fs::File;
use std::fs::OpenOptions;
use std::path::PathBuf;
use std::sync::atomic::AtomicBool;
use std::sync::atomic::AtomicU64;
use std::sync::atomic::Ordering;

use crate::DurableHoldoutError;
use crate::FinalHoldoutCasAnchorV1;
use crate::HoldoutAnchorAuthorityV1;
use crate::HoldoutAnchorV1;
use crate::LockedFileFinalHoldoutCasStoreV1;
use crate::product_input_codec;
use crate::product_input_codec::InputCodecLimitsV1;
use crate::product_input_journal::FileProductInputJournalV1;
use crate::product_input_journal::ProductComputeAttemptV1;
use crate::product_input_journal::ProductComputeOutcomeV1;
use crate::product_input_journal::ProductInputJournalAnchorV1;
use crate::product_input_journal::ProductInputJournalLimitsV1;
use pretty_assertions::assert_eq;

type TestResult<T = ()> = Result<T, Box<dyn std::error::Error>>;
type Runner = ProductEvaluationRunnerV1<LockedFileFinalHoldoutCasStoreV1>;
type Retained = RetainedProductEvaluationInputsV1<Witness>;
type RetentionResult<T> = Result<T, ProductInputRetentionErrorV1>;

#[derive(Clone, Default)]
struct Witness {
    anchors: Arc<Mutex<Vec<(Digest32, HoldoutAnchorV1)>>>,
    anchor_reads: Arc<AtomicU64>,
    anchor_cas_calls: Arc<AtomicU64>,
    reject_finish_once: Arc<AtomicBool>,
    commit_then_error_on: Arc<AtomicU64>,
}

impl HoldoutAnchorAuthorityV1 for Witness {
    fn current_anchor(
        &mut self,
        binding: Digest32,
    ) -> Result<HoldoutAnchorV1, DurableHoldoutError> {
        self.anchor_reads.fetch_add(/*val*/ 1, Ordering::SeqCst);
        let anchors = self
            .anchors
            .lock()
            .map_err(|_| DurableHoldoutError::Poisoned)?;
        Ok(anchors
            .iter()
            .find(|(key, _)| *key == binding)
            .map(|(_, anchor)| *anchor)
            .unwrap_or(HoldoutAnchorV1 {
                sequence: 0,
                head: Digest32::ZERO,
            }))
    }

    fn compare_and_swap_anchor(
        &mut self,
        binding: Digest32,
        expected: HoldoutAnchorV1,
        next: HoldoutAnchorV1,
    ) -> Result<bool, DurableHoldoutError> {
        self.anchor_cas_calls.fetch_add(/*val*/ 1, Ordering::SeqCst);
        let mut anchors = self
            .anchors
            .lock()
            .map_err(|_| DurableHoldoutError::Poisoned)?;
        let position = anchors.iter().position(|(key, _)| *key == binding);
        let current = position
            .map(|index| anchors[index].1)
            .unwrap_or(HoldoutAnchorV1 {
                sequence: 0,
                head: Digest32::ZERO,
            });
        if current != expected {
            return Ok(false);
        }
        // A definite original-authority CAS rejection, without changing files
        // or adding a test hook to production. Sequence 5 is the first Finish.
        if next.sequence == 5
            && self
                .reject_finish_once
                .swap(/*val*/ false, Ordering::SeqCst)
        {
            return Ok(false);
        }
        match position {
            Some(index) => anchors[index].1 = next,
            None => anchors.push((binding, next)),
        }
        if self.commit_then_error_on.load(Ordering::SeqCst) == next.sequence {
            self.commit_then_error_on.store(/*val*/ 0, Ordering::SeqCst);
            return Err(DurableHoldoutError::Indeterminate);
        }
        Ok(true)
    }
}

static NEXT_DIRECTORY: AtomicU64 = AtomicU64::new(0);

struct Files(PathBuf);

impl Files {
    fn new() -> std::io::Result<Self> {
        let path = std::env::temp_dir().join(format!(
            "hepta-retained-evaluation-{}-{}",
            std::process::id(),
            NEXT_DIRECTORY.fetch_add(/*val*/ 1, Ordering::Relaxed),
        ));
        fs::create_dir(&path)?;
        Ok(Self(path))
    }

    fn create(&self, name: &str) -> std::io::Result<File> {
        OpenOptions::new()
            .create_new(true)
            .read(true)
            .write(true)
            .open(self.0.join(name))
    }

    fn open(&self, name: &str) -> std::io::Result<File> {
        OpenOptions::new()
            .read(true)
            .write(true)
            .open(self.0.join(name))
    }

    fn read(&self, name: &str) -> std::io::Result<Vec<u8>> {
        fs::read(self.0.join(name))
    }
}

impl Drop for Files {
    fn drop(&mut self) {
        let _ = fs::remove_dir_all(&self.0);
    }
}

fn fence(generation: u64) -> HoldoutWriterFenceV1 {
    HoldoutWriterFenceV1 {
        owner_id: id("retained-evaluation-test-owner"),
        generation,
        lease_digest: digest(&format!("retained-lease-{generation}")),
    }
}

struct Case {
    fixture: Fixture,
    frozen: ProductFrozenEvaluationPlanV1,
    policy: ProductInputRetentionPolicyV1,
    files: Files,
    witness: Witness,
}

impl Case {
    fn new() -> TestResult<Self> {
        let fixture = fixture();
        let frozen = freeze_product_evaluation_plan_v1(
            fixture.cross_fold.clone(),
            fixture.roles.clone(),
            fixture.sources.clone(),
            &fixture.candidate_plan,
            &fixture.baseline_plan,
        )?;
        Ok(Self {
            fixture,
            frozen,
            files: Files::new()?,
            witness: Witness::default(),
            policy: ProductInputRetentionPolicyV1 {
                source_profile: digest("original-retained-input-profile"),
                limits: ProductInputRetentionLimitsV1 {
                    training_rows: 512,
                    evaluation_rows: 128,
                    actions_per_row: 16,
                    action_cells: 2048,
                    snapshot_ids: 16,
                    future_window_ids: 16,
                    encoded_bytes: 2 * 1024 * 1024,
                    max_recorded_compute_attempts: 2,
                },
            },
        })
    }

    // Author the fresh cohort before any runner or retained file is created.
    // Historical readers use the plan from the original captured result.
    fn freeze_authored_holdout_cohort(&mut self) -> TestResult {
        let inputs = self
            .fixture
            .provider
            .inputs
            .as_ref()
            .ok_or_else(|| std::io::Error::other("fresh authored holdout inputs"))?;
        let final_window = &self.fixture.cross_fold.final_holdout_window_id;
        let final_fold = self
            .fixture
            .cross_fold
            .folds
            .iter_mut()
            .find(|fold| fold.holdout_windows.contains(final_window))
            .ok_or_else(|| std::io::Error::other("fresh final holdout fold"))?;
        final_fold.holdout_principals = inputs
            .targets
            .iter()
            .map(|row| row.principal_lineage.clone())
            .collect();
        final_fold.holdout_episodes = inputs
            .targets
            .iter()
            .map(|row| row.episode_lineage.clone())
            .collect();
        self.frozen = freeze_product_evaluation_plan_v1(
            self.fixture.cross_fold.clone(),
            self.fixture.roles.clone(),
            self.fixture.sources.clone(),
            &self.fixture.candidate_plan,
            &self.fixture.baseline_plan,
        )?;
        Ok(())
    }

    fn runner(&self, namespace: &str) -> TestResult<Runner> {
        let store = LockedFileFinalHoldoutCasStoreV1::create(
            self.files.create(&format!("{namespace}-holdout"))?,
            digest(namespace),
        )?;
        let owner = FencedFinalHoldoutOwnerV1::initialize(
            store,
            digest(namespace),
            fence(/*generation*/ 1),
        )?;
        Ok(ProductEvaluationRunnerV1::new(owner))
    }

    fn reopen_runner(
        &self,
        namespace: &str,
        minimum: FinalHoldoutCasAnchorV1,
    ) -> TestResult<Runner> {
        let store = LockedFileFinalHoldoutCasStoreV1::recover(
            self.files.open(&format!("{namespace}-holdout"))?,
            digest(namespace),
            Some(minimum),
        )?;
        let owner =
            FencedFinalHoldoutOwnerV1::recover(store, digest(namespace), fence(/*generation*/ 2))?;
        Ok(ProductEvaluationRunnerV1::new(owner))
    }

    fn create<S: FinalHoldoutCasStoreV1>(
        &self,
        runner: &ProductEvaluationRunnerV1<S>,
        name: &str,
    ) -> RetentionResult<Retained> {
        let file = self
            .files
            .create(name)
            .map_err(|error| ProductInputRetentionErrorV1::Io(error.kind()))?;
        runner.create_retained_inputs(
            ProductInputRetentionStorageV1 {
                file,
                authority: self.witness.clone(),
            },
            &self.frozen,
            &self.fixture.candidate_plan,
            &self.fixture.baseline_plan,
            self.policy,
        )
    }

    fn recover<S: FinalHoldoutCasStoreV1>(
        &self,
        runner: &ProductEvaluationRunnerV1<S>,
        name: &str,
    ) -> RetentionResult<Retained> {
        let file = self
            .files
            .open(name)
            .map_err(|error| ProductInputRetentionErrorV1::Io(error.kind()))?;
        runner.recover_retained_inputs(
            ProductInputRetentionStorageV1 {
                file,
                authority: self.witness.clone(),
            },
            &self.frozen,
            &self.fixture.candidate_plan,
            &self.fixture.baseline_plan,
            self.policy,
        )
    }

    fn start<S: FinalHoldoutCasStoreV1>(
        &mut self,
        runner: &mut ProductEvaluationRunnerV1<S>,
        retained: &mut Retained,
    ) -> RetentionResult<RetainedProductTemporalEvaluationV1> {
        runner.start_retained_temporal_comparison(
            &self.frozen,
            &self.fixture.candidate_plan,
            &self.fixture.baseline_plan,
            retained,
            &mut self.fixture.provider,
        )
    }

    fn recompute<S: FinalHoldoutCasStoreV1>(
        &self,
        runner: &mut ProductEvaluationRunnerV1<S>,
        retained: &mut Retained,
    ) -> RetentionResult<RetainedProductTemporalEvaluationV1> {
        runner.recompute_retained_temporal_comparison(
            &self.frozen,
            &self.fixture.candidate_plan,
            &self.fixture.baseline_plan,
            retained,
        )
    }

    fn codec_limits(&self) -> InputCodecLimitsV1 {
        let limits = self.policy.limits;
        InputCodecLimitsV1 {
            training_rows: limits.training_rows,
            evaluation_rows: limits.evaluation_rows,
            actions_per_row: limits.actions_per_row,
            action_cells: limits.action_cells,
            snapshot_ids: limits.snapshot_ids,
            future_window_ids: limits.future_window_ids,
            encoded_bytes: limits.encoded_bytes,
        }
    }

    fn original_raw_digest(&self) -> TestResult<Digest32> {
        let inputs = match self.fixture.provider.inputs.as_ref() {
            Some(inputs) => inputs,
            None => panic!("the original fixture has already released its inputs"),
        };
        Ok(Digest32::of_bytes(&product_input_codec::encode(
            inputs,
            self.codec_limits(),
        )?))
    }

    fn read_attempts(&self, name: &str) -> TestResult<Vec<ProductComputeAttemptV1>> {
        // Observe the genuine private journal after dropping its runner-owned
        // handle. The anchor comes from the independently surviving test authority.
        let (job, anchor) = {
            let anchors = self
                .witness
                .anchors
                .lock()
                .map_err(|_| std::io::Error::other("test authority lock"))?;
            match anchors.as_slice() {
                [entry] => *entry,
                _ => panic!("attempt readback requires the single test job"),
            }
        };
        let journal = FileProductInputJournalV1::recover(
            self.files.open(name)?,
            job,
            ProductInputJournalLimitsV1 {
                max_input_bytes: self.codec_limits().maximum_encoded_len()?,
                max_attempts: self.policy.limits.max_recorded_compute_attempts,
            },
            ProductInputJournalAnchorV1 {
                sequence: anchor.sequence - 1,
                head: anchor.head,
            },
        )
        .map_err(|error| std::io::Error::other(format!("journal readback: {error:?}")))?;
        Ok(journal.attempts().to_vec())
    }
}

#[test]
fn fresh_retention_runs_the_original_computation_on_actual_provider_inputs() -> TestResult {
    let mut case = Case::new()?;
    let mut ordinary = case.runner("ordinary")?;
    let mut provider = fixture().provider;
    let original = ordinary.evaluate_temporal_comparison_strict_support_v3(
        &case.frozen,
        &case.fixture.candidate_plan,
        &case.fixture.baseline_plan,
        &mut provider,
    )?;
    let expected_raw = case.original_raw_digest()?;
    let mut runner = case.runner("retained")?;
    let mut retained = case.create(&runner, "inputs")?;
    let actual = case.start(&mut runner, &mut retained)?;
    assert_eq!(actual.receipt(), &original);
    assert_eq!(actual.raw_inputs_digest(), expected_raw);
    assert_eq!(retained.raw_inputs_digest(), Some(expected_raw));
    assert_eq!(
        actual.origin(),
        ProductEvaluationInputOriginV1::FreshProvider
    );
    assert_eq!(actual.attempt_id(), 1);
    assert_eq!(actual.input_anchor(), retained.anchor());
    assert_eq!(case.fixture.provider.release_count, 1);
    assert!(matches!(
        case.start(&mut runner, &mut retained),
        Err(ProductInputRetentionErrorV1::AlreadyStarted)
    ));
    assert_eq!(case.fixture.provider.release_count, 1);
    Ok(())
}

#[test]
fn cold_file_reopen_recomputes_as_new_work_under_the_original_owner() -> TestResult {
    let mut case = Case::new()?;
    let mut runner = case.runner("cold")?;
    let mut retained = case.create(&runner, "inputs")?;
    let first = case.start(&mut runner, &mut retained)?;
    let minimum = runner.holdout_anchor();
    let before = case.files.read("inputs")?;
    drop(retained);
    drop(runner);
    let mut runner = case.reopen_runner("cold", minimum)?;
    let mut retained = case.recover(&runner, "inputs")?;
    assert_eq!(case.files.read("inputs")?, before);
    let second = case.recompute(&mut runner, &mut retained)?;
    assert_eq!(second.receipt(), first.receipt());
    assert_eq!(second.raw_inputs_digest(), first.raw_inputs_digest());
    assert_eq!(
        second.origin(),
        ProductEvaluationInputOriginV1::RetainedInputs
    );
    assert_eq!(second.attempt_id(), 2);
    assert_eq!(case.fixture.provider.release_count, 1);
    let before = case.files.read("inputs")?;
    let anchor = retained.anchor();
    assert!(matches!(
        case.recompute(&mut runner, &mut retained),
        Err(ProductInputRetentionErrorV1::Capacity)
    ));
    assert_eq!(retained.anchor(), anchor);
    assert_eq!(case.files.read("inputs")?, before);
    Ok(())
}

#[test]
fn same_consumption_digest_cannot_move_retained_inputs_between_namespaces() -> TestResult {
    let mut case = Case::new()?;
    let mut a = case.runner("namespace-a")?;
    let mut b = case.runner("namespace-b")?;
    let mut retained_a = case.create(&a, "inputs-a")?;
    let retained_b = case.create(&b, "inputs-b")?;
    let actual = case.start(&mut a, &mut retained_a)?;
    let consumed_b = b.holdout.consume(&case.frozen.frozen_plan)?;
    assert_eq!(
        actual.receipt().holdout.record_digest,
        consumed_b.record_digest
    );
    drop(retained_a);
    drop(retained_b);
    let before = case.files.read("inputs-a")?;
    assert!(matches!(
        case.recover(&b, "inputs-a"),
        Err(ProductInputRetentionErrorV1::Binding("input journal"))
    ));
    assert_eq!(case.files.read("inputs-a")?, before);
    let retained_a = case.recover(&a, "inputs-a")?;
    assert_eq!(
        retained_a.raw_inputs_digest(),
        Some(actual.raw_inputs_digest())
    );
    Ok(())
}

#[test]
fn prepared_consumption_and_missing_release_response_never_release_again() -> TestResult {
    #[derive(Clone, Copy)]
    enum Incomplete {
        Prepared,
        ProviderRejected,
        StorageCapacity,
    }
    for phase in [
        Incomplete::Prepared,
        Incomplete::ProviderRejected,
        Incomplete::StorageCapacity,
    ] {
        let mut case = Case::new()?;
        if matches!(phase, Incomplete::StorageCapacity) {
            // Legal original provider response has four training rows. This
            // policy bounds retained bytes, not the provider's prior allocation.
            case.policy.limits.training_rows = 3;
        }
        let mut runner = case.runner("unknown")?;
        let mut retained = case.create(&runner, "inputs")?;
        let expected_releases = match phase {
            Incomplete::Prepared => {
                runner.holdout.consume(&case.frozen.frozen_plan)?;
                0
            }
            Incomplete::ProviderRejected => {
                case.fixture.provider.inputs = None;
                assert!(matches!(
                    case.start(&mut runner, &mut retained),
                    Err(ProductInputRetentionErrorV1::Evaluation(
                        ProductEvaluationError::Provider(ProductProviderErrorV1::Rejected)
                    ))
                ));
                1
            }
            Incomplete::StorageCapacity => {
                assert!(matches!(
                    case.start(&mut runner, &mut retained),
                    Err(ProductInputRetentionErrorV1::Capacity)
                ));
                1
            }
        };
        let minimum = runner.holdout_anchor();
        let before = case.files.read("inputs")?;
        drop(retained);
        drop(runner);
        let mut runner = case.reopen_runner("unknown", minimum)?;
        let mut retained = case.recover(&runner, "inputs")?;
        assert!(matches!(
            case.start(&mut runner, &mut retained),
            Err(ProductInputRetentionErrorV1::UnknownRelease)
        ));
        assert!(matches!(
            case.recompute(&mut runner, &mut retained),
            Err(ProductInputRetentionErrorV1::UnknownRelease)
        ));
        assert_eq!(case.fixture.provider.release_count, expected_releases);
        assert_eq!(retained.raw_inputs_digest(), None);
        assert_eq!(case.files.read("inputs")?, before);
    }
    Ok(())
}

#[test]
fn exact_plan_policy_and_current_holdout_fence_are_required() -> TestResult {
    let mut case = Case::new()?;
    let store = MemoryCas::default();
    let binding = digest("current-holdout-owner");
    let owner =
        FencedFinalHoldoutOwnerV1::initialize(store.clone(), binding, fence(/*generation*/ 1))?;
    let mut runner = ProductEvaluationRunnerV1::new(owner);
    let mut retained = case.create(&runner, "inputs")?;
    case.start(&mut runner, &mut retained)?;
    let before = case.files.read("inputs")?;
    let mut changed_plan = case.fixture.candidate_plan.clone();
    changed_plan.ope.outcome_watermark += 1;
    changed_plan.plan_digest = changed_plan.canonical_digest()?;
    assert!(matches!(
        runner.recompute_retained_temporal_comparison(
            &case.frozen,
            &changed_plan,
            &case.fixture.baseline_plan,
            &mut retained,
        ),
        Err(ProductInputRetentionErrorV1::Binding(
            "retained execution plan"
        ))
    ));
    drop(retained);
    let mut changed_limits = case.policy.limits;
    changed_limits.encoded_bytes += 1; // Same effective codec bound, distinct declared policy.
    for policy in [
        ProductInputRetentionPolicyV1 {
            source_profile: digest("different-profile"),
            ..case.policy
        },
        ProductInputRetentionPolicyV1 {
            limits: changed_limits,
            ..case.policy
        },
    ] {
        let result = runner.recover_retained_inputs(
            ProductInputRetentionStorageV1 {
                file: case.files.open("inputs")?,
                authority: case.witness.clone(),
            },
            &case.frozen,
            &case.fixture.candidate_plan,
            &case.fixture.baseline_plan,
            policy,
        );
        assert!(matches!(
            result,
            Err(ProductInputRetentionErrorV1::Binding(_))
        ));
    }
    let mut retained = case.recover(&runner, "inputs")?;
    let _new_owner = FencedFinalHoldoutOwnerV1::recover(store, binding, fence(/*generation*/ 2))?;
    let anchor = retained.anchor();
    assert!(matches!(
        case.recompute(&mut runner, &mut retained),
        Err(ProductInputRetentionErrorV1::Evaluation(
            ProductEvaluationError::Holdout(FencedHoldoutError::StaleFence)
        ))
    ));
    assert_eq!(retained.anchor(), anchor);
    assert_eq!(case.files.read("inputs")?, before);
    Ok(())
}

#[test]
fn ignored_provider_fields_change_retained_bytes_without_changing_estimator_receipt() -> TestResult
{
    let mut original = Case::new()?;
    let mut changed = Case::new()?;
    let inputs = match changed.fixture.provider.inputs.as_mut() {
        Some(inputs) => inputs,
        None => panic!("original fixture inputs are required"),
    };
    inputs.candidate_observations[0].actions[0].predicted_outcome = FixedQ32::from_raw(i64::MIN);
    inputs.baseline_observations[0].outcome_model_evidence = digest("different-unused-model");
    let raw_original = original.original_raw_digest()?;
    let raw_changed = changed.original_raw_digest()?;
    assert_ne!(raw_original, raw_changed);
    let mut a = original.runner("original")?;
    let mut b = changed.runner("changed")?;
    let mut retained_a = original.create(&a, "inputs")?;
    let mut retained_b = changed.create(&b, "inputs")?;
    let result_a = original.start(&mut a, &mut retained_a)?;
    let result_b = changed.start(&mut b, &mut retained_b)?;
    assert_eq!(result_a.receipt(), result_b.receipt());
    assert_eq!(result_a.raw_inputs_digest(), raw_original);
    assert_eq!(result_b.raw_inputs_digest(), raw_changed);
    Ok(())
}

#[test]
fn finish_without_independent_ack_withholds_result_and_rejects_unacknowledged_tail() -> TestResult {
    let mut case = Case::new()?;
    let mut runner = case.runner("unacknowledged-finish")?;
    let mut retained = case.create(&runner, "inputs")?;
    case.witness
        .reject_finish_once
        .store(/*val*/ true, Ordering::SeqCst);
    assert!(matches!(
        case.start(&mut runner, &mut retained),
        Err(ProductInputRetentionErrorV1::Indeterminate)
    ));
    assert_eq!(case.fixture.provider.release_count, 1);
    let before = case.files.read("inputs")?;
    assert!(matches!(
        case.recompute(&mut runner, &mut retained),
        Err(ProductInputRetentionErrorV1::Indeterminate)
    ));
    drop(retained);
    assert!(matches!(
        case.recover(&runner, "inputs"),
        Err(ProductInputRetentionErrorV1::Indeterminate)
    ));
    assert_eq!(case.files.read("inputs")?, before);
    Ok(())
}

#[test]
fn committed_authority_with_lost_ack_recovers_only_the_original_durable_phase() -> TestResult {
    #[derive(Clone, Copy)]
    enum Phase {
        Header,
        Release,
        Inputs,
        Begin,
        Finish,
    }
    for (sequence, phase) in [
        (1, Phase::Header),
        (2, Phase::Release),
        (3, Phase::Inputs),
        (4, Phase::Begin),
        (5, Phase::Finish),
    ] {
        let mut case = Case::new()?;
        let expected_raw = case.original_raw_digest()?;
        let mut runner = case.runner("committed-lost-ack")?;
        case.witness
            .commit_then_error_on
            .store(sequence, Ordering::SeqCst);
        let creation = case.create(&runner, "inputs");
        if matches!(phase, Phase::Header) {
            assert!(matches!(
                creation,
                Err(ProductInputRetentionErrorV1::Authority(
                    DurableHoldoutError::Indeterminate
                ))
            ));
        } else {
            let mut retained = creation?;
            assert!(matches!(
                case.start(&mut runner, &mut retained),
                Err(ProductInputRetentionErrorV1::Authority(
                    DurableHoldoutError::Indeterminate
                ))
            ));
            let released = case.fixture.provider.release_count;
            assert!(matches!(
                case.recompute(&mut runner, &mut retained),
                Err(ProductInputRetentionErrorV1::Indeterminate)
            ));
            assert!(matches!(
                case.start(&mut runner, &mut retained),
                Err(ProductInputRetentionErrorV1::Indeterminate)
            ));
            assert_eq!(case.fixture.provider.release_count, released);
            drop(retained);
        }
        let minimum = runner.holdout_anchor();
        drop(runner);
        let before_attempts = case.read_attempts("inputs")?;
        let mut runner = case.reopen_runner("committed-lost-ack", minimum)?;
        let mut retained = case.recover(&runner, "inputs")?;
        match phase {
            Phase::Header => {
                assert!(before_attempts.is_empty());
                assert_eq!(case.fixture.provider.release_count, 0);
                let result = case.start(&mut runner, &mut retained)?;
                assert_eq!(
                    result.origin(),
                    ProductEvaluationInputOriginV1::FreshProvider
                );
                assert_eq!(result.attempt_id(), 1);
                assert_eq!(result.raw_inputs_digest(), expected_raw);
                assert_eq!(case.fixture.provider.release_count, 1);
            }
            Phase::Release => {
                assert!(before_attempts.is_empty());
                assert_eq!(case.fixture.provider.release_count, 0);
                assert!(matches!(
                    case.recompute(&mut runner, &mut retained),
                    Err(ProductInputRetentionErrorV1::UnknownRelease)
                ));
                assert_eq!(case.fixture.provider.release_count, 0);
                assert_eq!(retained.raw_inputs_digest(), None);
            }
            Phase::Inputs | Phase::Begin | Phase::Finish => {
                let expected_attempt = match phase {
                    Phase::Inputs => {
                        assert!(before_attempts.is_empty());
                        1
                    }
                    Phase::Begin => {
                        assert_eq!(before_attempts.len(), 1);
                        assert_eq!(before_attempts[0].finished, None);
                        2
                    }
                    Phase::Finish => {
                        assert_eq!(before_attempts.len(), 1);
                        2
                    }
                    Phase::Header | Phase::Release => unreachable!("matched above"),
                };
                let result = case.recompute(&mut runner, &mut retained)?;
                assert_eq!(
                    result.origin(),
                    ProductEvaluationInputOriginV1::RetainedInputs
                );
                assert_eq!(result.attempt_id(), expected_attempt);
                assert_eq!(result.raw_inputs_digest(), expected_raw);
                assert_eq!(case.fixture.provider.release_count, 1);
                if matches!(phase, Phase::Finish) {
                    assert_eq!(
                        before_attempts[0].finished.map(|finish| finish.outcome),
                        Some(ProductComputeOutcomeV1::Success(
                            result.receipt().execution_digest
                        ))
                    );
                }
                drop(retained);
                let after_attempts = case.read_attempts("inputs")?;
                assert_eq!(after_attempts.len(), expected_attempt as usize);
                if matches!(phase, Phase::Begin) {
                    assert_eq!(after_attempts[0].finished, None);
                }
            }
        }
    }
    Ok(())
}

#[path = "product_runner_result_retention_tests.rs"]
mod result_retention;
