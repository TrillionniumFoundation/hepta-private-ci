//! Required integration counterexamples; none is a media-model qualification.
use super::*;
use pretty_assertions::assert_eq;
use pretty_assertions::assert_ne;

#[tokio::test]
async fn cell_generation_committed_state_actual_output_and_single_completion() -> issuer::Result<()>
{
    let _profile = runtime_profile();
    let f = committed_cell(false).await?;
    let v = view(&f)?;
    let cell = binding(&f, &v)?;
    let before = all_cell_bytes(&f)?;
    assert_eq!(cell.cell_receipt(), &f.receipt);
    assert_eq!(cell.input_bytes(), f.input.observation.as_slice());
    assert_ne!(cell.input_digest(), f.receipt.operation_digest);
    let mut g = generator(&cell, mw::ExecutionStatus::Succeeded, false)?;
    assert!(g.session.completion().is_none());
    let decision = g.session.plan()?;
    let req = request(&g, &cell, "emit");
    let result = g.session.execute_with_cell_sequence(
        &mut g.worker,
        2,
        decision,
        req.clone(),
        &v,
        &cell,
        &mut g.validator,
    )?;
    assert_eq!(result.phase, GenerationExecutionPhaseV1::Sealed);
    assert_eq!(
        result.execution.payload_digest,
        cell.input_digest().to_string()
    );
    assert_eq!(
        g.session.completion().map(|r| r.output_digest),
        Some(d_bytes(&5_i64.to_le_bytes()))
    );
    assert!(matches!(
        g.session.execute_with_cell_sequence(
            &mut g.worker,
            2,
            decision,
            req,
            &v,
            &cell,
            &mut g.validator
        ),
        Err(crate::GenerationCellErrorV1::Worker(_))
    ));
    assert_eq!(
        (
            g.store.borrow().calls,
            g.validator.calls,
            g.session.snapshot().remaining_units
        ),
        (1, 1, 2)
    );
    assert_eq!(all_cell_bytes(&f)?, before);
    Ok(())
}

fn d_bytes(bytes: &[u8]) -> Digest32 {
    Digest32::of_bytes(bytes)
}

#[tokio::test]
async fn cell_generation_complete_input_reader_and_committed_lookup_binding() -> issuer::Result<()>
{
    let _profile = runtime_profile();
    let f = committed_cell(false).await?;
    let v = view(&f)?;
    let cell = binding(&f, &v)?;
    let g = generator(&cell, mw::ExecutionStatus::Succeeded, false)?;
    let other_reader = CellSequenceReaderV1::bind(
        &f.base,
        CellSequenceReadoutV1::new(6, 1)?,
        d("source-frontier"),
    )?;
    assert!(matches!(
        crate::GenerationCellObservationV1::from_cell_sequence(
            &v,
            &other_reader,
            &f.specs[0].definition,
            &f.input
        ),
        Err(crate::GenerationCellErrorV1::ReaderBindingMismatch)
    ));
    for offset in [8, 40, 52, 84, 86, 98] {
        let mut input = f.input.clone();
        input.observation[offset] ^= 1;
        assert!(
            crate::GenerationCellObservationV1::from_cell_sequence(
                &v,
                &cell_reader(&f)?,
                &f.specs[0].definition,
                &input
            )
            .is_err()
        );
    }
    let mut absent = f.input.clone();
    absent.operation_id = id("not-committed");
    assert!(matches!(
        crate::GenerationCellObservationV1::from_cell_sequence(
            &v,
            &cell_reader(&f)?,
            &f.specs[0].definition,
            &absent
        ),
        Err(crate::GenerationCellErrorV1::NoCommittedCell)
    ));
    assert_eq!(
        (
            g.store.borrow().calls,
            g.validator.calls,
            g.session.snapshot().remaining_units
        ),
        (0, 0, 3)
    );
    Ok(())
}

#[tokio::test]
async fn cell_generation_input_and_observation_mismatch_precede_dispatch() -> issuer::Result<()> {
    let _profile = runtime_profile();
    let f = committed_cell(false).await?;
    let v = view(&f)?;
    let cell = binding(&f, &v)?;
    let mut g = generator(&cell, mw::ExecutionStatus::Succeeded, false)?;
    let mut decision = g.session.plan()?;
    decision.before.observation_digest = d("other state");
    let req = request(&g, &cell, "emit");
    assert!(matches!(
        g.session.execute_with_cell_sequence(
            &mut g.worker,
            2,
            decision,
            req,
            &v,
            &cell,
            &mut g.validator
        ),
        Err(crate::GenerationCellErrorV1::ObservationBindingMismatch)
    ));
    let decision = g.session.plan()?;
    let mut req = request(&g, &cell, "emit");
    req.payload_digest =
        codex_hepta_neuron::canonical_shared_encoder_input_digest_v1(&[Q, 0, 0, Q]).to_string();
    req.lease_payload_digest = req.payload_digest.clone();
    assert!(matches!(
        g.session.execute_with_cell_sequence(
            &mut g.worker,
            2,
            decision,
            req,
            &v,
            &cell,
            &mut g.validator
        ),
        Err(crate::GenerationCellErrorV1::InputBindingMismatch)
    ));
    assert_eq!(
        (
            g.store.borrow().calls,
            g.validator.calls,
            g.session.snapshot().remaining_units
        ),
        (0, 0, 3)
    );
    Ok(())
}

#[tokio::test]
async fn cell_generation_reset_or_pending_cannot_reuse_historical_current_state()
-> issuer::Result<()> {
    let _profile = runtime_profile();
    for pending in [false, true] {
        let f = committed_cell(false).await?;
        let v = view(&f)?;
        let cell = binding(&f, &v)?;
        drop(v);
        let mut run = open_run(&f.host, f.specs.clone())?;
        if pending {
            let mut input = f.input.clone();
            input.operation_id = id("pending-next");
            input.monotonic_micros = 200;
            let CellDeferredPreparationV1::Ready(prepared) =
                run.prepare_deferred_step(&cell_reader(&f)?, input, 200)?
            else {
                return Err("expected a fresh pending Cell operation".into());
            };
            let _pending = run.admit_deferred_step(*prepared, 210)?;
        } else {
            run.reset_at_frontier(&f.input.scope, d("changed frontier"), 2)?;
        }
        drop(run);
        let next = view(&f)?;
        let mut g = generator(&cell, mw::ExecutionStatus::Succeeded, false)?;
        let decision = g.session.plan()?;
        let req = request(&g, &cell, "emit");
        let result = g.session.execute_with_cell_sequence(
            &mut g.worker,
            2,
            decision,
            req,
            &next,
            &cell,
            &mut g.validator,
        );
        if pending {
            assert!(matches!(
                result,
                Err(crate::GenerationCellErrorV1::Cell(
                    CellExecutionError::InferencePending
                ))
            ));
        } else {
            assert!(matches!(
                result,
                Err(crate::GenerationCellErrorV1::StaleCell)
            ));
        }
        assert_eq!(
            (g.store.borrow().calls, g.session.snapshot().remaining_units),
            (0, 3)
        );
        assert!(g.session.completion().is_none());
    }
    Ok(())
}

#[tokio::test]
async fn cell_generation_execution_and_validation_failures_retain_original_charge()
-> issuer::Result<()> {
    let _profile = runtime_profile();
    let f = committed_cell(false).await?;
    let v = view(&f)?;
    let cell = binding(&f, &v)?;
    let before = all_cell_bytes(&f)?;
    for status in [
        mw::ExecutionStatus::Failed,
        mw::ExecutionStatus::Indeterminate,
        mw::ExecutionStatus::Succeeded,
    ] {
        let mut g = generator(&cell, status, false)?;
        g.validator.reject = status == mw::ExecutionStatus::Succeeded;
        let decision = g.session.plan()?;
        let req = request(&g, &cell, "emit");
        assert!(matches!(
            g.session.execute_with_cell_sequence(
                &mut g.worker,
                2,
                decision,
                req,
                &v,
                &cell,
                &mut g.validator
            ),
            Err(crate::GenerationCellErrorV1::Worker(_))
        ));
        assert_eq!(
            (g.store.borrow().calls, g.session.snapshot().remaining_units),
            (1, 2)
        );
        assert_eq!(
            g.validator.calls,
            usize::from(status == mw::ExecutionStatus::Succeeded)
        );
        assert!(g.session.completion().is_none());
        assert!(g.session.plan().is_err());
    }
    assert_eq!(all_cell_bytes(&f)?, before);
    Ok(())
}

#[tokio::test]
async fn cell_generation_refinement_uses_original_owner_and_rejects_duplicate_request()
-> issuer::Result<()> {
    let _profile = runtime_profile();
    let f = committed_cell(false).await?;
    let v = view(&f)?;
    let cell = binding(&f, &v)?;
    let mut g = generator(&cell, mw::ExecutionStatus::Succeeded, true)?;
    let decision = g.session.plan()?;
    let first = request(&g, &cell, "refine");
    let result = g.session.execute_with_cell_sequence(
        &mut g.worker,
        2,
        decision,
        first.clone(),
        &v,
        &cell,
        &mut g.validator,
    )?;
    assert_eq!((result.after.state, result.after.remaining_units), (1, 2));
    assert!(g.session.completion().is_none());
    let decision = g.session.plan()?;
    assert!(matches!(
        g.session.execute_with_cell_sequence(
            &mut g.worker,
            2,
            decision,
            first,
            &v,
            &cell,
            &mut g.validator
        ),
        Err(crate::GenerationCellErrorV1::Worker(
            mw::GenerationWorkerErrorV1::ReusedRequest
        ))
    ));
    let req = request(&g, &cell, "emit");
    let result = g.session.execute_with_cell_sequence(
        &mut g.worker,
        2,
        decision,
        req,
        &v,
        &cell,
        &mut g.validator,
    )?;
    assert_eq!(
        (
            result.after.remaining_units,
            g.store.borrow().calls,
            g.validator.calls
        ),
        (1, 2, 2)
    );
    assert!(g.session.completion().is_some());
    assert_eq!(cell.cell_receipt(), &f.receipt);
    Ok(())
}

#[tokio::test]
async fn cell_generation_cancel_and_deadline_keep_original_worker_gates() -> issuer::Result<()> {
    let _profile = runtime_profile();
    let f = committed_cell(false).await?;
    let v = view(&f)?;
    let cell = binding(&f, &v)?;
    for cancelled in [false, true] {
        let mut g = generator(&cell, mw::ExecutionStatus::Succeeded, false)?;
        let decision = g.session.plan()?;
        let mut req = request(&g, &cell, "emit");
        req.cancelled = cancelled;
        assert!(matches!(
            g.session.execute_with_cell_sequence(
                &mut g.worker,
                if cancelled { 2 } else { 51 },
                decision,
                req,
                &v,
                &cell,
                &mut g.validator
            ),
            Err(crate::GenerationCellErrorV1::Worker(_))
        ));
        assert_eq!((g.store.borrow().calls, g.validator.calls), (0, 0));
        assert_eq!(
            g.session.snapshot().remaining_units,
            if cancelled { 2 } else { 3 }
        );
        assert!(g.session.completion().is_none());
    }
    Ok(())
}

#[tokio::test]
async fn cell_generation_advisory_abstention_is_not_a_task_completion() -> issuer::Result<()> {
    let _profile = runtime_profile();
    let f = committed_cell(true).await?;
    assert!(f.receipt.deadline_exceeded);
    assert_eq!(f.receipt.selected_candidate, id("abstain"));
    let v = view(&f)?;
    let cell = binding(&f, &v)?;
    let mut detached = cell.cell_receipt().clone();
    detached.selected_candidate = id("forged-completed");
    Arc::make_mut(&mut detached.representation).drive_q24[0] = 0;
    assert_eq!(cell.cell_receipt(), &f.receipt);
    let mut g = generator(&cell, mw::ExecutionStatus::Succeeded, false)?;
    assert!(g.session.completion().is_none());
    let decision = g.session.plan()?;
    assert_eq!(decision.action, GenerationActionV1::Emit);
    let req = request(&g, &cell, "emit");
    let result = g.session.execute_with_cell_sequence(
        &mut g.worker,
        2,
        decision,
        req,
        &v,
        &cell,
        &mut g.validator,
    )?;
    assert_eq!(result.phase, GenerationExecutionPhaseV1::Sealed);
    assert_eq!((g.store.borrow().calls, g.validator.calls), (1, 1));
    assert!(g.session.completion().is_some());
    Ok(())
}
