//! Test-only controlled holdout. Exact raw or Parameters bytes execute for every policy row.
//! Fixture outcomes are independent test labels, not measured user usefulness.
//! It uses the original fenced owner and unchanged estimator/selection gates.
use std::fs::OpenOptions;
use std::io::Write;
use std::path::Path;
use std::path::PathBuf;
use std::sync::Arc;
use std::sync::Mutex;
use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;
use std::time::Duration;
use std::time::SystemTime;

use super::TestResult;
use super::artifacts::EvaluationArtifact as TabularOperatorArtifactV1;
use super::provider::EvaluationProvider as CognitiveRankArtifactHoldoutProviderV1;
use super::signing as evaluation_owners;
use crate::CognitiveContextItem;
use crate::CognitiveRankEvaluationContextV1;
use crate::CognitiveRankHoldoutInputsV1;
use crate::CognitiveRankHoldoutSourceV1;
use crate::cognitive_action_id;
use crate::cognitive_rank_context_digest_v1;
use codex_hepta_intelligence_eval::*;
use codex_hepta_learning_ledger::DatasetSnapshotReceiptV3;
use codex_hepta_learning_ledger::LearningEvidenceRoleV1;
use codex_hepta_learning_ledger::LedgerSnapshot;
use codex_hepta_learning_ledger::SignedLearningEvidenceV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::ProbabilityQ32;
use codex_hepta_types::StableId;
use pretty_assertions::assert_eq;

const ROWS: usize = 4096;
const MIN_WINDOW_MICROS: u64 = 50_000;

pub(super) fn clock() -> TestResult<SelfEvolutionSelectionClockV1> {
    Ok(SelfEvolutionSelectionClockV1::from_system_time(
        SystemTime::now(),
    )?)
}
fn id(value: &str) -> StableId {
    evaluation_owners::id(value)
}
fn digest(value: &str) -> Digest32 {
    evaluation_owners::digest(value)
}

#[path = "objective_memory_canonical_calibration_windows.rs"]
mod windows;
use windows::window;

struct Sink {
    path: PathBuf,
}
impl ProductQualificationEvidenceSinkV1 for Sink {
    fn persist(
        &mut self,
        execution: Digest32,
        decision: &SignedEvaluationDecisionV1,
    ) -> Result<Digest32, ProductEvidenceSinkErrorV1> {
        let mut bytes = b"qualification.same-domain.actual-policy-evaluation.v1\0".to_vec();
        bytes.extend_from_slice(execution.as_array());
        bytes.extend_from_slice(decision.decision.evidence_digest.as_array());
        bytes.extend_from_slice(decision.authentication_digest.as_array());
        let mut f = OpenOptions::new()
            .create_new(true)
            .write(true)
            .open(&self.path)
            .map_err(|_| ProductEvidenceSinkErrorV1::Rejected)?;
        f.write_all(&bytes)
            .map_err(|_| ProductEvidenceSinkErrorV1::Rejected)?;
        f.sync_all()
            .map_err(|_| ProductEvidenceSinkErrorV1::Rejected)?;
        Ok(Digest32::of_bytes(&bytes))
    }
}

pub(super) struct Evaluation {
    pub selected: VerifiedSelfEvolutionSelectionV1,
    pub bundle: IndependentEvaluationBundleV1,
    pub roles: Vec<MetricRoleContractV2>,
    pub evidence: SignedEvaluationEvidenceV1,
    pub timing: LongitudinalTimeEvidenceV1,
    pub policy: SelfEvolutionSelectionPolicyV1,
    pub request: SelfEvolutionSelectionRequestV1,
    pub selector: SignedLearningEvidenceV1,
    pub holdout_anchor: FinalHoldoutCasAnchorV1,
}

#[allow(clippy::too_many_arguments)]
pub(super) fn qualify(
    root: &Path,
    candidate: &TabularOperatorArtifactV1,
    baseline: &TabularOperatorArtifactV1,
    dataset: &DatasetSnapshotReceiptV3,
    snapshot: &LedgerSnapshot,
    query: &str,
    items: &[CognitiveContextItem],
    reward_index: usize,
    signing: &evaluation_owners::Signing,
) -> TestResult<Evaluation> {
    std::fs::create_dir(root)?;
    let before = clock()?.evidence_unix_micros();
    let mut first = window(
        root,
        "rank-window-a",
        "rank-window-b",
        candidate,
        baseline,
        dataset,
        query,
        items,
        reward_index,
        before,
    )?;
    let mut second = window(
        root,
        "rank-window-b",
        "rank-window-a",
        candidate,
        baseline,
        dataset,
        query,
        items,
        reward_index,
        before,
    )?;
    let candidate_bytes = candidate.bytes.clone();
    let baseline_bytes = baseline.bytes.clone();
    let artifacts = ProductArtifactPairV1 {
        candidate: ProductArtifactPayloadV1::new(
            &candidate_bytes,
            candidate.generation,
            digest("exact-cognitive-rank-product-compiled-profile.v1"),
            candidate.semantics(),
        )?,
        baseline: ProductArtifactPayloadV1::new(
            &baseline_bytes,
            baseline.generation,
            digest("exact-cognitive-rank-product-compiled-profile.v1"),
            candidate.semantics(),
        )?,
    };
    let frozen_first = freeze_product_artifact_evaluation_plan_v1(
        first.cross_fold.clone(),
        first.roles.clone(),
        first.sources.clone(),
        &first.candidate_plan,
        &first.baseline_plan,
        artifacts,
    )?;
    let frozen_second = freeze_product_artifact_evaluation_plan_v1(
        second.cross_fold.clone(),
        second.roles.clone(),
        second.sources.clone(),
        &second.candidate_plan,
        &second.baseline_plan,
        artifacts,
    )?;
    let frozen_at = clock()?.evidence_unix_micros();
    let generator_plan = signing.sign_at(
        LearningEvidenceRoleV1::Generator,
        frozen_first
            .product_plan()
            .frozen_plan
            .plan_digest
            .as_array(),
        frozen_at,
    );
    let holdout_path = root.join("original-final-holdout-cas");
    let file = OpenOptions::new()
        .create_new(true)
        .read(true)
        .write(true)
        .open(&holdout_path)?;
    let mut owner_binding = b"qualification.canonical-memory-final-holdout.v1\0".to_vec();
    owner_binding.extend_from_slice(Digest32::of_bytes(&candidate_bytes).as_array());
    owner_binding.extend_from_slice(Digest32::of_bytes(&baseline_bytes).as_array());
    owner_binding.extend_from_slice(dataset.snapshot.dataset_digest.as_array());
    let binding = Digest32::of_bytes(&owner_binding);
    let store = LockedFileFinalHoldoutCasStoreV1::create(file, binding)?;
    let owner = FencedFinalHoldoutOwnerV1::initialize(
        store,
        binding,
        HoldoutWriterFenceV1 {
            owner_id: id(&format!("evaluate-{}", candidate.artifact_id)),
            generation: 1,
            lease_digest: binding,
        },
    )?;
    let mut runner = ProductEvaluationRunnerV1::new(owner);
    let temporal_first = runner.evaluate_artifact_temporal_comparison(
        &frozen_first,
        &first.candidate_plan,
        &first.baseline_plan,
        artifacts,
        &mut first.provider,
    )?;
    // Exercise the actual retained bytes and original consumption receipt.
    // Invalid replacements must fail before the already-consumed source is
    // called again; these checks create no new holdout owner or observation.
    assert!(
        first
            .provider
            .release_after_consumption(
                &temporal_first.holdout,
                ProductArtifactPairV1 {
                    candidate: artifacts.baseline,
                    baseline: artifacts.candidate,
                }
            )
            .is_err()
    );
    let wrong_runtime = ProductArtifactPayloadV1::new(
        &candidate_bytes,
        candidate.generation,
        digest("different-runtime-profile"),
        candidate.semantics(),
    )?;
    assert!(
        first
            .provider
            .release_after_consumption(
                &temporal_first.holdout,
                ProductArtifactPairV1 {
                    candidate: wrong_runtime,
                    baseline: artifacts.baseline,
                }
            )
            .is_err()
    );
    let mut corrupt_candidate = candidate_bytes.clone();
    *corrupt_candidate
        .last_mut()
        .ok_or("original candidate payload empty")? ^= 1;
    let corrupt_payload = ProductArtifactPayloadV1::new(
        &corrupt_candidate,
        candidate.generation,
        digest("exact-cognitive-rank-product-compiled-profile.v1"),
        candidate.semantics(),
    )?;
    assert!(
        first
            .provider
            .release_after_consumption(
                &temporal_first.holdout,
                ProductArtifactPairV1 {
                    candidate: corrupt_payload,
                    baseline: artifacts.baseline,
                }
            )
            .is_err()
    );
    assert_eq!(first.releases.load(Ordering::SeqCst), 1);
    let temporal_second = runner.evaluate_artifact_temporal_comparison(
        &frozen_second,
        &second.candidate_plan,
        &second.baseline_plan,
        artifacts,
        &mut second.provider,
    )?;
    assert_eq!(first.releases.load(Ordering::SeqCst), 1);
    assert_eq!(second.releases.load(Ordering::SeqCst), 1);
    let context = ProductQualificationContextV1 {
        generator: signing.principals[0].clone(),
        evaluator: signing.principals[2].clone(),
        retention_receipt_digests: vec![
            Digest32::of_bytes(&std::fs::read(&holdout_path)?),
            digest("same-domain-controlled-source-retention"),
        ],
        unlearning_receipt_digest: digest("same-domain-fixture-no-withdrawals"),
    };
    let bundle = runner.qualification_bundle(&temporal_first, &context)?;
    let first_times = first
        .timing
        .lock()
        .map_err(|_| "window timing lock")?
        .ok_or("missing first observation")?;
    let second_times = second
        .timing
        .lock()
        .map_err(|_| "window timing lock")?
        .ok_or("missing second observation")?;
    assert!(frozen_at < first_times.0 && first_times.1 <= second_times.0);
    let mut timing = LongitudinalTimeEvidenceV1 {
        frozen_unix_micros: frozen_at,
        windows: vec![
            ObservedFutureWindowV1 {
                window_id: id("rank-window-a"),
                snapshot_id: id("rank-window-a-snapshot"),
                starts_unix_micros: first_times.0,
                ends_unix_micros: first_times.1,
                observation_count: ROWS as u64,
                observed_source_cut: temporal_first.execution_digest,
            },
            ObservedFutureWindowV1 {
                window_id: id("rank-window-b"),
                snapshot_id: id("rank-window-b-snapshot"),
                starts_unix_micros: second_times.0,
                ends_unix_micros: second_times.1,
                observation_count: ROWS as u64,
                observed_source_cut: temporal_second.execution_digest,
            },
        ],
        observer: signing.sign(LearningEvidenceRoleV1::Observer, b"unadmitted placeholder"),
    };
    timing.observer = signing.sign_at(
        LearningEvidenceRoleV1::Observer,
        &future_window_signing_payload_v1(&bundle, &timing, MIN_WINDOW_MICROS)?,
        clock()?.evidence_unix_micros(),
    );
    let evidence = SignedEvaluationEvidenceV1 {
        generator_plan,
        evaluator_bundle: signing.sign_at(
            LearningEvidenceRoleV1::Evaluator,
            &longitudinal_evaluation_signing_payload_v3(
                &bundle,
                &first.roles,
                &timing,
                MIN_WINDOW_MICROS,
            )?,
            clock()?.evidence_unix_micros(),
        ),
    };
    let qualification = runner.qualify_and_persist(
        &temporal_first,
        &context,
        &evidence,
        ProductTimingEvidenceV1::SystemLongitudinal {
            timing: &timing,
            minimum_window_micros: MIN_WINDOW_MICROS,
        },
        &signing.verifier,
        clock()?.evidence_unix_micros(),
        &mut Sink {
            path: root.join("original-qualification-evidence"),
        },
    )?;
    assert_eq!(
        qualification.decision.decision.disposition,
        IndependentEvaluationDispositionV1::EligibleForIndependentSelection
    );
    let policy = SelfEvolutionSelectionPolicyV1 {
        no_change_baseline_id: baseline.artifact_id.clone(),
        no_change_baseline_digest: Digest32::of_bytes(&baseline_bytes),
        minimum_dataset_records: 2,
        minimum_future_window_micros: MIN_WINDOW_MICROS,
    };
    let request = SelfEvolutionSelectionRequestV1 {
        selection_id: id(&format!("select-{}", candidate.artifact_id)),
        predecessor_id: baseline.artifact_id.clone(),
        predecessor_generation: baseline.generation,
        predecessor_artifact_digest: Digest32::of_bytes(&baseline_bytes),
        candidate_id: candidate.artifact_id.clone(),
        candidate_generation: candidate.generation,
        candidate_artifact_digest: Digest32::of_bytes(&candidate_bytes),
    };
    let now = clock()?;
    let prepared = prepare_self_evolution_selection_for_native_ledger_v1(
        &policy,
        request.clone(),
        bundle.clone(),
        first.roles.clone(),
        &evidence,
        &timing,
        dataset,
        snapshot,
        &signing.verifier,
        now,
    )?;
    let selector = signing.sign_at(
        LearningEvidenceRoleV1::Selector,
        &selection_signing_payload_v1(prepared.receipt())?,
        clock()?.evidence_unix_micros(),
    );
    let selected = admit_self_evolution_selection_v1(
        prepared,
        &selector,
        &signing.verifier,
        clock()?.evidence_unix_micros(),
    )?;
    selected.revalidate_current(&signing.verifier, clock()?.evidence_unix_micros())?;
    // Pure explicit-clock boundary checks on an actually signature-admitted
    // opaque token. These future instants never authorize the product host.
    // Product load/use still sample real CURRENT time independently.
    let expires_at = [
        selector.expires_at,
        evidence.generator_plan.expires_at,
        evidence.evaluator_bundle.expires_at,
        timing.observer.expires_at,
    ]
    .into_iter()
    .min()
    .ok_or("selection evidence expiry")?;
    selected.revalidate_current(&signing.verifier, expires_at)?;
    assert!(
        selected
            .revalidate_current(
                &signing.verifier,
                expires_at
                    .checked_add(1)
                    .ok_or("selection expiry overflow")?
            )
            .is_err()
    );
    let holdout_anchor = runner.holdout_anchor();
    drop(runner);
    Ok(Evaluation {
        selected,
        bundle,
        roles: first.roles,
        evidence,
        timing,
        policy,
        request,
        selector,
        holdout_anchor,
    })
}
