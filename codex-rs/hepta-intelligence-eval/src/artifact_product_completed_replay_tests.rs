//! Original artifact replay success through the completed execution owner.
//! The recorded receipt is read again; neither holdout nor inference is repeated.
use super::super::execution_tests::Attestor;
use super::*;
use crate::LockedFileProductEvaluationExecutionStoreV1;
use crate::ProductEvaluationExecutionErrorV1;
use crate::ProductEvaluationExecutionRequestV1;
use codex_hepta_learning_ledger::AuthenticatedPrincipalV1;
use codex_hepta_learning_ledger::LearningEvidenceRoleV1;
use codex_hepta_learning_ledger::LearningEvidenceTrustV1;
use codex_hepta_learning_ledger::LearningEvidenceVerifierV1;
use codex_hepta_learning_ledger::TrustedLearningSignerV1;
use ed25519_dalek::SigningKey;
use pretty_assertions::assert_eq;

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
    let (path, mut runner) = file_runner()?;
    let mut adapter = Adapter {
        original: fixture.provider,
        response: Response::Exact,
        observed: Vec::new(),
    };
    let sequence = NEXT.fetch_add(/*val*/ 1, Ordering::Relaxed);
    let execution_path = StoreFile(std::env::temp_dir().join(format!(
        "hepta-artifact-completed-{}-{sequence}",
        std::process::id()
    )));
    let file = OpenOptions::new()
        .read(true)
        .write(true)
        .create_new(true)
        .open(&execution_path.0)?;
    let mut executions =
        LockedFileProductEvaluationExecutionStoreV1::create(file, digest("artifact-execution"))?;
    let key = SigningKey::from_bytes(&[72; 32]);
    let evaluator = AuthenticatedPrincipalV1 {
        principal_id: id("original-artifact-evaluator"),
        credential_chain_digest: digest("original-artifact-credential"),
        signing_key_digest: Digest32::of_bytes(&key.verifying_key().to_bytes()),
        scope_digest: digest("original-artifact-scope"),
        authority_epoch: 7,
        authenticated_at: 1,
        expires_at: 100,
    };
    let verifier = LearningEvidenceVerifierV1::new(LearningEvidenceTrustV1 {
        scope_digest: evaluator.scope_digest,
        objective_digest: plan.product_plan().frozen_plan.objective_digest,
        authority_epoch: 7,
        signers: vec![TrustedLearningSignerV1 {
            principal: evaluator.clone(),
            controller_id: id("original-artifact-controller"),
            verifying_key: key.verifying_key().to_bytes(),
            roles: vec![LearningEvidenceRoleV1::Evaluator],
            revoked_at: None,
        }],
    })?;
    let mut attestor = Attestor {
        principal: evaluator.clone(),
        key,
        trust: verifier.trust_digest(),
        objective: plan.product_plan().frozen_plan.objective_digest,
        calls: 0,
        unavailable: false,
        original: None,
    };
    let request = ProductEvaluationExecutionRequestV1 {
        plan: plan.product_plan(),
        candidate_plan: &fixture.candidate_plan,
        baseline_plan: &fixture.baseline_plan,
        evaluator: &evaluator,
        verifier: &verifier,
        clock: &|| Ok(50),
    };
    let first = runner.evaluate_or_readback_artifact_temporal_comparison(
        &plan,
        &request,
        artifacts,
        &mut adapter,
        &mut executions,
        &mut attestor,
    )?;
    let anchor = runner.holdout_anchor();
    let execution_anchor = executions.anchor();
    adapter.original.inputs = super::super::fixture().provider.inputs;
    let replay = runner.evaluate_or_readback_artifact_temporal_comparison(
        &plan,
        &request,
        artifacts,
        &mut adapter,
        &mut executions,
        &mut attestor,
    )?;
    assert_eq!(
        replay.holdout.disposition,
        crate::HoldoutUseDispositionV1::Recorded
    );
    assert_eq!(runner.holdout_anchor(), anchor);
    assert_eq!(adapter.original.release_count, 1);
    assert_eq!(first.candidate, replay.candidate);
    assert_eq!(first.baseline, replay.baseline);
    assert_eq!(first.product_plan, plan.product_plan().clone());
    assert_eq!(
        adapter.observed,
        vec![(b"candidate model".to_vec(), b"baseline model".to_vec())]
    );
    assert_eq!(replay, first);
    assert_eq!(attestor.calls, 1);
    assert!(adapter.original.inputs.is_some());
    assert_eq!(executions.anchor(), execution_anchor);

    drop(runner);
    drop(executions);
    let file = OpenOptions::new().read(true).write(true).open(&path.0)?;
    let store =
        LockedFileFinalHoldoutCasStoreV1::recover(file, digest("artifact-holdout"), Some(anchor))?;
    let owner = FencedFinalHoldoutOwnerV1::recover(store, digest("artifact-holdout"), fence())?;
    let mut runner = ProductEvaluationRunnerV1::new(owner);
    let file = OpenOptions::new()
        .read(true)
        .write(true)
        .open(&execution_path.0)?;
    let mut executions = LockedFileProductEvaluationExecutionStoreV1::recover(
        file,
        digest("artifact-execution"),
        execution_anchor,
    )?;
    let cold = runner.readback_artifact_temporal_comparison(
        &plan,
        &request,
        artifacts,
        &mut executions,
    )?;
    assert_eq!(cold, first);
    assert_eq!(runner.holdout_anchor(), anchor);
    assert_eq!(executions.anchor(), execution_anchor);
    assert_eq!((adapter.original.release_count, attestor.calls), (1, 1));
    assert!(matches!(
        runner.readback_artifact_temporal_comparison(
            &plan,
            &request,
            ProductArtifactPairV1 {
                candidate: artifacts.baseline,
                baseline: artifacts.candidate,
            },
            &mut executions,
        ),
        Err(ProductEvaluationExecutionErrorV1::Evaluation(
            ProductEvaluationError::Binding("artifact execution identity")
        ))
    ));
    assert_eq!(runner.holdout_anchor(), anchor);
    assert_eq!(executions.anchor(), execution_anchor);
    assert_eq!((adapter.original.release_count, attestor.calls), (1, 1));
    Ok(())
}
