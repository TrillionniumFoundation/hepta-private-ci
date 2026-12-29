//! Exercise both actual proposal owners through the queued Agentd producer.

use std::io::Read;
use std::io::Seek;
use std::io::SeekFrom;
use std::time::Duration;

use tokio::task::AbortHandle;

use super::*;
use crate::PlasticityRuntimeCallErrorV1;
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

fn new_observed_file(
    path: &Path,
    observations: &mut Vec<(PathBuf, File)>,
) -> std::io::Result<File> {
    let file = new_file(path);
    if cfg!(windows) {
        observations.push((path.to_path_buf(), file.try_clone()?));
    }
    Ok(file)
}

fn proposal_file_bytes_while_owned(
    files: &RuntimeFiles,
    observations: &[(PathBuf, File)],
) -> std::io::Result<Vec<(PathBuf, Vec<u8>)>> {
    if !cfg!(windows) {
        return Ok(proposal_file_bytes(files));
    }
    [
        &files.ledger,
        &files.parameter_registry,
        &files.parameter_anchor,
        &files.topology_registry,
        &files.topology_anchor,
    ]
    .into_iter()
    .map(|path| {
        let mut file = &observations
            .iter()
            .find(|(observed_path, _)| observed_path == path)
            .ok_or_else(|| {
                std::io::Error::other(format!("missing observation handle for {}", path.display()))
            })?
            .1;
        // Duplicated Windows handles share the owner's cursor. These snapshots
        // run before the owner starts or after its closed-prerequisite response.
        let position = file.stream_position()?;
        let mut bytes = Vec::new();
        let read = file.rewind().and_then(|()| file.read_to_end(&mut bytes));
        let restored = file.seek(SeekFrom::Start(position));
        read?;
        restored?;
        Ok((path.clone(), bytes))
    })
    .collect()
}

#[tokio::test]
async fn plasticity_owner_rejects_each_closed_prerequisite_without_durable_writes()
-> std::io::Result<()> {
    for missing in [
        MissingRuntimePrerequisite::CriticalStores,
        MissingRuntimePrerequisite::Revocation,
        MissingRuntimePrerequisite::RequiredPorts,
        MissingRuntimePrerequisite::AdmissionOpen,
    ] {
        let daemon = AgentdFixture::new();
        let state = daemon.state().await;
        let runtime_root = tempfile::tempdir().expect("runtime root");
        let files = runtime_files(runtime_root.path());
        let mut observations = Vec::new();
        let mut ledger = DurableLedger::create(
            new_observed_file(&files.ledger, &mut observations)?,
            digest("ledger:admission-binding"),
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
        let (parameter_writer, parameter_anchor_store) = bootstrap_agentd_plasticity_writer_v1(
            new_observed_file(&files.parameter_registry, &mut observations)?,
            new_observed_file(&files.parameter_anchor, &mut observations)?,
            digest("parameter-registry:admission"),
            /*maximum_records*/ 32,
        )
        .expect("actual parameter owner");
        let (topology_writer, topology_anchor_store) = bootstrap_agentd_topology_writer_v1(
            new_observed_file(&files.topology_registry, &mut observations)?,
            new_observed_file(&files.topology_anchor, &mut observations)?,
            digest("topology-registry:admission"),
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
                .expect("compose actual producer and owner");
        let before = proposal_file_bytes_while_owned(&files, &observations)?;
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
        assert_eq!(
            proposal_file_bytes_while_owned(&files, &observations)?,
            before
        );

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
        assert_eq!(
            proposal_file_bytes_while_owned(&files, &observations)?,
            before
        );

        cancellation.cancel();
        tokio::time::timeout(OWNER_TIMEOUT, owner_task)
            .await
            .expect("owner must stop")
            .expect("owner task join")
            .expect("owner shutdown");
        drop(observations);
        assert_eq!(proposal_file_bytes(&files), before);
    }
    Ok(())
}
