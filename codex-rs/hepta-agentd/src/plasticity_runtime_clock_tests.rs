//! Queued requests cannot extend the lifetime of already signed evidence.

use std::sync::atomic::AtomicU64;
use std::sync::atomic::Ordering;

use codex_hepta_intelligence::TopologyPlasticityProductErrorV1;
use codex_hepta_learning_ledger::SignedEvidenceError;

use super::*;
use crate::AgentdError;
use crate::AgentdPlasticityHostErrorV1;
use crate::AgentdTopologyHostErrorV1;
use crate::PlasticityOwnerEvidenceErrorV1;

#[derive(Clone, Copy, Debug)]
enum ProcessingClock {
    Expired,
    Failed,
}

#[tokio::test]
async fn queued_proposals_recheck_time_and_clock_failure_leaves_both_owners_unchanged() {
    for scenario in [ProcessingClock::Expired, ProcessingClock::Failed] {
        let daemon = AgentdFixture::new();
        let state = daemon.state().await;
        let runtime_root = tempfile::tempdir().expect("runtime root");
        let files = runtime_files(runtime_root.path());
        let mut ledger = DurableLedger::create(
            new_file(&files.ledger),
            digest("ledger:queued-clock"),
            /*max_records*/ 32,
        )
        .expect("actual durable ledger");
        ledger
            .append_qualification(
                Digest32::ZERO,
                ledger_decision(digest("plasticity-objective")),
            )
            .expect("ledger fixture decision");
        let sources = build_owner_sources(
            runtime_root.path(),
            &ledger,
            digest("plasticity-objective"),
            digest("selected-artifact:queued-clock"),
        );
        let signing = SigningFixture::new();
        let verifier = signing.verifier(sources.objective_digest);
        let request = signed_request(&sources, &ledger, &signing, &verifier);
        let topology_request = signed_topology_request(&sources, &ledger, &signing, &verifier);
        let (parameter_writer, parameter_anchor_store) = bootstrap_agentd_plasticity_writer_v1(
            new_file(&files.parameter_registry),
            new_file(&files.parameter_anchor),
            digest("parameter-registry:queued-clock"),
            /*maximum_records*/ 32,
        )
        .expect("actual parameter owner");
        let (topology_writer, topology_anchor_store) = bootstrap_agentd_topology_writer_v1(
            new_file(&files.topology_registry),
            new_file(&files.topology_anchor),
            digest("topology-registry:queued-clock"),
            /*maximum_records*/ 32,
        )
        .expect("actual topology owner");
        let bootstrap = PlasticityRuntimeBootstrapV1::new(
            /*capacity*/ 2,
            sources.artifacts.clone(),
            ledger,
            Box::new(resolver(&sources)),
            sources.owner_policy.clone(),
            verifier,
            parameter_writer,
            parameter_anchor_store,
            topology_writer,
            topology_anchor_store,
        )
        .expect("runtime bootstrap");
        let owner =
            crate::plasticity_runtime::compose_plasticity_runtime_v1(&state, Some(bootstrap))
                .expect("compose real owner")
                .expect("configured owner");
        let before = proposal_file_bytes(&files);
        let clock = Arc::new(AtomicU64::new(/*v*/ 50));

        let parameter_state = Arc::clone(&state);
        let parameter_task = tokio::spawn(async move {
            parameter_state
                .submit_parameter_plasticity_v1(request, /*now*/ 50)
                .await
        });
        let topology_state = Arc::clone(&state);
        let topology_task = tokio::spawn(async move {
            topology_state
                .submit_topology_plasticity_v1(topology_request, /*now*/ 50)
                .await
        });
        // Both commands must really be pending before the test advances time.
        tokio::time::timeout(OWNER_TIMEOUT, async {
            while owner.receiver.len() != 2 {
                tokio::task::yield_now().await;
            }
        })
        .await
        .expect("both commands must enter the bounded queue");
        clock.store(/*val*/ 91, Ordering::SeqCst);
        let processing_clock = Arc::clone(&clock);
        let cancellation = CancellationToken::new();
        let owner_task = crate::plasticity_runtime::spawn_plasticity_runtime_v1(
            Arc::clone(&state),
            Some(owner),
            cancellation.clone(),
            move || match scenario {
                ProcessingClock::Expired => Ok(processing_clock.load(Ordering::SeqCst)),
                ProcessingClock::Failed => Err(AgentdError::Protocol(
                    "processing clock unavailable".to_string(),
                )),
            },
        );
        let _stop_on_drop = StopOwnerOnDrop {
            cancellation: cancellation.clone(),
            abort: owner_task.abort_handle(),
        };
        let parameter_result = tokio::time::timeout(OWNER_TIMEOUT, parameter_task)
            .await
            .expect("parameter response deadline")
            .expect("parameter task join");
        let topology_result = tokio::time::timeout(OWNER_TIMEOUT, topology_task)
            .await
            .expect("topology response deadline")
            .expect("topology task join");
        match scenario {
            ProcessingClock::Expired => {
                assert!(matches!(
                    parameter_result,
                    Err(PlasticityRuntimeCallErrorV1::Parameter(
                        AgentdPlasticityHostErrorV1::OwnerEvidence(
                            PlasticityOwnerEvidenceErrorV1::Stale
                        )
                    ))
                ));
                assert!(matches!(
                    topology_result,
                    Err(PlasticityRuntimeCallErrorV1::Topology(
                        AgentdTopologyHostErrorV1::Product(
                            TopologyPlasticityProductErrorV1::GeneratorEvidence(
                                SignedEvidenceError::ValidityWindow
                            )
                        )
                    ))
                ));
            }
            ProcessingClock::Failed => {
                assert!(matches!(
                    parameter_result,
                    Err(PlasticityRuntimeCallErrorV1::Closed)
                ));
                assert!(matches!(
                    topology_result,
                    Err(PlasticityRuntimeCallErrorV1::Closed)
                ));
            }
        }
        assert_eq!(proposal_file_bytes(&files), before);
        cancellation.cancel();
        let owner_result = tokio::time::timeout(OWNER_TIMEOUT, owner_task)
            .await
            .expect("owner shutdown deadline")
            .expect("owner task join");
        match scenario {
            ProcessingClock::Expired => owner_result.expect("owner remains available"),
            ProcessingClock::Failed => {
                assert!(matches!(owner_result, Err(AgentdError::Protocol(_))))
            }
        }
        assert_eq!(proposal_file_bytes(&files), before);
    }
}
