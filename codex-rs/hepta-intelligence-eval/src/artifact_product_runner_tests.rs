//! Artifact admission controls around the real file CAS and product runner.
//! The existing synthetic OPE fixture is software evidence, not model execution.

use super::*;

use std::fs;
use std::fs::OpenOptions;
use std::io::Write;
use std::path::PathBuf;
use std::sync::atomic::AtomicU64;
use std::sync::atomic::Ordering;

use codex_hepta_types::Generation;
use pretty_assertions::assert_eq;

use crate::LockedFileFinalHoldoutCasStoreV1;
use crate::ProductArtifactComparisonInputsV1;
use crate::ProductArtifactEvaluationPlanV1;
use crate::ProductArtifactHoldoutProviderV1;
use crate::ProductArtifactPairV1;
use crate::ProductArtifactPayloadV1;
use crate::freeze_product_artifact_evaluation_plan_v1;

type TestResult<T = ()> = Result<T, Box<dyn std::error::Error>>;
type FileRunner = ProductEvaluationRunnerV1<LockedFileFinalHoldoutCasStoreV1>;
static NEXT: AtomicU64 = AtomicU64::new(/*v*/ 0);

struct StoreFile(PathBuf);

impl Drop for StoreFile {
    fn drop(&mut self) {
        let _ = fs::remove_file(&self.0);
    }
}

fn file_runner() -> TestResult<(StoreFile, FileRunner)> {
    let sequence = NEXT.fetch_add(/*val*/ 1, Ordering::Relaxed);
    let path = std::env::temp_dir().join(format!(
        "hepta-artifact-product-{}-{sequence}",
        std::process::id()
    ));
    let file = OpenOptions::new()
        .read(true)
        .write(true)
        .create_new(true)
        .open(&path)?;
    let store = LockedFileFinalHoldoutCasStoreV1::create(file, digest("artifact-holdout"))?;
    let owner = FencedFinalHoldoutOwnerV1::initialize(store, digest("artifact-holdout"), fence())?;
    Ok((StoreFile(path), ProductEvaluationRunnerV1::new(owner)))
}

fn fence() -> HoldoutWriterFenceV1 {
    HoldoutWriterFenceV1 {
        owner_id: id("artifact-evaluator"),
        generation: 1,
        lease_digest: digest("artifact-lease"),
    }
}

fn fixture_generation(value: u64) -> Generation {
    match Generation::new(value) {
        Ok(generation) => generation,
        Err(error) => panic!("artifact generation fixture: {error}"),
    }
}

fn payload<'a>(
    bytes: &'a [u8],
    generation: u64,
    runtime: &str,
    adapter: &str,
) -> ProductArtifactPayloadV1<'a> {
    match ProductArtifactPayloadV1::new(
        bytes,
        fixture_generation(generation),
        digest(runtime),
        digest(adapter),
    ) {
        Ok(payload) => payload,
        Err(error) => panic!("artifact payload fixture: {error}"),
    }
}

fn pair() -> ProductArtifactPairV1<'static> {
    ProductArtifactPairV1 {
        candidate: payload(
            b"candidate model",
            /*generation*/ 2,
            "runtime",
            "adapter",
        ),
        baseline: payload(
            b"baseline model",
            /*generation*/ 1,
            "runtime",
            "adapter",
        ),
    }
}

fn freeze(
    fixture: &Fixture,
    artifacts: ProductArtifactPairV1<'_>,
) -> ProductArtifactEvaluationPlanV1 {
    match freeze_product_artifact_evaluation_plan_v1(
        fixture.cross_fold.clone(),
        fixture.roles.clone(),
        fixture.sources.clone(),
        &fixture.candidate_plan,
        &fixture.baseline_plan,
        artifacts,
    ) {
        Ok(plan) => plan,
        Err(error) => panic!("artifact evaluation plan fixture: {error}"),
    }
}

#[derive(Clone, Copy)]
enum Response {
    Exact,
    WrongGeneration,
    WrongAdapter,
    WrongBaseline,
}

struct Adapter {
    original: Provider,
    response: Response,
    observed: Vec<(Vec<u8>, Vec<u8>)>,
}

impl ProductArtifactHoldoutProviderV1 for Adapter {
    fn manifest_digest(&mut self) -> Result<Digest32, ProductProviderErrorV1> {
        self.original.manifest_digest()
    }

    fn release_after_consumption(
        &mut self,
        receipt: &FinalHoldoutJournalReceiptV1,
        artifacts: ProductArtifactPairV1<'_>,
    ) -> Result<ProductArtifactComparisonInputsV1, ProductProviderErrorV1> {
        let inputs = self.original.release_after_consumption(receipt)?;
        self.observed.push((
            artifacts.candidate.bytes().to_vec(),
            artifacts.baseline.bytes().to_vec(),
        ));
        let mut candidate = artifacts.candidate.identity();
        let mut baseline = artifacts.baseline.identity();
        match self.response {
            Response::Exact => {}
            Response::WrongGeneration => {
                candidate.generation = fixture_generation(/*value*/ 3)
            }
            Response::WrongAdapter => {
                candidate.adapter_semantics_digest = digest("another adapter")
            }
            Response::WrongBaseline => baseline.payload_digest = digest("another baseline"),
        }
        Ok(ProductArtifactComparisonInputsV1 {
            candidate,
            baseline,
            inputs,
        })
    }
}

#[test]
fn artifact_preflight_rejects_changed_bytes_generation_runtime_adapter_and_order_without_consumption()
-> TestResult {
    let artifacts = pair();
    for candidate in [
        payload(
            b"changed model",
            /*generation*/ 2,
            "runtime",
            "adapter",
        ),
        payload(
            b"candidate model",
            /*generation*/ 3,
            "runtime",
            "adapter",
        ),
        payload(
            b"candidate model",
            /*generation*/ 2,
            "another runtime",
            "adapter",
        ),
        payload(
            b"candidate model",
            /*generation*/ 2,
            "runtime",
            "another adapter",
        ),
        artifacts.baseline,
    ] {
        let fixture = fixture();
        let plan = freeze(&fixture, artifacts);
        let (_path, mut runner) = file_runner()?;
        let before = runner.holdout_anchor();
        let mut adapter = Adapter {
            original: fixture.provider,
            response: Response::Exact,
            observed: Vec::new(),
        };
        let changed = ProductArtifactPairV1 {
            candidate,
            baseline: artifacts.baseline,
        };
        assert!(matches!(
            runner.evaluate_artifact_temporal_comparison(
                &plan,
                &fixture.candidate_plan,
                &fixture.baseline_plan,
                changed,
                &mut adapter,
            ),
            Err(ProductEvaluationError::Binding(
                "artifact execution identity"
            ))
        ));
        assert_eq!(runner.holdout_anchor(), before);
        assert_eq!(adapter.original.release_count, 0);
        assert!(adapter.observed.is_empty());
    }
    Ok(())
}

#[test]
fn artifact_response_mismatch_keeps_durable_consumption_and_rejects_rebinding_after_recovery()
-> TestResult {
    for response in [
        Response::WrongGeneration,
        Response::WrongAdapter,
        Response::WrongBaseline,
    ] {
        let fixture = fixture();
        let artifacts = pair();
        let plan = freeze(&fixture, artifacts);
        let (path, mut runner) = file_runner()?;
        let mut adapter = Adapter {
            original: fixture.provider,
            response,
            observed: Vec::new(),
        };
        assert!(matches!(
            runner.evaluate_artifact_temporal_comparison(
                &plan,
                &fixture.candidate_plan,
                &fixture.baseline_plan,
                artifacts,
                &mut adapter,
            ),
            Err(ProductEvaluationError::Provider(
                ProductProviderErrorV1::Rejected
            ))
        ));
        assert_eq!(adapter.original.release_count, 1);
        let anchor = runner.holdout_anchor();
        assert_eq!(anchor.record_count, 1);
        let committed = runner.holdout.store_mut().locked_file_bytes()?;
        drop(runner);
        let file = OpenOptions::new().read(true).write(true).open(&path.0)?;
        let store = LockedFileFinalHoldoutCasStoreV1::recover(
            file,
            digest("artifact-holdout"),
            Some(anchor),
        )?;
        let owner = FencedFinalHoldoutOwnerV1::recover(store, digest("artifact-holdout"), fence())?;
        let mut runner = ProductEvaluationRunnerV1::new(owner);
        assert_eq!(runner.holdout_anchor(), anchor);
        assert_eq!(runner.holdout.store_mut().locked_file_bytes()?, committed);
        let replacement = ProductArtifactPairV1 {
            candidate: payload(
                b"candidate model",
                /*generation*/ 3,
                "runtime",
                "adapter",
            ),
            baseline: artifacts.baseline,
        };
        let new_fixture = super::fixture();
        let changed_plan = freeze(&new_fixture, replacement);
        let mut adapter = Adapter {
            original: new_fixture.provider,
            response: Response::Exact,
            observed: Vec::new(),
        };
        assert!(matches!(
            runner.evaluate_artifact_temporal_comparison(
                &changed_plan,
                &new_fixture.candidate_plan,
                &new_fixture.baseline_plan,
                replacement,
                &mut adapter,
            ),
            Err(ProductEvaluationError::Holdout(_))
        ));
        assert_eq!(runner.holdout_anchor(), anchor);
        assert_eq!(adapter.original.release_count, 0);
    }
    Ok(())
}

#[test]
fn artifact_binding_changes_the_original_frozen_plan_and_preserves_exact_plan_replay() -> TestResult
{
    let artifacts = pair();
    let fixture = fixture();
    let plan = freeze(&fixture, artifacts);
    let swapped = freeze(
        &fixture,
        ProductArtifactPairV1 {
            candidate: artifacts.baseline,
            baseline: artifacts.candidate,
        },
    );
    assert_ne!(
        plan.product_plan().frozen_plan.plan_digest,
        swapped.product_plan().frozen_plan.plan_digest
    );
    let (_path, mut runner) = file_runner()?;
    let mut adapter = Adapter {
        original: fixture.provider,
        response: Response::Exact,
        observed: Vec::new(),
    };
    let first = runner.evaluate_artifact_temporal_comparison(
        &plan,
        &fixture.candidate_plan,
        &fixture.baseline_plan,
        artifacts,
        &mut adapter,
    )?;
    let anchor = runner.holdout_anchor();
    adapter.original.inputs = super::fixture().provider.inputs;
    let replay = runner.evaluate_artifact_temporal_comparison(
        &plan,
        &fixture.candidate_plan,
        &fixture.baseline_plan,
        artifacts,
        &mut adapter,
    )?;
    assert_eq!(
        replay.holdout.disposition,
        crate::HoldoutUseDispositionV1::IdempotentReplay
    );
    assert_eq!(runner.holdout_anchor(), anchor);
    assert_eq!(adapter.original.release_count, 2);
    assert_eq!(first.candidate, replay.candidate);
    assert_eq!(first.baseline, replay.baseline);
    assert_eq!(first.product_plan, plan.product_plan().clone());
    assert_eq!(
        adapter.observed,
        vec![
            (b"candidate model".to_vec(), b"baseline model".to_vec()),
            (b"candidate model".to_vec(), b"baseline model".to_vec()),
        ]
    );
    Ok(())
}

#[test]
fn artifact_payload_rejects_empty_oversized_and_zero_semantics() {
    let generation = fixture_generation(/*value*/ 1);
    let oversized = vec![0; 16 * 1024 * 1024 + 1];
    for bytes in [b"".as_slice(), oversized.as_slice()] {
        assert!(
            ProductArtifactPayloadV1::new(bytes, generation, digest("runtime"), digest("adapter"))
                .is_err()
        );
    }
    assert!(
        ProductArtifactPayloadV1::new(b"model", generation, Digest32::ZERO, digest("adapter"))
            .is_err()
    );
    assert!(
        ProductArtifactPayloadV1::new(b"model", generation, digest("runtime"), Digest32::ZERO)
            .is_err()
    );
}

struct FileSink {
    path: PathBuf,
}

impl ProductQualificationEvidenceSinkV1 for FileSink {
    fn persist(
        &mut self,
        execution: Digest32,
        decision: &SignedEvaluationDecisionV1,
    ) -> Result<Digest32, ProductEvidenceSinkErrorV1> {
        let mut bytes = b"test.artifact-product.durable-sink.v1\0".to_vec();
        bytes.extend_from_slice(execution.as_array());
        bytes.extend_from_slice(decision.decision.evidence_digest.as_array());
        let mut file = OpenOptions::new()
            .write(true)
            .create_new(true)
            .open(&self.path)
            .map_err(|_| ProductEvidenceSinkErrorV1::Unavailable)?;
        file.write_all(&bytes)
            .and_then(|()| file.sync_all())
            .map_err(|_| ProductEvidenceSinkErrorV1::Indeterminate)?;
        Ok(Digest32::of_bytes(&bytes))
    }
}

#[test]
fn artifact_comparison_uses_original_signed_qualification_and_committed_sink() -> TestResult {
    let fixture = fixture();
    let artifacts = pair();
    let plan = freeze(&fixture, artifacts);
    let (path, mut runner) = file_runner()?;
    let mut adapter = Adapter {
        original: fixture.provider,
        response: Response::Exact,
        observed: Vec::new(),
    };
    let temporal = runner.evaluate_artifact_temporal_comparison(
        &plan,
        &fixture.candidate_plan,
        &fixture.baseline_plan,
        artifacts,
        &mut adapter,
    )?;
    assert_ne!(
        temporal.candidate.model_digest,
        artifacts.candidate.identity().payload_digest
    );
    let principal = |name: &str| AuthenticatedPrincipalV1 {
        principal_id: id(name),
        credential_chain_digest: digest(name),
        signing_key_digest: digest(name),
        scope_digest: digest("template"),
        authority_epoch: 7,
        authenticated_at: 1,
        expires_at: 100,
    };
    let template_context = ProductQualificationContextV1 {
        generator: principal("template-generator"),
        evaluator: principal("template-evaluator"),
        retention_receipt_digests: Vec::new(),
        unlearning_receipt_digest: Digest32::ZERO,
    };
    let template = runner.qualification_bundle(&temporal, &template_context)?;
    let (context, _, _) = signed_context(&template, &fixture.roles);
    let bundle = runner.qualification_bundle(&temporal, &context)?;
    let (_, evidence, verifier) = signed_context(&bundle, &fixture.roles);
    let sink_path = StoreFile(path.0.with_extension("evidence"));
    let mut sink = FileSink {
        path: sink_path.0.clone(),
    };
    let qualified = runner.qualify_and_persist(
        &temporal,
        &context,
        &evidence,
        ProductTimingEvidenceV1::Qualification,
        &verifier,
        /*now*/ 50,
        &mut sink,
    )?;
    qualified.validate_integrity()?;
    assert_eq!(
        qualified.publication_digest,
        Digest32::of_bytes(&fs::read(&sink.path)?)
    );
    assert_eq!(
        qualified.temporal_execution_digest,
        temporal.execution_digest
    );
    assert_eq!(temporal.product_plan, plan.product_plan().clone());
    assert!(!qualified.authority.grants_any());
    Ok(())
}

struct TakeoverAdapter {
    adapter: Adapter,
    cas: MemoryCas,
    during_release: bool,
}

fn take_over_artifact_owner(cas: MemoryCas) {
    let mut successor = fence();
    successor.generation = 2;
    successor.lease_digest = digest("artifact-replay-successor");
    FencedFinalHoldoutOwnerV1::recover(cas, digest("artifact-replay-binding"), successor)
        .expect("take over the original artifact test store");
}

impl ProductArtifactHoldoutProviderV1 for TakeoverAdapter {
    fn manifest_digest(&mut self) -> Result<Digest32, ProductProviderErrorV1> {
        self.adapter.manifest_digest()
    }

    fn release_after_consumption(
        &mut self,
        receipt: &FinalHoldoutJournalReceiptV1,
        artifacts: ProductArtifactPairV1<'_>,
    ) -> Result<ProductArtifactComparisonInputsV1, ProductProviderErrorV1> {
        let response = self.adapter.release_after_consumption(receipt, artifacts);
        if self.during_release {
            take_over_artifact_owner(self.cas.clone());
        }
        response
    }
}

#[test]
fn artifact_replay_keeps_fresh_only_entry_and_rechecks_original_owner() -> TestResult {
    for during_release in [false, true] {
        let fixture = fixture();
        let artifacts = pair();
        let plan = freeze(&fixture, artifacts);
        let cas = MemoryCas::default();
        let owner = FencedFinalHoldoutOwnerV1::initialize(
            cas.clone(),
            digest("artifact-replay-binding"),
            fence(),
        )?;
        let mut runner = ProductEvaluationRunnerV1::new(owner);
        let mut adapter = Adapter {
            original: fixture.provider,
            response: Response::Exact,
            observed: Vec::new(),
        };
        runner.evaluate_artifact_temporal_comparison(
            &plan,
            &fixture.candidate_plan,
            &fixture.baseline_plan,
            artifacts,
            &mut adapter,
        )?;
        adapter.original.inputs = super::fixture().provider.inputs;
        let anchor = runner.holdout_anchor();
        assert_eq!(
            runner.evaluate_temporal_comparison(
                plan.product_plan(),
                &fixture.candidate_plan,
                &fixture.baseline_plan,
                &mut adapter.original,
            ),
            Err(ProductEvaluationError::Binding(
                "final holdout already consumed"
            )),
        );
        assert_eq!(adapter.original.release_count, 1);
        assert_eq!(runner.holdout_anchor(), anchor);
        let mut provider = TakeoverAdapter {
            adapter,
            cas: cas.clone(),
            during_release,
        };
        if !during_release {
            take_over_artifact_owner(cas);
        }
        assert!(matches!(
            runner.evaluate_artifact_temporal_comparison(
                &plan,
                &fixture.candidate_plan,
                &fixture.baseline_plan,
                artifacts,
                &mut provider,
            ),
            Err(ProductEvaluationError::Holdout(_))
        ));
        assert!(runner.holdout.is_poisoned());
        assert_eq!(
            provider.adapter.original.release_count,
            if during_release { 2 } else { 1 }
        );
    }
    Ok(())
}

#[test]
fn artifact_replay_uses_original_record_and_current_head_after_another_plan() -> TestResult {
    let fixture = fixture();
    let artifacts = pair();
    let plan = freeze(&fixture, artifacts);
    let (_path, mut runner) = file_runner()?;
    let mut adapter = Adapter {
        original: fixture.provider,
        response: Response::Exact,
        observed: Vec::new(),
    };
    let first = runner.evaluate_artifact_temporal_comparison(
        &plan,
        &fixture.candidate_plan,
        &fixture.baseline_plan,
        artifacts,
        &mut adapter,
    )?;

    let other_plan = |name: &str| {
        let mut other = super::fixture();
        let window = id(&format!("{name}-window"));
        other.cross_fold.plan_id = id(name);
        other.cross_fold.final_holdout_window_id = window.clone();
        other.cross_fold.final_holdout_digest = digest(&format!("{name}-manifest"));
        other.cross_fold.folds[0].holdout_windows = vec![window];
        freeze(&other, artifacts)
    };
    let later = other_plan("artifact-later-plan");
    let later_use = runner.holdout.consume(&later.product_plan().frozen_plan)?;
    assert_eq!(later_use.disposition, HoldoutUseDispositionV1::Recorded);
    assert_ne!(later_use.record_digest, first.holdout.record_digest);
    let anchor = runner.holdout_anchor();
    let bytes = runner.holdout.store_mut().locked_file_bytes()?;
    let (namespace, canonical) = runner
        .holdout
        .read_artifact_replay_for_execution(&plan.product_plan().frozen_plan)?;
    assert_eq!(namespace, digest("artifact-holdout"));
    assert_eq!(
        (
            canonical.disposition,
            canonical.use_receipt.disposition,
            canonical.sequence,
            canonical.record_digest,
            canonical.head_digest,
        ),
        (
            HoldoutUseDispositionV1::IdempotentReplay,
            HoldoutUseDispositionV1::IdempotentReplay,
            first.holdout.sequence,
            first.holdout.record_digest,
            later_use.head_digest,
        ),
    );
    assert_eq!(runner.holdout_anchor(), anchor);
    assert_eq!(runner.holdout.store_mut().locked_file_bytes()?, bytes);

    let unknown = other_plan("artifact-unconsumed-plan");
    assert!(matches!(
        runner
            .holdout
            .read_artifact_replay_for_execution(&unknown.product_plan().frozen_plan),
        Err(FencedHoldoutError::Binding),
    ));
    assert_eq!(runner.holdout_anchor(), anchor);
    assert_eq!(runner.holdout.store_mut().locked_file_bytes()?, bytes);

    adapter.original.inputs = super::fixture().provider.inputs;
    let replay = runner.evaluate_artifact_temporal_comparison(
        &plan,
        &fixture.candidate_plan,
        &fixture.baseline_plan,
        artifacts,
        &mut adapter,
    )?;
    assert_eq!(replay.holdout, canonical);
    assert_eq!(replay.candidate, first.candidate);
    assert_eq!(replay.baseline, first.baseline);
    assert_eq!(adapter.original.release_count, 2);
    assert_eq!(runner.holdout_anchor(), anchor);
    assert_eq!(runner.holdout.store_mut().locked_file_bytes()?, bytes);
    assert_eq!(
        runner.evaluate_temporal_comparison(
            plan.product_plan(),
            &fixture.candidate_plan,
            &fixture.baseline_plan,
            &mut adapter.original,
        ),
        Err(ProductEvaluationError::Binding(
            "final holdout already consumed"
        )),
    );
    assert_eq!(adapter.original.release_count, 2);
    assert_eq!(runner.holdout_anchor(), anchor);
    assert_eq!(runner.holdout.store_mut().locked_file_bytes()?, bytes);
    Ok(())
}
