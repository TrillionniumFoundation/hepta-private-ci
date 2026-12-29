use super::fixture::*;
use super::*;
use pretty_assertions::assert_eq;

struct ArtifactProvider {
    inner: ObservedProvider,
    wrong_identity: bool,
}
impl crate::ProductArtifactHoldoutProviderV1 for ArtifactProvider {
    fn manifest_digest(&mut self) -> Result<Digest32, ProductProviderErrorV1> {
        self.inner.manifest_digest()
    }
    fn release_after_consumption(
        &mut self,
        receipt: &FinalHoldoutJournalReceiptV1,
        pair: crate::ProductArtifactPairV1<'_>,
    ) -> Result<crate::ProductArtifactComparisonInputsV1, ProductProviderErrorV1> {
        let inputs = self.inner.release_after_consumption(receipt)?;
        let mut candidate = pair.candidate.identity();
        if self.wrong_identity {
            candidate.payload_digest = digest("substituted-response-payload");
        }
        Ok(crate::ProductArtifactComparisonInputsV1 {
            candidate,
            baseline: pair.baseline.identity(),
            inputs,
        })
    }
}

#[test]
fn r14_actual_artifact_overload_preserves_original_identity() {
    use codex_hepta_types::Generation;
    for wrong in [false, true] {
        let case = Case::new(if wrong {
            "r14-wrong-response"
        } else {
            "r14-artifacts"
        });
        let f = fixture();
        let payload = |bytes| {
            crate::ProductArtifactPayloadV1::new(
                bytes,
                Generation::new(1).expect("generation"),
                digest("runtime-declaration"),
                digest("adapter-declaration"),
            )
            .expect("payload")
        };
        let pair = crate::ProductArtifactPairV1 {
            candidate: payload(b"candidate-fixture"),
            baseline: payload(b"baseline-fixture"),
        };
        let plan = crate::freeze_product_artifact_evaluation_plan_v1(
            f.cross_fold.clone(),
            f.roles.clone(),
            f.sources.clone(),
            &f.candidate_plan,
            &f.baseline_plan,
            pair,
        )
        .expect("artifact plan");
        let risk = case.risk();
        let store = crate::LockedFileFinalHoldoutCasStoreV1::create(
            new_file(&case.file("holdout.bin")),
            risk.binding(),
        )
        .expect("store");
        let owner = FencedFinalHoldoutOwnerV1::initialize(
            crate::BudgetedFinalHoldoutCasStoreV1::new(store, risk.clone()),
            risk.binding(),
            case.fence(/*generation*/ 1),
        )
        .expect("owner");
        let mut runner = ProductEvaluationRunnerV1::new(owner);
        let policy = case.policy();
        let binding = runner
            .original_result_binding_v1(
                plan.product_plan(),
                &f.candidate_plan,
                &f.baseline_plan,
                &policy,
            )
            .expect("artifact original binding");
        let mut original = Original::create(new_file(&case.file("original.bin")), binding.clone())
            .expect("original");
        let mut provider = ArtifactProvider {
            inner: ObservedProvider {
                inputs: f.provider.inputs,
                manifest: f.provider.manifest,
                mode: Mode::Return,
                path: case.path.clone(),
                binding: binding.clone(),
            },
            wrong_identity: wrong,
        };
        let swapped = crate::ProductArtifactPairV1 {
            candidate: pair.baseline,
            baseline: pair.candidate,
        };
        assert!(
            runner
                .evaluate_artifact_temporal_comparison_recoverable_v1(
                    &plan,
                    &f.candidate_plan,
                    &f.baseline_plan,
                    swapped,
                    &policy,
                    &mut original,
                    &mut provider
                )
                .is_err()
        );
        assert_eq!(case.entries("manifest"), 0);
        let first = runner.evaluate_artifact_temporal_comparison_recoverable_v1(
            &plan,
            &f.candidate_plan,
            &f.baseline_plan,
            pair,
            &policy,
            &mut original,
            &mut provider,
        );
        write_retained(
            &case.file("first-artifact-outcome.txt"),
            format!("{first:?}\n").as_bytes(),
        );
        drop(original);
        drop(runner);
        let store = crate::LockedFileFinalHoldoutCasStoreV1::recover(
            existing_file(&case.file("holdout.bin")),
            risk.binding(),
            None,
        )
        .expect("cold store");
        let owner = FencedFinalHoldoutOwnerV1::recover(
            crate::BudgetedFinalHoldoutCasStoreV1::new(store, risk.clone()),
            risk.binding(),
            case.fence(/*generation*/ 1),
        )
        .expect("cold owner");
        let mut runner = ProductEvaluationRunnerV1::new(owner);
        let mut original =
            Original::recover(existing_file(&case.file("original.bin")), binding, None)
                .expect("cold original");
        provider.inner.mode = Mode::Forbidden;
        assert!(
            runner
                .evaluate_artifact_temporal_comparison_recoverable_v1(
                    &plan,
                    &f.candidate_plan,
                    &f.baseline_plan,
                    swapped,
                    &policy,
                    &mut original,
                    &mut provider
                )
                .is_err()
        );
        let recovered = runner.evaluate_artifact_temporal_comparison_recoverable_v1(
            &plan,
            &f.candidate_plan,
            &f.baseline_plan,
            pair,
            &policy,
            &mut original,
            &mut provider,
        );
        if wrong {
            assert!(matches!(
                first,
                Err(crate::ProductRecoverableEvaluationErrorV1::Product(
                    ProductEvaluationError::Provider(ProductProviderErrorV1::Rejected)
                ))
            ));
            assert!(matches!(
                recovered,
                Err(crate::ProductRecoverableEvaluationErrorV1::Original(
                    crate::ProductOriginalResultErrorV1::Pending
                ))
            ));
        } else {
            let first = first.expect("actual artifact evaluation");
            let recovered = recovered.expect("same original artifact result");
            assert_eq!(recovered.temporal, first.temporal);
            assert_eq!(recovered.original, first.original);
        }
        assert_eq!((case.entries("manifest"), case.entries("release")), (1, 1));
    }
}
