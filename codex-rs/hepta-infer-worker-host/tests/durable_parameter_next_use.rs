//! Actual durable parameter Reader/NextUse currentness with qualification keys.
//! No model/native/task execution, future-utility claim or adoption occurs.
#![cfg(unix)]
#[path = "mem_credit_native/artifacts.rs"]
mod artifacts;
#[path = "mem_credit_native/definition.rs"]
mod definition;
#[path = "durable_parameter_next_use/interleaving.rs"]
mod interleaving;
#[path = "durable_parameter_next_use/support.rs"]
mod support;

use codex_hepta_agentd::*;
use codex_hepta_infer_worker_host::LoadedSequenceHeadV1;
use codex_hepta_learning_artifacts::*;
use codex_hepta_neuron::AnchorWitnessStore;
use codex_hepta_neuron::CellDefinitionV1;
use codex_hepta_neuron::CellScopeV1;
use codex_hepta_neuron::FileAnchorWitnessStore;
use codex_hepta_neuron::JournalAnchor;
use codex_hepta_neuron::JournalScope;
use codex_hepta_neuron::WitnessStoreError;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;
use std::fs::File;
use std::fs::OpenOptions;
use std::sync::Arc;
use std::sync::Mutex;
use std::sync::atomic::AtomicBool;
use std::sync::atomic::AtomicU8;
use std::sync::atomic::Ordering;
use support::Fault;
use support::Fixture;

type Result<T> = std::result::Result<T, Box<dyn std::error::Error + Send + Sync>>;
const Q: i64 = 1 << 24;
const CELL: &str = "direct-quarter-head";
fn checked<T, E: std::fmt::Debug>(value: std::result::Result<T, E>) -> Result<T> {
    value.map_err(|error| format!("fixture API rejected: {error:?}").into())
}
fn id(value: &str) -> StableId {
    StableId::new(value).expect("fixture ID")
}
fn generation(value: u64) -> Generation {
    Generation::new(value).expect("fixture generation")
}
fn digest(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}
fn scope(cell: &str) -> CellScopeV1 {
    CellScopeV1 {
        agent_id: id("prospective-durable-agent"),
        cell_id: id(cell),
        run_id: id("prospective-durable-origin-run"),
        principal_digest: digest("fixture-principal"),
    }
}
mod files {
    pub fn create_dir(path: &std::path::Path) -> super::Result<()> {
        std::fs::create_dir(path)?;
        Ok(())
    }
}

#[test]
fn parameter_reader_and_next_use_observe_the_same_durable_owner_successor() -> Result<()> {
    let mut f = Fixture::new()?;
    f.publish(/*n*/ 1, Q / 2)?;
    let mut reader = checked(f.reader())?;
    let origin = checked(f.reader())?;
    let before = (
        origin.scope().clone(),
        origin.bundle().clone(),
        origin.selection_receipt().clone(),
        origin.head_bytes().to_vec(),
    );
    let mut next = f.next(origin)?;
    let durable_bytes = f.parameter_bytes()?;
    checked(reader.require_current())?;
    checked(next.require_current())?;
    assert_eq!(
        (
            next.origin().scope().clone(),
            next.origin().bundle().clone(),
            next.origin().selection_receipt().clone(),
            next.origin().head_bytes().to_vec()
        ),
        before
    );
    assert_eq!(f.parameter_bytes()?, durable_bytes);
    f.publish(/*n*/ 2, -Q / 2)?;
    assert!(matches!(
        reader.require_current(),
        Err(AgentdCellParameterErrorV1::Closure(
            CellParameterClosureErrorV1::RecordNotCurrent
        ))
    ));
    assert!(matches!(
        next.require_current(),
        Err(AgentdCellParameterErrorV1::Closure(
            CellParameterClosureErrorV1::RecordNotCurrent
        ))
    ));
    assert!(matches!(
        reader.require_current(),
        Err(AgentdCellParameterErrorV1::Invalidated)
    ));
    assert!(matches!(
        next.require_current(),
        Err(AgentdCellParameterErrorV1::Invalidated)
    ));
    let mut actual = f.parameters.lock().map_err(|_| "same durable mutex")?;
    assert_eq!(checked(actual.owner())?.records().len(), 2);
    assert_eq!(
        checked(actual.current_anchor())?
            .expect("actual witness")
            .sequence,
        2
    );
    Ok(())
}

#[test]
fn a_real_durable_commit_failure_cannot_fall_back_to_its_previous_in_memory_core() -> Result<()> {
    let mut f = Fixture::new()?;
    f.publish(/*n*/ 1, Q / 2)?;
    let mut reader = checked(f.reader())?;
    let mut next = f.next(checked(f.reader())?)?;
    let old = f.parameter_bytes()?;
    f.fault.store(Fault::Publish as u8, Ordering::SeqCst);
    assert!(f.publish(/*n*/ 2, -Q / 2).is_err());
    let uncertain = f.parameter_bytes()?;
    assert_ne!(uncertain[0], old[0]);
    assert_eq!(uncertain[1], old[1]);
    assert!(matches!(
        reader.require_current(),
        Err(AgentdCellParameterErrorV1::Durable(
            AgentdCellParameterJournalErrorV1::Poisoned
        ))
    ));
    assert!(matches!(
        next.require_current(),
        Err(AgentdCellParameterErrorV1::Durable(
            AgentdCellParameterJournalErrorV1::Poisoned
        ))
    ));
    f.fault.store(Fault::Clear as u8, Ordering::SeqCst);
    assert!(matches!(
        f.reader(),
        Err(AgentdCellParameterErrorV1::Durable(
            AgentdCellParameterJournalErrorV1::Poisoned
        ))
    ));
    assert!(matches!(
        reader.require_current(),
        Err(AgentdCellParameterErrorV1::Invalidated)
    ));
    assert!(matches!(
        next.require_current(),
        Err(AgentdCellParameterErrorV1::Invalidated)
    ));
    assert_eq!(f.parameter_bytes()?, uncertain);
    Ok(())
}

#[test]
fn initial_reader_load_rechecks_the_actual_witness_after_artifact_io() -> Result<()> {
    let mut f = Fixture::new()?;
    f.publish(/*n*/ 1, Q / 2)?;
    let fail_during_original_clock = Arc::clone(&f.fault);
    let before = f.parameter_bytes()?;
    let result = f.reader_with_clock(Box::new(move || {
        fail_during_original_clock.store(Fault::Read as u8, Ordering::SeqCst);
        20
    }));
    assert!(matches!(
        result,
        Err(AgentdCellParameterErrorV1::Durable(
            AgentdCellParameterJournalErrorV1::Witness(WitnessStoreError::Indeterminate)
        ))
    ));
    f.fault.store(Fault::Clear as u8, Ordering::SeqCst);
    assert!(matches!(
        f.reader(),
        Err(AgentdCellParameterErrorV1::Durable(
            AgentdCellParameterJournalErrorV1::Poisoned
        ))
    ));
    assert_eq!(f.parameter_bytes()?, before);
    Ok(())
}

#[test]
fn next_use_keeps_its_original_clock_and_requires_the_live_witness_after_selection() -> Result<()> {
    let mut f = Fixture::new()?;
    f.publish(/*n*/ 1, Q / 2)?;
    let armed = Arc::new(AtomicBool::new(/*v*/ false));
    let sampler_armed = Arc::clone(&armed);
    let fault = Arc::clone(&f.fault);
    let origin = checked(f.reader_with_clock(Box::new(move || {
        if sampler_armed.load(Ordering::SeqCst) {
            fault.store(Fault::Read as u8, Ordering::SeqCst);
        }
        20
    })))?;
    let mut next = f.next(origin)?;
    let selected = next.selection_digest();
    let before = f.parameter_bytes()?;
    armed.store(/*val*/ true, Ordering::SeqCst);
    assert!(matches!(
        next.require_current(),
        Err(AgentdCellParameterErrorV1::Durable(
            AgentdCellParameterJournalErrorV1::Witness(WitnessStoreError::Indeterminate)
        ))
    ));
    assert_eq!(next.selection_digest(), selected);
    armed.store(/*val*/ false, Ordering::SeqCst);
    f.fault.store(Fault::Clear as u8, Ordering::SeqCst);
    assert!(matches!(
        next.require_current(),
        Err(AgentdCellParameterErrorV1::Invalidated)
    ));
    assert_eq!(f.parameter_bytes()?, before);
    Ok(())
}
