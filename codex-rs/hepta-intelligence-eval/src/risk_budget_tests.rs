//! Integration controls using the original journal, file store and runner.
use super::*;

use std::fs;
use std::fs::OpenOptions;
use std::path::PathBuf;
use std::sync::atomic::AtomicBool;
use std::sync::atomic::AtomicU64;
use std::sync::atomic::Ordering;

use codex_hepta_types::AuthorityPosture;
use pretty_assertions::assert_eq;

use crate::BudgetedFinalHoldoutCasStoreV1;
use crate::FinalHoldoutCasRecordV1;
use crate::FinalHoldoutCasStoreError;
use crate::FinalHoldoutJournalV1;
use crate::FinalHoldoutRiskAnchorV1;
use crate::FinalHoldoutRiskPolicyV1;
use crate::LockedFileCasErrorV1;
use crate::LockedFileFinalHoldoutCasStoreV1;

type TestResult<T = ()> = Result<T, Box<dyn std::error::Error>>;
type BudgetStore = BudgetedFinalHoldoutCasStoreV1<LockedFileFinalHoldoutCasStoreV1>;
static NEXT: AtomicU64 = AtomicU64::new(/*v*/ 0);

struct StoreFile(PathBuf);
impl Drop for StoreFile {
    fn drop(&mut self) {
        let _ = fs::remove_file(&self.0);
    }
}

fn policy() -> TestResult<FinalHoldoutRiskPolicyV1> {
    Ok(FinalHoldoutRiskPolicyV1::new(
        id("risk-campaign"),
        /*global_alpha_ppm*/ 100_000,
        digest("conditional-information-protocol"),
    )?)
}

fn fence(generation: u64) -> HoldoutWriterFenceV1 {
    HoldoutWriterFenceV1 {
        owner_id: id("risk-owner"),
        generation,
        lease_digest: digest(&format!("lease-{generation}")),
    }
}

fn file_owner(
    policy: &FinalHoldoutRiskPolicyV1,
) -> TestResult<(StoreFile, FencedFinalHoldoutOwnerV1<BudgetStore>)> {
    let sequence = NEXT.fetch_add(/*val*/ 1, Ordering::Relaxed);
    let path = std::env::temp_dir().join(format!("hepta-risk-{}-{sequence}", std::process::id()));
    let file = OpenOptions::new()
        .create_new(true)
        .read(true)
        .write(true)
        .open(&path)?;
    let store = LockedFileFinalHoldoutCasStoreV1::create(file, policy.binding())?;
    let owner = FencedFinalHoldoutOwnerV1::initialize(
        BudgetedFinalHoldoutCasStoreV1::new(store, policy.clone()),
        policy.binding(),
        fence(/*generation*/ 1),
    )?;
    Ok((StoreFile(path), owner))
}

fn named_plan(name: &str, alpha_ppm: u32) -> TestResult<crate::CrossFoldPlanReceiptV1> {
    let mut plan = fixture().cross_fold;
    plan.plan_id = id(name);
    plan.family_alpha_ppm = alpha_ppm;
    plan.final_holdout_digest = digest(name);
    plan.final_holdout_window_id = id(&format!("{name}-window"));
    plan.folds[0].holdout_windows = vec![plan.final_holdout_window_id.clone()];
    Ok(crate::freeze_cross_fold_plan(plan)?)
}

#[test]
fn risk_budget_survives_file_recovery_and_rejects_replay_excess_and_policy_rebinding() -> TestResult
{
    let policy = policy()?;
    let (path, mut owner) = file_owner(&policy)?;
    let first = named_plan("first", /*alpha_ppm*/ 50_000)?;
    owner.consume(&first)?;
    let first_anchor = owner.anchor();
    let first_bytes = owner.store_mut().inner_mut().locked_file_bytes()?;
    assert_eq!(owner.consume(&first), Err(FencedHoldoutError::Rejected));
    assert_eq!(
        (
            owner.anchor(),
            owner.store_mut().inner_mut().locked_file_bytes()?
        ),
        (first_anchor, first_bytes)
    );
    let mut store = owner.into_store();
    assert_eq!(
        store.risk_anchor()?,
        Some(FinalHoldoutRiskAnchorV1 {
            policy_binding: policy.binding(),
            global_alpha_ppm: 100_000,
            spent_alpha_ppm: 50_000,
            remaining_alpha_ppm: 50_000,
            holdout: first_anchor,
            authority: AuthorityPosture::DENY_ALL,
        })
    );
    drop(store);
    let changed = FinalHoldoutRiskPolicyV1::new(
        id("risk-campaign"),
        /*global_alpha_ppm*/ 75_000,
        digest("conditional-information-protocol"),
    )?;
    let file = OpenOptions::new().read(true).write(true).open(&path.0)?;
    assert!(matches!(
        LockedFileFinalHoldoutCasStoreV1::recover(file, changed.binding(), Some(first_anchor)),
        Err(LockedFileCasErrorV1::Corrupt)
    ));
    let file = OpenOptions::new().read(true).write(true).open(&path.0)?;
    let raw =
        LockedFileFinalHoldoutCasStoreV1::recover(file, policy.binding(), Some(first_anchor))?;
    let mut owner = FencedFinalHoldoutOwnerV1::recover(
        BudgetedFinalHoldoutCasStoreV1::new(raw, policy.clone()),
        policy.binding(),
        fence(/*generation*/ 2),
    )?;
    assert_eq!(owner.consume(&first), Err(FencedHoldoutError::Rejected));
    owner.consume(&named_plan("second", /*alpha_ppm*/ 50_000)?)?;
    let full_anchor = owner.anchor();
    let full_bytes = owner.store_mut().inner_mut().locked_file_bytes()?;
    assert_eq!(
        owner.consume(&named_plan("third", /*alpha_ppm*/ 50_000)?),
        Err(FencedHoldoutError::Rejected)
    );
    assert_eq!(
        (
            owner.anchor(),
            owner.store_mut().inner_mut().locked_file_bytes()?
        ),
        (full_anchor, full_bytes)
    );
    assert_eq!(
        owner.into_store().risk_anchor()?,
        Some(FinalHoldoutRiskAnchorV1 {
            policy_binding: policy.binding(),
            global_alpha_ppm: 100_000,
            spent_alpha_ppm: 100_000,
            remaining_alpha_ppm: 0,
            holdout: full_anchor,
            authority: AuthorityPosture::DENY_ALL,
        })
    );
    Ok(())
}

#[test]
fn failed_provider_consumption_is_not_refunded_or_released_again_after_cold_reopen() -> TestResult {
    let policy = policy()?;
    let (path, owner) = file_owner(&policy)?;
    let mut fixture = fixture();
    let plan = freeze_product_evaluation_plan_v1(
        fixture.cross_fold.clone(),
        fixture.roles.clone(),
        fixture.sources.clone(),
        &fixture.candidate_plan,
        &fixture.baseline_plan,
    )?;
    fixture.provider.inputs = None;
    let mut runner = ProductEvaluationRunnerV1::new(owner);
    assert!(matches!(
        runner.evaluate_temporal_comparison(
            &plan,
            &fixture.candidate_plan,
            &fixture.baseline_plan,
            &mut fixture.provider
        ),
        Err(ProductEvaluationError::Provider(
            ProductProviderErrorV1::Rejected
        ))
    ));
    let anchor = runner.holdout_anchor();
    assert_eq!(fixture.provider.release_count, 1);
    drop(runner);
    let file = OpenOptions::new().read(true).write(true).open(&path.0)?;
    let raw = LockedFileFinalHoldoutCasStoreV1::recover(file, policy.binding(), Some(anchor))?;
    let mut store = BudgetedFinalHoldoutCasStoreV1::new(raw, policy.clone());
    assert_eq!(
        store.risk_anchor()?,
        Some(FinalHoldoutRiskAnchorV1 {
            policy_binding: policy.binding(),
            global_alpha_ppm: 100_000,
            spent_alpha_ppm: 50_000,
            remaining_alpha_ppm: 50_000,
            holdout: anchor,
            authority: AuthorityPosture::DENY_ALL,
        })
    );
    let owner =
        FencedFinalHoldoutOwnerV1::recover(store, policy.binding(), fence(/*generation*/ 2))?;
    let mut runner = ProductEvaluationRunnerV1::new(owner);
    fixture.provider.inputs = super::fixture().provider.inputs;
    let before = runner.holdout_anchor();
    assert!(matches!(
        runner.evaluate_temporal_comparison(
            &plan,
            &fixture.candidate_plan,
            &fixture.baseline_plan,
            &mut fixture.provider
        ),
        Err(ProductEvaluationError::Holdout(
            FencedHoldoutError::Rejected
        ))
    ));
    assert_eq!(
        (fixture.provider.release_count, runner.holdout_anchor()),
        (1, before)
    );
    assert!(fixture.provider.inputs.is_some());
    Ok(())
}

#[test]
fn competing_fence_and_nonappend_transitions_cannot_reset_budget_history() -> TestResult {
    let policy = policy()?;
    let raw = MemoryCas::default();
    let mut stale = FencedFinalHoldoutOwnerV1::initialize(
        BudgetedFinalHoldoutCasStoreV1::new(raw.clone(), policy.clone()),
        policy.binding(),
        fence(/*generation*/ 1),
    )?;
    let mut owner = FencedFinalHoldoutOwnerV1::recover(
        BudgetedFinalHoldoutCasStoreV1::new(raw, policy.clone()),
        policy.binding(),
        fence(/*generation*/ 2),
    )?;
    assert_eq!(
        stale.consume(&named_plan("stale", /*alpha_ppm*/ 50_000)?),
        Err(FencedHoldoutError::Conflict)
    );
    assert!(stale.is_poisoned());
    owner.consume(&named_plan("accepted", /*alpha_ppm*/ 50_000)?)?;
    let mut store = owner.into_store();
    let current = store
        .load(policy.binding())?
        .ok_or("missing current record")?;
    let empty = FinalHoldoutCasRecordV1::new(
        policy.binding(),
        fence(/*generation*/ 3),
        FinalHoldoutJournalV1::new().snapshot().try_into()?,
    )?;
    assert_eq!(
        store.compare_and_swap(policy.binding(), Some(current.state_digest), &empty),
        Err(FinalHoldoutCasStoreError::Rejected)
    );
    let mut journal = crate::holdout_envelope::HoldoutJournalV2::from_snapshot_with_record_limit(
        current.journal.clone(),
        1_000_000,
    )?;
    journal.consume(
        journal.head_digest(),
        &named_plan("batch-a", /*alpha_ppm*/ 10_000)?,
    )?;
    journal.consume(
        journal.head_digest(),
        &named_plan("batch-b", /*alpha_ppm*/ 10_000)?,
    )?;
    let batch =
        FinalHoldoutCasRecordV1::new(policy.binding(), current.fence.clone(), journal.snapshot())?;
    assert_eq!(
        store.compare_and_swap(policy.binding(), Some(current.state_digest), &batch),
        Err(FinalHoldoutCasStoreError::Rejected)
    );
    assert_eq!(store.load(policy.binding())?, Some(current));
    Ok(())
}

struct UncertainStore {
    raw: MemoryCas,
    uncertain: Arc<AtomicBool>,
}
impl FinalHoldoutCasStoreV1 for UncertainStore {
    fn load(
        &mut self,
        binding: Digest32,
    ) -> Result<Option<FinalHoldoutCasRecordV1>, FinalHoldoutCasStoreError> {
        self.raw.load(binding)
    }
    fn compare_and_swap(
        &mut self,
        binding: Digest32,
        expected: Option<Digest32>,
        next: &FinalHoldoutCasRecordV1,
    ) -> Result<(), FinalHoldoutCasStoreError> {
        self.raw.compare_and_swap(binding, expected, next)?;
        if self.uncertain.swap(/*val*/ false, Ordering::SeqCst) {
            return Err(FinalHoldoutCasStoreError::Indeterminate);
        }
        Ok(())
    }
}

#[test]
fn uncertain_committed_write_remains_spent_and_poisoned_until_reconciled() -> TestResult {
    let policy = policy()?;
    let raw = MemoryCas::default();
    let uncertain = Arc::new(AtomicBool::new(/*v*/ false));
    let store = UncertainStore {
        raw: raw.clone(),
        uncertain: Arc::clone(&uncertain),
    };
    let mut owner = FencedFinalHoldoutOwnerV1::initialize(
        BudgetedFinalHoldoutCasStoreV1::new(store, policy.clone()),
        policy.binding(),
        fence(/*generation*/ 1),
    )?;
    uncertain.store(/*val*/ true, Ordering::SeqCst);
    let plan = named_plan("uncertain", /*alpha_ppm*/ 50_000)?;
    assert_eq!(owner.consume(&plan), Err(FencedHoldoutError::Indeterminate));
    assert!(owner.is_poisoned());
    assert_eq!(owner.consume(&plan), Err(FencedHoldoutError::Poisoned));
    drop(owner);
    let mut owner = FencedFinalHoldoutOwnerV1::recover(
        BudgetedFinalHoldoutCasStoreV1::new(raw, policy.clone()),
        policy.binding(),
        fence(/*generation*/ 2),
    )?;
    assert_eq!(owner.consume(&plan), Err(FencedHoldoutError::Rejected));
    let anchor = owner.anchor();
    assert_eq!(
        owner.into_store().risk_anchor()?,
        Some(FinalHoldoutRiskAnchorV1 {
            policy_binding: policy.binding(),
            global_alpha_ppm: 100_000,
            spent_alpha_ppm: 50_000,
            remaining_alpha_ppm: 50_000,
            holdout: anchor,
            authority: AuthorityPosture::DENY_ALL,
        })
    );
    Ok(())
}

#[test]
fn mixed_cross_fold_and_paired_risk_stays_spent_after_cold_recovery() -> TestResult {
    let policy = policy()?;
    let (path, mut owner) = file_owner(&policy)?;
    owner.consume(&named_plan(
        "mixed-risk-cross-fold",
        /*alpha_ppm*/ 40_000,
    )?)?;
    let paired = crate::freeze_paired_plan_v1(crate::PairedPlanSpecV1 {
        plan_id: id("mixed-risk-paired"),
        candidate_id: id("mixed-risk-candidate"),
        baseline_id: id("mixed-risk-baseline"),
        holdout_window_id: id("mixed-risk-paired-window"),
        objective_digest: digest("mixed-risk-objective"),
        dataset_digest: digest("mixed-risk-dataset"),
        holdout_digest: digest("mixed-risk-paired-cohort"),
        context_manifest_digest: digest("mixed-risk-context"),
        version_manifest_digest: digest("mixed-risk-versions"),
        source_bundle_digest: digest("mixed-risk-sources"),
        outcome_bundle_digest: digest("mixed-risk-outcomes"),
        metric_digest: digest("mixed-risk-metric"),
        audit_observer_digest: digest("mixed-risk-auditor"),
        reward_observer_digest: digest("mixed-risk-reward-observer"),
        estimand_digest: digest("mixed-risk-estimand"),
        source_cases: 2,
        seeds: 1,
        family_alpha_ppm: 60_000,
        simultaneous_comparisons: 2,
        required_modalities: 3,
        minimum_loss_improvement: FixedQ32::ZERO,
        maximum_fact_error_increase: FixedQ32::ZERO,
    })?;
    owner.consume_paired(&paired)?;
    let full = owner.anchor();
    let mut store = owner.into_store();
    assert_eq!(
        store.risk_anchor()?,
        Some(FinalHoldoutRiskAnchorV1 {
            policy_binding: policy.binding(),
            global_alpha_ppm: 100_000,
            spent_alpha_ppm: 100_000,
            remaining_alpha_ppm: 0,
            holdout: full,
            authority: AuthorityPosture::DENY_ALL,
        }),
    );
    drop(store);
    let file = OpenOptions::new().read(true).write(true).open(&path.0)?;
    let raw = LockedFileFinalHoldoutCasStoreV1::recover(file, policy.binding(), Some(full))?;
    let mut owner = FencedFinalHoldoutOwnerV1::recover(
        BudgetedFinalHoldoutCasStoreV1::new(raw, policy.clone()),
        policy.binding(),
        fence(/*generation*/ 2),
    )?;
    let recovered = owner.anchor();
    let recovered_bytes = owner.store_mut().inner_mut().locked_file_bytes()?;
    assert_eq!(
        owner.consume_paired(&paired),
        Err(FencedHoldoutError::Rejected)
    );
    assert_eq!(
        owner.consume(&named_plan("mixed-risk-over-budget", /*alpha_ppm*/ 1)?),
        Err(FencedHoldoutError::Rejected),
    );
    assert_eq!(
        (
            owner.anchor(),
            owner.store_mut().inner_mut().locked_file_bytes()?
        ),
        (recovered, recovered_bytes),
    );
    assert_eq!(
        owner.into_store().risk_anchor()?,
        Some(FinalHoldoutRiskAnchorV1 {
            policy_binding: policy.binding(),
            global_alpha_ppm: 100_000,
            spent_alpha_ppm: 100_000,
            remaining_alpha_ppm: 0,
            holdout: recovered,
            authority: AuthorityPosture::DENY_ALL,
        }),
    );
    Ok(())
}
