use super::*;
use crate::cell_head_training::tests::support::Temp;
use crate::cell_head_training::tests::support::TestResult;
use crate::cell_test_support::d;
use crate::cell_test_support::id;
use crate::*;
use codex_hepta_types::AuthorityPosture;
use pretty_assertions::assert_eq;

#[path = "cell_head_source_set_training_test_support.rs"]
mod support;
use support::*;
#[path = "cell_head_source_set_training_budget_tests.rs"]
mod budgets;
#[path = "cell_head_source_set_training_cold_tests.rs"]
mod cold;
#[path = "cell_head_source_set_training_crash_tests.rs"]
mod crash;
#[path = "cell_head_source_rows_tests.rs"]
mod source_rows;

#[test]
fn strict_original_fit_cold_loads_exact_ordinary_artifact_and_never_a_permit() -> TestResult {
    let temp = Temp::new()?;
    let (n, sources) = setup(&temp, "candidate")?;
    let owners = sources.owners(&n)?;
    assert_eq!(
        (sources.set.contributions().len(), owners.sources.len()),
        (2, 3)
    );
    let mut learner = sources.learner(&n)?;
    let request = n.request(&learner)?;
    let mut journal = open(&temp, owners.clone())?;
    let preview = journal.preview(&learner, &request, &n.binding)?;
    let mut authority = Authority::install(&temp, &preview)?;
    let completion = journal
        .admit(&mut learner, &request, &n.binding, &mut authority)?
        .run()?;
    assert_eq!(authority.reads, [2, 2, 2, 2]);
    assert_eq!(authority.consumer_entries, 1);
    assert_eq!(learner.attempt_receipt(), Some(&completion.attempt));
    let CellUpdateOutcomeV1::Candidate(candidate) = completion
        .attempt
        .result
        .as_ref()
        .map_err(|_| "expected actual strict candidate")?
    else {
        return Err("missing strict candidate".into());
    };
    assert_eq!(candidate.authority, AuthorityPosture::DENY_ALL);
    assert_eq!(completion.attempt.parent_retention_evaluations_attempted, 2);
    assert_eq!(
        completion.attempt.candidate_retention_evaluations_attempted,
        2
    );
    let artifact = completion
        .artifact
        .as_ref()
        .ok_or("missing ordinary artifact")?;
    let bytes = artifact.to_bytes()?;
    assert_eq!(
        Digest32::of_bytes(&bytes),
        candidate.candidate_artifact_digest
    );
    let expected = journal.readback(&request)?;
    drop(journal);
    let mut cold = open(&temp, owners)?;
    assert_eq!(cold.readback(&request)?, expected);
    let CellHeadSourceSetTrainingStatusV1::Completed {
        admission,
        completion: restored,
    } = cold.readback(&request)?
    else {
        return Err("missing cold strict completion".into());
    };
    assert_eq!(*restored, completion);
    let mut spec = admission.inputs.binding.spec;
    spec.artifact_digest = candidate.candidate_artifact_digest;
    let mut port = FrozenCellActionHeadV1::from_activation_identity_bytes(&bytes, spec)?;
    let row = &n.data.retention[0];
    let values = row.candidate_features.feature_vector_q24().to_vec();
    let output = port
        .execute(&CellActionHeadRequestV1 {
            request_id: id("strict-cold-inference"),
            binding_digest: port.binding().binding_digest,
            source_cell_id: n.supervision.source_scope.cell_id.clone(),
            source_evidence_digest: row.source_digest,
            source_profile_digest: port.binding().spec.source_profile_digest,
            input_digest: canonical_shared_encoder_input_digest_v1(&values),
            input_q24: values,
        })
        .outcome?;
    assert_eq!(output, artifact.head().evaluate(&row.candidate_features)?);
    let mut fresh = sources.learner(&n)?;
    assert!(matches!(
        cold.admit(&mut fresh, &request, &n.binding, &mut authority),
        Err(E::AttemptAlreadyAdmitted)
    ));
    assert!(fresh.attempt_receipt().is_none());
    let mut changed = request.clone();
    changed.budget.maximum_steps += 1;
    assert_eq!(cold.readback(&changed), Err(E::ContextMismatch));
    assert_eq!(authority.reads, [2, 2, 2, 2]);
    Ok(())
}

#[test]
fn every_original_grant_and_the_model_consumer_are_rechecked_before_fit() -> TestResult {
    for (index, revision, expected) in [
        (1, 0, E::SourceUseDenied),
        (1, 2, E::AuthorizationChanged),
        (3, 0, E::ModelUpdateDenied),
        (3, 2, E::AuthorizationChanged),
    ] {
        let temp = Temp::new()?;
        let (n, sources) = setup(&temp, "candidate")?;
        let owners = sources.owners(&n)?;
        let mut learner = sources.learner(&n)?;
        let request = n.request(&learner)?;
        let mut journal = open(&temp, owners.clone())?;
        let preview = journal.preview(&learner, &request, &n.binding)?;
        let mut authority = Authority::install(&temp, &preview)?;
        let permit = journal.admit(&mut learner, &request, &n.binding, &mut authority)?;
        change_policy(&temp, index, revision)?;
        assert_eq!(permit.run(), Err(expected));
        assert_eq!(
            authority.reads,
            if index == 1 {
                [2, 2, 1, 1]
            } else {
                [2, 2, 2, 2]
            }
        );
        assert_eq!(
            authority.consumer_entries,
            u32::from(index == 3 && revision != 0)
        );
        assert!(learner.attempt_receipt().is_none());
        assert!(learner.candidate_artifact().is_none());
        let status = journal.readback(&request)?;
        assert!(matches!(
            status,
            CellHeadSourceSetTrainingStatusV1::AdmittedUnknown(_)
        ));
        drop(journal);
        let mut cold = open(&temp, owners)?;
        assert_eq!(cold.readback(&request)?, status);
        let mut fresh = sources.learner(&n)?;
        assert!(matches!(
            cold.admit(&mut fresh, &request, &n.binding, &mut authority),
            Err(E::AttemptAlreadyAdmitted)
        ));
        assert!(fresh.attempt_receipt().is_none());
    }
    Ok(())
}

#[test]
fn unavailable_source_and_independent_consumer_fence_leave_unknown_without_fitting() -> TestResult {
    for consumer in [false, true] {
        let temp = Temp::new()?;
        let (n, sources) = setup(&temp, "candidate")?;
        let owners = sources.owners(&n)?;
        let mut learner = sources.learner(&n)?;
        let request = n.request(&learner)?;
        let mut journal = open(&temp, owners.clone())?;
        let preview = journal.preview(&learner, &request, &n.binding)?;
        let mut authority = Authority::install(&temp, &preview)?;
        let permit = journal.admit(&mut learner, &request, &n.binding, &mut authority)?;
        if consumer {
            temp.write("strict-consumer-state", b"revoked")?;
        } else {
            std::fs::remove_file(temp.0.join("strict-policy-1"))?;
        }
        assert_eq!(
            permit.run(),
            Err(if consumer {
                E::ModelUpdateDenied
            } else {
                E::AuthorizationUnavailable
            })
        );
        assert_eq!(
            authority.reads,
            if consumer { [2, 2, 2, 2] } else { [2, 2, 1, 1] }
        );
        assert_eq!(authority.consumer_entries, 0);
        assert!(learner.attempt_receipt().is_none());
        assert!(learner.candidate_artifact().is_none());
        let status = journal.readback(&request)?;
        assert!(matches!(
            status,
            CellHeadSourceSetTrainingStatusV1::AdmittedUnknown(_)
        ));
        drop(journal);
        assert_eq!(open(&temp, owners)?.readback(&request)?, status);
    }
    Ok(())
}

#[test]
fn missing_coauthorizing_grant_is_not_authorized_by_complete_numerical_coverage() -> TestResult {
    let temp = Temp::new()?;
    let (n, sources) = setup(&temp, "candidate")?;
    let original = sources.owners(&n)?;
    let mut learner = sources.learner(&n)?;
    let request = n.request(&learner)?;
    let mut journal = open(&temp, original.clone())?;
    let preview = journal.preview(&learner, &request, &n.binding)?;
    let mut authority = Authority::install(&temp, &preview)?;
    let mut missing = original;
    missing.sources.truncate(1);
    let other = Temp::new()?;
    let mut shortened = open(&other, missing)?;
    // Grant zero covers every row and context. Only the real authority can
    // know that these two omitted coauthorizers remain independently required.
    shortened.preview(&learner, &request, &n.binding)?;
    assert!(matches!(
        shortened.admit(&mut learner, &request, &n.binding, &mut authority),
        Err(E::AuthorizationChanged)
    ));
    assert_eq!(
        shortened.readback(&request)?,
        CellHeadSourceSetTrainingStatusV1::Empty
    );
    assert_eq!(authority.reads, [1, 0, 0, 0]);
    assert!(learner.attempt_receipt().is_none());
    Ok(())
}

#[test]
fn normalized_resharding_and_grant_order_preserve_the_complete_use_identity() -> TestResult {
    let temp = Temp::new()?;
    let (n, sources) = setup(&temp, "candidate")?;
    let reshared = Sources::new(&n, /*count*/ 2, /*sharded*/ true)?;
    assert_eq!(sources.set, reshared.set);
    let learner = sources.learner(&n)?;
    let reshared_learner = reshared.learner(&n)?;
    let request = n.request(&learner)?;
    assert_eq!(n.request(&reshared_learner)?, request);
    let owners = sources.owners(&n)?;
    let mut shuffled = owners.clone();
    shuffled.sources.reverse();
    for grant in &mut shuffled.sources {
        grant.rows.reverse();
    }
    let mut journal = open(&temp, owners)?;
    let preview = journal.preview(&learner, &request, &n.binding)?;
    let other = Temp::new()?;
    let mut reordered = open(&other, shuffled)?;
    let repeated = reordered.preview(&reshared_learner, &request, &n.binding)?;
    assert_eq!(preview, repeated);
    let mut changed = preview.inputs().clone();
    changed.source_grants[0].rows[0].context_digest = d("caller-invented-group");
    let mut owners = preview.owners().clone();
    owners.sources = changed.source_grants.clone();
    owners = owners.canonicalize()?;
    changed.source_grants = owners.sources.clone();
    assert!(codec::validate_inputs(&owners, &changed).is_err());
    Ok(())
}

#[test]
fn strict_profile_refuses_incomplete_duplicate_unknown_and_unbound_cover() -> TestResult {
    let temp = Temp::new()?;
    let (n, sources) = setup(&temp, "candidate")?;
    let learner = sources.learner(&n)?;
    let request = n.request(&learner)?;
    let original = sources.owners(&n)?;
    for mode in [
        "missing-row",
        "unknown-row",
        "duplicate-grant",
        "duplicate-assignment",
        "wrong-context",
    ] {
        let mut changed = original.clone();
        match mode {
            "missing-row" => {
                let target = changed.sources[0].rows[0].row_id;
                for grant in &mut changed.sources {
                    grant.rows.retain(|row| row.row_id != target);
                }
            }
            "unknown-row" => changed.sources[0].rows[0].row_id = d("not-an-original-row"),
            "duplicate-grant" => changed.sources.push(changed.sources[0].clone()),
            "duplicate-assignment" => {
                let duplicate = changed.sources[0].rows[0].clone();
                changed.sources[0].rows.push(duplicate);
            }
            _ => changed.sources[0].rows[0].context_digest = d("not-an-original-context"),
        }
        let other = Temp::new()?;
        if let Ok(mut journal) = open(&other, changed) {
            assert!(
                journal.preview(&learner, &request, &n.binding).is_err(),
                "{mode}"
            );
        }
    }
    let mut journal = open(&temp, original)?;
    let raw = n.learner()?;
    assert!(
        journal
            .preview(&raw, &n.request(&raw)?, &n.binding)
            .is_err()
    );
    let aggregate = CellHeadUpdateLearnerV1::new_for_action_only_source_set(
        &n.binding,
        &n.parent,
        &n.data,
        &n.plan,
        &sources.set,
    )?;
    assert!(
        journal
            .preview(&aggregate, &n.request(&aggregate)?, &n.binding)
            .is_err()
    );
    let mut binding = n.binding.clone();
    binding.spec.source_profile_digest = d("relabelled-feature-profile");
    assert!(journal.preview(&learner, &request, &binding).is_err());
    assert_eq!(
        journal.readback(&request)?,
        CellHeadSourceSetTrainingStatusV1::Empty
    );
    Ok(())
}

#[test]
fn no_update_and_original_strict_retention_refusal_are_cold_exact_outcomes() -> TestResult {
    for mode in ["no-update", "fitter-refusal", "retention-refusal"] {
        let temp = Temp::new()?;
        let (n, sources) = setup(&temp, mode)?;
        let owners = sources.owners(&n)?;
        let mut learner = sources.learner(&n)?;
        let request = n.request(&learner)?;
        let mut journal = open(&temp, owners.clone())?;
        let preview = journal.preview(&learner, &request, &n.binding)?;
        let mut authority = Authority::install(&temp, &preview)?;
        let completion = journal
            .admit(&mut learner, &request, &n.binding, &mut authority)?
            .run()?;
        assert_eq!(
            completion.attempt.result,
            if mode == "no-update" {
                Ok(CellUpdateOutcomeV1::NoUpdate)
            } else {
                Err(CellExecutionError::InvalidInput)
            }
        );
        assert!(completion.artifact.is_none());
        assert!(completion.attempt.fit_attempted);
        let status = journal.readback(&request)?;
        drop(journal);
        assert_eq!(open(&temp, owners)?.readback(&request)?, status);
    }
    Ok(())
}
