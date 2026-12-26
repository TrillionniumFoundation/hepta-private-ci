//! Installation and original-owner behavior; no daemon CLI or deployed weights.
use super::*;
use codex_hepta_fleet::AgentLifecycle;
use codex_hepta_neuron::{NeuronModelError, NeuronRuntimeError};
use std::time::Duration;

#[path = "neuron_runtime_task_fixture.rs"]
mod support;
use support::{Fault, Host, Model, d};

async fn started(handle: &AgentdNeuronRuntimeHandleV1) {
    tokio::time::timeout(Duration::from_secs(2), async {
        while !handle.active.load(Ordering::Acquire) { tokio::task::yield_now().await; }
    }).await.expect("registered task starts");
}

#[tokio::test]
async fn neuron_owner_config_default_disabled_and_explicit_identity_is_exact() {
    let mut host = Host::new().await;
    let none = host.config.as_mut().expect("config").take_neuron_runtime_bootstrap();
    assert!(none.is_none());
    crate::runtime::spawn_neuron_runtime(
        &mut host.tasks, none, Arc::clone(&host.state), host.cancellation.clone(),
    ).expect("unchanged default");
    assert_eq!(host.tasks.active_count(), 0);
    let mut model = Model::new(&host, Fault::None);
    let mut wrong = host.identity.clone();
    wrong.workspace = host.root.path().join("different-workspace");
    let (bootstrap, handle) = AgentdNeuronRuntimeBootstrapV1::new(
        wrong, model.owner.take().expect("owner"), 1,
    ).expect("explicit envelope");
    assert!(matches!(
        host.config.take().expect("config").with_neuron_runtime_bootstrap(bootstrap),
        Err(AgentdError::GenerationFenced(_))
    ));
    assert!(matches!(handle.tick(model.input.clone()).await, Err(AgentdNeuronRuntimeErrorV1::Unavailable)));
    assert_eq!(model.count(), (0, 0));
    host.stop().await;
    model.assert_no_commit();
}

#[tokio::test]
async fn neuron_owner_config_rejects_duplicate_and_out_of_range_queue() {
    let mut host = Host::new().await;
    for capacity in [0, 65] {
        let mut model = Model::new(&host, Fault::None);
        assert!(matches!(
            AgentdNeuronRuntimeBootstrapV1::new(
                host.identity.clone(), model.owner.take().expect("owner"), capacity,
            ), Err(AgentdError::Invalid(_))
        ));
        assert_eq!(model.count(), (0, 0));
        model.assert_no_commit();
    }
    let mut first = Model::new(&host, Fault::None);
    let mut second = Model::new(&host, Fault::None);
    let (one, _) = AgentdNeuronRuntimeBootstrapV1::new(
        host.identity.clone(), first.owner.take().expect("first"), 1,
    ).expect("first bootstrap");
    let (two, _) = AgentdNeuronRuntimeBootstrapV1::new(
        host.identity.clone(), second.owner.take().expect("second"), 1,
    ).expect("second bootstrap");
    let configured = host.config.take().expect("config").with_neuron_runtime_bootstrap(one).expect("first");
    assert!(matches!(configured.with_neuron_runtime_bootstrap(two), Err(AgentdError::Invalid(_))));
    assert_eq!(first.count(), (0, 0));
    assert_eq!(second.count(), (0, 0));
    host.stop().await;
    first.assert_no_commit();
    second.assert_no_commit();
}

#[tokio::test]
async fn neuron_owner_installed_tick_crosses_final_use_control_runtime_and_witness() {
    let mut host = Host::new().await;
    host.ready();
    let mut model = Model::new(&host, Fault::None);
    let before = model.journal_bytes();
    let handle = host.install(&mut model);
    started(&handle).await;
    assert_eq!(host.tasks.active_count(), 1);
    let output = handle.tick(model.input.clone()).await.expect("actual owner tick");
    assert_eq!(model.count(), (1, 1));
    assert_eq!(output.tick.tick_id, model.input.tick_id);
    assert_eq!(output.tick.active_indices, vec![0]);
    assert_ne!(output.tick.checkpoint_after, output.tick.checkpoint_before);
    assert_ne!(model.journal_bytes(), before);
    let committed = model.journal_bytes();
    assert!(matches!(handle.tick(model.input.clone()).await,
        Err(AgentdNeuronRuntimeErrorV1::Tick(NeuronRuntimeError::CheckpointMismatch))));
    assert_eq!(model.count(), (1, 1));
    assert_eq!(model.journal_bytes(), committed);
    host.stop().await;
    assert!(matches!(handle.tick(model.input.clone()).await, Err(AgentdNeuronRuntimeErrorV1::Unavailable)));
    model.assert_recovered(&output);
}

#[tokio::test]
async fn neuron_owner_readiness_shape_and_fleet_drain_reject_before_model() {
    let mut host = Host::new().await;
    let mut model = Model::new(&host, Fault::None);
    let before = model.journal_bytes();
    let handle = host.install(&mut model);
    started(&handle).await;
    assert!(matches!(handle.tick(model.input.clone()).await, Err(AgentdNeuronRuntimeErrorV1::NotReady)));
    host.ready();
    let mut changed = model.input.clone();
    changed.feature_vector_q24[0] += 1;
    assert!(matches!(handle.tick(changed).await,
        Err(AgentdNeuronRuntimeErrorV1::Tick(NeuronRuntimeError::FeatureDigestMismatch))));
    host.registry.compare_and_transition(&host.identity.agent_id, 2, AgentLifecycle::Draining)
        .expect("actual Fleet drain generation");
    assert!(matches!(handle.tick(model.input.clone()).await, Err(AgentdNeuronRuntimeErrorV1::NotReady)));
    assert_eq!(model.count(), (0, 0));
    assert_eq!(model.journal_bytes(), before);
    host.stop().await;
    model.assert_no_commit();
}

#[tokio::test]
async fn neuron_owner_invalid_final_use_reaches_original_rejection_without_a_tick() {
    let mut host = Host::new().await;
    host.ready();
    let mut model = Model::new(&host, Fault::BadGrant);
    let before = model.journal_bytes();
    let handle = host.install(&mut model);
    started(&handle).await;
    assert!(matches!(handle.tick(model.input.clone()).await,
        Err(AgentdNeuronRuntimeErrorV1::Tick(NeuronRuntimeError::Model(NeuronModelError::Rejected)))));
    assert_eq!(model.count(), (1, 0)); // Original port entered, physical fixture did not.
    assert_eq!(model.journal_bytes(), before);
    host.stop().await;
    model.assert_no_commit();
}

#[tokio::test]
async fn neuron_owner_pending_witness_reconciles_exact_input_without_second_dispatch() {
    let mut host = Host::new().await;
    host.ready();
    let mut model = Model::new(&host, Fault::WitnessOnce);
    let handle = host.install(&mut model);
    started(&handle).await;
    let anchor = match handle.tick(model.input.clone()).await {
        Err(AgentdNeuronRuntimeErrorV1::Tick(NeuronRuntimeError::WitnessAfterCommit { anchor, .. })) => anchor,
        other => panic!("expected original durable pending error: {other:?}"),
    };
    let committed = model.journal_bytes();
    assert_eq!(model.count(), (1, 1));
    let mut different = model.input.clone();
    different.ndu_snapshot_digest = d("different-ndu");
    assert!(matches!(handle.tick(different).await,
        Err(AgentdNeuronRuntimeErrorV1::Tick(NeuronRuntimeError::PendingReconciliation))));
    let output = handle.tick(model.input.clone()).await.expect("original exact-input reconciliation");
    assert_eq!(output.tick.checkpoint_after, anchor.checkpoint_digest);
    assert_eq!(model.count(), (1, 1));
    assert_eq!(model.journal_bytes(), committed);
    host.stop().await;
    model.assert_recovered(&output);
}

#[tokio::test]
async fn neuron_owner_post_execution_drain_keeps_the_completed_fact_and_blocks_next() {
    let mut host = Host::new().await;
    host.ready();
    let mut model = Model::new(&host, Fault::DrainDuringModel);
    let handle = host.install(&mut model);
    started(&handle).await;
    let completed = match handle.tick(model.input.clone()).await {
        Err(AgentdNeuronRuntimeErrorV1::AdmissionChanged { completed, reason }) => {
            assert!(!reason.is_empty());
            completed
        }
        other => panic!("expected committed historical fact after drain: {other:?}"),
    };
    assert_eq!(model.count(), (1, 1));
    assert!(matches!(handle.tick(model.input.clone()).await, Err(AgentdNeuronRuntimeErrorV1::NotReady)));
    assert_eq!(model.count(), (1, 1));
    host.stop().await;
    model.assert_recovered(&completed);
}

#[tokio::test]
async fn neuron_owner_full_queue_has_no_hidden_retry_and_shutdown_joins() {
    let mut host = Host::new().await;
    host.ready();
    let mut model = Model::new(&host, Fault::None);
    let handle = host.install(&mut model);
    started(&handle).await;
    // Current-thread runtime: fill the bounded queue before yielding to the owner.
    let (reply, receive) = oneshot::channel();
    handle.sender.try_send(TickCommand { input: model.input.clone(), reply })
        .unwrap_or_else(|_| panic!("one queue slot"));
    assert!(matches!(handle.tick(model.input.clone()).await, Err(AgentdNeuronRuntimeErrorV1::Busy)));
    let output = receive.await.expect("original response").expect("one executed tick");
    assert_eq!(model.count(), (1, 1));
    host.stop().await;
    assert!(!handle.active.load(Ordering::Acquire));
    assert!(matches!(handle.tick(model.input.clone()).await, Err(AgentdNeuronRuntimeErrorV1::Unavailable)));
    assert_eq!(model.count(), (1, 1));
    model.assert_recovered(&output);
}
