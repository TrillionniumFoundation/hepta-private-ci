//! External callers exercise the default qualified API against real owners.
//! Owner keys and host selection witnesses are isolated fixtures, not deployment
//! evidence. No private capability constructor or compatibility feature is used.
#![cfg(unix)]

use codex_hepta_bellman_operator::authoritative as qualified;
use codex_hepta_learning_ledger::DatasetSnapshotReceiptV3;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::Generation;

#[path = "support/qualified_owner.rs"]
mod support;
use support::Fixture;
use support::TestResult;
use support::hash;
use support::id;
use support::wall_micros;

fn request(
    receipt: &DatasetSnapshotReceiptV3,
    target: FixedQ32,
) -> TestResult<qualified::TabularTrainingRequestV1> {
    let profile = qualified::TrainingProfileV1::new(
        hash("objective"),
        hash("sensors"),
        receipt.snapshot.eligible_frontier,
        /*minimum_samples_per_cell*/ 1,
        FixedQ32::ONE,
        qualified::OperatorResourceBudgetV1::qualification_default(),
    )
    .map_err(|error| format!("bounded canonical profile: {error:?}"))?;
    Ok(qualified::TabularTrainingRequestV1::new(
        id("operator")?,
        id("generator")?,
        Generation::new(/*value*/ 1).map_err(|error| format!("generation: {error:?}"))?,
        profile,
        vec![id("sensor")?],
        vec![id("action")?],
        receipt
            .snapshot
            .source_record_digests
            .iter()
            .enumerate()
            .map(|(index, evidence)| {
                Ok(qualified::TabularOperatorSampleV1 {
                    sample_id: id(&format!("row-{index}"))?,
                    sensor_id: id("sensor")?,
                    action_id: id("action")?,
                    target,
                    evidence_digest: *evidence,
                })
            })
            .collect::<TestResult<Vec<_>>>()?,
    )
    .map_err(|error| format!("bounded complete request: {error:?}"))?)
}

fn window(
    receipt: &DatasetSnapshotReceiptV3,
    observed: u64,
) -> TestResult<(qualified::FinalUseFenceV1, qualified::FinalUseWitnessV1)> {
    let generation =
        Generation::new(/*value*/ 1).map_err(|error| format!("generation: {error:?}"))?;
    Ok((
        qualified::FinalUseFenceV1::new(
            receipt.snapshot.ledger_head_digest,
            receipt.snapshot.eligible_frontier,
            generation,
            /*expected_authority_epoch*/ 7,
            /*expected_stop_epoch*/ 3,
            observed + 30_000_000,
        )
        .map_err(|error| format!("original host fence: {error:?}"))?,
        qualified::FinalUseWitnessV1::new(
            observed,
            receipt.snapshot.ledger_head_digest,
            receipt.snapshot.eligible_frontier,
            generation,
            /*authority_epoch*/ 7,
            /*stop_epoch*/ 3,
            /*stop_requested*/ false,
        )
        .map_err(|error| format!("same owner and host window: {error:?}"))?,
    ))
}

#[test]
fn default_public_request_reaches_qualified_fit_publication_and_selected_prediction()
-> TestResult<()> {
    let fixture = Fixture::new()?;
    let (receipt, freeze) = fixture.dataset()?;
    let request = request(&receipt, FixedQ32::from_raw(/*raw*/ 20))?;
    let bytes = request
        .signing_payload(&receipt, &fixture.owner)
        .map_err(|error| {
            format!("public signer-side bytes from the exact original owner: {error:?}")
        })?;
    let rows = fixture.observe(&bytes)?;
    let observed = wall_micros()?;
    let (fence, witness) = window(&receipt, observed)?;
    let capability = qualified::issue_tabular_final_use_capability_v1(
        &fixture.owner,
        &receipt,
        &freeze,
        &rows,
        request,
        fence,
        qualified::WorkControlV1::new(),
        &witness,
    )
    .map_err(|error| format!("actual owner and independent signed rows: {error:?}"))?;
    let candidate =
        qualified::fit_tabular_final_use_v1(capability, &witness, &witness).map_err(|error| {
            format!("single-use public capability consumed by the real fitter: {error:?}")
        })?;
    let publication = candidate.publication_view();
    assert_eq!(
        publication.dataset_digest(),
        receipt.snapshot.dataset_digest
    );
    assert!(publication.published_at_unix_micros() >= observed);
    assert!(!publication.payload().is_empty());
    let selected_at = wall_micros()?.max(publication.published_at_unix_micros());
    let selection = qualified::SelectionCurrentnessV1::new(
        candidate.artifact_digest(),
        hash("independent-host-selection"),
        publication.runtime_profile_digest(),
        publication.trust_digest(),
        hash("current-owner-registry"),
        receipt.snapshot.ledger_head_digest,
        Generation::new(/*value*/ 1).map_err(|error| format!("generation: {error:?}"))?,
        /*authority_epoch*/ 7,
        /*stop_epoch*/ 3,
        selected_at,
        observed + 20_000_000,
        /*stop_requested*/ false,
    )
    .map_err(|error| format!("explicit independent host fixture: {error:?}"))?;
    let selected = candidate
        .pin_for_selection(selection)
        .map_err(|error| format!("same fitted candidate: {error:?}"))?;
    let loaded = selected
        .load(wall_micros()?)
        .map_err(|error| format!("original selected window: {error:?}"))?;
    let prediction = loaded
        .predict(&id("sensor")?, &id("action")?, wall_micros()?)
        .map_err(|error| format!("actual selected model prediction: {error:?}"))?;
    assert_eq!(prediction.value, FixedQ32::from_raw(/*raw*/ 20));
    assert!(!prediction.authority.grants_any());
    assert!(matches!(
        loaded.predict(&id("sensor")?, &id("action")?, observed + 20_000_000),
        Err(qualified::FinalUseErrorV1::SelectionBinding(_)),
    ));
    Ok(())
}

#[test]
fn default_public_api_rejects_substituted_rows_and_cancelled_original_work() -> TestResult<()> {
    let fixture = Fixture::new()?;
    let (receipt, freeze) = fixture.dataset()?;
    let original = request(&receipt, FixedQ32::from_raw(/*raw*/ 20))?;
    let bytes = original
        .signing_payload(&receipt, &fixture.owner)
        .map_err(|error| format!("original bytes: {error:?}"))?;
    let rows = fixture.observe(&bytes)?;
    let (fence, witness) = window(&receipt, wall_micros()?)?;
    let changed = request(&receipt, FixedQ32::from_raw(/*raw*/ 21))?;
    assert_ne!(changed.signing_payload(&receipt, &fixture.owner)?, bytes);
    assert!(matches!(
        qualified::issue_tabular_final_use_capability_v1(
            &fixture.owner,
            &receipt,
            &freeze,
            &rows,
            changed,
            fence,
            qualified::WorkControlV1::new(),
            &witness,
        ),
        Err(qualified::FinalUseErrorV1::Source(
            qualified::OperatorDatasetBindingError::SignedEvidence(_)
        )),
    ));
    let control = qualified::WorkControlV1::new();
    control.cancel();
    assert!(matches!(
        qualified::issue_tabular_final_use_capability_v1(
            &fixture.owner,
            &receipt,
            &freeze,
            &rows,
            original,
            fence,
            control,
            &witness,
        ),
        Err(qualified::FinalUseErrorV1::Stopped),
    ));
    Ok(())
}

#[test]
fn cancellation_after_issuance_stops_use_of_an_otherwise_current_capability() -> TestResult<()> {
    let fixture = Fixture::new()?;
    let (receipt, freeze) = fixture.dataset()?;
    let original = request(&receipt, FixedQ32::from_raw(/*raw*/ 20))?;
    let rows = fixture.observe(&original.signing_payload(&receipt, &fixture.owner)?)?;
    let (fence, witness) = window(&receipt, wall_micros()?)?;
    let control = qualified::WorkControlV1::new();
    let issued = qualified::issue_tabular_final_use_capability_v1(
        &fixture.owner,
        &receipt,
        &freeze,
        &rows,
        original,
        fence,
        control.clone(),
        &witness,
    )?;
    control.cancel();
    assert!(matches!(
        qualified::fit_tabular_final_use_v1(issued, &witness, &witness),
        Err(qualified::FinalUseErrorV1::Stopped),
    ));
    Ok(())
}

#[test]
fn default_public_terminal_v3_uses_original_owner_projection_and_independent_signature()
-> TestResult<()> {
    let fixture = Fixture::new()?;
    let (receipt, freeze) = fixture.dataset()?;
    let profile = qualified::TerminalCellProfileV1 {
        artifact_id: id("terminal-operator")?,
        producer_id: id("generator")?,
        generation: Generation::new(/*value*/ 1)?,
        sensor_id: id("fixed-state")?,
        objective_digest: hash("objective"),
        run_snapshot_digest: hash("run"),
        unit_profile_digest: hash("unit"),
        action_ids: vec![id("abstain")?, id("action")?],
        minimum_samples_per_action: 1,
    };
    let prepared = qualified::prepare_terminal_cell_from_owner_v3(
        &fixture.owner,
        &receipt,
        profile,
        &freeze,
        wall_micros()? / 1_000,
    )
    .map_err(|error| format!("real complete original owner projection: {error:?}"))?;
    assert_eq!(prepared.sample_count(), 2);
    assert_eq!(prepared.dataset(), &receipt);
    let rows = fixture.observe(prepared.signing_payload())?;
    let verified = prepared
        .verify(&rows, wall_micros()? / 1_000)
        .map_err(|error| {
            format!("independent observer attests the exact owner-derived rows: {error:?}")
        })?;
    let artifact = qualified::fit_terminal_cell_verified_v3(verified, wall_micros()? / 1_000)
        .map_err(|error| {
            format!("original millisecond trust window survives actual fitting: {error:?}")
        })?;
    let actual: Vec<_> = artifact
        .cells
        .iter()
        .map(|cell| (cell.action_id.clone(), cell.mean_target, cell.sample_count))
        .collect();
    assert_eq!(
        actual,
        vec![
            (id("abstain")?, FixedQ32::from_raw(/*raw*/ 20), 1),
            (id("action")?, FixedQ32::from_raw(/*raw*/ 20), 1),
        ],
    );
    assert!(!artifact.authority.grants_any());
    Ok(())
}
