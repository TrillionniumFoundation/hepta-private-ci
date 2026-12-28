//! A zero target margin alone does not preserve the first-index tie winner.
use super::*;
use crate::*;
use pretty_assertions::assert_eq;
#[path = "cell_head_dual_update_test_support.rs"]
mod support;
use support::*;

#[test]
fn gated_program_cold_record_must_match_live_rejection_of_a_tie_flip() -> TestResult {
    let mut f = fixture(3, 3, 2, Prior::Zero)?;
    let old = f.parent.head();
    let mut weights = vec![0; 15];
    weights[4] = 1;
    weights[7] = 1;
    let hash = canonical_cell_head_digest_v1(
        old.cell_id(),
        old.generation(),
        old.encoder_digest(),
        3,
        3,
        &weights,
        old.bias_q24(),
        old.abstain_threshold_q24(),
    );
    f.parent = CellHeadArtifactV1::from_head(CellHeadV1::new(
        old.cell_id().clone(),
        old.generation(),
        old.encoder_digest(),
        hash,
        3,
        3,
        weights,
        old.bias_q24().to_vec(),
        old.abstain_threshold_q24(),
    )?);
    let mut spec = f.binding.spec.clone();
    spec.artifact_digest = Digest32::of_bytes(&f.parent.to_bytes()?);
    f.binding = CellHeadDualFeatureBindingV1::for_parent(spec, &f.parent)?;
    for i in 0..2 {
        let extra = if i == 0 { 0 } else { Q };
        f.data.training[i].features = batch(
            f.parent.head(),
            f.parent.head().generation(),
            &format!("tie-train-{i}"),
            vec![Q, 0, extra],
        )?;
        f.data.training[i].targets_q24 = vec![Q, 0, 0];
        f.data.retention[i].parent_features = batch(
            f.parent.head(),
            f.parent.head().generation(),
            &format!("tie-retain-before-{i}"),
            vec![Q, Q, extra],
        )?;
        f.data.retention[i].candidate_features = batch(
            f.parent.head(),
            f.parent.head().generation().next()?,
            &format!("tie-retain-after-{i}"),
            vec![Q, Q, extra],
        )?;
        f.data.retention[i].targets_q24 = vec![0, Q, 0];
    }
    let program = CellHeadGatedMarginProgramV1 {
        gates: vec![CellHeadMarginGateV1 {
            feature_index: 0,
            action_index: 0,
        }],
        required_margin_q24: 1,
    };
    let mut learner = CellHeadDualUpdateLearnerV1::new_gated_margin(
        &f.binding, &f.parent, &f.data, &f.plan, &f.groups, &program,
    )?;
    let material: material::Material = serde_json::from_slice(learner.admission_parts().2)?;
    let request = request(&learner)?;
    let mut observed = CellHeadGatedProgramObservationV1 {
        program_digest: program.digest()?.into_array(),
        parent_evaluations_attempted: 0,
        increments_q24: vec![0],
        artifact_constructed: false,
        elapsed_nanos: 0,
    };
    let candidate = crate::cell_head_gated_program::execute(
        f.parent.head(),
        &f.data,
        &program,
        f.plan.ridge.maximum_parameter_delta_q24,
        &mut observed,
    )?;
    let before = f
        .parent
        .head()
        .evaluate(&f.data.retention[0].parent_features)?;
    let after = candidate
        .head()
        .evaluate(&f.data.retention[0].candidate_features)?;
    assert_eq!(before.action_logits_q24.as_ref(), &[0, 1, 1]);
    assert_eq!(after.action_logits_q24.as_ref(), &[1, 1, 1]);
    assert_eq!(
        crate::cell_head_gated_program::margin(&before.action_logits_q24, 1),
        0
    );
    assert_eq!(
        crate::cell_head_gated_program::margin(&after.action_logits_q24, 1),
        0
    );
    assert_eq!(
        learner.propose(&request),
        Err(CellExecutionError::InvalidInput)
    );
    assert!(learner.candidate_artifact().is_none());
    // This is a consistency rejection, not a granted historical capability.
    assert_eq!(
        super::validate(
            &observed,
            &material,
            f.parent.head(),
            Some(&candidate),
            true
        ),
        Err(CellHeadTrainingErrorV1::ContextMismatch)
    );
    drop(learner);
    // Even an improved formerly incorrect target cannot bypass the original
    // explicit per-logit protected-output movement limit during cold validation.
    for row in &mut f.data.retention {
        row.targets_q24 = vec![Q, 0, 0];
    }
    f.plan.maximum_retention_output_delta_q24 = 0;
    let mut limited = CellHeadDualUpdateLearnerV1::new_gated_margin(
        &f.binding, &f.parent, &f.data, &f.plan, &f.groups, &program,
    )?;
    let material: material::Material = serde_json::from_slice(limited.admission_parts().2)?;
    let request = support::request(&limited)?;
    assert_eq!(
        limited.propose(&request),
        Err(CellExecutionError::InvalidInput)
    );
    assert_eq!(
        super::validate(
            &observed,
            &material,
            f.parent.head(),
            Some(&candidate),
            true
        ),
        Err(CellHeadTrainingErrorV1::ContextMismatch)
    );
    Ok(())
}
