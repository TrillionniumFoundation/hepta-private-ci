use super::*;
use std::error::Error as StdError;
use std::time::Duration;

#[tokio::test]
async fn legacy_parameter_calls_bound_queue_and_receipt_wait_without_changing_evidence_time()
-> Result<(), Box<dyn StdError>> {
    let runtime_root = tempfile::tempdir()?;
    let files = runtime_files(runtime_root.path());
    let mut ledger = DurableLedger::create(
        new_file(&files.ledger),
        digest("ledger:binding"),
        /*max_records*/ 32,
    )?;
    ledger.append_qualification(
        Digest32::ZERO,
        ledger_decision(digest("plasticity-objective")),
    )?;
    let sources = build_owner_sources(
        runtime_root.path(),
        &ledger,
        digest("plasticity-objective"),
        digest("selected-artifact:lifetime"),
    );
    let signing = SigningFixture::new();
    let verifier = signing.verifier(sources.objective_digest);
    let request = signed_request(&sources, &ledger, &signing, &verifier);
    let (parameter_writer, parameter_anchor_store) = bootstrap_agentd_plasticity_writer_v1(
        new_file(&files.parameter_registry),
        new_file(&files.parameter_anchor),
        digest("parameter-registry:scope"),
        /*maximum_records*/ 32,
    )?;
    let (topology_writer, topology_anchor_store) = bootstrap_agentd_topology_writer_v1(
        new_file(&files.topology_registry),
        new_file(&files.topology_anchor),
        digest("topology-registry:scope"),
        /*maximum_records*/ 32,
    )?;
    let (handle, _retained_owner) = crate::plasticity_runtime_channel_v1(
        /*capacity*/ 1,
        sources.artifacts.clone(),
        ledger,
        Box::new(resolver(&sources)),
        sources.owner_policy.clone(),
        verifier,
        parameter_writer,
        parameter_anchor_store,
        topology_writer,
        topology_anchor_store,
    )?;
    let paths = [
        &files.parameter_registry,
        &files.parameter_anchor,
        &files.topology_registry,
        &files.topology_anchor,
    ];
    let before = paths
        .iter()
        .map(std::fs::read)
        .collect::<std::io::Result<Vec<_>>>()?;
    // The owner remains alive but does not consume commands. The first call
    // reaches receipt wait; the next call must wait for the single queue slot.
    // Both use the existing public API and the original signed-evidence clock.
    let result = tokio::time::timeout(Duration::from_secs(/*secs*/ 32), async {
        tokio::join!(
            handle.propose_parameter(request.clone(), /*now*/ 50),
            handle.propose_parameter(request, /*now*/ 50),
        )
    })
    .await;
    let (first, second) = result.expect("legacy calls must honor their default 30-second budget");
    assert_eq!(
        first
            .expect_err("an unconsumed request cannot produce success")
            .to_string(),
        "DeadlineExceeded"
    );
    assert_eq!(
        second
            .expect_err("a full queue must not wait without a deadline")
            .to_string(),
        "DeadlineExceeded"
    );
    let after = paths
        .iter()
        .map(std::fs::read)
        .collect::<std::io::Result<Vec<_>>>()?;
    assert_eq!(after, before);
    Ok(())
}
