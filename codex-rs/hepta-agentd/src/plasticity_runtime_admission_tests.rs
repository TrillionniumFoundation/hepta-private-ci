//! Exercise both actual proposal owners through the queued Agentd producer.

use std::time::Duration;

use tokio::task::AbortHandle;

use super::*;
use crate::PlasticityRuntimeCallErrorV1;
use crate::resume_agentd_plasticity_writer_v1;
use crate::resume_agentd_topology_writer_v1;
use crate::state::plasticity_admission_test_support::MissingRuntimePrerequisite;
use crate::state::plasticity_admission_test_support::close_runtime_prerequisite;

const OWNER_TIMEOUT: Duration = Duration::from_secs(/*secs*/ 5);

struct StopOwnerOnDrop {
    cancellation: CancellationToken,
    abort: AbortHandle,
}

impl Drop for StopOwnerOnDrop {
    fn drop(&mut self) {
        self.cancellation.cancel();
        self.abort.abort();
    }
}

fn proposal_file_bytes(files: &RuntimeFiles) -> Vec<(PathBuf, Vec<u8>)> {
    [
        &files.ledger,
        &files.parameter_registry,
        &files.parameter_anchor,
        &files.topology_registry,
        &files.topology_anchor,
    ]
    .into_iter()
    .map(|path| {
        (
            path.clone(),
            fs::read(path).unwrap_or_else(|error| panic!("read {}: {error}", path.display())),
        )
    })
    .collect()
}

#[derive(Clone, Copy, Debug)]
enum ProposalPrefix {
    Parameter,
    ParameterThenTopology,
}

#[tokio::test]
async fn plasticity_owner_rejects_each_closed_prerequisite_without_durable_writes() {
    for missing in [
        MissingRuntimePrerequisite::CriticalStores,
        MissingRuntimePrerequisite::Revocation,
        MissingRuntimePrerequisite::RequiredPorts,
        MissingRuntimePrerequisite::AdmissionOpen,
    ] {
        // Each prefix has its own owner so a later request cannot hide a write
        // from the earlier refusal. Read complete files only after releasing
        // the production locks, which also exclude other handles on Windows.
        for prefix in [
            ProposalPrefix::Parameter,
            ProposalPrefix::ParameterThenTopology,
        ] {
            let daemon = AgentdFixture::new();
            let state = daemon.state().await;
            let runtime_root = tempfile::tempdir().expect("runtime root");
            let files = runtime_files(runtime_root.path());
            let ledger_binding = digest("ledger:admission-binding");
            let parameter_scope = digest("parameter-registry:admission");
            let topology_scope = digest("topology-registry:admission");
            let mut ledger = DurableLedger::create(
                new_file(&files.ledger),
                ledger_binding,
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
                digest("selected-artifact:admission"),
            );
            let signing = SigningFixture::new();
            let verifier = signing.verifier(sources.objective_digest);
            let request = signed_request(&sources, &ledger, &signing, &verifier);
            let topology_request = signed_topology_request(&sources, &ledger, &signing, &verifier);
            let ledger_snapshot = ledger.snapshot().expect("ledger snapshot");
            let ledger_anchor = LedgerAnchor {
                sequence: u64::try_from(ledger_snapshot.records().len()).expect("ledger sequence"),
                chain_digest: ledger_snapshot.head_digest,
            };
            let (parameter_writer, parameter_anchor_store) = bootstrap_agentd_plasticity_writer_v1(
                new_file(&files.parameter_registry),
                new_file(&files.parameter_anchor),
                parameter_scope,
                /*maximum_records*/ 32,
            )
            .expect("actual parameter owner");
            let (topology_writer, topology_anchor_store) = bootstrap_agentd_topology_writer_v1(
                new_file(&files.topology_registry),
                new_file(&files.topology_anchor),
                topology_scope,
                /*maximum_records*/ 32,
            )
            .expect("actual topology owner");
            drop((
                ledger,
                parameter_writer,
                parameter_anchor_store,
                topology_writer,
                topology_anchor_store,
            ));
            let before = proposal_file_bytes(&files);
            let ledger = DurableLedger::recover(
                existing_file(&files.ledger),
                ledger_binding,
                /*max_records*/ 32,
                LedgerRecovery::Acknowledged(ledger_anchor),
            )
            .expect("recover the same durable ledger");
            // These fresh registries have a reserved fence but no acknowledged
            // proposal. Resume that generation without issuing another fence.
            let (parameter_writer, parameter_anchor_store) = resume_agentd_plasticity_writer_v1(
                existing_file(&files.parameter_registry),
                existing_file(&files.parameter_anchor),
                parameter_scope,
                /*maximum_records*/ 32,
            )
            .expect("resume the same unacknowledged parameter owner");
            let (topology_writer, topology_anchor_store) = resume_agentd_topology_writer_v1(
                existing_file(&files.topology_registry),
                existing_file(&files.topology_anchor),
                topology_scope,
                /*maximum_records*/ 32,
            )
            .expect("resume the same unacknowledged topology owner");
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
                    .expect("compose actual producer and owner");
            close_runtime_prerequisite(&state, missing);
            let cancellation = CancellationToken::new();
            let owner_task = crate::plasticity_runtime::spawn_plasticity_runtime_v1(
                Arc::clone(&state),
                owner,
                cancellation.clone(),
            );
            let _stop_on_drop = StopOwnerOnDrop {
                cancellation: cancellation.clone(),
                abort: owner_task.abort_handle(),
            };

            let parameter_result = tokio::time::timeout(
                OWNER_TIMEOUT,
                state.submit_parameter_plasticity_v1(request, /*now*/ 50),
            )
            .await
            .expect("parameter admission must respond");
            assert!(
                matches!(
                    &parameter_result,
                    Err(PlasticityRuntimeCallErrorV1::Unavailable)
                ),
                "parameter request was not refused for {missing:?}: {parameter_result:?}",
            );
            if matches!(prefix, ProposalPrefix::ParameterThenTopology) {
                let topology_result = tokio::time::timeout(
                    OWNER_TIMEOUT,
                    state.submit_topology_plasticity_v1(topology_request, /*now*/ 50),
                )
                .await
                .expect("topology admission must respond");
                assert!(
                    matches!(
                        &topology_result,
                        Err(PlasticityRuntimeCallErrorV1::Unavailable)
                    ),
                    "topology request was not refused for {missing:?}: {topology_result:?}",
                );
            }

            cancellation.cancel();
            tokio::time::timeout(OWNER_TIMEOUT, owner_task)
                .await
                .expect("owner must stop")
                .expect("owner task join")
                .expect("owner shutdown");
            assert_eq!(
                proposal_file_bytes(&files),
                before,
                "durable writes for {missing:?} after {prefix:?}"
            );
        }
    }
}
