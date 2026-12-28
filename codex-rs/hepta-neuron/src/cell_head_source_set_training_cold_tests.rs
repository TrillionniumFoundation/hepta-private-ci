use super::*;
use crate::cell_head_source_set_observations::StrictMaterial;
use crate::cell_head_source_set_observations::moments_digest;
use crate::cell_head_source_set_observations::strict_context;
use pretty_assertions::assert_eq;

fn rehash_material(
    inputs: &mut CellHeadSourceSetTrainingInputsV1,
    material: &mut StrictMaterial<String>,
) -> TestResult {
    let sources = &mut material.sources;
    let head = inputs.parent.head().head_digest();
    let mut context_bytes = (sources.sources.len() as u64).to_be_bytes().to_vec();
    for source in &mut sources.sources {
        source.digest = moments_digest(
            CELL_HEAD_ACTION_ONLY_STATISTICS_PROFILE_V1,
            source.context,
            head,
            &source.rows,
            &source.gram_q48,
            &source.rhs_q48,
        )
        .into_array();
        context_bytes.extend_from_slice(&source.context);
        context_bytes.extend_from_slice(&source.digest);
        let group = material
            .groups
            .iter_mut()
            .find(|g| g.0 == source.context)
            .ok_or("missing original group")?;
        group.1 = source.digest;
    }
    sources.context = Digest32::of_parts(&[
        CELL_HEAD_ACTION_ONLY_SOURCE_SET_PROFILE_V1.as_bytes(),
        &context_bytes,
    ])
    .into_array();
    sources.digest = moments_digest(
        CELL_HEAD_ACTION_ONLY_SOURCE_SET_PROFILE_V1,
        sources.context,
        head,
        &sources.rows,
        &sources.gram_q48,
        &sources.rhs_q48,
    )
    .into_array();
    let base = strict_context(sources.context, sources.digest, &material.groups)?;
    let mut data: serde_json::Value = serde_json::from_str(&material.dataset)?;
    data[1] = serde_json::to_value(base.into_array())?;
    material.dataset = serde_json::to_string(&data)?;
    inputs.request.base_bundle_digest = base;
    inputs.request.dataset_digest = Digest32::of_bytes(material.dataset.as_bytes());
    inputs.request.dataset_bytes = material.dataset.len() as u64;
    inputs.request.budget.maximum_dataset_bytes = inputs.request.dataset_bytes;
    inputs.material_observations = encode(material, inputs.owner_budget.maximum_material_bytes)?;
    Ok(())
}

#[test]
fn cold_decode_recomputes_scalar_moments_even_if_every_public_commitment_is_rehashed() -> TestResult
{
    let temp = Temp::new()?;
    let (n, sources) = setup(&temp, "candidate")?;
    let owners = sources.owners(&n)?;
    let mut learner = sources.learner(&n)?;
    let request = n.request(&learner)?;
    let mut journal = open(&temp, owners.clone())?;
    let preview = journal.preview(&learner, &request, &n.binding)?;
    let mut authority = Authority::install(&temp, &preview)?;
    {
        let _permit = journal.admit(&mut learner, &request, &n.binding, &mut authority)?;
    }
    let CellHeadSourceSetTrainingStatusV1::AdmittedUnknown(admission) =
        journal.readback(&request)?
    else {
        return Err("missing original admission".into());
    };
    for rhs in [false, true] {
        let mut forged = (*admission).clone();
        let mut material: StrictMaterial<String> =
            serde_json::from_slice(&forged.inputs.material_observations)?;
        if rhs {
            material.sources.sources[0].rhs_q48[0] += 1;
            material.sources.rhs_q48[0] += 1;
        } else {
            material.sources.sources[0].gram_q48[0] += 1;
            material.sources.gram_q48[0] += 1;
        }
        rehash_material(&mut forged.inputs, &mut material)?;
        forged.use_digest = codec::use_digest(&owners, &forged.inputs)?;
        for observed in &mut forged.source_uses {
            observed.use_digest = forged.use_digest;
        }
        forged.model_update.use_digest = forged.use_digest;
        let bytes = codec::encode_admission(&forged)?;
        assert_ne!(forged.use_digest, admission.use_digest);
        assert_eq!(
            codec::decode_admission(&bytes, &owners),
            Err(E::ContextMismatch)
        );
    }
    let honest = codec::encode_admission(&admission)?;
    assert_eq!(codec::decode_admission(&honest, &owners)?, *admission);
    assert!(learner.attempt_receipt().is_none());
    Ok(())
}

#[test]
fn changing_actual_training_membership_or_holdout_groups_changes_use_and_invalidates_old_cover()
-> TestResult {
    for training in [true, false] {
        let temp = Temp::new()?;
        let (mut n, mut sources) = setup(&temp, "candidate")?;
        let original_owners = sources.owners(&n)?;
        let learner = sources.learner(&n)?;
        let request = n.request(&learner)?;
        let mut journal = open(&temp, original_owners.clone())?;
        let preview = journal.preview(&learner, &request, &n.binding)?;
        let mut authority = Authority::install(&temp, &preview)?;
        drop(learner);
        if training {
            n.data.training.swap(0, 2);
        } else {
            n.data.retention.swap(0, 1);
        }
        sources = Sources::new(&n, /*count*/ 2, /*sharded*/ false)?;
        let mut changed_learner = sources.learner(&n)?;
        let changed_request = n.request(&changed_learner)?;
        assert_ne!(
            changed_request.base_bundle_digest,
            request.base_bundle_digest
        );
        // Complete old coverage has the wrong original context for moved rows.
        assert!(
            journal
                .preview(&changed_learner, &changed_request, &n.binding)
                .is_err()
        );
        let other = Temp::new()?;
        let mut changed_journal = open(&other, sources.owners(&n)?)?;
        let changed = changed_journal.preview(&changed_learner, &changed_request, &n.binding)?;
        assert_ne!(changed.digest(), preview.digest());
        assert!(matches!(
            changed_journal.admit(
                &mut changed_learner,
                &changed_request,
                &n.binding,
                &mut authority
            ),
            Err(E::AuthorizationChanged)
        ));
        assert!(changed_learner.attempt_receipt().is_none());
    }
    Ok(())
}

#[test]
fn withdrawn_normalized_contribution_cannot_reuse_old_strict_groups() -> TestResult {
    let temp = Temp::new()?;
    let (mut n, sources) = setup(&temp, "candidate")?;
    let spec = sources
        .set
        .source_contexts()
        .find(|spec| spec.source_scope.run_id == id("declared-context-0"))
        .ok_or("missing first declared source")?;
    let removed = CellHeadActionOnlyStatisticsV1::from_samples(
        &n.binding,
        spec,
        &n.data.scope,
        &n.parent,
        std::slice::from_ref(&n.data.training[0]),
    )?;
    let remaining = sources
        .set
        .subtract(&removed)?
        .ok_or("unexpected whole withdrawal")?;
    n.data.training.remove(0);
    assert!(
        CellHeadUpdateLearnerV1::new_for_action_only_source_retention(
            &n.binding,
            &n.parent,
            &n.data,
            &n.plan,
            &remaining,
            &sources.groups,
        )
        .is_err()
    );
    Ok(())
}

#[test]
fn cold_material_preserves_legal_repeated_training_inputs_with_distinct_row_ids() -> TestResult {
    let temp = Temp::new()?;
    let (mut n, _) = setup(&temp, "candidate")?;
    n.data.training[1].features = n.data.training[0].features.clone();
    assert_ne!(n.data.training[0].row_id, n.data.training[1].row_id);
    let sources = Sources::new(&n, /*count*/ 2, /*sharded*/ false)?;
    let learner = sources.learner(&n)?;
    let request = n.request(&learner)?;
    let mut journal = open(&temp, sources.owners(&n)?)?;
    let preview = journal.preview(&learner, &request, &n.binding)?;
    let facts = codec::validate_inputs(preview.owners(), preview.inputs())?;
    assert_eq!(facts.coverage.len(), 6);
    // This is repeated numerical weight, not additional independent utility.
    assert!(learner.attempt_receipt().is_none());
    Ok(())
}
