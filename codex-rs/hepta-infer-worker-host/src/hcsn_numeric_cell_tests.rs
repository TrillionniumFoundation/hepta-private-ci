//! Real affine work and existing owners. Issuer and selection remain fixtures.
use std::fs;
use std::time::Duration;

use codex_hepta_neuron::CellCheckpointV1;
use codex_hepta_neuron::HcsnQ24Affine32V1;
use codex_hepta_types::Generation;
use codex_hepta_types::NumericSignalV1;

use super::*;
use crate::final_use_authorizer::UnixFinalUseAuthorizer;
use crate::final_use_authorizer::feature_issuer_test_support as issuer;

#[path = "hcsn_numeric_cell_test_support.rs"]
mod support;
use support::*;

#[path = "hcsn_numeric_cell_fault_tests.rs"]
mod faults;

fn changed_source(fixture: &Fixture, values: Vec<i64>) -> issuer::Result<HcsnNumeric32SourceV1> {
    let profile = fixture.provider.projection().input_profile();
    let mut input = fixture.source.event().input().clone();
    input.observation.clear();
    let event = profile.bind_input(
        input,
        &NumericSignalV1 {
            schema: profile.target_schema().clone(),
            values,
        },
        d("changed-source-fact"),
    )?;
    Ok(HcsnNumeric32SourceV1::bind(
        event,
        fixture.source.subject_id().clone(),
        /*authority_epoch*/ 1,
        fixture.source.expires_at_unix_ms(),
    )?)
}

#[tokio::test]
async fn actual_affine_and_recurrent_states_commit_then_cold_retry_never_contacts_issuer()
-> issuer::Result<()> {
    let mut observed = Vec::new();
    for polarity in [1, -1] {
        let values: [i64; 32] =
            std::array::from_fn(|index| polarity * [Q, -Q, Q / 2, -Q / 2][index % 4]);
        let expected: Vec<i64> = (0_usize..32)
            .map(|row| {
                let sign = if row.is_multiple_of(2) { 1 } else { -1 };
                values[row] / 2 + sign * values[(row + 1) % 32] / 4 + sign * (Q / 8)
            })
            .collect();
        let mut fixture = Fixture::new(values)?;
        let mut run = fixture.run()?;
        let prepared = fixture.ready(&run)?;
        let plan = fixture.provider.freeze_plan(
            &fixture.source,
            &prepared.feature_request(),
            &fixture.context,
        )?;
        let (authorizer, listener) = issuer::endpoint(fixture.root.path()).await?;
        let mut caller = fixture.caller(authorizer)?;
        let mut control = fixture.control()?;
        fixture.assign(&mut control, &plan)?;
        let original_control_owner = control.get(fixture.context.request_id.as_str()).cloned();
        let server = tokio::spawn(issuer::serve_once(listener, |request| {
            Ok(serde_json::to_value(issuer::response(request)?)?)
        }));
        let mut clock = 50;
        let receipt = caller
            .dispatch_hcsn_numeric32(
                &mut run,
                HcsnNumeric32DispatchV1 {
                    provider: &fixture.provider,
                    source: &fixture.source,
                    context: &fixture.context,
                    control: &mut control,
                    attempt_file: fixture.attempt()?,
                    resources: NeuronHostResourceSampleV1::default(),
                    prepared,
                },
                || {
                    clock += 10;
                    clock
                },
            )
            .await?;
        assert_eq!(server.await??.validate()?.digest(), plan.digest());
        assert_eq!(
            control.get(fixture.context.request_id.as_str()).cloned(),
            original_control_owner
        );
        assert_eq!(receipt.representation.drive_q24, expected);
        assert_ne!(receipt.representation.drive_q24, values);
        assert_eq!(receipt.representation.prediction_q24, vec![0; 32]);
        assert!(!receipt.authority.grants_any());
        let external = recover_neuron_feature_v2(&control, &caller.worker, &plan)?
            .ok_or("original worker receipt")?;
        assert_eq!(external.runtime_tuple, fixture.provider.runtime().clone());
        assert_eq!(receipt.cost.model_latency_micros, external.latency_micros);
        assert_eq!(receipt.cost.resident_bytes, external.observed_memory_bytes);
        assert!(receipt.cost.resident_bytes > 0);
        assert_eq!(receipt.cost.transient_allocation_bytes, 512);
        assert_eq!(receipt.cost.queue_age_micros, 10);
        assert_eq!(caller.worker.metrics.completed_execution_count(), 1);
        let snapshot = run.snapshot(&fixture.source.event().input().scope)?;
        let checkpoint = snapshot.checkpoint.as_ref().ok_or("committed HCSN state")?;
        let model = fixture.definition.native.recurrent_kernel().model();
        let numeric: [f64; 32] = std::array::from_fn(|index| expected[index] as f64 / Q as f64);
        let direct =
            model.step_numeric32(&numeric, /*elapsed_seconds*/ 0.0, &model.initial())?;
        assert_eq!(checkpoint.state(), &direct.state);
        assert_eq!(checkpoint.digest(), receipt.checkpoint_after);
        assert_eq!(checkpoint.monotonic_micros(), 10);
        observed.push(checkpoint.state().clone());
        let before = fixture.files()?;
        let mismatch = changed_source(&fixture, values.to_vec())?;
        assert!(matches!(
            caller.recover_hcsn_numeric32(
                &mut run,
                &fixture.provider,
                &mismatch,
                &fixture.context,
                &control,
                || panic!("conflicting retry sampled clock")
            ),
            Err(HcsnNumeric32BridgeErrorV1::Cell(
                CellExecutionError::OperationConflict
            ))
        ));
        assert_eq!(fixture.files()?, before);
        drop(caller);
        drop(control);
        drop(run);
        fs::remove_file(fixture.root.path().join("feature.sock"))?;
        let (authorizer, listener) = issuer::endpoint(fixture.root.path()).await?;
        let caller = fixture.caller(authorizer)?;
        let control = fixture.control()?;
        let mut run = fixture.run()?;
        assert_eq!(
            caller.recover_hcsn_numeric32(
                &mut run,
                &fixture.provider,
                &fixture.source,
                &fixture.context,
                &control,
                || panic!("completed replay sampled clock")
            )?,
            receipt
        );
        assert_eq!(
            run.snapshot(&fixture.source.event().input().scope)?,
            snapshot
        );
        assert!(
            tokio::time::timeout(Duration::from_millis(50), listener.accept())
                .await
                .is_err()
        );
        assert_eq!(fixture.files()?, before);
        println!(
            "HEPTA_NUMERIC32_PROVIDER polarity={polarity} actual_affine=1 recurrent_commits=1 completed_worker=1 cold_issuer_contacts=0 latency_us={} rss={} numeric_vec_payload=512",
            external.latency_micros, external.observed_memory_bytes
        );
    }
    assert_ne!(observed[0], observed[1]);
    Ok(())
}

#[tokio::test]
async fn wrong_source_or_unassigned_control_fails_before_pending_or_issuer_contact()
-> issuer::Result<()> {
    let mut fixture = Fixture::new([Q / 2; 32])?;
    let mut run = fixture.run()?;
    let prepared = fixture.ready(&run)?;
    let (authorizer, listener) = issuer::endpoint(fixture.root.path()).await?;
    let mut caller = fixture.caller(authorizer)?;
    let mut control = fixture.control()?;
    drop(fixture.attempt()?);
    let before = (
        run.snapshot(&fixture.source.event().input().scope)?,
        fixture.files()?,
    );
    let changed = changed_source(&fixture, vec![Q / 2; 32])?;
    assert!(matches!(
        caller
            .dispatch_hcsn_numeric32(
                &mut run,
                HcsnNumeric32DispatchV1 {
                    provider: &fixture.provider,
                    source: &changed,
                    context: &fixture.context,
                    control: &mut control,
                    attempt_file: fixture.attempt()?,
                    resources: NeuronHostResourceSampleV1::default(),
                    prepared,
                },
                || panic!("binding failure sampled Cell clock")
            )
            .await,
        Err(HcsnNumeric32BridgeErrorV1::Cell(
            CellExecutionError::EncodingMismatch
        ))
    ));
    assert_eq!(
        (
            run.snapshot(&fixture.source.event().input().scope)?,
            fixture.files()?
        ),
        before
    );
    let wrong_projection = HcsnQ24Affine32V1::new(
        fixture.provider.projection().input_profile().clone(),
        fixture.provider.projection().output_profile().clone(),
        vec![0; 1024],
        vec![0; 32],
    )?;
    let wrong_provider = HcsnNumeric32ProviderV1::bind(
        id("actual-affine32"),
        Generation::new(/*value*/ 1)?,
        wrong_projection,
        fixture.provider.runtime_profile().clone(),
    )?;
    let prepared = fixture.ready(&run)?;
    assert!(matches!(
        caller
            .dispatch_hcsn_numeric32(
                &mut run,
                HcsnNumeric32DispatchV1 {
                    provider: &wrong_provider,
                    source: &fixture.source,
                    context: &fixture.context,
                    control: &mut control,
                    attempt_file: fixture.attempt()?,
                    resources: NeuronHostResourceSampleV1::default(),
                    prepared,
                },
                || panic!("wrong actual projection sampled Cell clock")
            )
            .await,
        Err(HcsnNumeric32BridgeErrorV1::Cell(
            CellExecutionError::ModelBindingMismatch
        ))
    ));
    assert_eq!(
        (
            run.snapshot(&fixture.source.event().input().scope)?,
            fixture.files()?
        ),
        before
    );
    let prepared = fixture.ready(&run)?;
    assert!(
        caller
            .dispatch_hcsn_numeric32(
                &mut run,
                HcsnNumeric32DispatchV1 {
                    provider: &fixture.provider,
                    source: &fixture.source,
                    context: &fixture.context,
                    control: &mut control,
                    attempt_file: fixture.attempt()?,
                    resources: NeuronHostResourceSampleV1::default(),
                    prepared,
                },
                || panic!("unassigned request sampled Cell clock")
            )
            .await
            .is_err()
    );
    assert_eq!(
        (
            run.snapshot(&fixture.source.event().input().scope)?,
            fixture.files()?
        ),
        before
    );
    assert!(
        tokio::time::timeout(Duration::from_millis(50), listener.accept())
            .await
            .is_err()
    );
    assert_eq!(caller.worker.metrics.completed_execution_count(), 0);
    Ok(())
}

#[tokio::test]
async fn completed_projection_readback_never_reexecutes_provider_or_loses_original_cost()
-> issuer::Result<()> {
    let mut fixture = Fixture::new([Q / 2; 32])?;
    let mut run = fixture.run()?;
    let prepared = fixture.ready(&run)?;
    let plan = fixture.provider.freeze_plan(
        &fixture.source,
        &prepared.feature_request(),
        &fixture.context,
    )?;
    let (authorizer, listener) = issuer::endpoint(fixture.root.path()).await?;
    let mut caller = fixture.caller(authorizer)?;
    let mut control = fixture.control()?;
    fixture.assign(&mut control, &plan)?;
    let server = tokio::spawn(issuer::serve_once(listener, |request| {
        Ok(serde_json::to_value(issuer::response(request)?)?)
    }));
    let mut samples = [60, 70, 59].into_iter();
    let result = caller
        .dispatch_hcsn_numeric32(
            &mut run,
            HcsnNumeric32DispatchV1 {
                provider: &fixture.provider,
                source: &fixture.source,
                context: &fixture.context,
                control: &mut control,
                attempt_file: fixture.attempt()?,
                resources: NeuronHostResourceSampleV1::default(),
                prepared,
            },
            || samples.next().expect("three frozen samples"),
        )
        .await;
    assert!(matches!(
        result,
        Err(HcsnNumeric32BridgeErrorV1::Cell(
            CellExecutionError::DeadlineExceeded
        ))
    ));
    server.await??;
    assert!(
        run.snapshot(&fixture.source.event().input().scope)?
            .checkpoint
            .is_none()
    );
    let external = recover_neuron_feature_v2(&control, &caller.worker, &plan)?
        .ok_or("completed original projection")?;
    let before = fixture.files()?;
    let receipt = caller.recover_hcsn_numeric32(
        &mut run,
        &fixture.provider,
        &fixture.source,
        &fixture.context,
        &control,
        || 1_000_001,
    )?;
    assert!(receipt.deadline_exceeded);
    assert_eq!(receipt.selected_candidate.as_str(), "abstain");
    assert_eq!(receipt.cost.model_latency_micros, external.latency_micros);
    assert_eq!(receipt.cost.resident_bytes, external.observed_memory_bytes);
    assert_eq!(receipt.cost.queue_age_micros, 10);
    assert_eq!(caller.worker.metrics.completed_execution_count(), 1);
    let after = fixture.files()?;
    for (name, bytes) in before.iter().filter(|(name, _)| !name.starts_with("cell-")) {
        assert_eq!(after.get(name), Some(bytes));
    }
    assert!(
        run.snapshot(&fixture.source.event().input().scope)?
            .checkpoint
            .is_some()
    );
    println!(
        "HEPTA_NUMERIC32_LATE worker_completions=1 recovered_commits=1 original_queue_us=10 late_abstain=1"
    );
    Ok(())
}
