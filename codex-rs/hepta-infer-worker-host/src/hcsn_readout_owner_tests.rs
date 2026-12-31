//! Actual affine/FinalUse state transfer; fixture selection is not deployment.
use std::fs;
use std::time::Duration;

use codex_hepta_neuron::*;
use codex_hepta_types::{Generation, NumericSignalV1};

use super::*;
use crate::{HcsnNumeric32DispatchV1, HcsnNumeric32ProviderV1, HcsnNumeric32SourceV1};
use crate::final_use_authorizer::feature_issuer_test_support as issuer;

#[path = "hcsn_numeric_cell_test_support.rs"]
mod source_support;
use source_support::{Fixture, Q, d, id};
#[path = "hcsn_readout_test_support.rs"]
mod support;
use support::*;
#[path = "hcsn_readout_rejection_tests.rs"]
mod rejections;

#[tokio::test]
async fn readout_fence_carries_full_state_and_successor_consumes_events_after_cold_reopen() -> issuer::Result<()> {
    let fixture = Fixture::new([Q / 2; 32])?;
    let spec = source_spec(&fixture);
    let mut parent = fixture.run()?;
    let mut control = fixture.control()?;
    let first = operation(&fixture, &fixture.provider, &spec, "parent-first", /*monotonic*/ 10, [Q / 2; 32])?;
    execute(&fixture, "parent", &fixture.provider, &spec, &mut parent, &mut control, &first).await?;
    let second = operation(&fixture, &fixture.provider, &spec, "parent-second", /*monotonic*/ 1_000_010, [-Q / 2; 32])?;
    let (receipt, _) = execute(&fixture, "parent", &fixture.provider, &spec, &mut parent, &mut control, &second).await?;
    let old = parent.snapshot(&spec.scope)?;
    let checkpoint = old.checkpoint.as_ref().ok_or("source checkpoint")?.clone();
    assert_eq!(checkpoint.sequence(), 2);
    assert_eq!(checkpoint.state().physical_time(), 1.0);
    assert!(checkpoint.state().memory_bits().iter().any(|bits| *bits != 0.5_f64.to_bits()));
    let stale_source = operation(&fixture, &fixture.provider, &spec, "prepared-before-fence", /*monotonic*/ 1_000_020, [Q / 4; 32])?;
    let CellDeferredPreparationV1::Ready(stale) = parent.prepare_deferred_step(fixture.provider.projection().input_profile(),
        stale_source.event().input().clone(), /*now_micros*/ 1_000_030)? else { return Err("fresh source token".into()); };
    let (target, provider) = selected_target(&fixture, changed_readout(&fixture)?, fixture.provider.projection().clone())?;
    let before = fixture.files()?;
    let plan = parent.prepare_readout_genesis(&spec.scope, &receipt.operation_id, receipt.semantic_request_digest,
        id("readout-migration"), target.clone())?;
    assert_eq!(fixture.files()?, before);
    let request = CellHcsnReadoutFenceRequestV1 { scope: spec.scope.clone(), source_operation_id: receipt.operation_id,
        source_request_digest: receipt.semantic_request_digest, migration_operation_id: id("readout-migration"),
        target: target.clone(), expected_genesis_digest: plan.identity() };
    let genesis = parent.fence_readout_genesis(request.clone())?;
    assert_eq!(parent.snapshot(&spec.scope)?, old);
    let fenced_bytes = fixture.files()?;
    assert!(matches!(parent.admit_deferred_step(*stale, /*now_micros*/ 1_000_040), Err(CellExecutionError::PartitionFenced)));
    assert!(matches!(parent.prepare_deferred_step(fixture.provider.projection().input_profile(), stale_source.event().input().clone(),
        /*now_micros*/ 1_000_040), Err(CellExecutionError::PartitionFenced)));
    assert_eq!(fixture.files()?, fenced_bytes);
    let mut successor = target_run(&fixture, genesis.clone(), /*maximum*/ 128)?;
    let migration = successor.readout_genesis_receipt()?;
    assert_eq!(migration.parent_fence, genesis.parent_fence().clone());
    assert_eq!(migration.source_checkpoint_digest, checkpoint.digest());
    let carried = successor.snapshot(&target.scope)?.checkpoint.ok_or("carried checkpoint")?;
    assert_eq!(carried.state(), checkpoint.state());
    assert_eq!((carried.sequence(), carried.monotonic_micros(), carried.origin_micros()),
        (checkpoint.sequence(), checkpoint.monotonic_micros(), checkpoint.origin_micros()));
    assert_ne!(carried.digest(), checkpoint.digest());
    assert_eq!(migration.target_checkpoint_digest, carried.digest());
    let next = operation(&fixture, &provider, &target, "successor-same-clock", /*monotonic*/ 1_000_010, [Q / 2; 32])?;
    let (new_receipt, context) = execute(&fixture, "successor", &provider, &target, &mut successor, &mut control, &next).await?;
    let numeric = std::array::from_fn(|index| new_receipt.representation.drive_q24[index] as f64 / Q as f64);
    let expected = target.definition.native.recurrent_kernel().model().step_numeric32(&numeric, /*elapsed_seconds*/ 0.0, checkpoint.state())?;
    let old_head = spec.definition.native.recurrent_kernel().model().step_numeric32(&numeric, /*elapsed_seconds*/ 0.0, checkpoint.state())?;
    assert_eq!(expected.state, old_head.state);
    assert_ne!(expected.probes, old_head.probes);
    assert_eq!(new_receipt.selected_candidate.as_str(), "act");
    let after = successor.snapshot(&target.scope)?;
    assert_eq!(after.checkpoint.as_ref().ok_or("new state")?.state(), &expected.state);
    assert_eq!(after.checkpoint.as_ref().ok_or("new state")?.sequence(), 3);
    drop(successor); drop(parent); drop(control);
    let before_cold = fixture.files()?;
    let mut parent = fixture.run()?;
    let recovered_genesis = parent.fence_readout_genesis(request)?;
    assert_eq!(recovered_genesis, genesis);
    let mut successor = target_run(&fixture, recovered_genesis, /*maximum*/ 128)?;
    assert_eq!(successor.snapshot(&target.scope)?, after);
    assert_eq!(successor.readout_genesis_receipt()?, migration);
    assert_eq!(fixture.files()?, before_cold);
    let control = fixture.control()?;
    let (reader, listener) = caller(&fixture, "successor", &target).await?;
    assert_eq!(reader.recover_hcsn_numeric32(&mut successor, &provider, &next, &context, &control,
        || panic!("completed successor retry sampled clock"))?, new_receipt);
    assert!(tokio::time::timeout(Duration::from_millis(50), listener.accept()).await.is_err());
    assert_eq!(fixture.files()?, before_cold);
    drop(listener); drop(reader); drop(control);
    let mut control = fixture.control()?;
    let later = operation(&fixture, &provider, &target, "successor-later-clock", /*monotonic*/ 2_000_010, [-Q / 4; 32])?;
    let (later_receipt, _) = execute(&fixture, "successor", &provider, &target, &mut successor, &mut control, &later).await?;
    let numeric = std::array::from_fn(|index| later_receipt.representation.drive_q24[index] as f64 / Q as f64);
    let expected_later = target.definition.native.recurrent_kernel().model().step_numeric32(&numeric, /*elapsed_seconds*/ 1.0, &expected.state)?;
    let latest = successor.snapshot(&target.scope)?.checkpoint.ok_or("later state")?;
    assert_eq!(latest.state(), &expected_later.state);
    assert_eq!((latest.sequence(), latest.state().cursor(), latest.origin_micros()), (4, 4, 10));
    assert_eq!(latest.state().physical_time(), 2.0);
    assert!(matches!(parent.prepare_deferred_step(fixture.provider.projection().input_profile(), stale_source.event().input().clone(),
        /*now_micros*/ 2_000_020), Err(CellExecutionError::PartitionFenced)));
    println!("HEPTA_READOUT_CONTINUATION parent_affine=2 successor_affine=2 full_state_equal=1 source_fenced_after_cold=1 original_clock_origin=10 numeric_cursor=4");
    Ok(())
}
