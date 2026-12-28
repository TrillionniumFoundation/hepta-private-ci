//! Result publication requires the original sealed Circuit receipt.

use pretty_assertions::assert_eq;

use super::*;
use crate::AgentdCircuitTaskInvocationProviderV1;

struct PauseBeforeSuccessor<I> {
    inner: I,
    pause: bool,
}

impl<I: CircuitTaskInputProviderV1> CircuitTaskInputProviderV1 for PauseBeforeSuccessor<I> {
    fn resolve(
        &mut self,
        request: &CircuitTaskRequestV1,
        dispatch: &CircuitDispatchV2,
        completed: &BTreeMap<u64, CircuitCellExecutionV1>,
        mode: CircuitTaskInputModeV1,
    ) -> Result<CellStepInputV1, Error> {
        if self.pause && mode == CircuitTaskInputModeV1::Prepare && dispatch.node_id == "decide" {
            self.pause = false;
            return Err(Error::Unavailable);
        }
        self.inner.resolve(request, dispatch, completed, mode)
    }
}

#[tokio::test]
async fn data_owner_drives_original_claim_and_cold_readback_without_new_clock_or_inference() {
    let (definition, bindings) = configuration();
    let (root, mut old, expected, calls) = fixture(definition, bindings.clone()).await;
    let identity = identity(&checked(root.path().canonicalize()));
    let (runs, nodes) = sources(&bindings);
    let path = root.path().join("inputs");
    let witness = root.path().join("inputs-witness");
    old.fence.generation = identity.spawn_generation + 1;
    let data = checked(RetainedCircuitTaskDataV1::open(
        identity.clone(),
        file(&path),
        file(&witness),
        runs.clone(),
        nodes.clone(),
        time,
    ));
    let request = checked(data.build(&identity, &record()));
    assert_eq!(request, expected);
    let mut driver = CircuitTaskDriverV1 {
        store: old.store,
        fence: old.fence,
        cells: old.cells,
        inputs: data.clone(),
    };
    let receipt = checked(
        driver
            .execute(&request, CircuitTaskModeV1::Drive, || Ok(time()))
            .await,
    );
    // Withdrawal forbids future prepares but must not hide already completed
    // work or prevent the original owner from reconciling its exact receipt.
    checked(data.withdraw_source(&record().snapshot.run_id));
    checked(data.publish_result(&identity, &record(), &receipt));
    assert_eq!(calls.load(Ordering::SeqCst), 1);
    let source_bytes = std::fs::read(&path).expect("retained complete source");
    let CircuitTaskDriverV1 {
        store,
        fence,
        cells,
        inputs,
    } = driver;
    drop(inputs);
    drop(data);
    let cold = checked(RetainedCircuitTaskDataV1::open(
        identity.clone(),
        file(&path),
        file(&witness),
        runs,
        nodes,
        || panic!("readback must not sample a new input clock"),
    ));
    assert_eq!(checked(cold.build(&identity, &record())), request);
    let mut driver = CircuitTaskDriverV1 {
        store,
        fence,
        cells,
        inputs: cold.clone(),
    };
    let observed = checked(
        driver
            .execute(&request, CircuitTaskModeV1::Readback, || Ok(time()))
            .await,
    );
    checked(cold.publish_result(&identity, &record(), &observed));
    assert_eq!(observed, receipt);
    assert_eq!(calls.load(Ordering::SeqCst), 1);
    assert_eq!(
        std::fs::read(&path).expect("no fresh input or result frame"),
        source_bytes
    );
}

#[tokio::test]
async fn partial_observations_survive_withdrawal_without_fabricating_a_terminal_result() {
    let (definition, bindings, runs, nodes) = predecessor_configuration();
    let (root, mut original, _request, calls) = fixture(definition, bindings).await;
    let identity = identity(&checked(root.path().canonicalize()));
    original.fence.generation = identity.spawn_generation + 1;
    let path = root.path().join("inputs");
    let witness = root.path().join("witness");
    let data = checked(RetainedCircuitTaskDataV1::open(
        identity.clone(),
        file(&path),
        file(&witness),
        runs,
        nodes,
        time,
    ));
    let request = checked(data.build(&identity, &record()));
    let mut driver = CircuitTaskDriverV1 {
        store: original.store,
        fence: original.fence,
        cells: original.cells,
        inputs: PauseBeforeSuccessor {
            inner: data.clone(),
            pause: true,
        },
    };
    assert!(matches!(
        driver
            .execute(&request, CircuitTaskModeV1::Drive, || Ok(time()))
            .await,
        Err(Error::Unavailable)
    ));
    assert_eq!(calls.load(Ordering::SeqCst), 1);
    checked(data.withdraw_source(&record().snapshot.run_id));
    let partial = checked(
        driver
            .execute(&request, CircuitTaskModeV1::Readback, || Ok(time()))
            .await,
    );
    assert!(partial.trace().run().outcome().is_none());
    assert_eq!(partial.executions().len(), 1);
    assert!(data.publish_result(&identity, &record(), &partial).is_err());
    checked(data.retain_observed_results(&identity, &record(), &partial));
    let retained = std::fs::read(&path).expect("original partial result retained");
    checked(data.retain_observed_results(&identity, &record(), &partial));
    assert_eq!(
        std::fs::read(&path).expect("idempotent partial observation"),
        retained
    );
    assert!(matches!(
        driver
            .execute(&request, CircuitTaskModeV1::Drive, || Ok(time()))
            .await,
        Err(Error::Unavailable)
    ));
    assert_eq!(calls.load(Ordering::SeqCst), 1);
}

#[tokio::test]
async fn partial_then_terminal_observation_reuses_original_activation_facts() {
    let (definition, bindings, runs, nodes) = predecessor_configuration();
    let (root, mut original, _request, calls) = fixture(definition, bindings).await;
    let identity = identity(&checked(root.path().canonicalize()));
    original.fence.generation = identity.spawn_generation + 1;
    let path = root.path().join("inputs");
    let data = checked(RetainedCircuitTaskDataV1::open(
        identity.clone(),
        file(&path),
        file(&root.path().join("witness")),
        runs,
        nodes,
        time,
    ));
    let request = checked(data.build(&identity, &record()));
    let mut driver = CircuitTaskDriverV1 {
        store: original.store,
        fence: original.fence,
        cells: original.cells,
        inputs: PauseBeforeSuccessor {
            inner: data.clone(),
            pause: true,
        },
    };
    assert!(matches!(
        driver
            .execute(&request, CircuitTaskModeV1::Drive, || Ok(time()))
            .await,
        Err(Error::Unavailable)
    ));
    let partial = checked(
        driver
            .execute(&request, CircuitTaskModeV1::Readback, || Ok(time()))
            .await,
    );
    checked(data.retain_observed_results(&identity, &record(), &partial));
    let terminal = checked(
        driver
            .execute(&request, CircuitTaskModeV1::Drive, || Ok(time()))
            .await,
    );
    assert!(terminal.trace().run().outcome().is_some());
    assert_ne!(
        terminal.trace().history_digest(),
        partial.trace().history_digest()
    );
    assert_eq!(calls.load(Ordering::SeqCst), 2);
    checked(data.publish_result(&identity, &record(), &terminal));
    let complete = std::fs::read(&path).expect("all original observations");
    checked(data.retain_observed_results(&identity, &record(), &partial));
    checked(data.publish_result(&identity, &record(), &terminal));
    assert_eq!(
        std::fs::read(&path).expect("no revision-dependent rewrite"),
        complete
    );
    assert_eq!(calls.load(Ordering::SeqCst), 2);
}
