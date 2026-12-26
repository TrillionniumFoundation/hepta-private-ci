use super::*;
use codex_hepta_types::Generation;
use pretty_assertions::assert_eq;

#[test]
fn largest_legal_matrix_shape_and_all_grant_cover_use_the_new_material_budget() -> TestResult {
    let n = super::support::large_numerical_for_shape(
        /*input_width*/ 64, /*action_width*/ 15,
    )?;
    let sources = Sources::new(&n, /*count*/ 16, /*sharded*/ false)?;
    let learner = sources.learner(&n)?;
    let request = n.request(&learner)?;
    assert_eq!(
        (
            learner.trainable_parameters().len(),
            sources.set.contributions().len()
        ),
        (975, 16)
    );
    assert_eq!(
        17 * (65 * 65 + 15 * 65) * std::mem::size_of::<i128>(),
        1_414_400
    );
    let mut owners = sources.owners(&n)?;
    let all_rows = owners.sources[0].rows.clone();
    owners.sources = (0..16)
        .map(|index| CellHeadSourceGrantBindingV1 {
            owner_id: id(&format!("bounded-original-owner-{index}")),
            authorization_id: id(&format!("bounded-original-grant-{index}")),
            frozen_frontier: d(&format!("bounded-original-frontier-{index}")),
            rows: all_rows.clone(),
        })
        .collect();
    owners = owners.canonicalize()?;
    assert_eq!(
        owners.sources.iter().map(|g| g.rows.len()).sum::<usize>(),
        8192
    );
    let temp = Temp::new()?;
    let mut journal = open(&temp, owners.clone())?;
    let preview = journal.preview(&learner, &request, &n.binding)?;
    let length = preview.inputs().material_observations.len() as u64;
    assert!(length > 1_048_576);
    assert!(length < 5 * 1_048_576);
    assert!(length > learner.working_bytes_bound());
    codec::validate_inputs(preview.owners(), preview.inputs())?;
    let exact_temp = Temp::new()?;
    owners.budget.maximum_material_bytes = length;
    let mut exact = open(&exact_temp, owners.clone())?;
    let bounded = exact.preview(&learner, &request, &n.binding)?;
    assert_eq!(
        bounded.inputs().material_observations,
        preview.inputs().material_observations
    );
    assert!(bounded.inputs().material_observations.capacity() as u64 <= length);
    assert_ne!(bounded.digest(), preview.digest());
    let short_temp = Temp::new()?;
    owners.budget.maximum_material_bytes = length - 1;
    let mut short = open(&short_temp, owners.clone())?;
    assert_eq!(
        short.preview(&learner, &request, &n.binding),
        Err(E::CapacityExceeded)
    );
    let mut cold_inputs = bounded.inputs().clone();
    cold_inputs.owner_budget = owners.budget;
    assert!(matches!(
        codec::validate_inputs(&owners, &cold_inputs),
        Err(E::CapacityExceeded)
    ));
    assert_eq!(
        short.readback(&request)?,
        CellHeadSourceSetTrainingStatusV1::Empty
    );
    assert!(learner.attempt_receipt().is_none());
    Ok(())
}

#[test]
fn independent_frame_bound_and_budgeted_profile_header_are_not_raw_fallbacks() -> TestResult {
    let temp = Temp::new()?;
    let (n, sources) = setup(&temp, "candidate")?;
    let owners = sources.owners(&n)?;
    let mut learner = sources.learner(&n)?;
    let request = n.request(&learner)?;
    let mut journal = open(&temp, owners.clone())?;
    let preview = journal.preview(&learner, &request, &n.binding)?;
    let mut authority = Authority::install(&temp, &preview)?;
    let complete = journal
        .admit(&mut learner, &request, &n.binding, &mut authority)?
        .run()?;
    let bytes = super::super::super::source_set_completion::encode_for(
        COMPLETION,
        &complete,
        owners.budget.maximum_frame_payload_bytes,
    )?;
    assert_eq!(
        super::super::super::source_set_completion::encode_for(
            COMPLETION,
            &complete,
            bytes.len() as u64
        )?,
        bytes
    );
    assert_eq!(
        super::super::super::source_set_completion::encode_for(
            COMPLETION,
            &complete,
            bytes.len() as u64 - 1
        ),
        Err(E::CapacityExceeded)
    );
    assert_eq!(
        super::super::super::source_set_completion::decode_for(
            "hepta.cell-head-training.budgeted-raw.completion.v1",
            &bytes,
            &request,
            &n.parent,
            n.data.retention.len(),
            owners.budget.maximum_frame_payload_bytes
        ),
        Err(E::JournalCorrupt)
    );
    let CellHeadSourceSetTrainingStatusV1::Completed { admission, .. } =
        journal.readback(&request)?
    else {
        return Err("missing original strict admission".into());
    };
    let bytes = codec::encode_admission(&admission)?;
    let mut short = owners.clone();
    short.budget.maximum_frame_payload_bytes = bytes.len() as u64 - 1;
    assert_eq!(
        codec::decode_admission(&bytes, &short),
        Err(E::CapacityExceeded)
    );
    let before = crate::journal_lock::snapshot_bytes(&mut journal.store.file)?;
    drop(journal);
    let mut changed = owners.clone();
    changed.budget.maximum_material_bytes -= 1;
    let witness = FileAnchorWitnessStore::open(
        temp.file("strict-witness")?,
        JournalScope {
            scope_digest: Digest32::of_bytes(&codec::owners_bytes(&owners)?),
            objective_digest: d("strict-source-set-original-attempt-fixture"),
        },
        Generation::new(/*value*/ 1)?,
        /*max_records*/ 2,
    )?;
    assert!(matches!(
        CellHeadSourceSetTrainingJournalV1::open(temp.file("strict-training")?, witness, changed),
        Err(E::ContextMismatch)
    ));
    assert!(matches!(
        CellHeadTrainingJournalV1::open(
            temp.file("strict-training")?,
            temp.witness()?,
            crate::cell_head_training::tests::support::owners()
        ),
        Err(E::ContextMismatch)
    ));
    assert_eq!(std::fs::read(temp.0.join("strict-training"))?, before);
    Ok(())
}

#[test]
fn new_owner_hard_ceilings_and_grant_count_are_independent_of_source_count() -> TestResult {
    let temp = Temp::new()?;
    let (n, sources) = setup(&temp, "candidate")?;
    let owners = sources.owners(&n)?;
    for (material, frame) in [
        (0, 64 * 1_048_576),
        (16 * 1_048_576 + 1, 64 * 1_048_576),
        (16 * 1_048_576, 0),
        (16 * 1_048_576, 64 * 1_048_576 + 1),
    ] {
        let mut invalid = owners.clone();
        invalid.budget = CellHeadSourceSetTrainingBudgetV1 {
            maximum_material_bytes: material,
            maximum_frame_payload_bytes: frame,
        };
        assert_eq!(invalid.canonicalize(), Err(E::CapacityExceeded));
    }
    let mut too_many = owners;
    for index in 3..17 {
        let mut grant = too_many.sources[0].clone();
        grant.owner_id = id(&format!("extra-owner-{index}"));
        too_many.sources.push(grant);
    }
    assert_eq!(too_many.canonicalize(), Err(E::CapacityExceeded));
    Ok(())
}
