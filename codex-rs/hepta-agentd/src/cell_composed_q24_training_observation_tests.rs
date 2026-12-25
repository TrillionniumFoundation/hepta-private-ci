//! Native optimizer, control, CURRENT, nonce and witness mechanics. Original
//! source/role custody and signatures remain explicit fixtures; these are not
//! ordinary-task daemon/Root acceptance or independent quality qualification.

use codex_hepta_intelligence_eval::ProductEvaluationExecutionStoreErrorV1;
use pretty_assertions::assert_eq;

use super::*;

#[test]
fn q24_anchored_training_observation_preserves_actual_result_and_refuses_rebound_prefix()
-> anyhow::Result<()> {
    for target in [Q, 2 * Q] {
        let root = tempfile::tempdir()?;
        let baseline = Arc::new(load(root.path(), /*factor*/ 1)?);
        let selected = bundle(&baseline, /*prior*/ None)?;
        let data = batch(target)?;
        let rule = CellQ24SgdRuleV1 {
            epochs: 2,
            learning_rate_q24: Q / 2,
        };
        let (plan, prefix) = plan(
            Arc::clone(&baseline),
            &selected,
            &data,
            CellQ24PrivateHeadV1::Drive { index: 0 },
            rule,
            "none",
        )?;
        let original_heads = fs::read(root.path().join("heads"))?;
        let mut owner = CellQ24TrainingOwnerV1::create(
            opened(root.path(), "job")?,
            witness(root.path())?,
            plan,
            data.clone(),
            rule,
        )?;
        let empty = owner.qualification_file_bytes(/*maximum_bytes*/ 8 * 1024 * 1024)?;
        assert!(matches!(
            owner.read_learning_observation(&prefix),
            Err(OwnerError::Store(
                ProductEvaluationExecutionStoreErrorV1::Missing
            ))
        ));
        assert_eq!(
            owner.qualification_file_bytes(/*maximum_bytes*/ 8 * 1024 * 1024)?,
            empty
        );
        let result = owner.fit_or_readback(&AtomicBool::new(/*v*/ false))?;
        let identity = result_identity(&result)?;
        let observed = owner.read_learning_observation(&prefix)?;
        assert_eq!(observed.iteration_head(), prefix.head_digest);
        let frozen = FrozenLearningScopeV2::freeze(
            &prefix.request,
            &prefix.owners,
            LearningUpdateScopeV2::Cell,
            identity.2.update_rule,
        )?;
        assert_eq!(observed.scope_binding(), frozen.binding());
        assert!(!observed.evidence_digest().is_zero());
        match observed.observation() {
            LearningIterationObservationV1::Training {
                candidate,
                steps,
                milliseconds,
                artifact_bytes,
            } => {
                assert_eq!(
                    (candidate.digest()?, *steps, *milliseconds, *artifact_bytes),
                    (
                        identity.0,
                        identity.2.optimizer_steps,
                        identity
                            .2
                            .elapsed_microseconds
                            .div_ceil(/*rhs*/ 1_000)
                            .max(/*other*/ 1),
                        identity.1.len() as u64
                    )
                );
                assert_eq!(target, 2 * Q);
            }
            LearningIterationObservationV1::TrainingNoUpdateV2(outcome) => {
                assert_eq!(
                    (
                        outcome.retained_bundle,
                        outcome.dataset,
                        outcome.update_rule,
                        outcome.steps,
                        outcome.milliseconds,
                        outcome.reason
                    ),
                    (
                        selected.digest()?,
                        d("dataset"),
                        identity.2.update_rule,
                        identity.2.optimizer_steps,
                        identity
                            .2
                            .elapsed_microseconds
                            .div_ceil(/*rhs*/ 1_000)
                            .max(/*other*/ 1),
                        LearningTrainingNoUpdateReasonV2::QuantizedWeightsUnchanged
                    )
                );
                assert_eq!(target, Q);
            }
            _ => anyhow::bail!("owner manufactured another role's outcome"),
        }
        let saved = owner.qualification_file_bytes(/*maximum_bytes*/ 8 * 1024 * 1024)?;
        for change in ["source", "weights", "dataset", "budget"] {
            let mut rebound = prefix.clone();
            match change {
                "source" => rebound.request.source_run_id = StableId::new("different-source")?,
                "weights" => {
                    rebound.request.selected_bundle.components.heads = d("different-heads")
                }
                "dataset" => rebound.receipts[1].evidence_digest = d("different-dataset-owner"),
                "budget" => rebound.request.budget.maximum_training_steps += 1,
                _ => anyhow::bail!("unknown mutation"),
            }
            assert!(matches!(
                owner.read_learning_observation(&rebound),
                Err(OwnerError::Binding(_))
            ));
            assert_eq!(
                owner.qualification_file_bytes(/*maximum_bytes*/ 8 * 1024 * 1024)?,
                saved
            );
        }
        drop(owner);
        let plan = original_plan(baseline, &prefix, &data, rule)?;
        let mut owner = CellQ24TrainingOwnerV1::recover(
            opened(root.path(), "job")?,
            witness(root.path())?,
            plan,
            data,
            rule,
        )?;
        assert_eq!(owner.read_learning_observation(&prefix)?, observed);
        assert_eq!(
            owner.qualification_file_bytes(/*maximum_bytes*/ 8 * 1024 * 1024)?,
            saved
        );
        assert_eq!(fs::read(root.path().join("heads"))?, original_heads);
        let mut coordinator = LearningIterationCoordinatorV1::from_snapshot(prefix)?;
        let mut receipt = learning_test_receipt(&coordinator, observed.observation().clone());
        receipt.evidence_digest = observed.evidence_digest();
        coordinator.record(receipt, /*now_unix_seconds*/ 20)?;
        frozen.validate_snapshot(coordinator.snapshot())?;
        assert_eq!(
            coordinator.next_stage(),
            Some(if target == Q {
                LearningIterationStageV1::Selection
            } else {
                LearningIterationStageV1::Evaluation
            })
        );
        assert_eq!(coordinator.candidate().is_none(), target == Q);
    }
    Ok(())
}
