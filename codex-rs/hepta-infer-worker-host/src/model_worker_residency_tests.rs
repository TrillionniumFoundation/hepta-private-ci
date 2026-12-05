use super::*;

use std::assert_eq;

#[derive(Clone, Copy)]
enum GrowthPath {
    Ordinary,
    Feature,
}

fn observe_growth(worker: &mut InferenceWorker<Driver>, path: GrowthPath, resident: u64) {
    match path {
        GrowthPath::Ordinary => {
            worker.driver.run_observation = Some(DriverRunObservation {
                terminal_observed: true,
                succeeded: true,
                output_digest: Some("9".repeat(64)),
                consumed_tokens: 16,
                observed_memory_bytes: resident,
            });
            assert_eq!(
                worker
                    .run(/*now_ms*/ 100, "model.1", request())
                    .expect("ordinary observation")
                    .status,
                ExecutionStatus::Succeeded
            );
        }
        GrowthPath::Feature => {
            worker.driver.feature_resident_bytes = Some(resident);
            worker.driver.feature_transient_bytes = Some(80);
            assert_eq!(
                worker
                    .run_neuron_features(/*now_ms*/ 100, "model.1", neuron_feature_request())
                    .expect("feature observation")
                    .status,
                ExecutionStatus::Succeeded
            );
        }
    }
}

fn assert_growth_is_retained_for_other_model(path: GrowthPath) {
    for (transient, permitted) in [(1008, true), (1040, false)] {
        let mut worker = InferenceWorker::new(
            /*now_ms*/ 100,
            "worker.resident-cross-model".into(),
            /*generation*/ 3,
            grant(),
            Driver::default(),
        )
        .expect("worker");
        worker
            .load_model(/*now_ms*/ 100, manifest())
            .expect("first load");
        let mut second = manifest();
        second.model_id = "model.2".into();
        worker
            .load_model(/*now_ms*/ 100, second)
            .expect("second load");
        let first_handle = worker.models["model.1"].handle.clone();

        observe_growth(&mut worker, path, /*resident*/ 2048);
        // A lower later observation has no corresponding model-release proof.
        observe_growth(&mut worker, path, /*resident*/ 1024);
        assert_eq!(worker.models["model.1"].handle, first_handle);
        worker.driver.feature_resident_bytes = Some(1024);
        worker.driver.feature_transient_bytes = Some(transient);
        let before_calls = (worker.driver.run_calls, worker.driver.neuron_calls);
        // 2048 retained A + 1024 B + 16 input + transient: 4096 or 4128.
        let result =
            worker.run_neuron_features(/*now_ms*/ 100, "model.2", neuron_feature_request());
        if permitted {
            assert_eq!(
                result.expect("exact complete budget").status,
                ExecutionStatus::Succeeded
            );
            assert!(!worker.poisoned);
        } else {
            assert_eq!(result, Err(Error::ModelCapacity));
            assert!(worker.poisoned);
            assert_eq!(
                worker.run_neuron_features(
                    /*now_ms*/ 100,
                    "model.2",
                    neuron_feature_request(),
                ),
                Err(Error::IndeterminateLifecycle)
            );
        }
        assert_eq!(
            (worker.driver.run_calls, worker.driver.neuron_calls),
            (before_calls.0, before_calls.1 + 1)
        );
        assert!(worker.active_requests.is_empty());
        assert_eq!(worker.models["model.1"].active_requests, 0);
        assert_eq!(worker.models["model.2"].active_requests, 0);
        assert_eq!(worker.models["model.1"].handle, first_handle);
    }
}

#[test]
fn feature_growth_remains_charged_across_models_and_lower_reports() {
    assert_growth_is_retained_for_other_model(GrowthPath::Feature);
}

#[test]
fn ordinary_growth_remains_charged_across_models_and_lower_reports() {
    assert_growth_is_retained_for_other_model(GrowthPath::Ordinary);
}

fn assert_load_budget_tracks_residency_until_unload(path: GrowthPath) {
    let mut budget = grant();
    budget.maximum_models = 3;
    let mut worker = InferenceWorker::new(
        /*now_ms*/ 100,
        "worker.resident-load-budget".into(),
        /*generation*/ 3,
        budget,
        Driver::default(),
    )
    .expect("worker");
    worker
        .load_model(/*now_ms*/ 100, manifest())
        .expect("first load");
    let first_handle = worker.models["model.1"].handle.clone();
    observe_growth(&mut worker, path, /*resident*/ 3072);
    observe_growth(&mut worker, path, /*resident*/ 1024);
    let mut second = manifest();
    second.model_id = "model.2".into();
    worker
        .load_model(/*now_ms*/ 100, second)
        .expect("remaining 1024 bytes");
    assert_eq!(worker.driver.received_memory_budgets, vec![4096, 1024]);
    assert_eq!(worker.models["model.1"].handle, first_handle);
    let mut third = manifest();
    third.model_id = "model.3".into();
    assert_eq!(
        worker.load_model(/*now_ms*/ 100, third.clone()),
        Err(Error::ModelCapacity)
    );
    assert_eq!(worker.driver.load_calls, 2);
    assert!(!worker.poisoned);

    worker
        .unload_model(/*now_ms*/ 100, "model.1")
        .expect("observed unload");
    worker
        .load_model(/*now_ms*/ 100, third)
        .expect("released residency");
    assert_eq!(
        worker.driver.received_memory_budgets,
        vec![4096, 1024, 3072]
    );
    assert_eq!(
        (worker.driver.load_calls, worker.driver.unload_calls),
        (3, 1)
    );
}

#[test]
fn feature_growth_controls_later_loads_until_successful_unload() {
    assert_load_budget_tracks_residency_until_unload(GrowthPath::Feature);
}

#[test]
fn ordinary_growth_controls_later_loads_until_successful_unload() {
    assert_load_budget_tracks_residency_until_unload(GrowthPath::Ordinary);
}

#[test]
fn ordinary_growth_counts_other_loaded_residency_before_publishing() {
    let mut worker = InferenceWorker::new(
        /*now_ms*/ 100,
        "worker.ordinary-resident-overgrant".into(),
        /*generation*/ 3,
        grant(),
        Driver {
            run_observation: Some(DriverRunObservation {
                terminal_observed: true,
                succeeded: true,
                output_digest: Some("9".repeat(64)),
                consumed_tokens: 16,
                observed_memory_bytes: 3073,
            }),
            ..Driver::default()
        },
    )
    .expect("worker");
    worker
        .load_model(/*now_ms*/ 100, manifest())
        .expect("first load");
    let mut second = manifest();
    second.model_id = "model.2".into();
    worker
        .load_model(/*now_ms*/ 100, second)
        .expect("second load");
    assert_eq!(
        worker.run(/*now_ms*/ 100, "model.1", request()),
        Err(Error::ModelCapacity)
    );
    assert!(worker.poisoned);
    assert_eq!(
        worker.run(/*now_ms*/ 100, "model.2", request()),
        Err(Error::IndeterminateLifecycle)
    );
    assert_eq!(worker.driver.run_calls, 1);
    assert!(worker.active_requests.is_empty());
    assert_eq!(worker.models["model.1"].active_requests, 0);
    assert_eq!(worker.models["model.2"].active_requests, 0);
}
