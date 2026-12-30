//! The original numerical backend and independent Unix signing fixture execute
//! the declared scalar-axis model. These are fixture selections, not deployment.

use super::*;
use crate::CellSequenceReaderV1;
use crate::CellSequenceReadoutV1;

#[tokio::test]
async fn source_readout_executes_real_model_and_recovers_original_journals() -> issuer::Result<()> {
    let _profile = runtime_profile();
    let host = Host::new(unix_ms()? + 60_000);
    let base = reader(host.context.deadline_unix_ms);
    let readout = CellSequenceReaderV1::bind(
        &base,
        CellSequenceReadoutV1::new(/*width*/ 5, /*drive_index*/ 2)?,
        d("source-frontier"),
    )?;
    let request = readout.source_request(host.context.request_id.clone());
    let plan = readout.freeze_cell_plan(&request, &host.context)?;
    assert_eq!(request.input_digest, base.source_binding());
    assert_ne!(request.head_digest, base.request(id("request")).head_digest);
    let (authorizer, listener) = issuer::endpoint(host.root.path()).await?;
    let mut caller = open_host(authorizer, &host)?;
    let mut control = host.control();
    host.assign(&mut control, &plan);
    let original_owner = control.get("request").cloned();
    let server = tokio::spawn(issuer::serve_once(listener, |request| {
        Ok(serde_json::to_value(issuer::response(request)?)?)
    }));
    let outcome = caller
        .run_existing_readout(
            &readout,
            &host.context,
            &mut control,
            attempt_file(&host)?,
            NeuronHostResourceSampleV1::default(),
        )
        .await?;
    let SequenceReaderHostOutcomeV2::Executed(receipt) = outcome else {
        panic!("fresh numerical execution required");
    };
    assert_eq!(receipt.drive_q24, vec![0, 0, 10_485_760, 0, 0]);
    assert_eq!(receipt.prediction_q24, vec![0; 5]);
    assert_eq!(receipt.runtime_tuple, readout.runtime().clone());
    assert_eq!(receipt.head_digest, readout.head_digest());
    assert!(receipt.observed_memory_bytes > 0);
    assert!(!receipt.authority.grants_any());
    assert_eq!(control.get("request").cloned(), original_owner);
    assert_eq!(server.await??.validate()?.digest(), plan.digest());
    let bytes = original_bytes(&host)?;
    let fence = fs::read(host.root.path().join("acquire"))?;
    drop(caller);
    drop(control);
    assert_eq!(metrics(&host)?.completed_execution_count(), 1);
    fs::remove_file(host.root.path().join("feature.sock"))?;
    let (authorizer, listener) = issuer::endpoint(host.root.path()).await?;
    let caller = open_host(authorizer, &host)?;
    let control = host.control();
    assert_eq!(
        caller.recover_existing_readout(&readout, &host.context, &control)?,
        Some(*receipt)
    );
    assert!(
        tokio::time::timeout(Duration::from_millis(50), listener.accept())
            .await
            .is_err()
    );
    assert_eq!(original_bytes(&host)?, bytes);
    assert_eq!(fs::read(host.root.path().join("acquire"))?, fence);
    println!("HEPTA_SOURCE_READOUT executed=1 recovered=1 issuer_contacts=1 cell_commits=0");
    Ok(())
}

#[tokio::test]
async fn source_readout_cannot_consume_a_scalar_or_changed_axis_assignment() -> issuer::Result<()> {
    let _profile = runtime_profile();
    for scalar_assignment in [true, false] {
        let host = Host::new(unix_ms()? + 60_000);
        let base = reader(host.context.deadline_unix_ms);
        let readout = CellSequenceReaderV1::bind(
            &base,
            CellSequenceReadoutV1::new(/*width*/ 5, /*drive_index*/ 2)?,
            d("source-frontier"),
        )?;
        let other = CellSequenceReaderV1::bind(
            &base,
            CellSequenceReadoutV1::new(/*width*/ 5, /*drive_index*/ 1)?,
            d("source-frontier"),
        )?;
        let assigned = if scalar_assignment {
            base.freeze_plan(&host.context)?
        } else {
            other.freeze_cell_plan(
                &other.source_request(host.context.request_id.clone()),
                &host.context,
            )?
        };
        let (authorizer, listener) = issuer::endpoint(host.root.path()).await?;
        let mut caller = open_host(authorizer, &host)?;
        let mut control = host.control();
        host.assign(&mut control, &assigned);
        let bytes = original_bytes(&host)?;
        assert!(matches!(
            caller
                .run_existing_readout(
                    &readout,
                    &host.context,
                    &mut control,
                    attempt_file(&host)?,
                    NeuronHostResourceSampleV1::default(),
                )
                .await,
            Err(SequenceReaderHostErrorV2::Control(
                crate::neuron_microbatch::NeuronFeatureControlErrorV2::BindingMismatch
            ))
        ));
        assert!(
            tokio::time::timeout(Duration::from_millis(50), listener.accept())
                .await
                .is_err()
        );
        assert_eq!(original_bytes(&host)?, bytes);
        assert!(fs::read(host.root.path().join("acquire"))?.is_empty());
    }
    Ok(())
}
