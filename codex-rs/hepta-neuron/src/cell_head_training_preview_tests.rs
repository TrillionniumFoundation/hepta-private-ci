use super::*;
use pretty_assertions::assert_eq;

#[test]
fn complete_intent_preview_neither_reads_permissions_nor_admits_or_fits() -> TestResult {
    let temp = Temp::new()?;
    let (numerical, mut authorization) = numerical(&temp, "candidate")?;
    let mut learner = numerical.learner()?;
    let request = numerical.request(&learner)?;
    let mut journal = temp.open()?;
    let before = crate::journal_lock::snapshot_bytes(&mut journal.store.file)?;
    let witness = journal.store.witness.current()?;
    let preview = journal.preview(&learner, &request)?;
    assert_eq!(preview.owners(), &owners());
    assert_eq!(preview.inputs().request, request);
    assert_eq!(preview.inputs().parent, numerical.parent);
    assert_eq!(preview.authority(), AuthorityPosture::DENY_ALL);
    assert_eq!(
        preview.use_digest(),
        codec::use_digest(&owners(), preview.inputs())?
    );
    assert_eq!(authorization.reads, (0, 0));
    assert!(learner.attempt_receipt().is_none());
    assert_eq!(journal.readback(&request)?, CellHeadTrainingStatusV1::Empty);
    assert_eq!(
        crate::journal_lock::snapshot_bytes(&mut journal.store.file)?,
        before
    );
    assert_eq!(journal.store.witness.current()?, witness);

    // A preview survives as historical intent, but cannot replace a new current
    // owner read or a permission that was withdrawn after it was inspected.
    temp.change_policy(/*source*/ false, /*revision*/ 0)?;
    assert_eq!(journal.preview(&learner, &request)?, preview);
    assert!(matches!(
        journal.admit(&mut learner, &request, &mut authorization),
        Err(E::ModelUpdateDenied)
    ));
    assert_eq!(authorization.reads, (1, 1));
    assert!(learner.attempt_receipt().is_none());
    assert_eq!(journal.readback(&request)?, CellHeadTrainingStatusV1::Empty);
    assert_eq!(
        crate::journal_lock::snapshot_bytes(&mut journal.store.file)?,
        before
    );
    let mut changed = request.clone();
    changed.budget.maximum_steps -= 1;
    assert!(journal.preview(&learner, &changed).is_err());
    Ok(())
}

#[test]
fn numerical_recipe_is_distinct_and_cannot_replay_legacy_port_or_exact_permission() -> TestResult {
    let temp = Temp::new()?;
    let (numerical, mut authorization) = numerical(&temp, "candidate")?;
    let legacy = numerical.learner()?;
    let legacy_request = numerical.request(&legacy)?;
    let mut journal = temp.open()?;
    let old = journal.preview(&legacy, &legacy_request)?;
    let binding = CellActionHeadBindingV1::for_numerical_shared_features(
        old.inputs().binding.spec.clone(),
        &numerical.parent,
    )?;
    assert_eq!(
        old.inputs().binding.input_recipe()?,
        CELL_ACTION_HEAD_INPUT_RECIPE_V1
    );
    assert_eq!(
        binding.input_recipe()?,
        CellActionHeadBindingV1::NUMERICAL_INPUT_RECIPE_V1
    );
    assert_ne!(binding.binding_digest, old.inputs().binding.binding_digest);
    binding.validate_parent(&numerical.parent)?;
    old.inputs().binding.validate_parent(&numerical.parent)?;
    let row = &numerical.data.training[0];
    let request = CellActionHeadRequestV1 {
        request_id: crate::cell_test_support::id("recipe-is-not-a-label"),
        binding_digest: binding.binding_digest,
        source_cell_id: old.inputs().supervision.source_scope.cell_id.clone(),
        source_evidence_digest: row.source_digest,
        source_profile_digest: binding.spec.source_profile_digest,
        input_digest: row.features.input_digest(),
        input_q24: row.features.feature_vector_q24().to_vec(),
    };
    assert_eq!(
        request.digest_for(&binding),
        Err(CellActionHeadErrorV1::Request)
    );
    let mut old_port_request = request;
    old_port_request.binding_digest = old.inputs().binding.binding_digest;
    assert!(old_port_request.digest_for(&old.inputs().binding).is_ok());

    // Actual private batches may be inspected numerically under an explicit new
    // declaration. The old full-use authorization does not cover that new domain.
    let mut learner = CellHeadUpdateLearnerV1::new_for_action_only(
        &binding,
        &old.inputs().supervision,
        &numerical.parent,
        &numerical.data,
        &numerical.plan,
    )?;
    let request = numerical.request(&learner)?;
    let new = journal.preview(&learner, &request)?;
    assert_ne!(new.use_digest(), old.use_digest());
    assert_ne!(
        new.inputs().request.dataset_digest,
        old.inputs().request.dataset_digest
    );
    assert!(matches!(
        journal.admit(&mut learner, &request, &mut authorization),
        Err(E::AuthorizationChanged)
    ));
    assert!(learner.attempt_receipt().is_none());
    assert_eq!(journal.readback(&request)?, CellHeadTrainingStatusV1::Empty);
    let mut forged = binding.clone();
    forged.feature_generation = forged.feature_generation.next()?;
    assert!(forged.input_recipe().is_err());
    assert!(forged.validate_parent(&numerical.parent).is_err());

    // The pre-existing qualification fixture's independent administrator now
    // approves the exact new intent. This is not a production issuer. The new
    // binding must survive the real admission/completion codec and cold reopen.
    let mut policy: serde_json::Value =
        serde_json::from_slice(&fs::read(temp.0.join("fixture-authority-policy"))?)?;
    policy["complete_use"] = serde_json::json!(new.use_digest().into_array());
    temp.write("fixture-authority-policy", &serde_json::to_vec(&policy)?)?;
    journal
        .admit(&mut learner, &request, &mut authorization)?
        .run()?;
    let original = journal.readback(&request)?;
    drop(journal);
    let restored = temp.open()?.readback(&request)?;
    assert_eq!(restored, original);
    let CellHeadTrainingStatusV1::Completed { admission, .. } = restored else {
        return Err("missing original numerical-domain completion".into());
    };
    assert_eq!(admission.inputs.binding, binding);
    assert_eq!(
        admission.inputs.binding.input_recipe()?,
        CellActionHeadBindingV1::NUMERICAL_INPUT_RECIPE_V1
    );
    Ok(())
}
